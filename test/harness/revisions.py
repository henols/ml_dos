"""Identify what a test run used: KERNAL image(s), emulator, drive firmware, repository.

The proprietary JiffyDOS drive ROM is only ever hashed, never copied. `public()` strips
its hash so a report that goes into CI artifacts cannot identify the ROM (tools/ci-guard.sh
denies that hash); the full record stays in local output only.

Provenance: new code for this project.
"""
import hashlib
import os
import subprocess

from . import config

STOCK_DOS = {
    "1541": ["dos1541-325302-01+901229-05.bin"],
    "1541-II": ["dos1541ii-251968-03.bin"],
}


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _run(cmd):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return "unknown"
    lines = (r.stdout + r.stderr).strip().splitlines()
    return lines[0].strip() if lines else "unknown"


def git_describe():
    return _run(["git", "-C", config.ROOT, "describe", "--always", "--dirty", "--tags"])


def file_id(path):
    return {"path": os.path.relpath(path, config.ROOT) if path.startswith(config.ROOT) else path,
            "size": os.path.getsize(path), "sha256": sha256(path)}


def find_stock_drive_rom(kind="1541"):
    d = config.vice_c64_dir()
    if not d:
        return None
    for name in STOCK_DOS[kind]:
        p = os.path.join(os.path.dirname(d), "DRIVES", name)
        if os.path.isfile(p):
            return p
    return None


def drive_firmware(jiffy_rom=None):
    """Drive firmware revisions: the stock ROMs VICE ships plus the JiffyDOS ROM, if given."""
    out = {}
    for kind in STOCK_DOS:
        p = find_stock_drive_rom(kind)
        out["stock-" + kind] = file_id(p) if p else None
    if jiffy_rom and os.path.isfile(jiffy_rom):
        out["jiffydos-1541"] = {"present": True, "size": os.path.getsize(jiffy_rom),
                                "sha256": sha256(jiffy_rom)}
    else:
        out["jiffydos-1541"] = {"present": False}
    return out


def collect(kernals, jiffy_rom=None):
    """`kernals`: {label: path}. Returns the revisions record for a report."""
    stock = os.path.join(config.vice_c64_dir() or "", config.STOCK_KERNAL_NAME)
    return {
        "kernal": {k: file_id(p) for k, p in kernals.items() if os.path.isfile(p)},
        "stock_kernal_901227_03": file_id(stock) if os.path.isfile(stock) else None,
        "emulator": _run([config.X64SC, "--version"]) if config.X64SC else "not found",
        "c1541": os.path.realpath(config.C1541) if config.C1541 else "not found",
        "drive_firmware": drive_firmware(jiffy_rom),
        "repository": git_describe(),
    }


def public(rev):
    """Copy of `rev` safe for CI artifacts: no hash of the licensed JiffyDOS ROM."""
    out = dict(rev)
    fw = dict(out.get("drive_firmware", {}))
    jd = dict(fw.get("jiffydos-1541") or {})
    jd.pop("sha256", None)
    fw["jiffydos-1541"] = jd
    out["drive_firmware"] = fw
    return out
