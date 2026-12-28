#!/usr/bin/env python3
"""Public KERNAL API suite (KERNAL-025).

Builds test/api/api.s, runs it in headless VICE (x64sc, 1541 true drive) with the KERNAL under
test and records, for every jump table call, A, X, Y, the processor status, the change of the
stack pointer over the call and the I/O status byte ($90). The records are compared with
test/api/expected.json, which comes from the stock 901227-03 ROM, so a KERNAL that returns
other registers or flags, unbalances the stack or skips a RAM vector fails.

  api_suite.py                       test kernal.bin
  api_suite.py --kernal FILE         test another image (build/jiffy/kernal.bin, ...)
  api_suite.py --update-baseline     write expected.json from the stock ROM

Exit status: 0 all pass, 1 a difference or failed self-check, 2 the harness could not run.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stock_suite as ss  # noqa: E402

ROOT = ss.ROOT
API_DIR = os.path.join(ROOT, "test", "api")
BASELINE = os.path.join(API_DIR, "expected.json")
WORK = os.path.join(ROOT, "build", "api-test")
# B0 counts IRQ hook entries during a wait for a number of jiffies: it depends on the raster
# position at the start, so it is not compared (the IRQ is checked by the self-checks 50, 51).
UNSTABLE = {"B0"}
LOG_FROM, LOG_TO = 0x5000, 0x57FF
SEQA = b"abcdefgh"


def build(tmp):
    obj = os.path.join(tmp, "api.o")
    prg = os.path.join(tmp, "api.prg")
    lbl = os.path.join(tmp, "api.lbl")
    subprocess.run(["ca65", "-o", obj, os.path.join(API_DIR, "api.s")], check=True)
    subprocess.run(["ld65", "-C", os.path.join(API_DIR, "api.cfg"), "-o", prg, obj, "-Ln", lbl],
                   check=True)
    with open(lbl) as f:
        done = next(int(m.group(1), 16) for m in
                    (re.match(r"al ([0-9A-F]+) \.done$", line.strip()) for line in f) if m)
    return prg, done


def records(log):
    n = log[0]
    out = {}
    for i in range(n):
        tag, a, x, y, p, dsp, st, aux = log[1 + 8 * i:9 + 8 * i]
        key = "%02X" % tag
        if key in out:
            key += "#%d" % i
        out[key] = {"a": a, "x": x, "y": y, "p": p & 0xCF, "dsp": dsp, "st": st, "aux": aux}
    return out


def run(kernal):
    vice = ss.Vice(os.path.abspath(kernal), [], 600)
    os.makedirs(WORK, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        prg, done = build(tmp)
        host = os.path.join(tmp, "seqa")
        with open(host, "wb") as f:
            f.write(SEQA)
        d64 = os.path.join(tmp, "t.d64")
        vice.make_disk(d64, [(host, "SEQA,s")])
        for attempt in range(3):
            try:
                dump = vice.run(d64, prg, tmp, done, [("log", LOG_FROM, LOG_TO)])["log"]
                break
            except ss.SuiteError:
                # x64sc sometimes dies before the monitor saves the dump; try again
                if attempt == 2:
                    raise
    return records(dump)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--kernal", default=os.path.join(ROOT, "kernal.bin"))
    ap.add_argument("--stock", help="stock 901227-03 image (default: the one VICE installs)")
    ap.add_argument("--allow", default="",
                    help="comma separated record tags that may differ from the baseline "
                         "(documented deviations, see docs/KERNAL_API.md)")
    ap.add_argument("--update-baseline", action="store_true")
    args = ap.parse_args()
    try:
        kernal = args.kernal
        if args.update_baseline:
            kernal = args.stock or ss.find_stock()
            with open(kernal, "rb") as f:
                if ss.crc32(f.read()) != ss.STOCK_CRC32:
                    raise ss.SuiteError("%s is not 901227-03" % kernal)
        with open(kernal, "rb") as f:
            if len(f.read()) != 8192:
                raise ss.SuiteError("%s is not 8192 bytes" % kernal)
        got = run(kernal)
    except (ss.SuiteError, subprocess.CalledProcessError) as e:
        print("api suite: %s" % e, file=sys.stderr)
        return 2

    problems = []
    if "FE" in got and got["FE"]["a"]:
        problems.append("%d self-check(s) failed" % got["FE"]["a"])
    for k, r in got.items():
        if r["dsp"] != 0:
            problems.append("%s: stack pointer changed by %d" % (k, r["dsp"]))

    if args.update_baseline:
        if problems:
            for p in problems:
                print("FAIL  " + p)
            return 1
        with open(BASELINE, "w") as f:
            json.dump({"_meta": {"kernal": "901227-03", "emulator": "VICE x64sc, 1541 true drive"},
                       "records": got}, f, indent=1, sort_keys=True)
            f.write("\n")
        print("baseline written: %d records" % len(got))
        return 0

    with open(BASELINE) as f:
        want = json.load(f)["records"]
    allow = {a.strip().upper() for a in args.allow.split(",") if a.strip()}
    for k in sorted(set(got) | set(want)):
        if k in UNSTABLE or k in allow:
            continue
        if got.get(k) != want.get(k):
            problems.append("%s: got %s, expected %s" % (k, got.get(k), want.get(k)))
    for p in problems:
        print("FAIL  " + p)
    print("api suite: %d records, %d problem(s)" % (len(got), len(problems)))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
