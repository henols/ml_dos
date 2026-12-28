#!/usr/bin/env python3
"""KERNAL-014: ROM space budget for the 8 KB KERNAL ($E000-$FFFF).

Reads rom.cfg (regions and segment placement), the ld65 map file (segment sizes), kernal.bin and
the ld65 label file, and prints a per-segment occupancy report.

  tools/rom_budget.py                    report
  tools/rom_budget.py --check            also fail on overflow, gaps/overlaps, wrong size, changed entry points
  tools/rom_budget.py --analyze          also list unused regions, unreferenced labels, duplicate byte runs
  tools/rom_budget.py --update-entry-points   rewrite baseline/entry-points.txt from the current build

Only the stdlib is used. Exit status: 0 ok, 1 a --check rule failed, 2 input missing.
"""
import argparse
import json
import os
import re
import sys

ROM_START = 0xE000
ROM_END = 0xFFFF
ROM_SIZE = ROM_END - ROM_START + 1
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JUMP_TABLE = (0xFF80, 0xFFFF)


def num(text):
    text = text.strip()
    return int(text[1:], 16) if text.startswith("$") else int(text, 0)


def parse_cfg(path):
    """Return (areas, segments): areas name -> (start, size, in_file), segments name -> area name."""
    with open(path) as f:
        text = re.sub(r"#.*", "", f.read())
    areas, segments = {}, {}
    mem = re.search(r"MEMORY\s*\{(.*?)\}", text, re.S)
    seg = re.search(r"SEGMENTS\s*\{(.*?)\}", text, re.S)
    for name, body in re.findall(r"(\w+)\s*:\s*([^;]*);", mem.group(1)):
        attrs = dict((k, v.strip()) for k, v in re.findall(r"(\w+)\s*=\s*([^,]+)", body))
        areas[name] = (num(attrs["start"]), num(attrs["size"]), "file" in attrs)
    for name, body in re.findall(r"(\w+)\s*:\s*([^;]*);", seg.group(1)):
        attrs = dict((k, v.strip()) for k, v in re.findall(r"(\w+)\s*=\s*([^,]+)", body))
        segments[name] = attrs["load"]
    return areas, segments


def parse_map(path):
    """Segment name -> (start, size) from the first 'Segment list' of an ld65 map file."""
    sizes = {}
    with open(path) as f:
        lines = f.read().splitlines()
    i = lines.index("Segment list:")
    for line in lines[i + 4:]:
        if not line.strip():
            break
        name, start, _end, size = line.split()[:4]
        sizes[name] = (int(start, 16), int(size, 16))
    return sizes


def parse_labels(path):
    """Label file written by ld65 -Ln: name -> address."""
    labels = {}
    with open(path) as f:
        for line in f:
            m = re.match(r"al\s+([0-9A-Fa-f]+)\s+\.(\S+)", line)
            if m:
                labels[m.group(2)] = int(m.group(1), 16)
    return labels


def build_rows(areas, segments, sizes):
    rows = []
    for seg, area in segments.items():
        start, size, _ = areas[area]
        if start < ROM_START:
            continue
        s_start, s_size = sizes.get(seg, (start, 0))
        rows.append({"segment": seg, "area": area, "start": start, "region": size,
                     "end": start + size - 1 if size else start - 1,
                     "used": s_size, "free": size - s_size})
    rows.sort(key=lambda r: (r["start"], r["segment"]))
    return rows


def fill_tail(data, row):
    """Count trailing $AA fill bytes of a region (informational: stock code may end in $AA itself)."""
    if not row["region"]:
        return 0
    chunk = data[row["start"] - ROM_START:row["start"] - ROM_START + row["region"]]
    n = 0
    while n < len(chunk) and chunk[-1 - n] == 0xAA:
        n += 1
    return n


