#!/usr/bin/env python3
"""CI gate: summarize step results and decide whether the pipeline passes.

  tools/ci-report.py --step build=0 --step stock-test=1 [--jiffy-dir build/dolffydos-baseline]
                     [--require-jiffy] [--out build/ci]

--step NAME=CODE   a mandatory step and its exit code (0 = PASS, anything else = FAIL;
                   the word "missing" = FAIL, a step that never ran must not pass).
--jiffy-dir DIR    output of tools/dolffydos-baseline.sh. The jiffy-serial results are
                   read from DIR/regress-{pal,ntsc}.txt and DIR/manifest.txt.
--require-jiffy    release validation: the jiffy-serial tests must have run and passed
                   for PAL and NTSC. Without it, a missing JiffyDOS ROM is reported as
                   SKIPPED and does not fail the gate.

Writes OUT/report.md and OUT/report.json (no ROM content, only statuses). Exit 0 if the
gate passes, 1 if it does not. A SKIPPED optional check is never shown as PASS.
"""
import argparse
import json
import os
import re
import sys

PASS, FAIL, SKIPPED = "PASS", "FAIL", "SKIPPED"
MARKS = {"\u2713": PASS, "\u2717": FAIL, "-": SKIPPED}


def jiffy_status(directory, video):
    """Return (status, detail) of the jiffy-serial tests for one video standard."""
    manifest = os.path.join(directory, "manifest.txt")
    log = os.path.join(directory, "regress-%s.txt" % video)
    try:
        supplied = not re.search(r"supplied JiffyDOS drive ROM: none", open(manifest).read())
    except OSError:
        return SKIPPED, "no manifest; JiffyDOS tests did not run"
    if not supplied:
        return SKIPPED, "JiffyDOS drive ROM not supplied"
    try:
        lines = open(log, encoding="utf-8", errors="replace").read().splitlines()
    except OSError:
        return FAIL, "ROM supplied but %s is missing" % os.path.basename(log)
    counts = {PASS: 0, FAIL: 0, SKIPPED: 0}
    for line in lines:
        m = re.match(r"^\s+(\u2713|\u2717|-)\s+(.*)$", line)
        if m and "jiffy" in m.group(2).lower():
            counts[MARKS[m.group(1)]] += 1
    if counts[FAIL]:
        return FAIL, "%d jiffy-serial check(s) failed" % counts[FAIL]
    if counts[SKIPPED]:
        return FAIL, "ROM supplied but %d jiffy-serial check(s) were skipped" % counts[SKIPPED]
    if not counts[PASS]:
        return FAIL, "ROM supplied but no jiffy-serial check passed"
    return PASS, "%d jiffy-serial check(s) passed" % counts[PASS]


def evaluate(steps, jiffy_dir, require_jiffy):
    """Return (rows, ok). Row: dict(name, status, mandatory, detail)."""
    rows = []
    for name, code in steps:
        ok = code == "0"
        rows.append({"name": name, "status": PASS if ok else FAIL, "mandatory": True,
                     "detail": "" if ok else ("never ran" if code == "missing" else "exit code %s" % code)})
    if jiffy_dir is not None:
        for video in ("pal", "ntsc"):
            status, detail = jiffy_status(jiffy_dir, video)
            rows.append({"name": "jiffy-serial-" + video, "status": status,
                         "mandatory": require_jiffy, "detail": detail})
    elif require_jiffy:
        rows.append({"name": "jiffy-serial", "status": FAIL, "mandatory": True,
                     "detail": "release validation needs --jiffy-dir"})
    ok = True
    for r in rows:
        if r["mandatory"] and r["status"] != PASS:
            ok = False
        if not r["mandatory"] and r["status"] == FAIL:
            ok = False  # an optional check that ran and failed is still a failure
    return rows, ok


def write_reports(out, rows, ok, require_jiffy):
    os.makedirs(out, exist_ok=True)
    verdict = "PASSED" if ok else "FAILED"
    md = ["# CI report: %s" % verdict, "",
          "Mode: %s" % ("release validation (JiffyDOS tests required)" if require_jiffy else "standard"), "",
          "| Check | Status | Required | Detail |", "|---|---|---|---|"]
    for r in rows:
        md.append("| %s | %s | %s | %s |" % (r["name"], r["status"], "yes" if r["mandatory"] else "no", r["detail"]))
    skipped = [r["name"] for r in rows if r["status"] == SKIPPED]
    if skipped:
        md += ["", "SKIPPED is not a pass: %s did not run." % ", ".join(skipped)]
    open(os.path.join(out, "report.md"), "w").write("\n".join(md) + "\n")
    with open(os.path.join(out, "report.json"), "w") as f:
        json.dump({"verdict": verdict, "require_jiffy": require_jiffy, "checks": rows}, f, indent=2)
    return "\n".join(md)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--step", action="append", default=[], metavar="NAME=CODE")
    ap.add_argument("--jiffy-dir")
    ap.add_argument("--require-jiffy", action="store_true")
    ap.add_argument("--out", default="build/ci")
    a = ap.parse_args(argv)
    steps = []
    for s in a.step:
        name, _, code = s.partition("=")
        steps.append((name, code or "missing"))
    rows, ok = evaluate(steps, a.jiffy_dir, a.require_jiffy)
    print(write_reports(a.out, rows, ok, a.require_jiffy))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
