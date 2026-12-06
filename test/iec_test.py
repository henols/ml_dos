#!/usr/bin/env python3
"""IEC LOAD/SAVE test in headless VICE.

For each drive (CMD FD-2000, CMD FD-4000, 1541) the test boots x64sc with the
KERNAL under test and with the stock 901227-03 KERNAL. A BASIC program on the
disk LOADs a 16 KB file, SAVEs it back under a new name and writes the LOAD and
SAVE times (CIA 1 time-of-day clock, which keeps running while the transfer
blocks interrupts) to a result file. The saved file is then read back with
c1541 and compared byte for byte with the original, which checks the data on
both the LOAD and the SAVE path.

The FD-2000 and FD-4000 ROMs speak the JiffyDOS protocol; the 1541 does not,
so it checks the fallback to standard IEC. --expect-fast makes the test fail
unless the KERNAL under test is faster than stock on the given drives.

Needs x64sc, c1541 and petcat (VICE) with the CMD FD drive ROMs installed.
"""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile

DRIVES = {
    # name: (VICE drive type, disk image format)
    "fd2000": (2000, "d81"),
    "fd4000": (4000, "d81"),
    "1541": (1541, "d64"),
}

STOCK_PATHS = [
    "/opt/vice/share/vice/C64/kernal-901227-03.bin",
    "/usr/local/share/vice/C64/kernal-901227-03.bin",
    "/usr/share/vice/C64/kernal-901227-03.bin",
    "/usr/lib/vice/C64/kernal-901227-03.bin",
]

DATA_SIZE = 16384
DATA_ADDR = 0x4000

# A LOAD inside a program restarts it from line 10 with variables kept, so a
# guards the LOAD. The time-of-day clock is reset to 00:00:00.0 before each
# transfer; the SAVE goes through the KERNAL SAVE vector ($FFD8).
BASIC = """\
10 if a=0 then a=1:gosub 100:load"data",8,1
30 gosub 200:l=t:gosub 100
40 sys57812"copy",8,1:poke193,0:poke194,64:poke780,193:poke781,0:poke782,128:sys65496
50 gosub 200:s=t
60 open2,8,2,"result,s,w":print#2,"ok";l;s:close2
70 print "done":end
100 poke56335,peek(56335)and127:poke56331,0:poke56330,0:poke56329,0:poke56328,0:return
200 h=peek(56331):m=peek(56330):s=peek(56329):t=peek(56328)
210 s=int(s/16)*10+(s and15):m=int(m/16)*10+(m and15):t=m*600+s*10+t:return
"""


def run(cmd, **kw):
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          text=True, **kw)


def find_stock(explicit):
    for path in [explicit] if explicit else STOCK_PATHS:
        if path and os.path.isfile(path):
            return path
    sys.exit("stock KERNAL kernal-901227-03.bin not found; pass --stock")


def make_disks(work):
    data = bytes(((i * 7) ^ (i >> 8)) & 0xFF for i in range(DATA_SIZE))
    with open(os.path.join(work, "data.prg"), "wb") as f:
        f.write(bytes([DATA_ADDR & 0xFF, DATA_ADDR >> 8]) + data)
    with open(os.path.join(work, "t.bas"), "w") as f:
        f.write(BASIC)
    r = run(["petcat", "-w2", "-o", "t.prg", "--", "t.bas"], cwd=work)
    if r.returncode:
        sys.exit("petcat failed:\n" + r.stdout)
    for fmt in ("d81", "d64"):
        r = run(["c1541", "-format", "iectest,01", fmt, f"base.{fmt}",
                 "-write", "t.prg", "t", "-write", "data.prg", "data"], cwd=work)
        if r.returncode or not os.path.getsize(os.path.join(work, f"base.{fmt}")):
            sys.exit(f"c1541 could not make base.{fmt}:\n" + r.stdout)


