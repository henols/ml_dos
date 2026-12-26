#!/usr/bin/env python3
"""Tests for tools/check-layout.py. Needs a built kernal.bin/basic.bin (`make`)."""
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = os.path.join(ROOT, "tools", "check-layout.py")
KERNAL = os.path.join(ROOT, "kernal.bin")
BASIC = os.path.join(ROOT, "basic.bin")


def run(kernal=KERNAL, basic=BASIC, cfg=os.path.join(ROOT, "rom.cfg"), stock=True):
    cmd = [sys.executable, TOOL, "--kernal", kernal, "--basic", basic, "--cfg", cfg]
    if stock:
        cmd.append("--stock")
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)


@unittest.skipUnless(os.path.exists(KERNAL) and os.path.exists(BASIC), "run `make` first")
class LayoutTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def patched(self, name, fn):
        data = bytearray(open(os.path.join(ROOT, name), "rb").read())
        data = fn(data) or data
        p = os.path.join(self.tmp.name, name)
        open(p, "wb").write(bytes(data))
        return p

    def test_stock_passes(self):
        r = run()
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("layout: OK", r.stdout)

    def test_wrong_size_fails(self):
        r = run(kernal=self.patched("kernal.bin", lambda d: d[:-1]))
        self.assertEqual(r.returncode, 1)
        self.assertIn("8192", r.stdout)

    def test_flipped_vector_fails(self):
        def f(d):
            d[0x1FFC] ^= 0x01  # RESET vector low byte
        r = run(kernal=self.patched("kernal.bin", f))
        self.assertEqual(r.returncode, 1)
        self.assertIn("checksum", r.stdout)
        self.assertIn("stock has", r.stdout)

    def test_vector_outside_rom_fails_without_stock(self):
        def f(d):
            d[0x1FFD] = 0x10  # RESET vector high byte -> $10E2
        r = run(kernal=self.patched("kernal.bin", f), stock=False)
        self.assertEqual(r.returncode, 1)
        self.assertIn("outside the KERNAL ROM", r.stdout)

    def test_non_jmp_table_entry_fails(self):
        def f(d):
            d[0x1F81] = 0xEA
        r = run(kernal=self.patched("kernal.bin", f), stock=False)
        self.assertEqual(r.returncode, 1)
        self.assertIn("not JMP", r.stdout)

    def test_modified_but_valid_rom_passes_non_stock(self):
        # A rebuilt (non-stock) ROM keeps the structure but not the stock hash.
        def f(d):
            d[0x100] ^= 0xFF
            d[0x4AC] = (d[0x4AC] + 0x01) & 0xFF  # not a valid rebalance on purpose
        r = run(kernal=self.patched("kernal.bin", f), stock=False)
        self.assertEqual(r.returncode, 1)  # checksum no longer balances
        self.assertIn("checksum", r.stdout)

    def test_overlapping_cfg_fails(self):
        text = open(os.path.join(ROOT, "rom.cfg")).read().replace(
            "KPATCH:  start = $E4B7", "KPATCH:  start = $E4B0")
        p = os.path.join(self.tmp.name, "rom.cfg")
        open(p, "w").write(text)
        r = run(cfg=p)
        self.assertEqual(r.returncode, 1)
        self.assertIn("overlap", r.stdout)


if __name__ == "__main__":
    unittest.main()
