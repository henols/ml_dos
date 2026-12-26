"""KERNAL-014: tests for tools/rom_budget.py and the extension segments in rom.cfg.

Builds out of tree in a temp dir, so the repository files are not touched.
Run: python3 test/test_rom_budget.py -v
"""
import os
import shutil
import subprocess
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = os.path.join(ROOT, "tools", "rom_budget.py")
HAVE_LD65 = shutil.which("ld65") and shutil.which("ca65")


def run(*cmd, cwd=None):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)


@unittest.skipUnless(HAVE_LD65, "ca65/ld65 not installed")
class RomBudget(unittest.TestCase):
    def build(self, tmp, extra_asm=None, cfg=None):
        for d in ("basic", "kernal"):
            shutil.copytree(os.path.join(ROOT, d), os.path.join(tmp, d))
        shutil.copy(os.path.join(ROOT, "rom.cfg"), os.path.join(tmp, "rom.cfg"))
        if cfg:
            with open(os.path.join(tmp, "rom.cfg"), "w") as f:
                f.write(cfg)
        objs = []
        for src in ("basic/basic", "kernal/kernal"):
            r = run("ca65", "-g", src + ".s", "-o", src + ".o", cwd=tmp)
            self.assertEqual(r.returncode, 0, r.stderr)
            objs.append(src + ".o")
        if extra_asm:
            with open(os.path.join(tmp, "extra.s"), "w") as f:
                f.write(extra_asm)
            r = run("ca65", "extra.s", cwd=tmp)
            self.assertEqual(r.returncode, 0, r.stderr)
            objs.append("extra.o")
        return run("ld65", "-C", "rom.cfg", "-o", "rom.bin", *objs, "-Ln", "rom.txt", "-m", "rom.map", cwd=tmp)

    def tool(self, tmp, *args):
        return run("python3", TOOL, "--cfg", f"{tmp}/rom.cfg", "--map", f"{tmp}/rom.map",
                   "--bin", f"{tmp}/kernal.bin", "--labels", f"{tmp}/rom.txt", *args)

    def test_stock_budget_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(self.build(tmp).returncode, 0)
            r = self.tool(tmp, "--check")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("TAPE", r.stdout)
            self.assertIn("1462", r.stdout)

    def test_code_in_jiffy_segment_overflows_linker(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self.build(tmp, extra_asm='.segment "JIFFY"\n.byte 1\n')
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("JIFFY", r.stdout + r.stderr)

    def test_changed_entry_point_fails_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(self.build(tmp).returncode, 0)
            with open(f"{tmp}/kernal.bin", "rb") as f:
                data = bytearray(f.read())
            data[0x1F81 - 0x0000] ^= 0xFF  # $FF81 in the jump table
            with open(f"{tmp}/kernal.bin", "wb") as f:
                f.write(data)
            r = self.tool(tmp, "--check")
            self.assertEqual(r.returncode, 1, r.stdout)

    def test_wrong_size_fails_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(self.build(tmp).returncode, 0)
            with open(f"{tmp}/kernal.bin", "ab") as f:
                f.write(b"\0")
            self.assertEqual(self.tool(tmp, "--check").returncode, 1)

    def test_missing_input_exit_2(self):
        r = run("python3", TOOL, "--map", "/nonexistent.map")
        self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main()
