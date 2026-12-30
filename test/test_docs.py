#!/usr/bin/env python3
"""Documentation checks (KERNAL-042): required docs exist, have their sections,
links resolve, `make <target>` references exist, and docs/README.md indexes every doc."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"

REQUIRED = {
    "INSTALL.md": ["Requirements", "Install", "Verify"],
    "USER_COMMANDS.md": ["DOS wedge", "Function keys", "File browser", "Utilities"],
    "MEATLOAF_COMMANDS.md": ["Command lookup", "Typical sessions"],
    "KNOWN_LIMITATIONS.md": ["Space", "Fast IEC", "Meatloaf", "Verification status"],
    "TROUBLESHOOTING.md": ["Symptoms"],
    "BUILDING.md": ["Prerequisites", "Configurations", "Checks"],
    "DEVELOPMENT.md": ["Rules", "Workflow"],
    "ROM_COMPATIBILITY.md": ["Configurations", "Software compatibility", "Drives"],
    "HARDWARE_TESTING.md": ["Status", "Procedure", "Recording"],
    "IEC_PROTOCOL.md": ["Standard protocol", "JiffyDOS", "Meatloaf"],
    "PROVENANCE.md": ["Register", "Rules"],
}
LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
MAKE = re.compile(r"`make ([a-z0-9-]+)")


def makefile_targets():
    text = (ROOT / "Makefile").read_text()
    return set(re.findall(r"^([a-z0-9-]+):", text, re.M))


class DocsTest(unittest.TestCase):
    def test_required_docs_have_sections(self):
        for name, sections in REQUIRED.items():
            path = DOCS / name
            self.assertTrue(path.is_file(), f"missing docs/{name}")
            text = path.read_text()
            h2 = [m.strip() for m in re.findall(r"^## (.+)$", text, re.M)]
            for s in sections:
                self.assertTrue(any(s.lower() in h.lower() for h in h2),
                                f"docs/{name}: no '## ...{s}...' section")

    def test_links_resolve(self):
        files = [DOCS / n for n in REQUIRED] + [DOCS / "README.md", ROOT / "README.md"]
        for f in files:
            for target in LINK.findall(f.read_text()):
                if re.match(r"[a-z]+:", target) or target.startswith("#"):
                    continue
                dest = (f.parent / target.split("#")[0]).resolve()
                self.assertTrue(dest.exists(), f"{f.relative_to(ROOT)}: broken link {target}")

    def test_make_targets_exist(self):
        targets = makefile_targets()
        for name in list(REQUIRED) + ["README.md"]:
            for t in MAKE.findall((DOCS / name).read_text()):
                self.assertIn(t, targets, f"docs/{name}: `make {t}` is not a Makefile target")

    def test_index_links_every_doc(self):
        index = (DOCS / "README.md").read_text()
        linked = {Path(t.split("#")[0]).name for t in LINK.findall(index)}
        for f in sorted(DOCS.glob("*.md")):
            if f.name != "README.md":
                self.assertIn(f.name, linked, f"docs/README.md does not link {f.name}")

    def test_root_readme_links_index(self):
        self.assertIn("docs/README.md", (ROOT / "README.md").read_text())

    def test_no_hardware_pass_claims(self):
        text = (DOCS / "HARDWARE_TESTING.md").read_text()
        self.assertIn("SKIPPED", text)


if __name__ == "__main__":
    unittest.main()
