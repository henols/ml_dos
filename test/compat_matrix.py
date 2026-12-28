#!/usr/bin/env python3
"""KERNAL-026 compatibility matrix runner.

Runs test_compat_data / test_compat_system / test_compat_jiffy and writes build/compat/report.md
and report.json: per-test status (PASS / FAIL / SKIPPED / EXPECTED FAIL) plus the ROM, emulator and
drive firmware revisions. A JiffyDOS cell without JIFFY_DRIVE_ROM is SKIPPED, never PASS.
The report carries no JiffyDOS ROM hash, so it may go into CI artifacts.

Exit: 0 no FAIL/ERROR (and, with --require-jiffy, no JiffyDOS cell SKIPPED), 1 otherwise.
"""
import argparse
import json
import os
import sys
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from harness import revisions  # noqa: E402
import compat  # noqa: E402

MODULES = ["test_compat_data", "test_compat_system", "test_compat_jiffy"]


class Collect(unittest.TextTestResult):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.rows = []

    def _add(self, test, status, why=""):
        self.rows.append({"test": test.id(), "status": status, "detail": str(why)[:300]})

    def addSuccess(self, t):
        super().addSuccess(t); self._add(t, "PASS")

    def addFailure(self, t, err):
        super().addFailure(t, err); self._add(t, "FAIL", err[1])

    def addError(self, t, err):
        super().addError(t, err); self._add(t, "FAIL", err[1])

    def addSkip(self, t, reason):
        super().addSkip(t, reason); self._add(t, "SKIPPED", reason)

    def addExpectedFailure(self, t, err):
        super().addExpectedFailure(t, err); self._add(t, "EXPECTED FAIL", err[1])

    def addUnexpectedSuccess(self, t):
        super().addUnexpectedSuccess(t); self._add(t, "FAIL", "unexpected success: remove expectedFailure")

    def addSubTest(self, t, sub, err):
        super().addSubTest(t, sub, err)
        if err is not None:
            self._add(sub, "FAIL", err[1])


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=os.path.join(compat.ROOT, "build", "compat"))
    ap.add_argument("--only", help="substring filter on test ids")
    ap.add_argument("--require-jiffy", action="store_true", help="a SKIPPED JiffyDOS cell is a failure")
    a = ap.parse_args()

    suite = unittest.TestSuite()
    for m in MODULES:
        suite.addTests(unittest.defaultTestLoader.loadTestsFromName(m))

    def flat(s):
        for t in s:
            yield from flat(t) if isinstance(t, unittest.TestSuite) else [t]
    tests = [t for t in flat(suite) if not a.only or a.only in t.id()]
    run = unittest.TestSuite(tests)
    t0 = time.time()
    res = unittest.TextTestRunner(verbosity=2, resultclass=Collect).run(run)
    rev = revisions.public(revisions.collect({"jiffy-send": compat.KERNAL}, compat.JIFFY_ROM or None))
    counts = {}
    for r in res.rows:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    jiffy_skipped = [r for r in res.rows if r["status"] == "SKIPPED" and "Jiffy" in r["test"]]
    ok = not counts.get("FAIL") and not (a.require_jiffy and jiffy_skipped)

    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "report.json"), "w") as f:
        json.dump({"ok": ok, "seconds": round(time.time() - t0), "counts": counts,
                   "revisions": rev, "results": res.rows}, f, indent=2)
    with open(os.path.join(a.out, "report.md"), "w") as f:
        f.write("# Compatibility matrix (KERNAL-026)\n\n")
        f.write(f"Result: **{'PASS' if ok else 'FAIL'}**  " + ", ".join(f"{k}={v}" for k, v in sorted(counts.items())) + "\n\n")
        f.write("## Revisions\n\n```json\n" + json.dumps(rev, indent=2) + "\n```\n\n")
        f.write("## Results\n\n| status | test | detail |\n|---|---|---|\n")
        for r in sorted(res.rows, key=lambda r: (r["status"] == "PASS", r["test"])):
            f.write(f"| {r['status']} | {r['test']} | {r['detail'].splitlines()[0] if r['detail'] else ''} |\n")
    print(f"report: {a.out}/report.md  ok={ok} {counts}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
