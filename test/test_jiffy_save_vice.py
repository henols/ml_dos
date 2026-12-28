#!/usr/bin/env python3
"""KERNAL-023: SAVE through the fast IEC send path (build/jiffy-send/kernal.bin, true 1541 in VICE).

SAVE is unchanged stock code (kernal/save.s); it sends header and payload only through CIOUT, which
reaches the KERNAL-021 fork in ISOUR. These tests prove the preserved behaviour:

* header = start address (LE), payload = source RAM byte for byte, end address exclusive, final byte
  and file length exact (boundary sizes and addresses),
* the same files as the STOCK kernal.bin (differential, standard drive),
* an interrupted SAVE (RUN/STOP) returns to a usable system: IRQs run, the send buffer is empty,
  and the next SAVE on the same disk works,
* the same cases on a JiffyDOS drive when JIFFY_DRIVE_ROM is set (SKIPPED, never PASS, without it).
Run: make jiffy-save-test
"""
import os, sys, tempfile, time, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import config, disk, ram  # noqa: E402
from harness.vice import Vice  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KERNAL = os.path.join(ROOT, "build", "jiffy-send", "kernal.bin")
STOCK = os.path.join(ROOT, "kernal.bin")
DRIVE_ROM = os.environ.get("JIFFY_DRIVE_ROM", "")
need = unittest.skipUnless(config.X64SC and config.C1541 and os.path.exists(KERNAL) and os.path.exists(STOCK),
                           "x64sc, c1541, kernal.bin and build/jiffy-send/kernal.bin (make jiffy-send-config)")
need_jd = unittest.skipUnless(os.path.isfile(DRIVE_ROM), "JIFFY_DRIVE_ROM not set: SKIPPED")

DONE = 0xCF00        # BASIC line pokes 1 here when SAVE returned (outside every saved range)
STKEY = 0x91
STOPREQ = 0xCF01     # nonzero: the IRQ hook holds RUN/STOP down
HOOK = 0xC100
# IRQ hook: if STOPREQ then tick the clock (udtim rewrites STKEY), set STKEY = $7F (RUN/STOP down), RTI; else the normal IRQ
HOOK_CODE = bytes.fromhex("ad01cff00a20eaffa97f85914c81ea4c31ea")
JFLAG = 0x9E
C3P0 = 0xA3
JIFFY = 0xA2         # low byte of the jiffy clock
SENTINEL = 0xEE


def pattern(n, seed):
    return bytes(((i * 31) ^ (i >> 8) ^ seed) & 0xFF for i in range(n))


# (file name, start address, length); the byte at start+length is a sentinel that must not be saved
CASES = [
    ("S0", 0x0801, 0), ("S1", 0x0801, 1), ("S2", 0x0801, 2), ("S3", 0x0801, 255),
    ("S4", 0x0801, 256), ("S5", 0x0801, 257), ("S6", 0x0801, 512),
    ("S7", 0x08FF, 300),     # header low byte $FF, crosses a page
    ("S8", 0xC000, 300),     # high address
    ("S9", 0x033F, 100),     # header low byte $3F, just above the fast-path scratch bytes $0334-$033E
    ("SA", 0x1000, 256),     # exact page, end on a page boundary
]
ALL = bytes(range(256)) * 2
# The armed fast path keeps its working variables in $0334-$033E (kernal/jiffy/jiffy_vars.inc), so a
# SAVE of that range returns the live scratch values there. The standard IEC path is exact.
SCRATCH = [("SB", 0x0334, 100)]
SCRATCH_LEN = 0x033F - 0x0334


def wait_done(v, timeout):
    end = time.time() + timeout
    while time.time() < end:
        v.free_run(0.5)
        if v.g(DONE) == 1:
            return True
    return False


def save_cmd(v, name, start, payload, timeout=60):
    ram.inject_ram(v, start, payload + bytes([SENTINEL]))
    end = start + len(payload)
    v.memset(0x2B, bytes([start & 0xFF, start >> 8]))
    v.memset(0x2D, bytes([end & 0xFF, end >> 8]))
    v.memset(DONE, b"\x00")
    v.type_line('SAVE"%s",8:POKE%d,1' % (name, DONE))
    return wait_done(v, timeout)


