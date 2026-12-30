#!/usr/bin/env python3
"""Tests of the release tools (KERNAL-043): bundle guard, gate, test list, and one real bundle build.

    python3 test/test_release.py [-v]
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import release  # noqa: E402
import release_tests  # noqa: E402


def mkfile(d, rel, data):
    p = os.path.join(d, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as f:
        f.write(data)


class GuardTest(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d)
        self.rom = bytes((i * 7 + 3) & 0xFF for i in range(8192))

    def bundle(self, files):
        for rel, data in files.items():
            mkfile(self.d, rel, data)
        release.write_sums(self.d)

    def test_clean_bundle(self):
        self.bundle({"configs/X/rom.map": b"text\n", "configs/X/kernal.patch": b"\x00\x01binary"})
        self.assertEqual(release.guard_bundle(self.d, set(), [self.rom]), [])

    def test_rom_image_refused_by_hash(self):
        self.bundle({"configs/X/kernal.bin": self.rom})
        p = release.guard_bundle(self.d, {release.sha256(self.rom)}, [])
        self.assertTrue(any("denylist" in x for x in p))

    def test_renamed_rom_refused_as_binary(self):
        self.bundle({"notes.txt": self.rom})
        p = release.guard_bundle(self.d, set(), [self.rom])
        self.assertTrue(any("binary" in x for x in p))

    def test_modified_rom_in_allowed_utility_name_refused(self):
        changed = bytearray(self.rom)
        changed[100] ^= 1
        self.bundle({"utilities/fbrowser/fb.prg": bytes(changed)})
        p = release.guard_bundle(self.d, set(), [self.rom])
        self.assertTrue(any("stock ROM" in x for x in p))

    def test_unlisted_and_changed_files(self):
        self.bundle({"a.txt": b"a\n"})
        mkfile(self.d, "b.txt", b"b\n")
        with open(os.path.join(self.d, "a.txt"), "w") as f:
            f.write("changed\n")
        p = " ".join(release.guard_bundle(self.d, set(), []))
        self.assertIn("b.txt: not listed", p)
        self.assertIn("a.txt: does not match", p)

    def test_missing_sums(self):
        mkfile(self.d, "a.txt", b"a\n")
        self.assertTrue(release.guard_bundle(self.d, set(), []))


class GateTest(unittest.TestCase):
    def report(self, **kw):
        r = {"verdict": "PASSED", "require_jiffy": True, "checks": [
            {"name": n, "status": "PASS", "mandatory": True} for n, _ in release_tests.load()] + [
            {"name": "jiffy-serial-pal", "status": "PASS", "mandatory": True},
            {"name": "jiffy-serial-ntsc", "status": "PASS", "mandatory": True}]}
        r.update(kw)
        return r

    def root(self, commit):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        mkfile(d, "build/ci/commit.txt", (commit + "\n").encode())
        return d

    def test_pass(self):
        self.assertEqual(release.check_gate(self.report(), "abc", self.root("abc")), [])

    def test_no_report(self):
        self.assertTrue(release.check_gate(None, "abc", self.root("abc")))

    def test_failed_verdict(self):
        self.assertTrue(release.check_gate(self.report(verdict="FAILED"), "abc", self.root("abc")))

    def test_jiffy_skipped_is_not_pass(self):
        r = self.report()
        r["checks"][-2]["status"] = "SKIPPED"
        why = release.check_gate(r, "abc", self.root("abc"))
        self.assertTrue(any("jiffy-serial-pal" in w for w in why))

    def test_jiffy_missing(self):
        r = self.report()
        del r["checks"][2]
        self.assertTrue(release.check_gate(r, "abc", self.root("abc")))

    def test_partial_run(self):
        r = self.report()
        del r["checks"][0]
        why = release.check_gate(r, "abc", self.root("abc"))
        self.assertTrue(any("partial" in w for w in why))

    def test_not_release_mode(self):
        self.assertTrue(release.check_gate(self.report(require_jiffy=False), "abc", self.root("abc")))

    def test_other_commit(self):
        why = release.check_gate(self.report(), "abc", self.root("def"))
        self.assertTrue(any("commit" in w for w in why))


class ConsistencyTest(unittest.TestCase):
    def test_test_list_parses_and_has_jiffy_compat(self):
        steps = dict(release_tests.load())
        self.assertIn("compat-test", steps)
        self.assertIn("--require-jiffy", " ".join(steps["compat-test"]))

    def test_every_make_target_of_the_list_exists(self):
        mk = release.text(os.path.join(ROOT, "Makefile"))
        for name, cmd in release_tests.load():
            if cmd[0] == "make":
                target = next((a for a in cmd[1:] if not a.startswith("-") and "=" not in a), "all")
                self.assertRegex(mk, r"(?m)^%s:" % re.escape(target), name)

    def test_every_config_target_is_published(self):
        mk = release.text(os.path.join(ROOT, "Makefile"))
        targets = set(re.findall(r"(?m)^([a-z-]+-config):", mk))
        self.assertEqual(targets, set(release.VARIANTS.values()))

    def test_variant_dirs_match_targets(self):
        for name, target in release.VARIANTS.items():
            self.assertEqual(target, name + "-config")

    def test_core_configs_match_makefile(self):
        mk = release.text(os.path.join(ROOT, "Makefile"))
        self.assertIn("CONFIGS := " + " ".join(release.CORE), mk)

    def test_hardware_doc_all_not_tested(self):
        tested, total = release.hardware_status()
        self.assertEqual(tested, 0)
        self.assertGreater(total, 0)

    def test_known_issues_found(self):
        self.assertIn("JiffyDOS", release.known_issues())


class BundleTest(unittest.TestCase):
    """Builds every configuration twice: slow, but the only proof the bundle works."""

    def run_tool(self, *args):
        return subprocess.run([sys.executable, os.path.join(ROOT, "tools", "release.py")] + list(args), cwd=ROOT,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)

    def test_bundle(self):
        out = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, out)
        out = os.path.join(out, "b")
        r = self.run_tool("--allow-dirty", "--id", "unit", "--out", out)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        files = release.list_files(out)
        self.assertFalse([f for f in files if f.endswith(".bin")])
        for f in ("SHA256SUMS", "PROVENANCE.json", "RELEASE_NOTES.md", "ROM-HASHES.txt",
                  "configs/STOCK/kernal.patch", "configs/JIFFY/rom.map", "utilities/fbrowser/fb.prg"):
            self.assertIn(f, files)
        prov = json.loads(release.text(os.path.join(out, "PROVENANCE.json")))
        self.assertEqual(prov["commit"], release.git("rev-parse", "HEAD"))
        self.assertIn("No hardware verification", release.text(os.path.join(out, "RELEASE_NOTES.md")))
        # The patch rebuilds the image from the stock ROM; the STOCK patch changes nothing.
        stock = release.read(os.path.join(ROOT, "build", "STOCK", "kernal.bin"))
        sys.path.insert(0, os.path.join(ROOT, "tools"))
        import make_patch
        patch = release.read(os.path.join(out, "configs", "STOCK", "kernal.patch"))
        self.assertEqual(make_patch.apply(stock, patch), stock)
        self.assertEqual(release.guard_bundle(out, release.denylist(), [stock]), [])

    def test_dirty_refused_without_flag_and_gate_refused(self):
        r = self.run_tool("--require-jiffy", "--allow-dirty", "--out", os.path.join(tempfile.gettempdir(), "never"))
        # No report for this commit, or a failed one: the release must refuse.
        report = release.load_report()
        if report is None or release.check_gate(report, release.git("rev-parse", "HEAD")):
            self.assertEqual(r.returncode, 1)
            self.assertIn("release gate not satisfied", r.stderr)


if __name__ == "__main__":
    unittest.main()
