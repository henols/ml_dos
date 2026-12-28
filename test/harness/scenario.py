"""Scenario helpers for the compatibility matrix: disks with many files, LOAD/SAVE through
the BASIC prompt, canary-guarded RAM compares and the payload generators.

Provenance: new code for this project, on top of harness.vice / disk / ram.
"""
import os
import random
import struct

from . import disk, ram

CANARY = 0xEE
# Stock 1541-II firmware for a second drive that does not run JiffyDOS.
DRIVE9_ARGS = ["-drive9type", "1542", "-drive9truedrive"]


# ----------------------------------------------------------------------------------------
# Payloads

def all_values():
    """Every byte value, rotated one place per 256-byte page so each value meets each offset."""
    return b"".join(bytes((i + p) & 0xFF for i in range(256)) for p in range(256))[:256 * 4]


def fill(value, n):
    return bytes([value]) * n


def walking(bit_set, n):
    """Walking-one (or walking-zero) bit pattern."""
    out = bytearray()
    for i in range(n):
        b = 1 << (i % 8)
        out.append(b if bit_set else (~b) & 0xFF)
    return bytes(out)


def alternating(n):
    return bytes([0x55, 0xAA] * (n // 2 + 1))[:n]


def seeded(seed, n):
    return random.Random(seed).randbytes(n)


# ----------------------------------------------------------------------------------------
# Disks

def make_multi_disk(path, files, name="compat"):
    """D64 holding `files`: {cbm name: PRG bytes incl. 2-byte load address}."""
    if os.path.exists(path):
        os.remove(path)
    disk._c1541("-format", f"{name},01", "d64", path)
    if not os.path.exists(path):
        raise disk.DiskError("c1541 could not create " + path)
    tmps = []
    try:
        for fname, prg in files.items():
            tmp = f"{path}.{len(tmps)}.prg"
            with open(tmp, "wb") as f:
                f.write(prg)
            tmps.append(tmp)
            disk._c1541("-attach", path, "-write", tmp, fname.lower())  # c1541 maps ASCII lower case to PETSCII upper case
    finally:
        for t in tmps:
            os.remove(t)


def prg(addr, body):
    return struct.pack("<H", addr) + body


# ----------------------------------------------------------------------------------------
# Running BASIC commands on a Vice session

def blank_screen(v):
    for a in range(0x0400, 0x07E8, 256):
        v.memset(a, b"\x20" * min(256, 0x07E8 - a))


def run_command(v, line, budget=60, unit=1.0):
    """Type `line` at the BASIC prompt and run until READY. shows after it.

    Returns the screen text. The monitor pauses emulated time, so polling does not disturb
    cycle-exact transfer loops. Raises TimeoutError when `budget` seconds pass.
    """
    import time
    blank_screen(v)
    v.type_line(line)
    deadline = time.time() + budget
    while time.time() < deadline:
        v.free_run(unit)
        text = v.screen_text()
        lines = [l.strip().upper() for l in text.split("\n")]
        head = line.strip().upper()[:20]
        echo = [i for i, l in enumerate(lines) if l.startswith(head)]
        # READY. only counts when it follows the echoed command (an old prompt must not match)
        if echo and "READY." in lines[echo[-1] + 1:]:
            return text
    raise TimeoutError("READY. not seen after: " + line)


def load_at(v, name, addr_ok=None, dev=8, secondary=1, budget=60):
    """LOAD"name",dev,secondary. Returns (screen text, end pointer from $AE/$AF)."""
    text = run_command(v, f'LOAD"{name}",{dev},{secondary}', budget=budget)
    v.free_run(0.5)   # $AE/$AF is occasionally still stale right after READY.; it settles within a frame or so
    end = v.g(0xAE) | (v.g(0xAF) << 8)
    return text, end


def save_range(v, name, start, end, dev=8, budget=60):
    """SAVE the RAM range [start, end) as `name` using the BASIC SAVE command."""
    v.memset(0x2B, bytes([start & 0xFF, start >> 8, end & 0xFF, end >> 8]))
    # $2B/$2C start of BASIC, $2D/$2E end of BASIC
    return run_command(v, f'SAVE"{name}",{dev}', budget=budget)


def guard_compare(v, addr, expected, margin=16):
    """Byte-compare RAM [addr, addr+len) and check the canary margin on both sides.

    Returns (ok, message).
    """
    ok, bad, first = ram.compare_ram(v, addr, expected)
    if not ok:
        return False, f"{bad} byte(s) differ, first at ${first:04X}"
    lo = max(0x0334, addr - margin)
    if addr >= 0xC000:
        lo = max(lo, 0xC000)    # the CPU view of $A000-$BFFF is BASIC ROM, not the canary RAM
    pre = ram.read_ram(v, lo, addr - lo) if addr > lo else b""
    end = addr + len(expected)
    hi = min(0x10000, end + margin)
    post = ram.read_ram(v, end, hi - end) if hi > end else b""
    if any(b != CANARY for b in pre):
        return False, "canary before the load address was overwritten"
    if any(b != CANARY for b in post):
        return False, "canary after the end address was overwritten"
    return True, ""
