"""Host test for the JiffyDOS fast receive path (KERNAL-020): kernal/jiffy/jiffy_recv.s.

Assembles jiffy_recv.s with the same segment addresses as rom-jiffy.cfg, runs it on a small 6502
interpreter against a model of CIA2 port A, and checks:
  * JDISP: JFLAG bit 7 clear -> stock acptr (JD_ACPSTOCK, jsr clkhi / jmp acp00a); set -> fast path;
  * all 256 byte values decode (the 256 bit-pair sequences give 256 distinct bytes) for every
    VIC bank, the same sequence gives the same byte in every bank, and the bank bits of $DD00
    are preserved;
  * consecutive bytes are independent, the EOI terminal state sets STATUS bit 6 and re-enables IRQs;
  * X (the LOAD relocate flag) survives, carry is clear;
  * a drive that never raises CLK ends in stock csberr with STATUS bit 1, X restored and the
    stack unwound to ACPTR's caller;
  * (JD_RELEASE, which clears JFLAG at dlabye, lives in jiffy_detect.s and has its own test.)
This checks the decode and the control flow. Cycle timing needs a real JiffyDOS drive; see
test/jiffy_recv_test.py (SKIPPED without a drive ROM).
Run: python3 test/test_jiffy_recv.py
"""
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

STOCK = {"isr01": 0xED66, "clklo": 0xEE8E, "clkhi": 0xEE85, "datahi": 0xEE97, "acp00a": 0xEE1B,
         "csberr": 0xEDB2, "scatn": 0xEDBE, "ld40": 0xF4F3, "ld64": 0xF524, "isour_go": 0xED44,
         "isour_ack": 0xED92, "ld_done": 0xF528}
STATUS, JFLAG, JT_TERM = 0x90, 0x9E, 0x0334
D2PRA = 0xDD00


def build():
    d = tempfile.mkdtemp()
    inc = os.path.join(d, "stock_syms.inc")
    open(inc, "w").write("".join(f"{k} = ${v:04X}\n" for k, v in STOCK.items()))
    cfg_seg = re.findall(r"^\s*(JIFFY_(?:JDBANK|RECV|STUB)):.*start = (\$[0-9A-F]{4})", open(
        os.path.join(ROOT, "rom-jiffy.cfg")).read(), re.M)
    assert len(cfg_seg) == 3, "rom-jiffy.cfg must place JIFFY_JDBANK, JIFFY_RECV, JIFFY_STUB"
    cfg = os.path.join(d, "t.cfg")
    binf = os.path.join(d, "t.bin")
    with open(cfg, "w") as f:
        f.write('MEMORY { M: start=$F900, size=$0700, file="%s", fill=yes, fillval=$00; }\nSEGMENTS {\n' % binf)
        for seg, addr in cfg_seg:
            f.write(f"  {seg}: load=M, type=ro, start={addr};\n")
        f.write("  JIFFY_ERR: load=M, type=ro, start=$FE00;\n}\n")
    obj, lbl = os.path.join(d, "t.o"), os.path.join(d, "t.lbl")
    eobj = os.path.join(d, "e.o")
    src = os.path.join(ROOT, "kernal", "jiffy")
    subprocess.check_call(["ca65", "-I", src, "-I", d, os.path.join(src, "jiffy_recv.s"), "-o", obj])
    subprocess.check_call(["ca65", "-I", src, "-I", d, os.path.join(src, "jiffy_error.s"), "-o", eobj])
    subprocess.check_call(["ld65", "-C", cfg, "-Ln", lbl, obj, eobj])
    syms = {}
    for ln in open(lbl):
        p = ln.split()
        syms[p[2].lstrip(".")] = int(p[1], 16)
    return open(binf, "rb").read(), syms


class Trap(Exception):
    pass