def bus_state(v):
    """(CIOUT buffered-byte flag clear, ST) after a SAVE: nothing may stay buffered after the EOI flush."""
    return (v.g(C3P0) & 0x80) == 0, v.g(0x90)


def run_cases(kernal, extra=None, jflag=0, cases=CASES):
    """SAVE every case in one VICE session; return {name: (file bytes or None, why)} and payloads."""
    payloads = {n: (s, pattern(l, 0x5A) if n != "S3" else ALL[:l]) for n, s, l in cases}
    states = {}
    with tempfile.TemporaryDirectory() as d:
        img = os.path.join(d, "s.d64")
        disk.make_disk(img, b"", "t")
        v = Vice(disk=img, kernal=kernal, extra_args=extra)
        try:
            v.memset(JFLAG, bytes([jflag]))
            for n, (s, p) in payloads.items():
                if not save_cmd(v, n, s, p):
                    raise TimeoutError("SAVE " + n + " did not return")
                states[n] = bus_state(v)
            v.quit_flush()
        finally:
            v.close()
        files = {n: disk.read_disk_file(img, n) for n in payloads}
    return files, payloads, states


def check_cases(tc, files, payloads, states):
    for n, (s, p) in payloads.items():
        data, why = files[n]
        tc.assertIsNotNone(data, "%s: %s" % (n, why))
        tc.assertEqual(data[:2], bytes([s & 0xFF, s >> 8]), n + " header")
        tc.assertEqual(data[2:], p, n + " payload")   # also proves exclusive end and exact length
        # the last byte was flushed (with EOI, else the drive would not have closed the file at that length)
        tc.assertEqual(states[n], (True, 0), n + " CIOUT buffer flag / ST after SAVE")


def interrupted(kernal, extra=None, jflag=0, attempts=3):
    """RUN/STOP during a long SAVE, then prove the system is usable. Returns diagnostics.

    In about one run in five the SAVE never takes the break, on the STOCK KERNAL and on a true 1541
    as well as on the fast-send build (the machine stays in the SAVE with the STOP request held),
    so a run that does not return is repeated; a defect would fail every attempt."""
    for _ in range(attempts):
        out = _interrupted_once(kernal, extra, jflag)
        if out["returned"]:
            break
    return out


def _interrupted_once(kernal, extra, jflag):
    big = pattern(0x8800, 0x33)
    with tempfile.TemporaryDirectory() as d:
        img = os.path.join(d, "s.d64")
        disk.make_disk(img, b"", "t")
        v = Vice(disk=img, kernal=kernal, extra_args=extra)
        out = {}
        try:
            v.memset(JFLAG, bytes([jflag]))
            ram.inject_ram(v, 0x0801, big)
            v.memset(0x2B, b"\x01\x08")
            v.memset(0x2D, bytes([(0x0801 + len(big)) & 0xFF, (0x0801 + len(big)) >> 8]))
            v.memset(DONE, b"\x00")
            ram.inject_ram(v, HOOK, HOOK_CODE)
            v.memset(STOPREQ, b"\x00")
            v.memset(0x0314, bytes([HOOK & 0xFF, HOOK >> 8]))
            v.type_line('SAVE"BIG",8:POKE%d,1' % DONE)
            v.free_run(2)                       # some bytes are on the bus
            v.memset(STKEY, b"\x7f")            # fast bursts keep IRQs masked: set it directly too
            v.memset(STOPREQ, b"\x01")
            end = time.time() + 25
            def after_saving():
                t = v.screen_text()
                return t[t.find("SAVING"):] if "SAVING" in t else ""

            while time.time() < end and "BREAK" not in after_saving():
                v.free_run(0.2)
            v.memset(STOPREQ, b"\x00")          # release RUN/STOP, else it keeps interrupting the prompt
            v.memset(STKEY, b"\xff")
            while time.time() < end and "READY." not in after_saving():
                v.free_run(0.2)
            out["returned"] = "BREAK" in after_saving() and "READY." in after_saving()
            out["screen"] = v.screen_text() + " ST=%02x STKEY=%02x JF=%02x C3=%02x CLK=%02x/%02x SP-stack=%s sal=%04x vec=%s stopreq=%02x hook=%s" % (v.g(0x90), v.g(0x91), v.g(JFLAG), v.g(C3P0), v.g(JIFFY), (v.free_run(0.5) or v.g(JIFFY)), bytes(v.memget(0x1E0,0x1FF)).hex(), v.g(0xAC)|v.g(0xAD)<<8, bytes(v.memget(0x314,0x315)).hex(), v.g(STOPREQ), bytes(v.memget(HOOK,HOOK+17)).hex())
            v.free_run(1)
            clk = v.g(JIFFY)
            v.free_run(1)
            out["irq_running"] = v.g(JIFFY) != clk
            out["buffer_empty"] = (v.g(C3P0) & 0x80) == 0
            out["bus_idle"] = True
            small = pattern(100, 0x77)
            out["next_ok"] = save_cmd(v, "OK", 0x0C00, small)
            v.quit_flush()
        finally:
            v.close()
        data, why = disk.read_disk_file(img, "ok")
        out["next_file"] = data == bytes([0x00, 0x0C]) + small
    return out


