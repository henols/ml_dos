#!/usr/bin/env python3
"""Tests for tools/ci-report.py (no emulator needed)."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = os.path.join(ROOT, "tools", "ci-report.py")
OK, BAD, SKIP = "\u2713", "\u2717", "-"


class GateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out = os.path.join(self.tmp.name, "out")

    def jiffy_dir(self, supplied, marks=None):
        d = os.path.join(self.tmp.name, "jiffy")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "manifest.txt"), "w") as f:
            f.write("supplied JiffyDOS drive ROM: %s\n" % ("8192 bytes sha256 x" if supplied else "none"))
        for video in ("pal", "ntsc"):
            with open(os.path.join(d, "regress-%s.txt" % video), "w", encoding="utf-8") as f:
                for m in (marks or [(OK, "stock-serial LOAD")]):
                    f.write("  %s %s\n" % m)
        return d

    def run_tool(self, *args):
        r = subprocess.run([sys.executable, TOOL, "--out", self.out] + list(args),
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
        with open(os.path.join(self.out, "report.json")) as f:
            return r.returncode, json.load(f), r.stdout

    def test_all_pass(self):
        rc, rep, _ = self.run_tool("--step", "build=0", "--step", "stock-test=0")
        self.assertEqual(rc, 0)
        self.assertEqual(rep["verdict"], "PASSED")

    def test_failed_mandatory_fails(self):
        rc, rep, _ = self.run_tool("--step", "build=0", "--step", "stock-test=1")
        self.assertEqual(rc, 1)
        self.assertEqual(rep["verdict"], "FAILED")

    def test_step_without_code_is_a_failure(self):
        rc, _, _ = self.run_tool("--step", "stock-test")
        self.assertEqual(rc, 1)

    def test_missing_jiffy_rom_is_explicit_skip(self):
        rc, rep, out = self.run_tool("--step", "build=0", "--jiffy-dir", self.jiffy_dir(False))
        self.assertEqual(rc, 0)
        statuses = {c["name"]: c["status"] for c in rep["checks"]}
        self.assertEqual(statuses["jiffy-serial-pal"], "SKIPPED")
        self.assertEqual(statuses["jiffy-serial-ntsc"], "SKIPPED")
        self.assertIn("SKIPPED is not a pass", out)

    def test_release_without_jiffy_rom_fails(self):
        rc, _, _ = self.run_tool("--step", "build=0", "--require-jiffy", "--jiffy-dir", self.jiffy_dir(False))
        self.assertEqual(rc, 1)

    def test_release_without_jiffy_dir_fails(self):
        rc, _, _ = self.run_tool("--step", "build=0", "--require-jiffy")
        self.assertEqual(rc, 1)

    def test_release_with_passing_jiffy_tests(self):
        d = self.jiffy_dir(True, [(OK, "jiffy-serial LOAD"), (OK, "jiffy-serial SAVE")])
        rc, rep, _ = self.run_tool("--step", "build=0", "--require-jiffy", "--jiffy-dir", d)
        self.assertEqual(rc, 0)
        self.assertEqual([c["status"] for c in rep["checks"]][1:], ["PASS", "PASS"])

    def test_supplied_rom_but_skipped_tests_fail_release(self):
        d = self.jiffy_dir(True, [(OK, "jiffy-serial LOAD"), (SKIP, "jiffy-serial SAVE")])
        rc, _, _ = self.run_tool("--step", "build=0", "--require-jiffy", "--jiffy-dir", d)
        self.assertEqual(rc, 1)

    def test_failed_optional_jiffy_test_fails_standard_run(self):
        d = self.jiffy_dir(True, [(BAD, "jiffy-serial LOAD")])
        rc, _, _ = self.run_tool("--step", "build=0", "--jiffy-dir", d)
        self.assertEqual(rc, 1)

    def test_supplied_rom_without_jiffy_lines_is_not_a_pass(self):
        d = self.jiffy_dir(True)
        rc, _, _ = self.run_tool("--step", "build=0", "--require-jiffy", "--jiffy-dir", d)
        self.assertEqual(rc, 1)


if __name__ == "__main__":
    unittest.main()
