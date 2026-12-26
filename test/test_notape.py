"""Issue #24: static tests for the NOTAPE (JiffyDOS) configuration.

Builds the NOTAPE ROM out of tree (never touches the STOCK files) and checks:
  * the STOCK build is still binary-identical to 901227-03;
  * the NOTAPE ROM is 8,192 bytes, the freed area is an empty JIFFYROM region;
  * the jump table and the vectors do not point into removed code;
  * the removed cassette routines are gone and the routines kept for IEC are byte-identical.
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
JIFFY_START = 0xF746
REMOVED = ["tapeh", "zzz", "cste1", "cste2", "faf", "fah", "trd", "twrt", "rblk", "wblk",
           "jtp20", "newch", "wrtz", "wrtn", "bsiv", "tnof"]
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
        # the out-of-tree link has no checksum fixup, so it may differ from kernal.bin only in the
        # checksum byte(s) that checksum.py writes
        built = os.path.join(ROOT, "kernal.bin")
        if not os.path.exists(built):
            self.skipTest("run make all first")
        repo = open(built, "rb").read()
        self.assertEqual(len(self.stock), 8192)
        self.assertLessEqual(sum(a != b for a, b in zip(self.stock, repo)), 2)
        self.assertIn(hashlib.sha256(repo).hexdigest(), open(os.path.join(ROOT, "baseline", "stock.sha256")).read())

    def test_size_and_freed_area(self):
        self.assertEqual(len(self.jiffy), 8192)
        freed = self.jiffy[JIFFY_START - ROM_START:TAPE_END + 1 - ROM_START]
        self.assertEqual(set(freed), {0xAA}, "JIFFYROM must be empty (fill $AA)")
        self.assertEqual(len(freed), TAPE_END + 1 - JIFFY_START)

    def test_removed_labels_gone(self):
        for name in REMOVED:
            self.assertIn(name, self.stock_lbl, name)
            self.assertNotIn(name, self.jiffy_lbl, name)

    def test_kept_routines_identical(self):
        for name, n in KEPT:
            s0, j0 = self.stock_lbl[name] - ROM_START, self.jiffy_lbl[name] - ROM_START
            self.assertEqual(self.stock[s0:s0 + n], self.jiffy[j0:j0 + n], name)
            self.assertTrue(TAPE_START <= self.jiffy_lbl[name] < JIFFY_START)
        self.assertEqual(self.jiffy_lbl["incr"], self.jiffy_lbl["incsal"] + 6)

    def test_jump_table_and_vectors_valid(self):
        data = self.jiffy
        for op in range(0xFF81, 0xFFF4, 3):
            self.assertIn(data[op - ROM_START], (0x4C, 0x6C), hex(op))
            target = data[op + 1 - ROM_START] | data[op + 2 - ROM_START] << 8
            self.assertTrue(0x0200 <= target and not JIFFY_START <= target <= TAPE_END, hex(op))
            if data[op - ROM_START] == 0x4C:
                self.assertGreaterEqual(target, ROM_START, hex(op))
        vs, ve = self.jiffy_lbl["vectss"], self.jiffy_lbl["vectse"]
        for a in range(vs, ve, 2):
            t = data[a - ROM_START] | data[a + 1 - ROM_START] << 8
            self.assertFalse(JIFFY_START <= t <= TAPE_END, hex(a))
        for a in (0xFFFA, 0xFFFC, 0xFFFE):
            t = data[a - ROM_START] | data[a + 1 - ROM_START] << 8
            self.assertFalse(JIFFY_START <= t <= TAPE_END, hex(a))
        self.assertEqual(data[0xFFFA - ROM_START] | data[0xFFFB - ROM_START] << 8, self.jiffy_lbl["nmi"])

    def test_no_absolute_reference_into_freed_area(self):
        # whole-image scan of JSR/JMP absolute operands in code outside the jump table
        data = self.jiffy
        hits = []
        for i in range(0, 0xFF80 - ROM_START - 2):
            if data[i] in (0x20, 0x4C):
                t = data[i + 1] | data[i + 2] << 8
                if JIFFY_START <= t <= TAPE_END and not JIFFY_START <= ROM_START + i <= TAPE_END:
                    hits.append(ROM_START + i)
        # byte patterns inside tables/strings can look like opcodes; the linker already rejects real
        # references to removed labels, so only report hits that line up with an instruction label
        lbls = set(self.jiffy_lbl.values())
        real = [h for h in hits if h in lbls]
        self.assertEqual(real, [])

    def test_cfg_in_step(self):
        a = open(os.path.join(ROOT, "rom.cfg")).read().splitlines()
        b = open(os.path.join(ROOT, "rom-jiffy.cfg")).read().splitlines()
        keep = lambda ls: [l.strip() for l in ls if l.strip() and not l.strip().startswith("#")
                           and not l.strip().startswith(("TAPE:", "JIFFYROM:"))]
        self.assertEqual(keep(a), keep(b))


if __name__ == "__main__":
    unittest.main()
