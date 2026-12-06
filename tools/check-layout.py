#!/usr/bin/env python3
"""Static ROM layout checks (no emulator needed).

Checks kernal.bin and basic.bin, and rom.cfg:
  * both images are exactly 8,192 bytes;
  * the checksum balance bytes are in place (KERNAL $E0, BASIC $A0);
  * the KERNAL jump table ($FF81-$FFF3) is made of JMP instructions, the indirect ones
    (JMP ($03xx)) are untouched, and the hardware vectors point into the KERNAL ROM;
  * rom.cfg memory areas of one ROM image neither overlap nor leave their 8 KB window;
  * with --stock: images hash to baseline/stock.sha256, and the jump table and vectors
    equal baseline/kernal-jumptable.txt.

Exit status: 0 all checks pass, 1 any violation (one line per finding).
"""
import argparse
import hashlib
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIZE = 8192
IMAGES = {  # name: (load address, checksum offset, expected sum, algorithms accepted)
    "kernal.bin": (0xE000, 0x4AC, 0xE0, ("new",)),
    "basic.bin": (0xA000, 0x1F52, 0xA0, ("old", "new")),
}
TABLE_FIRST, TABLE_LAST = 0xFF81, 0xFFF3
VECTORS = (0xFFFA, 0xFFFC, 0xFFFE)


def byte_sum(data, old):
    """Same sum as checksum.py."""
    a = c = 0
    for b in data:
        a = a + b + c
        c = 0
        if a > 255:
            a -= 256
            c = 1
    return a if old else a + c


def check_image(name, data):
    base, _, expected, algos = IMAGES[name]
    del base
    findings = []
    if len(data) != SIZE:
        return ["%s is %d bytes, expected %d" % (name, len(data), SIZE)]
    sums = {a: byte_sum(data, a == "old") for a in algos}
    if expected not in sums.values():
        findings.append("%s checksum sum is %s, expected $%02X"
                        % (name, ", ".join("$%02X (%s)" % (v, k) for k, v in sums.items()), expected))
    return findings


def check_kernal_tables(data):
    findings = []
    if len(data) != SIZE:
        return findings
    for addr in range(TABLE_FIRST, TABLE_LAST + 1, 3):
        o = addr - 0xE000
        op, lo, hi = data[o], data[o + 1], data[o + 2]
        target = lo | hi << 8
        if op == 0x4C:
            if not 0xE000 <= target <= 0xFFFF:
                findings.append("jump table $%04X: JMP $%04X leaves the KERNAL ROM" % (addr, target))
        elif op == 0x6C:
            if not 0x0300 <= target <= 0x03FF:
                findings.append("jump table $%04X: JMP ($%04X) is not a RAM vector" % (addr, target))
        else:
            findings.append("jump table $%04X: opcode $%02X is not JMP" % (addr, op))
    for addr in VECTORS:
        o = addr - 0xE000
        target = data[o] | data[o + 1] << 8
        if not 0xE000 <= target <= 0xFFFF:
            findings.append("vector $%04X points to $%04X, outside the KERNAL ROM" % (addr, target))
    return findings


def load_jumptable(path):
    table = {}
    for line in open(path):
        line = line.strip()
        if line and not line.startswith("#"):
            addr, hexbytes = line.split()
            table[int(addr, 16)] = bytes.fromhex(hexbytes)
    return table


def check_stock_tables(data, table):
    findings = []
    for addr, expected in sorted(table.items()):
        o = addr - 0xE000
        got = bytes(data[o:o + len(expected)])
        if got != expected:
            findings.append("$%04X is %s, stock has %s" % (addr, got.hex(), expected.hex()))
    return findings


def check_stock_hashes(images, ref_path):
    findings = []
    ref = {}
    for line in open(ref_path):
        line = line.strip()
        if line and not line.startswith("#"):
            digest, name = line.split()
            ref[name] = digest
    for name, data in images.items():
        got = hashlib.sha256(data).hexdigest()
        if got != ref.get(name):
            findings.append("%s sha256 %s differs from baseline %s" % (name, got, ref.get(name)))
    return findings


def check_cfg(text):
    """Memory areas that write to the same image must not overlap and must stay in 8 KB."""
    findings = []
    areas = re.findall(r'^\s*(\w+):\s*start\s*=\s*\$([0-9A-Fa-f]+),\s*size\s*=\s*\$([0-9A-Fa-f]+)'
                       r'(?:[^;\n]*?file\s*=\s*"([^"]+)")?', text, re.M)
    by_file = {}
    for name, start, size, fname in areas:
        if fname in IMAGES:
            by_file.setdefault(fname, []).append((int(start, 16), int(size, 16), name))
    for fname in IMAGES:
        if fname not in by_file:
            findings.append("rom.cfg has no memory area writing %s" % fname)
    for fname, items in by_file.items():
        base = IMAGES[fname][0]
        items.sort()
        prev_end, prev_name = base, None
        for start, size, name in items:
            if start < base or start + size > base + SIZE:
                findings.append("rom.cfg area %s ($%04X-$%04X) leaves the %s window $%04X-$%04X"
                                % (name, start, start + size - 1, fname, base, base + SIZE - 1))
            if start < prev_end and prev_name:
                findings.append("rom.cfg areas %s and %s overlap at $%04X" % (prev_name, name, start))
            prev_end, prev_name = max(prev_end, start + size), name
    return findings


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--kernal", default=os.path.join(ROOT, "kernal.bin"))
    ap.add_argument("--basic", default=os.path.join(ROOT, "basic.bin"))
    ap.add_argument("--cfg", default=os.path.join(ROOT, "rom.cfg"))
    ap.add_argument("--stock", action="store_true",
                    help="also require the stock hashes, jump table and vectors")
    args = ap.parse_args()

    findings = []
    images = {}
    for name, path in (("kernal.bin", args.kernal), ("basic.bin", args.basic)):
        try:
            images[name] = open(path, "rb").read()
        except OSError as e:
            findings.append("cannot read %s: %s" % (path, e))
    for name, data in images.items():
        findings += check_image(name, data)
    if "kernal.bin" in images:
        findings += check_kernal_tables(images["kernal.bin"])
    findings += check_cfg(open(args.cfg).read())
    if args.stock and len(images) == 2:
        findings += check_stock_hashes(images, os.path.join(ROOT, "baseline", "stock.sha256"))
        if len(images["kernal.bin"]) == SIZE:
            findings += check_stock_tables(
                images["kernal.bin"], load_jumptable(os.path.join(ROOT, "baseline", "kernal-jumptable.txt")))
    for f in findings:
        print("LAYOUT FAIL: " + f)
    if findings:
        return 1
    print("layout: OK%s" % (" (stock)" if args.stock else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
