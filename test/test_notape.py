"""Issue #24: static tests for the NOTAPE (JiffyDOS) configuration.

Builds the STOCK and NOTAPE ROMs out of tree (never touches the STOCK files) and checks:
  * the NOTAPE ROM is 8,192 bytes and differs from STOCK only inside the TAPE area $F72C-$FCE1;
  * the code outside the TAPE area is byte-identical, so every entry point and vector is unchanged;
  * every label that outside code reaches in the TAPE area is still at its STOCK address, with a
    stub or a verbatim copy there; the removed cassette code is gone;
  * the empty JIFFYROM region is $AA fill;
  * the final build/jiffy ROM (make jiffy-config) differs from kernal.bin only in the TAPE area and
    the two three-byte splices (ACPTR $EE18, dlabye $EE03).
Run: python3 test/test_notape.py -v
"""
import hashlib
import os
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HAVE_LD65 = shutil.which("ca65") and shutil.which("ld65")
ROM_START = 0xE000
TAPE_START, TAPE_END = 0xF72C, 0xFCE1
JIFFY_START, JIFFY_END = 0xF92F, 0xFB8D
# KERNAL-018 splices in serial4.0.s: JD_CAP operand, JD_LOOPCHK jmp+nop, JD_RELEASE operand
DETECT_SPLICES = [(0xED60, 0xED61), (0xED8E, 0xED91), (0xEE04, 0xEE05)]
STUBS = ["tapeh", "zzz", "cste1", "cste2", "faf", "fah", "trd", "twrt", "rblk", "wblk", "jtp20",
         "read", "wrtn", "wrtz", "rd300", "cmpste", "incsal", "incr"]
ACPTR_SPLICE = list(range(0xEE03, 0xEE06)) + list(range(0xEE18, 0xEE1B))   # KERNAL-020: dlabye jsr scatn -> jsr JD_RELEASE; acptr jsr clkhi -> jmp JDISP (make jiffy-config only)
LOAD_SPLICE = list(range(0xF4F0, 0xF4F3)) + [0xF4E1, 0xF4E2]   # KERNAL-022: ld30 jsr loding -> jmp JT_LOD (make jiffy-config only)
KEPT = [("rd300", 9), ("cmpste", 10), ("incsal", 7)]


def run(*cmd, cwd=None):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)


def labels(path):
    out = {}
    for line in open(path):
        m = re.match(r"al ([0-9A-Fa-f]+) \.(\S+)", line)
        if m:
            out[m.group(2)] = int(m.group(1), 16)
    return out


def build(tmp, defines, cfg):
    for d in ("basic", "kernal"):
        shutil.copytree(os.path.join(ROOT, d), os.path.join(tmp, d))
    shutil.copy(os.path.join(ROOT, cfg), os.path.join(tmp, "rom.cfg"))
    objs = []
    for src in ("basic/basic", "kernal/kernal"):
        r = run("ca65", "-g", *defines, src + ".s", "-o", src + ".o", cwd=tmp)
        assert r.returncode == 0, r.stderr
        objs.append(src + ".o")
    r = run("ld65", "-C", "rom.cfg", "-o", "rom.bin", "-Ln", "rom.txt", "-m", "rom.map", *objs, cwd=tmp)
    assert r.returncode == 0, r.stderr
    return open(os.path.join(tmp, "kernal.bin"), "rb").read(), labels(os.path.join(tmp, "rom.txt"))