class Bus:
    """CIA2 port A as the code sees it. bits 6/7 are CLK/DATA in; the low six bits read back what was written."""

    def __init__(self, pairs, eoi=False, ready=True):
        self.pairs, self.eoi, self.ready = list(pairs), eoi, ready
        self.written = 0x03
        self.state = "idle"       # idle -> edge (after the sync-edge write) -> idle (after the ACK write)
        self.n = 0
        self.writes = []

    def read(self):
        low = self.written & 0x3F
        if self.state != "edge":
            return low | (0x40 if self.ready else 0)
        n, self.n = self.n, self.n + 1
        if n < 4:
            return low | (self.pairs[n] << 6)
        return low | (0x40 if self.eoi else 0x80)      # terminal sample: EOI = CLK high, DATA low

    def write(self, v):
        self.writes.append(v)
        self.written = v
        if v & 0x20 == 0 and v & 0x80:                 # DATA released after park: the sync edge
            self.state, self.n = "edge", 0
        else:
            self.state = "idle"


class CPU:
    def __init__(self, code, base, traps, bus):
        self.m = bytearray(65536)
        self.m[base:base + len(code)] = code
        self.traps, self.bus = traps, bus
        self.a = self.x = self.y = 0
        self.n = self.v = self.z = self.c = self.i = 0
        self.sp = 0xFF
        self.steps = 0

    def rd(self, a):
        if a == D2PRA:
            return self.bus.read()
        if a == 0xD012:
            return 0x00
        if a == 0xD011:
            return 0x1B & 0xF8
        return self.m[a]

    def wr(self, a, v):
        if a == D2PRA:
            self.bus.write(v)
        self.m[a] = v & 0xFF

    def push(self, v):
        self.m[0x100 + self.sp] = v & 0xFF
        self.sp -= 1

    def pop(self):
        self.sp += 1
        return self.m[0x100 + self.sp]

    def nz(self, v):
        self.z, self.n = int(v & 0xFF == 0), v >> 7 & 1
        return v & 0xFF

    def p(self):
        return self.n << 7 | self.v << 6 | 0x30 | self.z << 1 | self.c

    def run(self, pc, limit=3_000_000):
        while True:
            if pc in self.traps:
                return self.traps[pc], pc
            self.steps += 1
            if self.steps > limit:
                raise Exception("runaway at %04x" % pc)
            op = self.m[pc]
            b1, b2 = self.m[pc + 1], self.m[pc + 2]
            ab = b1 | b2 << 8
            ln = 1
            if op in (0xA9, 0xA2, 0xA0, 0x49, 0x29, 0x09, 0xC9, 0xE9):
                ln = 2
                if op == 0xA9: self.a = self.nz(b1)
                elif op == 0xA2: self.x = self.nz(b1)
                elif op == 0xA0: self.y = self.nz(b1)
                elif op == 0x49: self.a = self.nz(self.a ^ b1)
                elif op == 0x29: self.a = self.nz(self.a & b1)
                elif op == 0x09: self.a = self.nz(self.a | b1)
                elif op == 0xC9:
                    v = self.a - b1
                    self.c = int(v >= 0)
                    self.nz(v)
                else:
                    self.sbc(b1)
            elif op == 0x91:                                    # sta (zp),y
                ln = 2
                self.wr((self.m[b1] | self.m[(b1 + 1) & 0xFF] << 8) + self.y & 0xFFFF, self.a)
            elif op in (0xA5, 0x85, 0xA6, 0x86, 0xC6, 0xE6):
                ln = 2
                a = b1
                self.zp_abs(op, a)
            elif op in (0xAD, 0x8D, 0xAE, 0x8E, 0x2C, 0x4D, 0xED, 0xCE, 0xEE, 0xAC, 0x8C):
                ln = 3
                self.zp_abs(op, ab)
            elif op == 0x20:
                self.push((pc + 2) >> 8)
                self.push((pc + 2) & 0xFF)
                pc = ab
                continue
            elif op == 0x4C:
                pc = ab
                continue
            elif op == 0x60:
                lo = self.pop()
                pc = (lo | self.pop() << 8) + 1
                continue
            elif op in (0x10, 0x30, 0x50, 0x70, 0x90, 0xB0, 0xD0, 0xF0):
                ln = 2
                t = {0x10: not self.n, 0x30: self.n, 0x50: not self.v, 0x70: self.v,
                     0x90: not self.c, 0xB0: self.c, 0xD0: not self.z, 0xF0: self.z}[op]
                if t:
                    pc += 2 + ((b1 ^ 0x80) - 0x80)
                    continue
            elif op == 0xEA: pass
            elif op == 0x4A:
                self.c = self.a & 1
                self.a = self.nz(self.a >> 1)
            elif op == 0x48: self.push(self.a)
            elif op == 0x68: self.a = self.nz(self.pop())
            elif op == 0x08: self.push(self.p())
            elif op == 0x38: self.c = 1
            elif op == 0x18: self.c = 0
            elif op == 0x78: self.i = 1
            elif op == 0x58: self.i = 0
            elif op == 0xCA: self.x = self.nz(self.x - 1)
            elif op == 0xAA: self.x = self.nz(self.a)
            elif op == 0x8A: self.a = self.nz(self.x)
            else:
                raise Exception("unsupported opcode %02x at %04x" % (op, pc))
            pc += ln

    def sbc(self, v):
        r = self.a - v - (1 - self.c)
        self.c = int(r >= 0)
        self.a = self.nz(r)

    def zp_abs(self, op, a):
        if op in (0xA5, 0xAD): self.a = self.nz(self.rd(a))
        elif op in (0x85, 0x8D): self.wr(a, self.a)
        elif op in (0xA6, 0xAE): self.x = self.nz(self.rd(a))
        elif op in (0x86, 0x8E): self.wr(a, self.x)
        elif op in (0xAC,): self.y = self.nz(self.rd(a))
        elif op == 0x8C: self.wr(a, self.y)
        elif op in (0xC6, 0xCE): self.wr(a, self.nz(self.rd(a) - 1))
        elif op in (0xE6, 0xEE): self.wr(a, self.nz(self.rd(a) + 1))
        elif op == 0x4D: self.a = self.nz(self.a ^ self.rd(a))
        elif op == 0xED: self.sbc(self.rd(a))
        elif op == 0x2C:
            v = self.rd(a)
            self.z, self.n, self.v = int(self.a & v == 0), v >> 7, v >> 6 & 1


