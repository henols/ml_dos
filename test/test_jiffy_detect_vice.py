#!/usr/bin/env python3
"""KERNAL-018: the detection ROM (build/jiffy/kernal.bin) must leave stock-drive LOADs untouched.

Standard 1541 (no JiffyDOS drive ROM): LOAD"*",8,1 must still relocate correctly (X preserved across
TALK/TKSA) and the probe must time out, leaving the capability flag ($9E bit 7) clear. The JiffyDOS-drive
case needs a proprietary drive ROM (JIFFY_DRIVE_ROM) and is SKIPPED, never PASS, when it is absent.
SKIPPED when x64sc, c1541 or the ROM is missing. Run: python3 test/test_jiffy_detect_vice.py -v
"""
import os, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import config, disk  # noqa: E402
from harness.vice import Vice  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KERNAL = os.path.join(ROOT, "build", "jiffy", "kernal.bin")
need = unittest.skipUnless(config.X64SC and config.C1541 and os.path.exists(KERNAL),
                           "x64sc, c1541 and build/jiffy/kernal.bin (make jiffy-config) are required")


@need
class StandardDrive(unittest.TestCase):
    def test_load_relocates_and_flag_clear(self):
        prg = disk.ramp_prg(0x4001, 300)
        with tempfile.TemporaryDirectory() as d:
            img = os.path.join(d, "a.d64")
            disk.make_disk(img, prg, "hello")
            with Vice(kernal=KERNAL, disk=img) as v:
                v.type_line('LOAD"HELLO",8,1')
                v.free_run(6); v.resume()
                self.assertEqual(v.memget(0x4001, 0x4001)[0], prg[2])
                self.assertEqual(v.memget(0x9E, 0x9E)[0] & 0x80, 0)


@unittest.skipUnless(os.environ.get("JIFFY_DRIVE_ROM"), "JIFFY_DRIVE_ROM (proprietary JiffyDOS drive ROM) not set")
class JiffyDrive(unittest.TestCase):
    def test_detected(self):
        self.skipTest("JiffyDOS drive ROM harness not available in this repository yet")


if __name__ == "__main__":
    unittest.main()