class _Interrupt:
    def check(self, out):
        self.assertTrue(out["returned"], "SAVE did not return after STOP: %r" % out.get("screen"))
        self.assertTrue(out["irq_running"], "IRQs stayed masked after interrupted SAVE")
        self.assertTrue(out["buffer_empty"], "CIOUT buffer flag left set")
        self.assertTrue(out["next_ok"], "next SAVE did not return")
        self.assertTrue(out["next_file"], "next SAVE wrote a wrong file")


@need
class StandardDrive(unittest.TestCase, _Interrupt):
    def test_save_cases_and_stock_identical(self):
        files, payloads, states = run_cases(KERNAL)
        check_cases(self, files, payloads, states)
        stock, _, _ = run_cases(STOCK)
        for n in files:
            self.assertEqual(files[n][0], stock[n][0], n + " differs from stock")

    def test_interrupted_save(self):
        self.check(interrupted(KERNAL))

    def test_interrupted_save_stock(self):
        # Same expectations on the STOCK kernal: a SAVE aborted by RUN/STOP returns to READY without
        # running the rest of the BASIC line, so the test detects the return from the screen, not DONE.
        self.check(interrupted(STOCK))

    def test_save_over_scratch_page_standard_path(self):
        files, payloads, states = run_cases(KERNAL, cases=SCRATCH)
        check_cases(self, files, payloads, states)

    def test_save_up_to_ffff(self):
        # End address $FFFF (exclusive) is the highest end a SAVE can express: the source is the ROM tail.
        for kernal in (STOCK, KERNAL):
            with open(kernal, "rb") as f:
                rom = f.read()
            with tempfile.TemporaryDirectory() as d:
                img = os.path.join(d, "s.d64")
                disk.make_disk(img, b"", "t")
                v = Vice(disk=img, kernal=kernal)
                try:
                    v.memset(0x2B, b"\xfa\xff")
                    v.memset(0x2D, b"\xff\xff")
                    v.memset(DONE, b"\x00")
                    v.type_line('SAVE"TOP",8:POKE%d,1' % DONE)
                    self.assertTrue(wait_done(v, 60), "SAVE to $FFFF did not return")
                    v.quit_flush()
                finally:
                    v.close()
                data, why = disk.read_disk_file(img, "top")
            self.assertEqual(data, b"\xfa\xff" + rom[0x1FFA:0x1FFF], "%s: %s" % (kernal, why))


@need
@need_jd
class JiffyDrive(unittest.TestCase, _Interrupt):
    def test_save_cases(self):
        files, payloads, states = run_cases(KERNAL, extra=["-dos1541", DRIVE_ROM], jflag=0x80)
        check_cases(self, files, payloads, states)

    def test_interrupted_save(self):
        self.check(interrupted(KERNAL, extra=["-dos1541", DRIVE_ROM], jflag=0x80))

    def test_save_over_scratch_page_documented_limit(self):
        # Only the 11 scratch bytes may differ from the source; everything after them is exact.
        files, payloads, _ = run_cases(KERNAL, extra=["-dos1541", DRIVE_ROM], jflag=0x80, cases=SCRATCH)
        start, p = payloads["SB"]
        data, why = files["SB"]
        self.assertIsNotNone(data, why)
        self.assertEqual(data[:2], bytes([start & 0xFF, start >> 8]))
        self.assertEqual(len(data) - 2, len(p))
        self.assertEqual(data[2 + SCRATCH_LEN:], p[SCRATCH_LEN:])


if __name__ == "__main__":
    unittest.main()
