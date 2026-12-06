"""Harness configuration: environment, test/.env and tool/ROM discovery.

Provenance: adapted from wallneradam/dolffydos test/harness.py
(commit 66fa51d7f4fefc812c14625bd1e87ce5e8ae46ad, MIT, Copyright (c) 2026 Adam Wallner;
see test/LICENSE.dolffydos). Changes: split into a module, DolphinDOS/Jiffy drive-ROM
settings removed, default KERNAL is this project's build output kernal.bin,
VICE data directory discovery added.
"""
import os
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TEST_DIR = os.path.join(ROOT, "test")
KERNAL_SIZE = 8192

VICE_C64_DIRS = [
    "/opt/vice/share/vice/C64",
    "/usr/local/share/vice/C64",
    "/usr/share/vice/C64",
    "/usr/lib/vice/C64",
    "/opt/homebrew/share/vice/C64",
]
STOCK_KERNAL_NAME = "kernal-901227-03.bin"


def load_dotenv(path=None):
    """Load test/.env (KEY=VALUE per line) without overriding the environment."""
    path = path or os.path.join(TEST_DIR, ".env")
    if not os.path.exists(path):
        return
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


load_dotenv()


def _tool(env, name):
    return os.environ.get(env) or shutil.which(name) or shutil.which(name, path="/opt/vice/bin") or ""


X64SC = _tool("X64SC", "x64sc")
C1541 = _tool("C1541", "c1541")
VIDEO = os.environ.get("VIDEO", "pal")
TEST_TIMEOUT = float(os.environ.get("TEST_TIMEOUT", "60"))
DEFAULT_KERNAL = os.environ.get("KERNAL") or os.path.join(ROOT, "kernal.bin")


def vice_c64_dir():
    """Directory holding VICE's C64 ROMs, or "" when none is found."""
    cands = [os.environ.get("VICE_C64_DIR", "")]
    if X64SC:
        prefix = os.path.dirname(os.path.dirname(os.path.realpath(X64SC)))
        cands.append(os.path.join(prefix, "share", "vice", "C64"))
    cands += VICE_C64_DIRS
    for c in cands:
        if c and os.path.isfile(os.path.join(c, "basic-901226-01.bin")):
            return c
    return ""


def stock_kernal():
    """Path of the stock 901227-03 KERNAL shipped with VICE, or ""."""
    d = vice_c64_dir()
    p = os.path.join(d, STOCK_KERNAL_NAME) if d else ""
    return p if p and os.path.isfile(p) else ""


def check_kernal(path):
    """Return None when `path` is a usable KERNAL image, else a reason string."""
    if not os.path.isfile(path):
        return f"KERNAL image not found: {path}"
    if os.path.getsize(path) != KERNAL_SIZE:
        return f"KERNAL image is not {KERNAL_SIZE} bytes: {path}"
    return None
