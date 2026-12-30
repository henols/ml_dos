#!/usr/bin/env python3
"""Create and apply ROM patches that carry only the bytes that differ (KERNAL-043).

A release never ships a ROM image with Commodore-derived bytes. It ships a patch that is applied to the
user's own stock ROM. See docs/RELEASE_LICENSING.md.

  make_patch.py create SOURCE TARGET PATCH   write PATCH that turns SOURCE into TARGET
  make_patch.py apply SOURCE PATCH OUTPUT    write OUTPUT; refuses a SOURCE with the wrong SHA-256

Format (all integers big endian): magic "MLPATCH1", SHA-256 of source (32), SHA-256 of target (32),
target length (u32), then records of offset (u32), length (u16), data. Output is deterministic.
"""
import argparse
import hashlib
import struct
import sys

MAGIC = b"MLPATCH1"
MAX_RECORD = 0xFFFF
MERGE_GAP = 8  # equal bytes between two changes that are cheaper to include than to split


class PatchError(Exception):
    pass


def sha(data):
    return hashlib.sha256(data).digest()


def create(source, target):
    runs = []
    i, n = 0, len(target)
    while i < n:
        if i < len(source) and source[i] == target[i]:
            i += 1
            continue
        start, last = i, i
        while i < n:
            if i >= len(source) or source[i] != target[i]:
                last = i
            elif i - last > MERGE_GAP:
                break
            i += 1
        runs.append((start, last + 1))
    out = [MAGIC, sha(source), sha(target), struct.pack(">I", n)]
    for start, end in runs:
        while start < end:
            chunk = min(end, start + MAX_RECORD)
            out.append(struct.pack(">IH", start, chunk - start) + target[start:chunk])
            start = chunk
    return b"".join(out)


def apply(source, patch):
    if patch[:8] != MAGIC or len(patch) < 76:
        raise PatchError("not a patch file")
    src_hash, dst_hash = patch[8:40], patch[40:72]
    (length,) = struct.unpack(">I", patch[72:76])
    if sha(source) != src_hash:
        raise PatchError("source ROM is not the one this patch was made for (sha256 %s, expected %s)"
                         % (sha(source).hex(), src_hash.hex()))
    out = bytearray(source[:length].ljust(length, b"\0"))
    pos = 76
    while pos < len(patch):
        if pos + 6 > len(patch):
            raise PatchError("truncated record")
        off, ln = struct.unpack(">IH", patch[pos:pos + 6])
        pos += 6
        if pos + ln > len(patch) or off + ln > length:
            raise PatchError("record out of range")
        out[off:off + ln] = patch[pos:pos + ln]
        pos += ln
    if sha(bytes(out)) != dst_hash:
        raise PatchError("result does not match the target hash")
    return bytes(out)


def read(path):
    with open(path, "rb") as f:
        return f.read()


def write(path, data):
    with open(path, "wb") as f:
        f.write(data)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("create")
    c.add_argument("source")
    c.add_argument("target")
    c.add_argument("patch")
    a = sub.add_parser("apply")
    a.add_argument("source")
    a.add_argument("patch")
    a.add_argument("output")
    args = ap.parse_args(argv)
    try:
        if args.cmd == "create":
            write(args.patch, create(read(args.source), read(args.target)))
        else:
            write(args.output, apply(read(args.source), read(args.patch)))
    except PatchError as e:
        print("make_patch: %s" % e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