def run_case(work, name, kernal, drive, cycles, video=None, trace=None):
    """Run one LOAD+SAVE case. video: "pal" or "ntsc" (default: VICE's). trace:
    {label: address} of KERNAL routines to count with VICE trace checkpoints;
    the counts are returned in res["hits"]."""
    dtype, fmt = DRIVES[drive]
    img = os.path.join(work, f"{name}.{fmt}")
    shutil.copy(os.path.join(work, f"base.{fmt}"), img)
    # The delay loop lets the drive finish its own reset: a KERNAL that boots
    # faster than stock can otherwise reach the bus before a CMD FD is ready.
    keys = 'for i=1 to 5000:next\\nload"t",8\\nrun\\n'
    cmd = ["x64sc", "-default", "-sounddev", "dummy", "-warp"]
    if video:
        cmd.append("-" + video)
    if trace:
        mon = os.path.join(work, f"{name}.mon")
        with open(mon, "w") as f:
            f.write("".join(f"trace exec {addr:04x}\n" for addr in trace.values()) + "x\n")
        cmd += ["-moncommands", mon]
    cmd += ["-kernal", kernal, "-drive8type", str(dtype), "-drive8truedrive",
            "-8", img, "-limitcycles", str(cycles), "-keybuf", keys,
            "-exitscreenshot", os.path.join(work, f"{name}.png")]
    log = run(cmd, cwd=work, timeout=600).stdout
    with open(os.path.join(work, f"{name}.log"), "w") as f:
        f.write(log)

    res = {"name": name, "ok": False, "load": None, "save": None, "error": "", "hits": {}}
    for label, addr in (trace or {}).items():
        res["hits"][label] = log.count(f"(Trace  exec {addr:04x})")
    out = os.path.join(work, f"{name}.result")
    copy = os.path.join(work, f"{name}.copy")
    for fname, dest in (("result,s", out), ("copy", copy)):
        run(["c1541", "-attach", img, "-read", fname, dest], cwd=work)
    if not os.path.isfile(out):
        res["error"] = f"no result file (see {name}.png and {name}.log)"
        return res
    fields = open(out, "rb").read().decode("ascii", "replace").split()
    if len(fields) != 3 or fields[0].lower() != "ok":
        res["error"] = f"bad result file: {fields!r}"
        return res
    res["load"], res["save"] = int(fields[1]) / 10, int(fields[2]) / 10
    if not os.path.isfile(copy):
        res["error"] = "saved file missing"
    elif open(copy, "rb").read() != open(os.path.join(work, "data.prg"), "rb").read():
        res["error"] = "saved file differs from the original"
    else:
        res["ok"] = True
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--kernal", default="kernal.bin", help="KERNAL image to test (default: kernal.bin)")
    ap.add_argument("--stock", help="stock 901227-03 KERNAL (default: from the VICE data folder)")
    ap.add_argument("--drives", default=",".join(DRIVES), help="comma-separated: " + ", ".join(DRIVES))
    ap.add_argument("--expect-fast", default="", help="drives where the KERNAL must beat stock on LOAD and SAVE")
    ap.add_argument("--min-speedup", type=float, default=1.5, help="required stock/test time ratio (default 1.5)")
    ap.add_argument("--cycles", type=int, default=400_000_000, help="emulation cycle limit per run")
    ap.add_argument("--keep", help="keep work files in this folder")
    args = ap.parse_args()

    kernal = os.path.abspath(args.kernal)
    if os.path.getsize(kernal) != 8192:
        sys.exit(f"{args.kernal} is not 8192 bytes")
    stock = find_stock(args.stock)
    drives = [d for d in args.drives.split(",") if d]
    fast = [d for d in args.expect_fast.split(",") if d]
    for d in drives + fast:
        if d not in DRIVES:
            sys.exit(f"unknown drive {d!r}; use {', '.join(DRIVES)}")
    for tool in ("x64sc", "c1541", "petcat"):
        if not shutil.which(tool):
            sys.exit(f"{tool} not found (VICE)")

    work = os.path.abspath(args.keep) if args.keep else tempfile.mkdtemp(prefix="iec-test-")
    os.makedirs(work, exist_ok=True)
    make_disks(work)

    failed = False
    print(f"{'drive':8} {'kernal':7} {'load s':>7} {'save s':>7}  result")
    for drive in drives:
        rows = {}
        for label, rom in (("test", kernal), ("stock", stock)):
            r = run_case(work, f"{drive}-{label}", rom, drive, args.cycles)
            rows[label] = r
            load = f"{r['load']:7.1f}" if r["load"] is not None else "      -"
            save = f"{r['save']:7.1f}" if r["save"] is not None else "      -"
            print(f"{drive:8} {label:7} {load} {save}  {'ok' if r['ok'] else 'FAIL: ' + r['error']}")
            failed |= not r["ok"]
        t, s = rows["test"], rows["stock"]
        if drive in fast and t["ok"] and s["ok"]:
            for what in ("load", "save"):
                ratio = s[what] / t[what] if t[what] else float("inf")
                verdict = "ok" if ratio >= args.min_speedup else "FAIL: not fast"
                print(f"{drive:8} {what} speedup {ratio:.1f}x (need {args.min_speedup}x)  {verdict}")
                failed |= ratio < args.min_speedup

    if args.keep or failed:
        print(f"work files: {work}")
    else:
        shutil.rmtree(work)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
