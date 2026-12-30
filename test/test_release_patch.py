#!/usr/bin/env python3
"""Tests for tools/make_patch.py: diff-only ROM patches (KERNAL-043)."""
import os
import random
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import make_patch  # noqa: E402


def rom(seed, size=8192):
    return bytes(random.Random(seed).randrange(256) for _ in range(size))


class PatchTests(unittest.TestCase):
    def test_round_trip(self):
        src = rom(1)
        dst = bytearray(src)
        dst[10:20] = b"\xaa" * 10
        dst[5000] = 0x55
        dst[8191] ^= 0xFF
        dst = bytes(dst)
        patch = make_patch.create(src, dst)
        self.assertEqual(make_patch.apply(src, patch), dst)
        self.assertLess(len(patch), 200)

    def test_identity(self):
        src = rom(2)
        patch = make_patch.create(src, src)
        self.assertEqual(len(patch), 76)
        self.assertEqual(make_patch.apply(src, patch), src)

    def test_patch_holds_only_changed_bytes(self):
        src = rom(3)
        dst = bytearray(src)
        dst[100] ^= 1
        patch = make_patch.create(src, bytes(dst))
        body = patch[76:]
        self.assertEqual(len(body), 7)
        self.assertNotIn(src[200:232], patch)

    def test_different_length_target(self):
        src, dst = rom(4, 100), rom(4, 100) + b"tail"
        self.assertEqual(make_patch.apply(src, make_patch.create(src, dst)), dst)

    def test_large_change_is_split(self):
        src, dst = bytes(70000), bytes([1]) * 70000
        self.assertEqual(make_patch.apply(src, make_patch.create(src, dst)), dst)

    def test_wrong_source_rejected(self):
        src, other = rom(5), rom(6)
        patch = make_patch.create(src, rom(7))
        with self.assertRaises(make_patch.PatchError):
            make_patch.apply(other, patch)

    def test_corrupt_patch_rejected(self):
        src = rom(8)
        dst = bytearray(src)
        dst[1] ^= 1
        patch = bytearray(make_patch.create(src, bytes(dst)))
        patch[-1] ^= 0xFF
        with self.assertRaises(make_patch.PatchError):
            make_patch.apply(src, bytes(patch))
        with self.assertRaises(make_patch.PatchError):
            make_patch.apply(src, b"garbage")

    def test_deterministic(self):
        src, dst = rom(9), rom(10)
        self.assertEqual(make_patch.create(src, dst), make_patch.create(src, dst))

    def test_cli(self):
        with tempfile.TemporaryDirectory() as t:
            p = lambda n: os.path.join(t, n)
            src, dst = rom(11), rom(12)
            for n, d in (("s", src), ("d", dst)):
                with open(p(n), "wb") as f:
                    f.write(d)
            tool = os.path.join(ROOT, "tools", "make_patch.py")
            subprocess.check_call([sys.executable, tool, "create", p("s"), p("d"), p("p")])
            subprocess.check_call([sys.executable, tool, "apply", p("s"), p("p"), p("o")])
            with open(p("o"), "rb") as f:
                self.assertEqual(f.read(), dst)
            r = subprocess.run([sys.executable, tool, "apply", p("d"), p("p"), p("x")],
                               stderr=subprocess.PIPE)
            self.assertEqual(r.returncode, 1)
            self.assertFalse(os.path.exists(p("x")))


if __name__ == "__main__":
    unittest.main()
