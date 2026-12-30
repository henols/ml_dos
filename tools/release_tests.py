#!/usr/bin/env python3
"""Run the mandatory release test set and write the gate report (KERNAL-043).

  tools/release_tests.py [--only NAME ...] [--no-require-jiffy] [--list]

Runs every step of tools/release_tests.txt (all of them, also after a failure), logs each to
build/release-tests/<name>.log, then calls tools/ci-report.py with every exit code. The JiffyDOS serial
results come from build/dolffydos-baseline. By default the JiffyDOS tests are required: without
$JIFFY_DRIVE_ROM the gate fails. The report is build/ci/report.{md,json}; build/ci/commit.txt records the
commit that was tested, which tools/release.py compares with the commit it releases.
"""
import argparse
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIST = os.path.join(ROOT, "tools", "release_tests.txt")
JIFFY_DIR = "build/dolffydos-baseline"


def load(path=LIST):
    steps = []
    with open(path) as f:
        for n, line in enumerate(f, 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            name, sep, cmd = (p.strip() for p in line.partition("|"))
            if not sep or not name or not cmd or " " in name:
                raise ValueError("%s:%d: expected '<name> | <command>'" % (path, n))
            steps.append((name, cmd.split()))
    names = [s[0] for s in steps]
    if len(set(names)) != len(names):
        raise ValueError("%s: duplicate step name" % path)
    return steps


def head():
    r = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, stdout=subprocess.PIPE, universal_newlines=True)
    return r.stdout.strip()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", action="append", default=[], metavar="NAME")
    ap.add_argument("--no-require-jiffy", action="store_true", help="local runs only; release.py refuses this report")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args(argv)
    steps = load()
    if a.list:
        for name, cmd in steps:
            print("%-20s %s" % (name, " ".join(cmd)))
        return 0
    if a.only:
        unknown = set(a.only) - {s[0] for s in steps}
        if unknown:
            print("release-tests: unknown step %s" % ", ".join(sorted(unknown)), file=sys.stderr)
            return 2
        steps = [s for s in steps if s[0] in a.only]
    logdir = os.path.join(ROOT, "build", "release-tests")
    os.makedirs(logdir, exist_ok=True)
    codes = []
    for name, cmd in steps:
        print("release-tests: %s: %s" % (name, " ".join(cmd)), flush=True)
        with open(os.path.join(logdir, name + ".log"), "wb") as log:
            code = subprocess.call(cmd, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
        print("release-tests: %s: %s" % (name, "PASS" if code == 0 else "FAIL (exit %d), see build/release-tests/%s.log" % (code, name)),
              flush=True)
        codes.append("%s=%d" % (name, code))
    report = [sys.executable, os.path.join(ROOT, "tools", "ci-report.py"), "--jiffy-dir", JIFFY_DIR]
    if not a.no_require_jiffy:
        report.append("--require-jiffy")
    for c in codes:
        report += ["--step", c]
    rc = subprocess.call(report, cwd=ROOT)
    os.makedirs(os.path.join(ROOT, "build", "ci"), exist_ok=True)
    with open(os.path.join(ROOT, "build", "ci", "commit.txt"), "w") as f:
        f.write(head() + "\n")
    return rc


if __name__ == "__main__":
    sys.exit(main())
