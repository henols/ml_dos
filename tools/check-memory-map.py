#!/usr/bin/env python3
"""Check docs/MEMORY_MAP.md ownership tables against the assembled rom.txt.

For each table row whose first cell is `$ADDR` or `$START-$END`:
  * Size must equal the range length (when the Size cell is numeric).
  * Every backticked name in the Symbol cell must be a rom.txt label at ADDR.
  * Rows inside one section (### heading) must not overlap.
Only sections under "## Stock inventory" are checked.
"""
import re
import sys

doc = sys.argv[1] if len(sys.argv) > 1 else "docs/MEMORY_MAP.md"
sym = sys.argv[2] if len(sys.argv) > 2 else "rom.txt"

labels = {}
for line in open(sym):
    p = line.split()
    if len(p) == 3 and p[0] == "al":
        labels.setdefault(p[2].lstrip("."), set()).add(int(p[1], 16))

errors = []
in_stock = False
ranges = []


def flush():
    ranges.sort()
    for (a0, a1, l0), (b0, b1, l1) in zip(ranges, ranges[1:]):
        if b0 <= a1:
            errors.append(f"line {l1}: ${b0:04X} overlaps row at line {l0}")
    ranges.clear()


for n, line in enumerate(open(doc), 1):
    if line.startswith("#"):
        flush()
        in_stock = line.startswith("## Stock inventory") or (
            in_stock and not line.startswith("## ")
        )
        continue
    if not in_stock or not line.startswith("|"):
        continue
    cells = [c.strip() for c in line.strip().strip("|").split("|")]
    m = re.fullmatch(r"`\$([0-9A-Fa-f]{1,4})(?:-\$([0-9A-Fa-f]{1,4}))?`", cells[0])
    if not m:
        continue
    start = int(m.group(1), 16)
    end = int(m.group(2), 16) if m.group(2) else start
    if cells[1].isdigit() and int(cells[1]) != end - start + 1:
        errors.append(f"line {n}: size {cells[1]} != {end - start + 1}")
    for name in re.findall(r"`([^`]+)`", cells[2]):
        for alias in name.split("/"):
            if start not in labels.get(alias, ()):
                errors.append(f"line {n}: {alias} is not a label at ${start:04X}")
    ranges.append((start, end, n))
flush()

for e in errors:
    print(e)
print(f"{len(errors)} error(s)")
sys.exit(1 if errors else 0)
