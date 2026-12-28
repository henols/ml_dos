"""Host test for the accelerated LOAD gate (KERNAL-022): kernal/jiffy/jiffy_load.s.

Assembles jiffy_load.s and runs JT_LOD/JT_GATE on the small 6502 interpreter from
test/test_jiffy_recv.py. JD_BANKSET and JT_RX (checked by test_jiffy_recv.py) are replaced by
traps that feed a scripted byte stream, so this checks the LOAD body only:
  * JT_LOD does the stock `jsr loding`, then enters JT_GATE;
  * JFLAG clear, or VERCK non-zero (VERIFY), falls back to the stock body ld40 with nothing touched;
  * a jiffy LOAD stores every byte at (EAL) ascending, none lost between the header (already read
    by the caller) and the payload, crosses page boundaries, and leaves EAL/EAH one past the last byte;
  * EOI sets STATUS bit 6, enables IRQs and exits to ld_done; a 1-byte file and a multi-page file work;
  * an empty file (EOI on the first byte) stores that single byte, as the stock loop does;
  * LOAD to relocated addresses ($0801, $C000, $07FF, $1FF0), as the caller left EAL/EAH.
Not covered: cycle timing, drive behaviour, throughput (needs a JiffyDOS drive ROM; see docs/LOAD.md).
Run: python3 test/test_jiffy_load.py
"""
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_jiffy_recv import CPU, Bus, ROOT, STATUS, JFLAG, JT_TERM  # noqa: E402

STOCK = {"ld40": 0xF4F3, "ld64": 0xF524, "ld_done": 0xF528, "loding": 0xF5D2,
         "acptr": 0xEE13, "csberr": 0xEDB2, "ld90": 0xF530}
VERCK, EAL, EAH = 0x93, 0xAE, 0xAF
FAKE_BANKSET, FAKE_RX = 0xFD00, 0xFD10


def build():
    d = tempfile.mkdtemp()
    with open(os.path.join(d, "stock_syms.inc"), "w") as f:
        f.write("".join(f"{k} = ${v:04X}\n" for k, v in STOCK.items()))
    with open(os.path.join(d, "fake.s"), "w") as f:
        f.write('.export JD_BANKSET, JT_RX\nJD_BANKSET = $%04X\nJT_RX = $%04X\n' % (FAKE_BANKSET, FAKE_RX))
    binf = os.path.join(d, "t.bin")
    cfg = os.path.join(d, "t.cfg")
    with open(cfg, "w") as f:
        f.write('MEMORY { M: start=$F900, size=$0700, file="%s", fill=yes, fillval=$00; }\n'
                'SEGMENTS { JIFFY_LOAD: load=M, type=ro, start=$FA50; JIFFY_STUB: load=M, type=ro, start=$FAC0; }\n' % binf)
    src = os.path.join(ROOT, "kernal", "jiffy")
    objs = []
    for name, path in (("load", os.path.join(src, "jiffy_load.s")), ("fake", os.path.join(d, "fake.s"))):
        o = os.path.join(d, name + ".o")
        subprocess.check_call(["ca65", "-I", src, "-I", d, path, "-o", o])
        objs.append(o)
    lbl = os.path.join(d, "t.lbl")
    subprocess.check_call(["ld65", "-C", cfg, "-Ln", lbl] + objs)
    syms = {}
    for ln in open(lbl):
        p = ln.split()
        syms[p[2].lstrip(".")] = int(p[1], 16)
    return open(binf, "rb").read(), syms


def run_load(code, S, data, start=0x0801, jflag=0x80, verck=0, entry="JT_GATE", last_term=0x40, stall_after=None, status=0):
    """Run the LOAD body feeding `data` through the fake JT_RX; EOI is signalled with the last byte."""
    bus = Bus([0] * 4)
    traps = {a: k for k, a in STOCK.items()}
    traps.update({FAKE_BANKSET: "bankset", FAKE_RX: "rx"})
    cpu = CPU(code, 0xF900, traps, bus)
    cpu.m[JFLAG], cpu.m[VERCK] = jflag, verck
    cpu.m[EAL], cpu.m[EAH] = start & 0xFF, start >> 8
    cpu.m[STATUS] = status
    cpu.i = 0
    pc, queue, log = S[entry], list(data), []
    while True:
        hit, pc = cpu.run(pc)
        log.append(hit)
        if hit == "rx":
            if stall_after is not None and len(data) - len(queue) >= stall_after - 1:
                bus.ready = False
            assert queue, "loop asked for more bytes than the file has"
            cpu.a = queue.pop(0)
            cpu.m[JT_TERM] = last_term if not queue else 0x00     # EOI = CLK high, DATA low
        elif hit not in ("bankset", "loding"):
            return cpu, log, queue
        lo = cpu.pop()
        pc = (lo | cpu.pop() << 8) + 1


