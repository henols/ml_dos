#!/usr/bin/env python3
"""KERNAL-033: measure ROM savings per build configuration.

Reads the ld65 map file of every configuration and reports the bytes used per segment in the
KERNAL window $E000-$FFFF (BASIC at $A000 is not part of it).

  tools/rom_savings.py            report
  tools/rom_savings.py --save     write docs/rom-baseline.json from the current builds
  tools/rom_savings.py --compare  per-segment delta against the baseline; exit 1 if a segment grew,
                                  a new segment appeared, or the STOCK kernal.bin is not 901227-03

Only the stdlib is used. Exit status: 0 ok, 1 a rule failed, 2 input missing.
"""
import argparse
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rom_budget  # noqa: E402

ROOT = rom_budget.ROOT
CONFIGS = ["jiffy", "jiffy-send", "wedge", "defdev", "util", "keys"]
BASELINE = os.path.join(ROOT, "docs", "rom-baseline.json")


def read_segments(map_path):
    """Segment name -> bytes used, for segments inside $E000-$FFFF with a non-zero size."""
    return {n: size for n, (start, size) in rom_budget.parse_map(map_path).items()
            if rom_budget.ROM_START <= start <= rom_budget.ROM_END and size and n != "LOBASIC"}


def collect(root):
    """Config name -> segment sizes. STOCK comes from rom.map, the others from build/<name>/rom.map."""
    out, missing = {}, []
    for name, path in [("stock", os.path.join(root, "rom.map"))] + \
            [(c, os.path.join(root, "build", c, "rom.map")) for c in CONFIGS]:
        if os.path.exists(path):
            out[name] = read_segments(path)
        else:
            missing.append(path)
    return out, missing


def stock_ok(root):
    """True when kernal.bin matches the 901227-03 hash in baseline/stock.sha256."""
    want = None
    with open(os.path.join(root, "baseline", "stock.sha256")) as f:
        for line in f:
            parts = line.split()
            if len(parts) == 2 and parts[1] == "kernal.bin" and not line.startswith("#"):
                want = parts[0]
    with open(os.path.join(root, "kernal.bin"), "rb") as f:
        return hashlib.sha256(f.read()).hexdigest() == want


def compare(base, cur):
    """Return (lines, errors). Delta is current - baseline, so savings are negative."""
    lines, errors = [], []
    for cfg in cur:
        if cfg not in base:
            errors.append("%s: not in baseline" % cfg)
            continue
        total = 0
        for seg in sorted(set(base[cfg]) | set(cur[cfg])):
            b, c = base[cfg].get(seg, 0), cur[cfg].get(seg, 0)
            if c != b:
                lines.append("%-10s %-14s %5d -> %5d  %+d" % (cfg, seg, b, c, c - b))
                total += c - b
            if c > b:
                errors.append("%s: segment %s grew %d -> %d" % (cfg, seg, b, c))
        lines.append("%-10s TOTAL used %5d -> %5d  delta %+d" %
                     (cfg, sum(base[cfg].values()), sum(cur[cfg].values()), total))
    return lines, errors


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--root", default=ROOT)
    p.add_argument("--baseline", default=BASELINE)
    p.add_argument("--save", action="store_true")
    p.add_argument("--compare", action="store_true")
    a = p.parse_args(argv)
    cur, missing = collect(a.root)
    if missing:
        print("missing map files (run make first):", *missing, sep="\n  ", file=sys.stderr)
        return 2
    if a.save:
        with open(a.baseline, "w") as f:
            json.dump(cur, f, indent=1, sort_keys=True)
            f.write("\n")
        print("wrote", a.baseline)
        return 0
    if a.compare:
        with open(a.baseline) as f:
            base = json.load(f)
        lines, errors = compare(base, cur)
        if not stock_ok(a.root):
            errors.append("STOCK kernal.bin differs from baseline/stock.sha256")
        print("\n".join(lines))
        for e in errors:
            print("FAIL:", e, file=sys.stderr)
        if errors:
            return 1
        print("rom-savings OK: no segment grew, STOCK unchanged")
        return 0
    for cfg, segs in cur.items():
        print("%-10s used %5d bytes in %d segments" % (cfg, sum(segs.values()), len(segs)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
