"""RAM injection and comparison helpers.

Provenance: new code for this project, using the access pattern of
wallneradam/dolffydos test/regress.py (MIT, Copyright (c) 2026 Adam Wallner).
"""
CHUNK = 256


def inject_ram(vice, addr, data):
    """Write `data` into emulated RAM at `addr`."""
    for off in range(0, len(data), CHUNK):
        vice.memset(addr + off, data[off:off + CHUNK])


def read_ram(vice, addr, length):
    """Read `length` bytes of emulated RAM starting at `addr`."""
    out = bytearray()
    while len(out) < length:
        n = min(CHUNK, length - len(out))
        out += vice.memget(addr + len(out), addr + len(out) + n - 1)
    return bytes(out)


def compare_ram(vice, addr, expected):
    """Compare RAM at `addr` with `expected`: (ok, mismatch_count, first_bad_addr or None)."""
    got = read_ram(vice, addr, len(expected))
    bad = [i for i in range(len(expected)) if got[i] != expected[i]]
    return (not bad), len(bad), (addr + bad[0] if bad else None)
