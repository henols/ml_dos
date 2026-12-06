#!/usr/bin/env python3
"""Deterministic payloads for the stock KERNAL regression suite.

Every payload is a pure function of (pattern, size), so no binary fixtures are committed;
only test/stock/fixtures.sha256 (a SHA-256 per payload) is. `--check` regenerates the
payloads and compares them with that manifest, `--update` rewrites the manifest.
"""

import argparse
import hashlib
import os
import sys

SIZES = [0, 1, 2, 255, 256, 257, 511, 512, 513, 4096, 8192, 32768]

# The load address written in front of every payload. 32768 bytes from here end at $A000.
LOAD_ADDR = 0x2000

SEED = 0x5EED

MANIFEST = os.path.join(os.path.dirname(os.path.abspath(__file__)), "stock", "fixtures.sha256")


def _lcg(n):
    """Fixed-seed pseudorandom bytes; a self-defined LCG so the result never depends on the
    Python version."""
    x = SEED
    out = bytearray()
    for _ in range(n):
        x = (x * 1103515245 + 12345) & 0x7FFFFFFF
        out.append((x >> 16) & 0xFF)
    return bytes(out)


PATTERNS = {
    "Z00": lambda n: bytes(n),
    "FF": lambda n: b"\xff" * n,
    "55": lambda n: b"\x55" * n,
    "AA": lambda n: b"\xaa" * n,
    "ALL": lambda n: bytes(i & 0xFF for i in range(n)),
    "INC": lambda n: bytes((i + 1) & 0xFF for i in range(n)),
    "RND": _lcg,
}


def payload(pattern, size):
    return PATTERNS[pattern](size)


def prg(pattern, size):
    """The file as stored on disk: two byte load address followed by the payload."""
    return LOAD_ADDR.to_bytes(2, "little") + payload(pattern, size)


def name(pattern, size):
    """Disk file name; upper case ASCII is identical to PETSCII."""
    return "%s-%d" % (pattern, size)


def manifest_lines():
    lines = []
    for pattern in PATTERNS:
        for size in SIZES:
            digest = hashlib.sha256(prg(pattern, size)).hexdigest()
            lines.append("%s  %s" % (digest, name(pattern, size)))
    return lines


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="compare with the committed manifest")
    ap.add_argument("--update", action="store_true", help="rewrite the manifest")
    args = ap.parse_args()
    lines = manifest_lines()
    if args.update:
        with open(MANIFEST, "w") as f:
            f.write("\n".join(lines) + "\n")
        print("wrote %s (%d fixtures)" % (MANIFEST, len(lines)))
        return 0
    if args.check:
        with open(MANIFEST) as f:
            want = f.read().split("\n")[:-1]
        if want != lines:
            bad = [a for a, b in zip(want, lines) if a != b]
            print("fixture manifest mismatch (%d of %d differ)" % (len(bad), len(lines)),
                  file=sys.stderr)
            return 1
        for pattern in PATTERNS:
            for size in SIZES:
                if len(payload(pattern, size)) != size:
                    print("wrong size for %s" % name(pattern, size), file=sys.stderr)
                    return 1
        print("fixtures ok (%d)" % len(lines))
        return 0
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
