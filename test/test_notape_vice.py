#!/usr/bin/env python3
"""Issue #24: behaviour of the NOTAPE KERNAL (build/jiffy/kernal.bin) in VICE.

Cassette access must fail cleanly with ?ILLEGAL DEVICE NUMBER, while the screen editor, IEC disk
access and RS232 OPEN keep working. SKIPPED (never PASS) when x64sc, c1541 or the NOTAPE ROM is
missing. Run: make notape-test (builds the ROM first) or python3 test/test_notape_vice.py -v
"""
import os
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from harness import config, disk  # noqa: E402
from harness.vice import Vice  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KERNAL = os.path.join(ROOT, "build", "jiffy", "kernal.bin")
need = unittest.skipUnless(config.X64SC and config.C1541 and os.path.exists(KERNAL),
                           "x64sc, c1541 and build/jiffy/kernal.bin (make jiffy-config) are required")
ILLEGAL = "?ILLEGAL DEVICE NUMBER"


def run_line(v, text, wait=1.5):
    v.type_line(text)
    v.free_run(wait)
    v.resume()
    return v.screen_text()


@need
class NoTapeBehaviour(unittest.TestCase):
    def test_boot(self):
        with Vice(kernal=KERNAL) as v:
            self.assertIn("READY.", v.screen_text())
            self.assertIn("38911 BASIC BYTES FREE", v.screen_text())

    def test_cassette_calls_fail_cleanly(self):
        for line in ('OPEN1,1,0,"X"', 'OPEN1,1,1,"X"', 'LOAD"X",1', 'SAVE"X",1', 'VERIFY"X",1', "OPEN1,1"):
            with Vice(kernal=KERNAL) as v:
                scr = run_line(v, line)
                self.assertIn(ILLEGAL, scr, line)
                self.assertIn("READY.", scr.split(ILLEGAL)[1], line)
                # machine is still usable afterwards
                scr = run_line(v, "PRINT 6*7")
                self.assertIn("42", scr)

    def test_iec_load_and_directory(self):
        with tempfile.TemporaryDirectory() as d:
            img = os.path.join(d, "a.d64")
            disk.make_disk(img, disk.ramp_prg(0x4001, 300), "hello")
            with Vice(kernal=KERNAL, disk=img) as v:
                scr = run_line(v, 'LOAD"HELLO",8,1', wait=6)
                self.assertNotIn("?", scr.replace("?  ", ""), scr)
                self.assertEqual(v.memget(0x4001, 0x4001)[0], disk.ramp_prg(0x4001, 300)[2])

    def test_rs232_open_still_works(self):
        with Vice(kernal=KERNAL) as v:
            scr = run_line(v, "OPEN2,2,0,CHR$(8):PRINT ST;\"OPENED\"")
            self.assertIn("OPENED", scr)
            self.assertNotIn(ILLEGAL, scr)


if __name__ == "__main__":
    unittest.main()
