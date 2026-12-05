#!/usr/bin/env python3
"""LOAD/SAVE regression for a KERNAL ROM in x64sc with a true 1541.

Provenance: adapted from wallneradam/dolffydos test/regress.py (commit
66fa51d7f4fefc812c14625bd1e87ce5e8ae46ad, MIT, Copyright (c) 2026 Adam Wallner; see
test/LICENSE.dolffydos). DolphinDOS, JiffyDOS-drive and Ultimate modes were removed;
only the stock serial path is covered. Results use PASS/FAIL/SKIPPED/BLOCKED/NOT APPLICABLE.

Exit status: 0 all pass, 1 any FAIL, 2 BLOCKED (missing tool or ROM) and no FAIL.
"""
import argparse
import os
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from harness import config, disk, ram, results  # noqa: E402
from harness.results import Blocked, Status  # noqa: E402
from harness.vice import Vice  # noqa: E402

LOAD_ADDR = 0x4001
N = 2000


def _need(kernal):
    if not (config.X64SC and os.access(config.X64SC, os.X_OK)):
        raise Blocked("x64sc not found (set X64SC)")
    if not (config.C1541 and os.access(config.C1541, os.X_OK)):
        raise Blocked("c1541 not found (set C1541)")
    why = config.check_kernal(kernal)
    if why:
        raise Blocked(why)


def test_load(kernal, work, run_s):
    _need(kernal)
    prg = disk.ramp_prg(LOAD_ADDR, N)
    img = os.path.join(work, "load.d64")
    disk.make_disk(img, prg, "t")
    with Vice(disk=img, kernal=kernal) as v:
        ram.inject_ram(v, LOAD_ADDR, bytes([0xEE]) * N)
        v.type_line('LOAD"T",8,1')
        v.free_run(run_s)
        ok, bad, first = ram.compare_ram(v, LOAD_ADDR, prg[2:])
    if not ok:
        return Status.FAIL, f"{bad} bytes differ, first at ${first:04x}"
    return Status.PASS, f"{N} bytes loaded byte-exact"


def test_save(kernal, work, run_s):
    _need(kernal)
    payload = disk.ramp_prg(0x0801, N)[2:]
    img = os.path.join(work, "save.d64")
    disk.make_disk(img, b"", "t")
    v = Vice(disk=img, kernal=kernal)
    try:
        ram.inject_ram(v, 0x0801, payload)
        v.memset(0x2B, bytes([0x01, 0x08]))
        end = 0x0801 + N
        v.memset(0x2D, bytes([end & 0xFF, end >> 8]))
        v.type_line('SAVE"T",8')
        v.free_run(run_s)
        v.quit_flush()
    finally:
        v.close()
    data, why = disk.read_disk_file(img, "t")
    if data is None:
        return Status.FAIL, "SAVE produced no file: " + why
    if data[2:] != payload:
        return Status.FAIL, f"saved {len(data) - 2} bytes, content differs"
    return Status.PASS, f"{N} bytes saved byte-exact"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--kernal", default=config.DEFAULT_KERNAL, help="KERNAL image to test")
    ap.add_argument("--stock", action="store_true", help="test VICE's stock 901227-03 instead")
    ap.add_argument("--timeout", type=float, default=config.TEST_TIMEOUT, help="seconds per test")
    ap.add_argument("--run", type=float, default=6.0, help="seconds of free-run per transfer")
    ap.add_argument("--json", help="write structured results to this file")
    ap.add_argument("--keep", action="store_true", help="keep work files")
    a = ap.parse_args(argv)

    kernal = a.kernal
    if a.stock:
        kernal = config.stock_kernal()
        if not kernal:
            print("BLOCKED        stock KERNAL not found (set VICE_C64_DIR)")
            return 2
    work = tempfile.mkdtemp(prefix="kernal-regress-")
    res = []
    try:
        for name, fn in (("stock-serial LOAD", test_load), ("stock-serial SAVE", test_save)):
            res.append(results.run_test(name, lambda fn=fn: fn(kernal, work, a.run), a.timeout))
    finally:
        if a.keep:
            print("work files:", work)
        else:
            shutil.rmtree(work, ignore_errors=True)
    print("KERNAL:", kernal)
    return results.report(res, a.json)


if __name__ == "__main__":
    sys.exit(main())
