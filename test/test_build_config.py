#!/usr/bin/env python3
"""Tests for tools/build_config.py (KERNAL-015). Needs ca65/ld65."""
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import build_config  # noqa: E402

HAVE_CC65 = shutil.which("ca65") and shutil.which("ld65")


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


@unittest.skipUnless(HAVE_CC65, "cc65 not installed")
class BuildConfigTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def out(self, name):
        return os.path.join(self.tmp.name, name)

    def test_all_configs_8192_and_clean(self):
        for c in build_config.CONFIGS:
            d = self.out(c)
            self.assertEqual(build_config.build(c, d, quiet=True), [], c)
            for n in ("kernal.bin", "basic.bin"):
                self.assertEqual(os.path.getsize(os.path.join(d, n)), 8192, (c, n))
            self.assertTrue(os.path.exists(os.path.join(d, "features.txt")))

    def test_stock_matches_baseline(self):
        d = self.out("STOCK")
        build_config.build("STOCK", d, quiet=True)
        base = dict(reversed(l.split()) for l in open(os.path.join(ROOT, "baseline", "stock.sha256"))
                    if l.strip() and not l.startswith("#"))
        for n in ("kernal.bin", "basic.bin"):
            self.assertEqual(sha(os.path.join(d, n)), base[n])

    def test_deterministic(self):
        for c in ("STOCK", "JIFFY"):
            a, b = self.out(c + "a"), self.out(c + "b")
            build_config.build(c, a, quiet=True)
            build_config.build(c, b, quiet=True)
            for n in ("kernal.bin", "basic.bin", "rom.map", "rom.txt", "features.txt"):
                self.assertEqual(sha(os.path.join(a, n)), sha(os.path.join(b, n)), (c, n))

    def test_no_writes_outside_out_dir(self):
        before = {n: os.path.getmtime(os.path.join(ROOT, n))
                  for n in ("kernal.bin", "basic.bin") if os.path.exists(os.path.join(ROOT, n))}
        build_config.build("MEATLOAF", self.out("m"), quiet=True)
        for n, t in before.items():
            self.assertEqual(os.path.getmtime(os.path.join(ROOT, n)), t)

    def test_contamination_guard(self):
        labels = {"jiffy_probe": 0xE000, "ml_x": 0xE001, "chrout": 0xFFD2}
        self.assertEqual(len(build_config.contamination(labels, [])), 2)
        self.assertEqual(len(build_config.contamination(labels, ["JIFFY"])), 1)
        self.assertEqual(build_config.contamination({"chrout": 1}, []), [])

    def test_feature_code_in_stock_fails_link(self):
        """Bytes in the zero-size JIFFY segment must fail the link (docs/ROM_BUDGET.md)."""
        d = self.out("x")
        os.makedirs(d)
        open(os.path.join(d, "t.s"), "w").write('.segment "JIFFY"\n.byte 1\n')
        subprocess.check_call(["ca65", "t.s"], cwd=d)
        r = subprocess.run(["ld65", "-C", os.path.join(ROOT, "rom.cfg"), "-o", "r.bin", "t.o"],
                           cwd=d, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
        self.assertNotEqual(r.returncode, 0)

    def test_driver_rejects_unknown(self):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "build_config.py"), "NOPE"],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        self.assertNotEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()