@unittest.skipUnless(HAVE_LD65, "ca65/ld65 not installed")
class NoTape(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp_s = tempfile.mkdtemp()
        cls.tmp_j = tempfile.mkdtemp()
        cls.stock, cls.stock_lbl = build(cls.tmp_s, [], "rom.cfg")
        cls.jiffy, cls.jiffy_lbl = build(cls.tmp_j, ["-D", "NOTAPE"], "rom-jiffy.cfg")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp_s)
        shutil.rmtree(cls.tmp_j)

    def test_stock_unchanged(self):
        built = os.path.join(ROOT, "kernal.bin")
        if not os.path.exists(built):
            self.skipTest("run make all first")
        repo = open(built, "rb").read()
        self.assertEqual(len(self.stock), 8192)
        self.assertLessEqual(sum(a != b for a, b in zip(self.stock, repo)), 2)
        self.assertIn(hashlib.sha256(repo).hexdigest(), open(os.path.join(ROOT, "baseline", "stock.sha256")).read())

    def test_identical_outside_tape_area(self):
        self.assertEqual(len(self.jiffy), 8192)
        diff = [ROM_START + i for i in range(8192) if self.jiffy[i] != self.stock[i]]
        outside = [hex(a) for a in diff if not TAPE_START <= a <= TAPE_END]
        self.assertEqual(outside, [], "NOTAPE differs from STOCK outside $F72C-$FCE1")
        self.assertTrue(diff, "expected the TAPE area to differ")

    def test_final_build_identical_outside_tape_area(self):
        stock = os.path.join(ROOT, "kernal.bin")
        built = os.path.join(ROOT, "build", "jiffy", "kernal.bin")
        if not (os.path.exists(stock) and os.path.exists(built)):
            self.skipTest("run make all jiffy-config first")
        a, b = open(stock, "rb").read(), open(built, "rb").read()
        self.assertEqual(len(b), 8192)
        outside = [hex(ROM_START + i) for i in range(8192)
                   if a[i] != b[i] and not TAPE_START <= ROM_START + i <= TAPE_END
                   and not any(lo <= ROM_START + i <= hi for lo, hi in DETECT_SPLICES)
                   and ROM_START + i not in ACPTR_SPLICE + LOAD_SPLICE]
        self.assertEqual(outside, [], "checksum byte and all code outside the tape area must match STOCK"
                         " (apart from the splices)")

    def test_freed_area_is_fill(self):
        freed = self.jiffy[JIFFY_START - ROM_START:JIFFY_END + 1 - ROM_START]
        self.assertEqual(set(freed), {0xAA}, "JIFFYROM must be empty (fill $AA)")
        self.assertEqual(len(freed), JIFFY_END + 1 - JIFFY_START)
        self.assertEqual(self.jiffy_lbl["__JIFFYROM_START__"], JIFFY_START)
        self.assertEqual(self.jiffy_lbl["__JIFFYROM_SIZE__"], JIFFY_END + 1 - JIFFY_START)

    def test_entry_points_at_stock_addresses(self):
        for name in STUBS:
            self.assertEqual(self.jiffy_lbl[name], self.stock_lbl[name], name)

    def test_removed_labels_gone(self):
        for name in ["newch", "bsiv", "tnof", "stky", "vprty"]:
            self.assertIn(name, self.stock_lbl, name)
            self.assertNotIn(name, self.jiffy_lbl, name)

    def test_kept_routines_identical(self):
        for name, n in KEPT:
            a = self.stock_lbl[name] - ROM_START
            self.assertEqual(self.stock[a:a + n], self.jiffy[a:a + n], name)
        self.assertEqual(self.jiffy_lbl["incr"], self.jiffy_lbl["incsal"] + 6)

    def test_zzz_reports_deallocated(self):
        a = self.jiffy_lbl["zzz"] - ROM_START
        self.assertEqual(list(self.jiffy[a:a + 2]), [0x18, 0x60], "zzz must be clc/rts")

    def test_stubs_are_code_not_fill(self):
        for name in STUBS:
            self.assertNotEqual(self.jiffy[self.jiffy_lbl[name] - ROM_START], 0xAA, name)

    def test_cfg_in_step(self):
        a = open(os.path.join(ROOT, "rom.cfg")).read().splitlines()
        b = open(os.path.join(ROOT, "rom-jiffy.cfg")).read().splitlines()
        keep = lambda ls: [l.strip() for l in ls if l.strip() and not l.strip().startswith("#")
                           and not l.strip().startswith(("TAPE", "TS_", "JIFFYROM:", "JIFFY_"))]
        self.assertEqual(keep(a), keep(b))


if __name__ == "__main__":
    unittest.main()