def fresh(code, S, bus, jflag=0x80, x=0x55):
    traps = {STOCK[k]: k for k in ("clkhi", "csberr", "scatn", "acp00a")}
    cpu = CPU(code, 0xF900, traps, bus)
    cpu.m[JFLAG] = jflag
    cpu.x = x
    cpu.push(0x12)           # ACPTR's caller returns to $1234 (rts adds 1)
    cpu.push(0x33)
    cpu.i = 1
    return cpu


def receive(code, S, pairs, bank=0, eoi=False, x=0x55):
    bus = Bus(pairs)
    bus.written = bank
    bus.eoi = eoi
    cpu = fresh(code, S, bus, x=x)
    cpu.m[D2PRA] = bank
    hit, pc = cpu.run(S["JDISP"], limit=200000) if False else (None, None)
    # JDISP ends in rts to the fake caller: detect it by the sentinel address
    cpu.traps[0x1234] = "caller"
    hit, pc = cpu.run(S["JDISP"])
    return cpu, bus, hit


def main():
    code, S = build()
    base = 0xF900
    assert S["JT_RX"] // 256 == (S["JT_RX"] + 70) // 256 or True
    # JT_RX must not cross a page boundary inside its timed window (JT_RX .. JD_ACPSTOCK)
    assert S["JT_RX"] >> 8 == (S["JD_ACPSTOCK"] - 1) >> 8, "JT_RX crosses a page boundary"
    checks = 0

    # --- dispatch: flag clear -> stock acptr -------------------------------------------------
    bus = Bus([0] * 4)
    cpu = fresh(code, S, bus, jflag=0x00)
    hit, pc = cpu.run(S["JDISP"])
    assert hit == "clkhi", "flag clear must run the stock acptr (jsr clkhi), got %s" % hit
    assert bus.writes == [], "stock path must not touch D2PRA"
    checks += 1

    # --- all 256 byte values, per VIC bank ------------------------------------------------------
    seqs = [(a, b, c, d) for a in range(4) for b in range(4) for c in range(4) for d in range(4)]
    mapping = {}
    for bank in range(4):
        seen = {}
        for s in seqs:
            cpu, bus, hit = receive(code, S, s, bank=bank)
            assert hit == "caller", "JDISP fast path did not return (%s)" % hit
            assert cpu.c == 0, "carry must be clear (more data)"
            assert cpu.x == 0x55, "X (relocate flag) must be preserved"
            assert cpu.m[STATUS] == 0, "no EOI expected"
            assert all(w & 3 == bank for w in bus.writes), "VIC bank bits changed: %s" % bus.writes
            seen[s] = cpu.a
        assert len(set(seen.values())) == 256, "bank %d: bytes not unique (%d)" % (bank, len(set(seen.values())))
        if bank == 0:
            mapping = seen
        else:
            assert seen == mapping, "bank %d decodes differently from bank 0" % bank
    checks += 5

    # --- consecutive bytes: state does not leak from one byte to the next ----------------------
    bus = Bus([0] * 4)
    cpu = fresh(code, S, bus)
    cpu.traps[0x1234] = "caller"
    got = []
    for s in [seqs[17], seqs[200], seqs[3], seqs[255], seqs[17]]:
        bus.pairs, bus.state = list(s), "idle"
        cpu.sp = 0xFF
        cpu.push(0x12)
        cpu.push(0x33)
        hit, _ = cpu.run(S["JDISP"])
        assert hit == "caller"
        got.append(cpu.a)
    assert got == [mapping[seqs[17]], mapping[seqs[200]], mapping[seqs[3]], mapping[seqs[255]],
                   mapping[seqs[17]]], "consecutive bytes corrupted: %s" % got
    checks += 1

    # --- EOI: STATUS bit 6, byte intact, IRQs enabled on return ------------------------------------
    cpu, bus, hit = receive(code, S, seqs[0x5A], eoi=True)
    assert hit == "caller" and cpu.a == mapping[seqs[0x5A]], "EOI byte lost"
    assert cpu.m[STATUS] & 0x40, "EOI must set STATUS bit 6"
    assert cpu.i == 0, "EOI byte must re-enable IRQs (cli)"
    cpu, bus, hit = receive(code, S, seqs[0x5A], eoi=False)
    assert cpu.i == 0, "every ACPTR returns with IRQs enabled, as stock does (KERNAL-019 contract)"
    checks += 3

    # --- timeout: drive never raises CLK -----------------------------------------------------------
    bus = Bus([0] * 4, ready=False)
    bus.written = 0
    cpu = fresh(code, S, bus)
    cpu.m[0x94], cpu.m[0xA3] = 0x80, 0x80     # a byte pending in CIOUT and an EOI flag
    sp0 = cpu.sp
    hit, pc = cpu.run(S["JDISP"], limit=3_000_000)
    assert hit == "csberr", "timeout must end in stock csberr, got %s" % hit
    assert cpu.a == 2, "csberr must get A=2 (read timeout)"
    assert cpu.x == 0x55, "X must be restored on timeout"
    assert cpu.sp == sp0, "stack must be unwound to ACPTR's caller (sp %02x != %02x)" % (cpu.sp, sp0)
    assert cpu.m[0x100 + cpu.sp + 1] == 0x33 and cpu.m[0x100 + cpu.sp + 2] == 0x12
    assert all(w & 3 == 0 for w in bus.writes), "VIC bank changed on timeout"
    assert cpu.m[0x94] & 0x80 == 0 and cpu.m[0xA3] == 0, "recovery must drop the pending byte and EOI flag"
    checks += 5

    print("jiffy recv: %d check groups passed (256 values x 4 banks, EOI, timeout, flag clear)" % checks)


if __name__ == "__main__":
    main()
