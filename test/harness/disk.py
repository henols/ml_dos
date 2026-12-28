"""D64 image creation, listing and file extraction through c1541.

Provenance: adapted from wallneradam/dolffydos test/harness.py
(commit 66fa51d7f4fefc812c14625bd1e87ce5e8ae46ad, MIT, Copyright (c) 2026 Adam Wallner).
Changes: subprocess timeouts, errors raised instead of ignored, list_disk added.
"""
import os
import struct
import subprocess
import time

from . import config

CMD_TIMEOUT = 20


class DiskError(RuntimeError):
    pass


def _c1541(*args):
    if not config.C1541:
        raise DiskError("c1541 not found (set C1541)")
    try:
        return subprocess.run([config.C1541, *args], capture_output=True, text=True, errors="replace",
                              timeout=CMD_TIMEOUT)
    except subprocess.TimeoutExpired:
        raise TimeoutError(f"c1541 {' '.join(args[:3])} timed out after {CMD_TIMEOUT}s")


def ramp_prg(load_addr, n):
    """A PRG (2-byte load address + n bytes) with a position-dependent pattern."""
    body = bytes(((i * 7) ^ (i >> 8) ^ 0x5A) & 0xFF for i in range(n))
    return struct.pack("<H", load_addr) + body


def make_disk(path, prg, name="test"):
    """Format a fresh D64 at `path`; write `prg` as file `name` unless prg is empty."""
    if os.path.exists(path):
        os.remove(path)
    r = _c1541("-format", f"{name},01", "d64", path)
    if not os.path.exists(path):
        raise DiskError("c1541 could not create " + path + ": " + (r.stdout + r.stderr).strip())
    if prg:
        tmp = path + ".prg"
        with open(tmp, "wb") as f:
            f.write(prg)
        try:
            _c1541("-attach", path, "-write", tmp, name)
        finally:
            os.remove(tmp)


def list_disk(path):
    """Directory of a D64 as a list of (blocks, name, type) tuples."""
    r = _c1541("-attach", path, "-list")
    entries = []
    for line in r.stdout.splitlines():
        line = line.strip()
        if not line or not line[0].isdigit() or '"' not in line:
            continue
        blocks = int(line.split()[0])
        name = line.split('"')[1]
        ftype = line.rsplit('"', 1)[1].split()
        if ftype:
            entries.append((blocks, name, ftype[0]))
    return entries


def read_disk_file(path, name, tries=4):
    """Extract file `name` from `path`: (bytes incl. load address, "") or (None, reason).

    Retries briefly because VICE's D64 write-back can lag the emulator quit.
    """
    out = path + ".out"
    last = ""
    for _ in range(tries):
        if os.path.exists(out):
            os.remove(out)
        r = _c1541("-attach", path, "-read", name.lower(), out)
        if os.path.exists(out) and os.path.getsize(out) > 0:
            with open(out, "rb") as f:
                data = f.read()
            os.remove(out)
            return data, ""
        lines = (r.stdout + r.stderr).strip().splitlines()
        last = lines[-1] if lines else ""
        time.sleep(0.4)
    return None, last
