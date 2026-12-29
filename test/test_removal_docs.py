"""KERNAL-032: the removal decision documents agree with tools/removal_eval.py, and nothing was removed.

Needs the STOCK build (make) and the NOTAPE build (make jiffy-config).
Run: python3 test/test_removal_docs.py -v
"""
import hashlib
import json
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
DOCS = os.path.join(ROOT, "docs", "removals")
FILES = ["01-datasette.md", "02-rs232.md", "03-tape-buffer.md", "04-messages.md", "05-duplicates.md",
         "06-optional-startup.md"]
STATUS = "Status: PROPOSED — awaiting explicit approval"
HAVE_BUILD = all(os.path.exists(os.path.join(ROOT, f)) for f in ("rom.map", "rom.txt", "kernal.bin"))


def read(name):
    with open(os.path.join(DOCS, name), encoding="utf-8") as f:
        return f.read()


class RemovalDocs(unittest.TestCase):
    def test_every_document_is_proposed_only(self):
        for name in FILES:
            text = read(name)
            self.assertEqual(text.rstrip().splitlines()[-1], STATUS, name)
            for section in ("## Shared dependencies", "## Compatibility impact", "## Entry points that remain",
                            "## Implementation sketch", "## Alternatives", "## Risk"):
                self.assertIn(section, text, "%s lacks %s" % (name, section))

    def test_index_links_every_document(self):
        index = read("README.md")
        for name in FILES:
            self.assertIn("(%s)" % name, index)

    @unittest.skipUnless(HAVE_BUILD, "run make first")
    def test_documented_numbers_match_the_tool(self):
        import removal_eval
        jm = os.path.join(ROOT, "build", "jiffy", "rom.map")
        res = removal_eval.evaluate(ROOT, jm if os.path.exists(jm) else None)
        c = res["candidates"]
        index = read("README.md")
        for label, key in (("Datasette support", "datasette"), ("Software RS232", "rs232"),
                           ("Tape buffer management", "tape_buffer"), ("Duplicate routines", "duplicates"),
                           ("Optional startup functionality", "startup")):
            row = [l for l in index.splitlines() if "| %s |" % label in l]
            self.assertEqual(len(row), 1, label)
            self.assertIn("| %d |" % c[key]["gross"], row[0], label)
        self.assertIn("%d" % c["rs232"]["gross"], read("02-rs232.md"))
        self.assertIn("%d bytes" % c["datasette"]["gross"], read("01-datasette.md"))
        self.assertEqual(c["messages"]["unused_bytes"], 0)
        for run in c["duplicates"]["runs"]:
            self.assertIn(run["first"], read("05-duplicates.md"))
        self.assertIn("**%d**" % c["duplicates"]["net"], read("05-duplicates.md"))
        self.assertEqual(c["startup"]["gross"], 35)

    @unittest.skipUnless(HAVE_BUILD, "run make first")
    def test_tool_is_deterministic_and_check_passes(self):
        a = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "removal_eval.py"), "--check"],
                           capture_output=True, text=True)
        b = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "removal_eval.py"), "--check"],
                           capture_output=True, text=True)
        self.assertEqual(a.returncode, 0, a.stdout + a.stderr)
        self.assertEqual(a.stdout, b.stdout)

    @unittest.skipUnless(HAVE_BUILD, "run make first")
    def test_stock_rom_unchanged(self):
        data = open(os.path.join(ROOT, "kernal.bin"), "rb").read()
        self.assertEqual(len(data), 8192)
        base = os.path.join(ROOT, "baseline")
        recorded = [f for f in os.listdir(base) if f.endswith(".sha256")] if os.path.isdir(base) else []
        if not recorded:
            self.skipTest("no recorded STOCK hash in baseline/")
        self.assertTrue(any(hashlib.sha256(data).hexdigest() in open(os.path.join(base, f)).read()
                            for f in recorded))

    def test_json_output_parses(self):
        if not HAVE_BUILD:
            self.skipTest("run make first")
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "removal_eval.py"), "--json"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("datasette", json.loads(r.stdout)["candidates"])


if __name__ == "__main__":
    unittest.main()
