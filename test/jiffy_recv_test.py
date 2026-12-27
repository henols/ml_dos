#!/usr/bin/env python3
"""VICE test of the JIFFY KERNAL receive path (KERNAL-020), built on test/iec_test.py.

Cases (each reports PASS, FAIL, SKIPPED or BLOCKED; a case that cannot run is never a PASS):
  stock-1541   JIFFY kernal + stock 1541 ROM: JFLAG stays clear, ACPTR must take the stock path;
               LOAD/SAVE data must match byte for byte (standard IEC still operational).
  jiffy-drive  JIFFY kernal + licensed JiffyDOS 1541 ROM (JIFFY_DRIVE_ROM): mixed-device run,
               LOAD/SAVE data must match. SKIPPED without the ROM.
The 256-value decode, EOI, timeout and VIC-bank checks run in test/test_jiffy_recv.py (host model).
Fast-path decode on a real drive needs JiffyDOS detection wired into TALK (KERNAL-016 follow-up).
The ROM is read from the environment and is never copied or uploaded.
Run: python3 test/jiffy_recv_test.py [--kernal build/jiffy/kernal.bin]
"""
import argparse
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import iec_test  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kernal", default="build/jiffy/kernal.bin")
    ap.add_argument("--cycles", type=int, default=400_000_000)
    args = ap.parse_args()
    results = []

    kernal = os.path.abspath(args.kernal)
    missing = [t for t in ("x64sc", "c1541", "petcat") if not shutil.which(t)]
    if missing or not os.path.isfile(kernal):
        why = f"{', '.join(missing)} not found" if missing else f"{args.kernal} missing (make jiffy-config)"
        for name in ("stock-1541", "jiffy-drive"):
            results.append((name, "BLOCKED", why))
    else:
        work = tempfile.mkdtemp(prefix="jiffy-recv-")
        iec_test.make_disks(work)
        r = iec_test.run_case(work, "stock-1541", kernal, "1541", args.cycles)
        results.append(("stock-1541", "PASS" if r["ok"] else "FAIL", r["error"]))
        rom = os.environ.get("JIFFY_DRIVE_ROM")
        if not rom or not os.path.isfile(rom):
            results.append(("jiffy-drive", "SKIPPED", "JIFFY_DRIVE_ROM not set"))
        else:
            r = iec_test.run_case(work, "jiffy-drive", kernal, "1541", args.cycles, drive_rom=rom)
            results.append(("jiffy-drive", "PASS" if r["ok"] else "FAIL", r["error"]))
        shutil.rmtree(work, ignore_errors=True)

    for name, status, detail in results:
        print(f"{status:8} {name} {detail}".rstrip())
    sys.exit(1 if any(s in ("FAIL", "BLOCKED") for _, s, _ in results) else 0)


if __name__ == "__main__":
    main()
