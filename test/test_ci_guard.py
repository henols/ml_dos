#!/usr/bin/env python3
"""Tests for tools/ci-guard.sh: only text reports reach the artifact directory."""
import os
import subprocess
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GUARD = os.path.join(ROOT, "tools", "ci-guard.sh")


class GuardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.b = os.path.join(self.tmp.name, "build")
        os.makedirs(os.path.join(self.b, "baseline"))
        os.makedirs(os.path.join(self.b, "dolffydos-baseline"))
        self.write("tool-versions.txt", b"ca65 2.18\n")
        self.write("baseline/hashes.txt", b"ok\n")
        self.vice = os.path.join(self.tmp.name, "vice")
        os.makedirs(os.path.join(self.vice, "C64"))

    def write(self, rel, data):
        with open(os.path.join(self.b, rel), "wb") as f:
            f.write(data)

    def guard(self, **env):
        e = dict(os.environ, BUILD_DIR=self.b, VICE_DATA_DIR=self.vice)
        e.pop("JIFFY_DRIVE_ROM", None)
        e.update(env)
        return subprocess.run(["sh", GUARD], env=e, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              universal_newlines=True)

    def artifacts(self):
        out = os.path.join(self.b, "ci-artifacts")
        return sorted(os.path.relpath(os.path.join(d, f), out) for d, _, fs in os.walk(out) for f in fs)

    def test_copies_allowlisted_text_only(self):
        self.write("kernal.bin", b"\x00\xff" * 4096)
        self.write("baseline/kernal.bin", b"\x00\xff" * 4096)
        r = self.guard()
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(self.artifacts(), ["baseline/hashes.txt", "tool-versions.txt"])

    def test_config_build_outputs_are_never_uploaded(self):
        for c in ("STOCK", "JIFFY"):
            os.makedirs(os.path.join(self.b, c))
            for n in ("kernal.bin", "basic.bin", "rom.map", "features.txt"):
                self.write(os.path.join(c, n), b"\x00\xff" * 4096 if n.endswith(".bin") else b"x\n")
        r = self.guard()
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(self.artifacts(), ["baseline/hashes.txt", "tool-versions.txt"])

    def test_manifest_is_redacted(self):
        self.write("dolffydos-baseline/manifest.txt",
                   b"rom x: 8192 bytes sha256 abc\nsupplied JiffyDOS drive ROM: 8192 bytes sha256 deadbeef (local only)\n")
        self.assertEqual(self.guard().returncode, 0)
        text = open(os.path.join(self.b, "ci-artifacts", "dolffydos-baseline", "manifest.txt")).read()
        self.assertIn("supplied JiffyDOS drive ROM: yes\n", text)
        self.assertNotIn("deadbeef", text)

    def test_manifest_without_rom_says_no(self):
        self.write("dolffydos-baseline/manifest.txt", b"supplied JiffyDOS drive ROM: none\n")
        self.guard()
        text = open(os.path.join(self.b, "ci-artifacts", "dolffydos-baseline", "manifest.txt")).read()
        self.assertEqual(text, "supplied JiffyDOS drive ROM: no\n")

    def test_binary_in_allowlisted_name_is_rejected(self):
        self.write("baseline/rom.sym", b"\x00\x01\x02\xff" * 64)
        r = self.guard()
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("binary file", r.stdout)
        self.assertFalse(os.path.exists(os.path.join(self.b, "ci-artifacts")))

    def test_text_copy_of_a_denied_hash_is_rejected(self):
        rom = os.path.join(self.tmp.name, "jiffy.bin")
        with open(rom, "wb") as f:
            f.write(b"licensed text rom\n")
        self.write("baseline/rom.sym", b"licensed text rom\n")
        r = self.guard(JIFFY_DRIVE_ROM=rom)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("ROM image", r.stdout)

    def test_vice_rom_is_denied_in_any_listed_data_dir(self):
        other = os.path.join(self.tmp.name, "vice2")
        os.makedirs(os.path.join(other, "DRIVES"))
        with open(os.path.join(other, "DRIVES", "d1541.bin"), "wb") as f:
            f.write(b"vice drive rom text\n")
        self.write("baseline/rom.sym", b"vice drive rom text\n")
        r = self.guard(VICE_DATA_DIR="%s %s" % (self.vice, other))
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("ROM image", r.stdout)


if __name__ == "__main__":
    unittest.main()
