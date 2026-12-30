"""KERNAL-033: tests for tools/rom_savings.py (synthetic data, no toolchain needed).

Run: python3 test/test_rom_savings.py -v
"""
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import rom_savings  # noqa: E402

MAP = """Modules list:
Segment list:
-------------
Name                  Start     End    Size  Align
----------------------------------------------------
LOBASIC               00A000  00BFFF  002000  00001
%s

Exports list:
"""


class Savings(unittest.TestCase):
    def test_read_segments_filters_window(self):
        with tempfile.NamedTemporaryFile("w", suffix=".map", delete=False) as f:
            f.write(MAP % "EDITOR                00E500  00ED08  000809  00001\n"
                    "EMPTY                 00F000  00EFFF  000000  00001\n"
                    "KVAR                  000200  0002A6  0000A7  00001")
        try:
            self.assertEqual(rom_savings.read_segments(f.name), {"EDITOR": 0x809})
        finally:
            os.unlink(f.name)

    def test_saving_is_negative_and_ok(self):
        lines, errors = rom_savings.compare({"jiffy": {"A": 10, "B": 5}}, {"jiffy": {"A": 8, "B": 5}})
        self.assertEqual(errors, [])
        self.assertTrue(any("-2" in l for l in lines))

    def test_growth_fails(self):
        _, errors = rom_savings.compare({"jiffy": {"A": 10}}, {"jiffy": {"A": 11}})
        self.assertEqual(len(errors), 1)

    def test_new_segment_fails(self):
        _, errors = rom_savings.compare({"jiffy": {"A": 10}}, {"jiffy": {"A": 10, "N": 1}})
        self.assertEqual(len(errors), 1)

    def test_unknown_config_fails(self):
        _, errors = rom_savings.compare({}, {"keys": {"A": 1}})
        self.assertEqual(len(errors), 1)

    def test_stock_mismatch_flagged(self):
        with tempfile.TemporaryDirectory() as d:
            os.mkdir(os.path.join(d, "baseline"))
            with open(os.path.join(d, "baseline", "stock.sha256"), "w") as f:
                f.write("# c\n" + "0" * 64 + "  kernal.bin\n")
            with open(os.path.join(d, "kernal.bin"), "wb") as f:
                f.write(b"x")
            self.assertFalse(rom_savings.stock_ok(d))


if __name__ == "__main__":
    unittest.main()