def main():
    code, S = build()
    checks = 0

    # --- JT_LOD: stock `jsr loding` first, then the gate ---------------------------------------
    cpu, log, _ = run_load(code, S, [], jflag=0x00, entry="JT_LOD")
    # `jsr loding` is stubbed by the trap: it returns to JT_LOD, which then reaches ld40
    assert log[0] == "loding" and log[-1] == "ld40", "JT_LOD must call loding then gate: %s" % log
    checks += 1

    # --- EOI already seen in the header (empty file): stock body, fast mode forgotten ----------------
    cpu, log, _ = run_load(code, S, [], entry="JT_LOD", status=0x40)
    assert log[-1] == "ld40" and "rx" not in log and not cpu.m[JFLAG] & 0x80, log
    checks += 1

    # --- fallbacks: not jiffy, VERIFY -> stock body untouched ------------------------------------
    for jflag, verck in ((0x00, 0), (0x80, 1), (0x00, 1)):
        cpu, log, q = run_load(code, S, [1, 2, 3], jflag=jflag, verck=verck)
        assert log == ["ld40"], "flag=%02x verck=%d must use the stock body: %s" % (jflag, verck, log)
        assert (cpu.m[EAL], cpu.m[EAH], cpu.m[STATUS]) == (0x01, 0x08, 0) and cpu.m[0x0801] == 0
        checks += 1

    # --- jiffy LOAD: byte order, none lost, EOI, IRQ state ------------------------------------------
    for start, n in ((0x0801, 1), (0x0801, 5), (0xC000, 300), (0x07FF, 600), (0x1FF0, 0x2000)):
        data = [(i * 7 + 3) & 0xFF for i in range(n)]
        cpu, log, q = run_load(code, S, data, start=start)
        assert log[-1] == "ld_done", "must exit to ld_done: %s" % log[-3:]
        assert not q, "bytes left unread"
        got = [cpu.m[start + i] for i in range(n)]
        assert got == data, "start $%04X n=%d: stored bytes differ (first diff at %d)" % (
            start, n, next(i for i in range(n) if got[i] != data[i]))
        assert cpu.m[start + n] == 0 and cpu.m[start - 1] == 0, "stored outside the file"
        end = start + n
        assert (cpu.m[EAL], cpu.m[EAH]) == (end & 0xFF, end >> 8), "EA must point one past the last byte"
        assert cpu.m[STATUS] & 0x40, "EOI must set STATUS bit 6"
        assert cpu.i == 0, "IRQs must be re-enabled on exit"
        assert log.count("bankset") == 1
        checks += 1

    # --- page crossing hit exactly at the boundary --------------------------------------------------
    data = list(range(256)) * 2
    cpu, log, q = run_load(code, S, data, start=0x20FF)
    assert [cpu.m[0x20FF + i] for i in range(512)] == data
    checks += 1

    # --- never ends in a stock-drive state: STATUS only gets bit 6, no timeout bits --------------
    assert cpu.m[STATUS] == 0x40, "STATUS must be exactly EOI"
    checks += 1

    # --- stalled drive: bounded wait drops to the stock body at the right pointer --------------------
    data = [(i * 5 + 1) & 0xFF for i in range(10)]
    cpu, log, q = run_load(code, S, data, start=0x0801, stall_after=4)
    assert log[-1] == "ld40", "a stalled drive must fall back to the stock body: %s" % log[-3:]
    assert [cpu.m[0x0801 + i] for i in range(4)] == data[:4] and cpu.m[0x0805] == 0
    assert (cpu.m[EAL], cpu.m[EAH]) == (0x05, 0x08), "ld40 must resume at the next byte"
    assert cpu.i == 0, "IRQs must be re-enabled so STOP can be polled"
    checks += 1

    print("jiffy load: %d check groups passed (JT_LOD, fallbacks, order/page-crossing/EOI)" % checks)


if __name__ == "__main__":
    main()
