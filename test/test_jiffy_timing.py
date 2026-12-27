#!/usr/bin/env python3
"""KERNAL-019: tests of tools/jiffy_timing.py (cycle table, real sources, negative cases).
Needs ca65/ld65 only. Run: python3 test/test_jiffy_timing.py -v
"""
import contextlib
import io
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import jiffy_timing as jt  # noqa: E402

SRC = os.path.join(ROOT, "kernal", "jiffy")
need = unittest.skipUnless(shutil.which("ca65") and shutil.which("ld65"), "ca65/ld65 required")


def op(name, mode):
    return [c for c, v in jt.OPS.items() if v[0] == name and v[1] == mode][0]


class CycleTable(unittest.TestCase):
    def test_base_costs(self):
        self.assertEqual(jt.OPS[op("bit", "abs")][2], 4)
        self.assertEqual(jt.OPS[op("bne", "rel")][2], 2)
        self.assertEqual(jt.OPS[op("lda", "absy")][2:], (4, 1))   # 5 with a page cross

    def walk(self, base, code, decisions=""):
        mem = bytes(code) + bytes([0xEA])
        return jt.walk(mem, base, base, base + len(code), decisions)

    def test_taken_branch(self):
        bne = op("bne", "rel")
        self.assertEqual(self.walk(0x2000, [bne, 0x00], decisions="T")[0], 3)
        self.assertEqual(self.walk(0x2000, [bne, 0x00], decisions="N")[0], 2)

    def test_taken_branch_page_cross_refused(self):
        bne = op("bne", "rel")
        mem = bytes([0xEA] * 0xFE) + bytes([bne, 0x02, 0xEA, 0xEA, 0xEA])
        with self.assertRaises(jt.TimingError):
            jt.walk(mem, 0x2000, 0x20FE, 0x2104, "T")

    def test_indexed_access_refused(self):
        mem = bytes([op("lda", "absy"), 0xFF, 0x20, 0xEA])
        with self.assertRaises(jt.TimingError):
            jt.walk(mem, 0x2000, 0x2000, 0x2003)


@need
class Sources(unittest.TestCase):
    def run_tool(self, src):
        out = tempfile.mkdtemp()
        so, se = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(so), contextlib.redirect_stderr(se):
            rc = jt.main(["--src", src, "--out", out])
        return rc, so.getvalue(), se.getvalue()

    def mutated(self, fname, marker, insert):
        d = tempfile.mkdtemp()
        shutil.copytree(SRC, d, dirs_exist_ok=True)
        p = os.path.join(d, fname)
        with open(p) as f:
            text = f.read()
        self.assertIn(marker, text)
        with open(p, "w") as f:
            f.write(text.replace(marker, insert + marker, 1))
        return d

    def test_real_sources_match_budget(self):
        rc, out, err = self.run_tool(SRC)
        self.assertEqual(rc, 0, err)
        self.assertIn("rules ok", out)

    def test_nop_in_timed_window_fails(self):
        d = self.mutated("jiffy_recv.s", "JT_MK_RD0:", "        nop\n")
        rc, _, err = self.run_tool(d)
        self.assertEqual(rc, 1)
        self.assertIn("rx_", err)

    def test_page_shift_fails(self):
        failed = []
        for n in range(0, 256, 8):
            d = self.mutated("jiffy_send.s", "JS_RG:", "        .res %d, $EA\n" % n if n else "")
            rc, _, err = self.run_tool(d)
            if rc and "tx_guard_loop" in err:
                failed.append(n)
        self.assertTrue(failed, "no padding made the JS_RG loop straddle a page")


if __name__ == "__main__":
    unittest.main()
