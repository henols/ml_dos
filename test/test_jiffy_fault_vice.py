#!/usr/bin/env python3
"""KERNAL-024: recovery after a failed fast transfer, in VICE (build/jiffy-send/kernal.bin, true 1541).

A JiffyDOS drive is not needed to prove the recovery: the test arms the fast-path state by hand
(JFLAG bit 7, a byte pending in CIOUT, the EOI flag, as a half-sent byte would leave them) and
enters JE_RECOVER the way both bounded waits do (A = 1 write / 2 read, jmp JE_RECOVER). Then it checks
that
  * ST has exactly the code for the failure (read vs write distinguishable);
  * JFLAG bit 7, the CIOUT pending flag and R2D2 are cleared: no mid-transfer fallback, and the
    failed byte is not sent again by itself;
  * the IEC lines are idle ($DD00 bits 3-5 clear: ATN, CLK, DATA released);
  * the next SAVE is byte-exact on the standard engine (a stray pending byte would corrupt it).
The timeouts themselves need a drive that stops answering: JiffyDOS-drive fault injection is
SKIPPED (never PASS) without JIFFY_DRIVE_ROM, see docs/ERROR_RECOVERY.md.
Run: make jiffy-error-test
"""
import os, re, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import config, disk, ram  # noqa: E402
from harness.vice import Vice  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, "build", "jiffy-send")
KERNAL = os.path.join(BUILD, "kernal.bin")
need = unittest.skipUnless(config.X64SC and config.C1541 and os.path.exists(KERNAL),
                           "x64sc, c1541 and build/jiffy-send/kernal.bin (make jiffy-send-config)")
STATUS, C3P0, JFLAG, R2D2, D2PRA = 0x90, 0x94, 0x9E, 0xA3, 0xDD00
STUB = 0xC000
PAYLOAD = bytes(range(256)) * 2


def label(name):
    for ln in open(os.path.join(BUILD, "rom.lbl")):
        p = ln.split()
        if p[2] == "." + name:
            return int(p[1], 16)
    raise KeyError(name)


def failed_then_save(code):
    je = label("JE_RECOVER")
    with tempfile.TemporaryDirectory() as d:
        img = os.path.join(d, "s.d64")
        disk.make_disk(img, b"", "t")
        v = Vice(disk=img, kernal=KERNAL)
        try:
            ram.inject_ram(v, STUB, bytes([0xA9, code, 0x4C, je & 255, je >> 8]))
            v.memset(JFLAG, b"\x80")
            v.memset(C3P0, b"\x80")
            v.memset(R2D2, b"\x80")
            v.memset(STATUS, b"\x00")
            v.type_line("SYS%d" % STUB)
            v.free_run(2)
            v.resume()
            after = {k: v.g(a) for k, a in (("st", STATUS), ("jflag", JFLAG), ("c3p0", C3P0),
                                            ("r2d2", R2D2), ("dd00", D2PRA))}
            ram.inject_ram(v, 0x0801, PAYLOAD)
            v.memset(0x2B, bytes([0x01, 0x08]))
            end = 0x0801 + len(PAYLOAD)
            v.memset(0x2D, bytes([end & 0xFF, end >> 8]))
            v.type_line('SAVE"T",8')
            v.free_run(10)
            v.quit_flush()
        finally:
            v.close()
        data, why = disk.read_disk_file(img, "t")
    return after, data, why


@need
class Recovery(unittest.TestCase):
    def check(self, code):
        after, data, why = failed_then_save(code)
        self.assertEqual(after["st"], code, "ST must carry exactly the failure code")
        self.assertEqual(after["jflag"] & 0x80, 0, "fast mode must end with the failed transfer")
        self.assertEqual(after["c3p0"] & 0x80, 0, "pending CIOUT byte must be dropped")
        self.assertEqual(after["r2d2"], 0, "EOI flag must be cleared")
        self.assertEqual(after["dd00"] & 0x38, 0, "ATN, CLK and DATA must be released")
        self.assertIsNotNone(data, why)
        self.assertEqual(data[2:], PAYLOAD, "SAVE after recovery must be byte-exact")

    def test_write_failure_code_1(self):
        self.check(1)

    def test_read_failure_code_2(self):
        self.check(2)


if __name__ == "__main__":
    unittest.main()
