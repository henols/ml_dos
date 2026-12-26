#!/usr/bin/env python3
"""KERNAL-016: the ca65 JiffyDOS port must match the upstream ACME build.

Needs acme, ca65/ld65, the references/dolffydos submodule and a stock build (make). Without
them the tests are SKIPPED, never passed.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = os.path.join(ROOT, "tools", "jiffy_compare.py")


def missing():
    for exe in ("acme", "ca65", "ld65"):
        if not shutil.which(exe):
            return exe + " not installed"
    for path in ("references/dolffydos/kernal/kernal.asm", "rom.txt", "kernal.bin"):
        if not os.path.exists(os.path.join(ROOT, path)):
            return path + " missing (git submodule update --init; make)"
    return None


@unittest.skipIf(missing(), missing() or "")
class JiffyCompare(unittest.TestCase):
    def run_tool(self, src, out):
        return subprocess.run([sys.executable, TOOL, "--src", src, "--out", out],
                              capture_output=True, text=True)

    def test_port_matches_upstream(self):
        with tempfile.TemporaryDirectory() as out:
            r = self.run_tool(os.path.join(ROOT, "kernal", "jiffy"), out)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("allowed diffs", r.stdout)

    def test_flipped_nop_pad_is_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "jiffy")
            shutil.copytree(os.path.join(ROOT, "kernal", "jiffy"), src)
            cal = os.path.join(src, "jiffy_cal.inc")
            text = open(cal).read()
            self.assertIn("JT_R0 = 5", text)
            open(cal, "w").write(text.replace("JT_R0 = 5", "JT_R0 = 4"))
            r = self.run_tool(src, os.path.join(tmp, "out"))
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("UNEXPECTED diffs", r.stdout + r.stderr)

    # serial4.0.s is excluded: KERNAL-018 splices it under .ifdef JIFFY_DETECT; the STOCK sha256
    # baseline (make baseline) proves the STOCK image is unchanged.
    def test_stock_rom_untouched_by_port(self):
        # serial4.0.s carries the guarded ACPTR splice (KERNAL-020); stock.sha256 covers its STOCK bytes.
        out = subprocess.run(["git", "diff", "--stat", "HEAD", "--", "basic", "kernal/kernal.s",
                              "kernal/load.s"],
                             cwd=ROOT, capture_output=True, text=True).stdout
        self.assertEqual(out.strip(), "")


if __name__ == "__main__":
    unittest.main()
