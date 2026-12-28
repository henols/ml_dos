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

DONE = 0x03FC        # BASIC line pokes 1 here when SAVE returned
STKEY = 0x91
STOPREQ = 0x03FB     # nonzero: the IRQ hook holds RUN/STOP down
HOOK = 0xC100
# IRQ hook: if STOPREQ then STKEY = $7F (RUN/STOP down), tick the jiffy clock, RTI; else the normal IRQ
HOOK_CODE = bytes.fromhex("adfb03f00aa97f859120eaff4c81ea4c31ea")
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
    ("S9", 0xC234, 100),     # header low byte $34
    ("SA", 0x1000, 256),     # exact page, end on a page boundary
]
ALL = bytes(range(256)) * 2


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


def run_cases(kernal, extra=None, jflag=0, cases=CASES):
    """SAVE every case in one VICE session; return {name: (file bytes or None, why)} and payloads."""
    payloads = {n: (s, pattern(l, 0x5A) if n != "S3" else ALL[:l]) for n, s, l in cases}
    with tempfile.TemporaryDirectory() as d:
        img = os.path.join(d, "s.d64")
        disk.make_disk(img, b"", "t")
        v = Vice(disk=img, kernal=kernal, extra_args=extra)
        try:
            v.memset(JFLAG, bytes([jflag]))
            for n, (s, p) in payloads.items():
                if not save_cmd(v, n, s, p):
                    raise TimeoutError("SAVE " + n + " did not return")
            v.quit_flush()
        finally:
            v.close()
        files = {n: disk.read_disk_file(img, n) for n in payloads}
    return files, payloads


def check_cases(tc, files, payloads):
    for n, (s, p) in payloads.items():
        data, why = files[n]
        tc.assertIsNotNone(data, "%s: %s" % (n, why))
        tc.assertEqual(data[:2], bytes([s & 0xFF, s >> 8]), n + " header")
        tc.assertEqual(data[2:], p, n + " payload")   # also proves exclusive end and exact length


def interrupted(kernal, extra=None, jflag=0):
    """RUN/STOP during a long SAVE, then prove the system is usable. Returns diagnostics."""
    big = pattern(0x3800, 0x33)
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
            v.free_run(4)                       # some bytes are on the bus
            v.memset(STKEY, b"\x7f")            # fast bursts keep IRQs masked: set it directly too
            v.memset(STOPREQ, b"\x01")
            end = time.time() + 40
            def back():
                t = v.screen_text()
                i = t.find("SAVING")
                return i >= 0 and "READY." in t[i:]
            while time.time() < end and not back():
                v.free_run(0.2)
            v.memset(STOPREQ, b"\x00")
            out["returned"] = back()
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
        self.assertTrue(out["returned"], "SAVE did not return after STOP")
        self.assertTrue(out["irq_running"], "IRQs stayed masked after interrupted SAVE")
        self.assertTrue(out["buffer_empty"], "CIOUT buffer flag left set")
        self.assertTrue(out["next_ok"], "next SAVE did not return")
        self.assertTrue(out["next_file"], "next SAVE wrote a wrong file")


@need
class StandardDrive(unittest.TestCase, _Interrupt):
    def test_save_cases_and_stock_identical(self):
        files, payloads = run_cases(KERNAL)
        check_cases(self, files, payloads)
        stock, _ = run_cases(STOCK)
        for n in files:
            self.assertEqual(files[n][0], stock[n][0], n + " differs from stock")

    def test_interrupted_save(self):
        self.check(interrupted(KERNAL))


@need
@need_jd
class JiffyDrive(unittest.TestCase, _Interrupt):
    def test_save_cases(self):
        files, payloads = run_cases(KERNAL, extra=["-dos1541", DRIVE_ROM], jflag=0x80)
        check_cases(self, files, payloads)

    def test_interrupted_save(self):
        self.check(interrupted(KERNAL, extra=["-dos1541", DRIVE_ROM], jflag=0x80))


if __name__ == "__main__":
    unittest.main()
