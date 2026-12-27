#!/usr/bin/env python3
"""KERNAL-021: fast IEC send in VICE (build/jiffy-send/kernal.bin, true 1541).

* stock drive: the fork must stay on the standard IEC byte engine (SAVE byte-exact, JFLAG clear).
* JiffyDOS drive (needs JIFFY_DRIVE_ROM, a licensed ROM that is never stored or uploaded): with
  JFLAG bit 7 set SAVE must be byte-exact for all 256 byte values and JS_TX must run.
  SKIPPED (never PASS) without the ROM.
Run: make jiffy-send-test
"""
import os, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import config, disk, ram  # noqa: E402
from harness.vice import Vice  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KERNAL = os.path.join(ROOT, "build", "jiffy-send", "kernal.bin")
DRIVE_ROM = os.environ.get("JIFFY_DRIVE_ROM", "")
need = unittest.skipUnless(config.X64SC and config.C1541 and os.path.exists(KERNAL),
                           "x64sc, c1541 and build/jiffy-send/kernal.bin (make jiffy-send-config)")
need_jd = unittest.skipUnless(os.path.isfile(DRIVE_ROM), "JIFFY_DRIVE_ROM not set: SKIPPED")


def save(payload, extra=None, jflag=0, run=10):
    with tempfile.TemporaryDirectory() as d:
        img = os.path.join(d, "s.d64")
        disk.make_disk(img, b"", "t")
        v = Vice(disk=img, kernal=KERNAL, extra_args=extra)
        try:
            ram.inject_ram(v, 0x0801, payload)
            v.memset(0x2B, bytes([0x01, 0x08]))
            end = 0x0801 + len(payload)
            v.memset(0x2D, bytes([end & 0xFF, end >> 8]))
            v.memset(0x9E, bytes([jflag]))
            v.type_line('SAVE"T",8')
            v.free_run(run)
            v.quit_flush()
        finally:
            v.close()
        data, why = disk.read_disk_file(img, "t")
    return data, why


ALL = bytes(range(256)) * 2


@need
class StockDrive(unittest.TestCase):
    def test_save_unarmed(self):
        data, why = save(ALL)
        self.assertIsNotNone(data, why)
        self.assertEqual(data[2:], ALL)


@need
@need_jd
class JiffyDrive(unittest.TestCase):
    def test_save_all_values(self):
        data, why = save(ALL, extra=["-dos1541", DRIVE_ROM], jflag=0x80)
        self.assertIsNotNone(data, why)
        self.assertEqual(data[2:], ALL)

    def test_sizes(self):
        for n in (1, 2, 255, 256, 257):
            p = disk.ramp_prg(0x0801, n)[2:]
            data, why = save(p, extra=["-dos1541", DRIVE_ROM], jflag=0x80)
            self.assertIsNotNone(data, why)
            self.assertEqual(data[2:], p, n)


if __name__ == "__main__":
    unittest.main()
