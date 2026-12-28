#!/usr/bin/env python3
"""Drive-level LOAD/VERIFY test for the accelerated LOAD (KERNAL-022).

Runs the KERNAL under test with a licensed JiffyDOS 1541 ROM (JIFFY_DRIVE_ROM) and the
stock 901227-03 KERNAL with the same drive ROM as the reference. Each case is typed as a BASIC
command; the memory it loads, the KERNAL status ($90), the end pointer ($AE/$AF) and the
BASIC pointers ($2D/$2E) are compared with the reference. The file cases are also checked
against the expected bytes.

Cases: absolute address (,8,1), relocated (,8), directory ($), page-crossing file, header
only (empty), one-byte file (malformed header), missing file, VERIFY match and VERIFY
mismatch.

Without JIFFY_DRIVE_ROM the test reports SKIPPED, never PASS.
Exit status: 0 all pass, 1 any FAIL, 2 SKIPPED or BLOCKED and no FAIL.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from harness import config, disk, ram  # noqa: E402
from harness.vice import Vice  # noqa: E402

WIN_LO, WIN_HI = 0x0800, 0x1000      # relocated and directory loads land here
WIN2_LO, WIN2_HI = 0x4000, 0x5800    # absolute loads land here
MARK = 0xEE
# Compared fields that are not defined behaviour for a case. The end pointer after a missing
# file is whatever the failed header read left in EAL/EAH. A one-byte file has no usable load
# address: the stock KERNAL loads to $0001 (the CPU port) from timeout garbage, so only the
# absence of a hang (the snapshot is taken at READY) is required.
IGNORE = {
    "missing": ("end",),
    "short-header": ("st", "end", "basic", "low", "high"),
}


def make_image(path):
    files = {
        "t": disk.ramp_prg(0x4001, 2000),
        "pg": disk.ramp_prg(0x50F0, 700),          # crosses three page boundaries
        "empty": b"\x01\x40",                      # load address only
        "short": b"\x01",                          # truncated header
        # Starts with a null BASIC link so BASIC's relink after LOAD ends at once.
        "rel": b"\x01\x08\x00\x00" + disk.ramp_prg(0x0801, 1500)[2:],
    }
    disk.make_disk(path, b"", "ldtest")
    for name, data in files.items():
        tmp = os.path.join(os.path.dirname(path), name + ".prg")
        with open(tmp, "wb") as f:
            f.write(data)
        subprocess.run([config.C1541, "-attach", path, "-write", tmp, name],
                       capture_output=True, timeout=30, check=True)
    return files


def snapshot(v):
    return {
        "st": v.g(0x90),
        "end": bytes(v.memget(0xAE, 0xAF)),
        "basic": bytes(v.memget(0x2D, 0x2E)),
        "low": ram.read_ram(v, WIN_LO, WIN_HI - WIN_LO),
        "high": ram.read_ram(v, WIN2_LO, WIN2_HI - WIN2_LO),
    }


def run_cases(kernal, img, drive_rom, run_s, cases):
    """One fresh VICE per case: a loaded non-BASIC file leaves BASIC in a state that
    can stall later keyboard input, which would hide the result under test."""
    extra = ["-dos1541", drive_rom] if drive_rom else None
    out = {}
    for name, cmd, _ in cases:
        with Vice(kernal=kernal, disk=img, extra_args=extra) as v:
            v.erase(WIN_LO + 4, WIN_HI, MARK)   # keep the BASIC link chain at $0800 intact
            v.erase(WIN2_LO, WIN2_HI, MARK)
            v.memset(0x90, b"\x00")
            for i, line in enumerate([cmd] if isinstance(cmd, str) else cmd):
                if i:
                    v.wait_ready()
                v.type_line(line)
                v.free_run(run_s)
            v.resume()
            out[name] = snapshot(v)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--kernal", default=config.DEFAULT_KERNAL)
    ap.add_argument("--run", type=float, default=8.0, help="seconds of free-run per case")
    ap.add_argument("--keep", action="store_true")
    a = ap.parse_args(argv)

    rom = os.environ.get("JIFFY_DRIVE_ROM")
    if not rom or not os.path.isfile(rom):
        print("SKIPPED        JIFFY_DRIVE_ROM not set: drive-level LOAD/VERIFY not run")
        return 2
    stock = config.stock_kernal()
    if not (config.X64SC and config.C1541 and stock):
        print("BLOCKED        x64sc, c1541 or the stock KERNAL not found")
        return 2
    why = config.check_kernal(a.kernal)
    if why:
        print("BLOCKED       ", why)
        return 2

    work = tempfile.mkdtemp(prefix="load-drive-")
    try:
        img = os.path.join(work, "ld.d64")
        files = make_image(img)
        # VERIFY cases are typed after a LOAD of the same file in the same session.
        cases = [
            ("absolute", 'LOAD"T",8,1', None),
            ("relocated", 'LOAD"REL",8', None),
            ("directory", 'LOAD"$",8', None),
            ("page-crossing", 'LOAD"PG",8,1', None),
            ("empty", 'LOAD"EMPTY",8,1', None),
            ("short-header", 'LOAD"SHORT",8,1', None),
            ("missing", 'LOAD"NOFILE",8,1', None),
            # A LOAD in direct mode ends the line, so each statement is its own line.
            ("verify-match", ['LOAD"T",8,1', 'VERIFY"T",8,1'], None),
            ("verify-mismatch", ['LOAD"T",8,1', 'POKE16400,(PEEK(16400)+1)AND255',
                                 'VERIFY"T",8,1'], None),
        ]
        # The reference is the stock KERNAL with the same JiffyDOS drive, so only the
        # KERNAL's LOAD differs (the drive's own DOS answers differ from a stock 1541).
        ref = run_cases(stock, img, rom, a.run, cases)
        plain = run_cases(stock, img, None, a.run, cases)
        got = run_cases(os.path.abspath(a.kernal), img, rom, a.run, cases)
    finally:
        if a.keep:
            print("work files:", work)
        else:
            shutil.rmtree(work, ignore_errors=True)

    expect = {
        "absolute": ("high", 0x4000, files["t"][2:]),
        "relocated": ("low", 0x0800, files["rel"][2:]),
        "page-crossing": ("high", 0x50F0 - WIN2_LO, files["pg"][2:]),
        "verify-match": ("high", 0x4001 - WIN2_LO + 0, files["t"][2:]),
    }
    expect["absolute"] = ("high", 0x4001 - WIN2_LO, files["t"][2:])
    expect["relocated"] = ("low", 0x0801 - WIN_LO, files["rel"][2:])
    expect["page-crossing"] = ("high", 0x50F0 - WIN2_LO, files["pg"][2:])

    failed = False
    for name, _, _ in cases:
        r, g = ref[name], got[name]
        problems = [k for k in r if r[k] != g[k] and k not in IGNORE.get(name, ())]
        if name in expect:
            win, off, data = expect[name]
            if g[win][off:off + len(data)] != data:
                problems.append("content != expected file")
        if name == "verify-match" and g["st"] & 0x10:
            problems.append("VERIFY reported a mismatch on identical data")
        if name == "verify-mismatch" and not (g["st"] & 0x10):
            problems.append("VERIFY did not flag the modified byte")
        diff = [k for k in r if r[k] != plain[name][k]]
        note = f" (differs from stock 1541: {', '.join(diff)})" if diff else ""
        status = "FAIL" if problems else "PASS"
        failed |= bool(problems)
        print(f"{status:<14} {name} - st=${g['st']:02x} ref st=${r['st']:02x}"
              + (" : " + ", ".join(problems) if problems else "") + note)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