def format_report(rows, data):
    out = ["%-9s %-5s %-5s %6s %6s %6s %5s" % ("segment", "start", "end", "region", "used", "free", "$AA-tail"),
           "-" * 52]
    for r in rows:
        end = "$%04X" % r["end"] if r["region"] else "-"
        out.append("%-9s $%04X %-5s %6d %6d %6d %5d" % (
            r["segment"], r["start"], end, r["region"], r["used"], r["free"], fill_tail(data, r)))
    out.append("-" * 52)
    out.append("%-9s %-11s %6d %6d %6d" % ("total", "$E000-$FFFF", sum(r["region"] for r in rows),
                                           sum(r["used"] for r in rows), sum(r["free"] for r in rows)))
    return "\n".join(out)


def entry_points(data, labels):
    """Protected bytes: the jump table and signature at $FF80-$FFFF, and the default indirect vectors."""
    jt = data[JUMP_TABLE[0] - ROM_START:JUMP_TABLE[1] - ROM_START + 1]
    vs, ve = labels["vectss"], labels["vectse"]
    vec = data[vs - ROM_START:ve - ROM_START]
    return {"jumptable@%04X" % JUMP_TABLE[0]: jt.hex(), "vectss-len": str(ve - vs), "vectss": vec.hex()}


def read_entry_baseline(path):
    with open(path) as f:
        pairs = [line.split() for line in f if line.strip() and not line.startswith("#")]
    return {k: v for k, v in pairs}


def check(rows, areas, data, labels, entry_baseline, vector_overrides=()):
    errors = []
    entry_baseline = dict(entry_baseline)
    for off, name in vector_overrides:
        # a build that deliberately points a default vector elsewhere (the wedge's CHRIN, KERNAL-034)
        vec = bytearray.fromhex(entry_baseline["vectss"])
        vec[off:off + 2] = labels[name].to_bytes(2, "little")
        entry_baseline["vectss"] = vec.hex()
    for r in rows:
        if r["used"] > r["region"]:
            errors.append("%s overflows its region by %d bytes" % (r["segment"], r["used"] - r["region"]))
    spans = sorted((a, a + s) for a, s, _ in areas.values() if s and a >= ROM_START)
    pos = ROM_START
    for a, e in spans:
        if a < pos:
            errors.append("regions overlap at $%04X" % a)
        elif a > pos:
            errors.append("gap in ROM map $%04X-$%04X" % (pos, a - 1))
        pos = max(pos, e)
    if pos != ROM_END + 1:
        errors.append("regions end at $%04X, expected $10000" % pos)
    if len(data) != ROM_SIZE:
        errors.append("kernal.bin is %d bytes, expected %d" % (len(data), ROM_SIZE))
    now = entry_points(data, labels) if len(data) == ROM_SIZE else {}
    for key, want in entry_baseline.items():
        if now.get(key) != want:
            errors.append("protected entry points changed: %s" % key)
    return errors


