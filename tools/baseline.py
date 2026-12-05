#!/usr/bin/env python3
"""Build the unmodified ROMs out of tree and verify them against the stock baseline.

Writes everything to build/baseline/. Exits non-zero if any check fails.
"""
import binascii
import hashlib
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "build", "baseline")
SIZE = 8192

# Published CRC32 of the Commodore ROMs; independent of baseline/stock.sha256.
STOCK_CRC = {"basic.bin": 0xF833D117, "kernal.bin": 0xDBE3E7C7}
# Checksum byte the original ROMs carry: (file, offset, expected sum, algorithm).
CHECKSUMS = [("basic.bin", 0x1F52, 0xA0, "old"), ("kernal.bin", 0x4AC, 0xE0, "new")]
# CRC32 of the BASIC image before checksum adjustment that selects the old algorithm (see Makefile).
BASIC_PRE_CRC = 0xCFDEBFF8

failures = []


def fail(msg):
    failures.append(msg)
    print("FAIL: " + msg)


def run(cmd, cwd=ROOT):
    print("+ " + " ".join(cmd))
    subprocess.run(cmd, cwd=cwd, check=True)


def crc32(data):
    return binascii.crc32(data) & 0xFFFFFFFF


def byte_sum(data, old):
    a = c = 0
    for b in data:
        a = a + b + c
        c = 0
        if a > 255:
            a -= 256
            c = 1
    return a if old else a + c


def adjust(path, old, desired, offset):
    """Same adjustment as checksum.py."""
    data = bytearray(open(path, "rb").read())
    s = byte_sum(data, old)
    data[offset] = desired - s if s < desired else 0xFF - (s - desired)
    open(path, "wb").write(data)


def build():
    os.makedirs(OUT, exist_ok=True)
    for f in os.listdir(OUT):
        os.remove(os.path.join(OUT, f))
    for src in ("basic", "kernal"):
        run(["ca65", "-g", "-l", os.path.join(OUT, src + ".lst"),
             os.path.join(ROOT, src, src + ".s"), "-o", os.path.join(OUT, src + ".o")])
    # rom.cfg names its output files relatively, so link inside OUT.
    run(["ld65", "-C", os.path.join(ROOT, "rom.cfg"), "-o", "rom.bin",
         "basic.o", "kernal.o", "-m", "rom.map", "-Ln", "rom.sym"], cwd=OUT)
    basic = os.path.join(OUT, "basic.bin")
    old = crc32(open(basic, "rb").read()) == BASIC_PRE_CRC
    adjust(basic, old, 0xA0, 0x1F52)
    adjust(os.path.join(OUT, "kernal.bin"), False, 0xE0, 0x4AC)


def load_reference():
    ref = {}
    for line in open(os.path.join(ROOT, "baseline", "stock.sha256")):
        line = line.strip()
        if line and not line.startswith("#"):
            digest, name = line.split()
            ref[name] = digest
    return ref


def verify():
    ref = load_reference()
    lines = []
    for name, offset, expected, algo in CHECKSUMS:
        data = open(os.path.join(OUT, name), "rb").read()
        sha, crc = hashlib.sha256(data).hexdigest(), crc32(data)
        lines.append("%s  size=%d  crc32=%08x  sha256=%s" % (name, len(data), crc, sha))
        if len(data) != SIZE:
            fail("%s is %d bytes, expected %d" % (name, len(data), SIZE))
        if crc != STOCK_CRC[name]:
            fail("%s CRC32 %08x, expected %08x" % (name, crc, STOCK_CRC[name]))
        if sha != ref.get(name):
            fail("%s SHA-256 %s, expected %s" % (name, sha, ref.get(name)))
        total = byte_sum(data, algo == "old")
        lines.append("%s  checksum byte at $%04X = $%02X, %s-algorithm sum = $%02X"
                     % (name, offset, data[offset], algo, total))
        if total != expected:
            fail("%s checksum sum $%02X, expected $%02X" % (name, total, expected))
    open(os.path.join(OUT, "hashes.txt"), "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))


def memory_map():
    """Write the segment table from rom.map; check it against rom.cfg's memory areas."""
    text = open(os.path.join(OUT, "rom.map")).read()
    segs = re.search(r"Segment list:\n-+\n(.*?)\n\n", text, re.S).group(1)
    cfg = open(os.path.join(ROOT, "rom.cfg")).read()
    areas = re.findall(r"^\s*(\w+):\s*start\s*=\s*\$([0-9A-Fa-f]+),\s*size\s*=\s*\$([0-9A-Fa-f]+)",
                       cfg, re.M)
    out = ["Segment list (from rom.map):", segs, "", "Memory areas (from rom.cfg):"]
    for name, start, size in areas:
        end = int(start, 16) + int(size, 16) - 1
        out.append("%-9s $%04X-$%04X  size $%04X" % (name, int(start, 16), end, int(size, 16)))
    open(os.path.join(OUT, "memory-map.txt"), "w").write("\n".join(out) + "\n")
    # Each segment is loaded at the start of its same-named memory area.
    starts = {n: int(st, 16) for n, st, _ in areas}
    for line in segs.splitlines()[2:]:
        parts = line.split()
        if len(parts) >= 3 and starts.get(parts[0]) != int(parts[1], 16):
            fail("segment %s starts at $%s, rom.cfg says $%04X"
                 % (parts[0], parts[1], starts.get(parts[0], -1)))


def main():
    build()
    verify()
    memory_map()
    if failures:
        sys.exit("%d baseline check(s) failed" % len(failures))
    print("OK: basic.bin == 901226-01, kernal.bin == 901227-03, both %d bytes" % SIZE)


main()