def analyze(data, labels, rows, sources):
    out = ["", "Unused ROM regions (runs of >= 8 identical $AA/$FF/$00 bytes):"]
    i, found = 0, 0
    while i < len(data):
        j = i
        while j < len(data) and data[j] == data[i]:
            j += 1
        if j - i >= 8 and data[i] in (0xAA, 0xFF, 0x00):
            out.append("  $%04X-$%04X  %d bytes of $%02X" % (ROM_START + i, ROM_START + j - 1, j - i, data[i]))
            found += 1
        i = j
    if not found:
        out.append("  none")

    text = "\n".join(open(p, errors="replace").read() for p in sources)
    skip = {name for name in labels if labels[name] < ROM_START}
    unref = []
    for name, addr in sorted(labels.items(), key=lambda kv: kv[1]):
        if name in skip or addr < ROM_START:
            continue
        if len(re.findall(r"(?<![\w.])%s(?!\w)" % re.escape(name), text)) <= 1:
            unref.append((addr, name))
    out.append("")
    out.append("Labels defined in ROM and never referenced in the sources (candidates only; "
               "fixed addresses, tables and jump-table targets are false positives): %d" % len(unref))
    for addr, name in unref:
        out.append("  $%04X %s" % (addr, name))

    win = 12
    seen = {}
    for i in range(len(data) - win + 1):
        key = data[i:i + win]
        if len(set(key)) > 2:
            seen.setdefault(key, []).append(i)
    dups, covered = [], set()
    for key, offs in seen.items():
        if len(offs) < 2:
            continue
        a = offs[0]
        for b in offs[1:]:
            if b in covered or a in covered:
                continue
            n = win
            while b + n < len(data) and a + n < len(data) and data[a + n] == data[b + n] and a + n < b:
                n += 1
            dups.append((n, a, b))
            covered.update(range(a, a + n))
            covered.update(range(b, b + n))
    dups.sort(reverse=True)
    out.append("")
    out.append("Duplicate byte runs >= %d bytes (identical code appearing twice; a shared routine could save "
               "up to the run length minus a JSR/RTS): %d" % (win, len(dups)))
    for n, a, b in dups[:40]:
        out.append("  %3d bytes at $%04X and $%04X" % (n, ROM_START + a, ROM_START + b))
    return "\n".join(out)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--cfg", default=os.path.join(ROOT, "rom.cfg"))
    p.add_argument("--map", default=os.path.join(ROOT, "rom.map"))
    p.add_argument("--bin", default=os.path.join(ROOT, "kernal.bin"))
    p.add_argument("--labels", default=os.path.join(ROOT, "rom.txt"))
    p.add_argument("--entry-points", default=os.path.join(ROOT, "baseline", "entry-points.txt"))
    p.add_argument("--vector-override", action="append", default=[], metavar="OFFSET=LABEL",
                   help="expect the word at byte OFFSET of vectss to be the address of LABEL (e.g. 16=wedge_basin)")
    p.add_argument("--check", action="store_true")
    p.add_argument("--analyze", action="store_true")
    p.add_argument("--json", action="store_true")
    p.add_argument("--update-entry-points", action="store_true")
    a = p.parse_args(argv)

    for path in (a.cfg, a.map, a.bin, a.labels):
        if not os.path.exists(path):
            print("missing input: %s (run make all first)" % path, file=sys.stderr)
            return 2
    areas, segments = parse_cfg(a.cfg)
    rows = build_rows(areas, segments, parse_map(a.map))
    data = open(a.bin, "rb").read()
    labels = parse_labels(a.labels)

    if a.update_entry_points:
        with open(a.entry_points, "w") as f:
            f.write("# Protected KERNAL entry points of the STOCK build (KERNAL-014).\n"
                    "# Jump table + signature at $FF80-$FFFF and the default indirect vectors (vectss).\n"
                    "# Regenerate only with an approved change: tools/rom_budget.py --update-entry-points\n")
            for k, v in entry_points(data, labels).items():
                f.write("%s %s\n" % (k, v))
        print("wrote", a.entry_points)
        return 0

    if a.json:
        print(json.dumps(rows, indent=1))
    else:
        print(format_report(rows, data))
    if a.analyze:
        srcs = [os.path.join(ROOT, "kernal", n) for n in sorted(os.listdir(os.path.join(ROOT, "kernal")))
                if n.endswith(".s")]
        print(analyze(data, labels, rows, srcs))
    if a.check:
        base = read_entry_baseline(a.entry_points) if os.path.exists(a.entry_points) else {}
        overrides = [(int(o), n) for o, n in (v.split("=") for v in a.vector_override)]
        errors = check(rows, areas, data, labels, base, overrides)
        if not base:
            errors.append("entry point baseline %s missing" % a.entry_points)
        for e in errors:
            print("FAIL:", e, file=sys.stderr)
        if errors:
            return 1
        print("rom-budget OK: no overflow, ROM fully tiled, entry points unchanged")
    return 0


if __name__ == "__main__":
    sys.exit(main())
