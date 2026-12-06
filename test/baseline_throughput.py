#!/usr/bin/env python3
"""LOAD/SAVE throughput baseline of the DolffyDOS Plain ROM against stock 901227-03.

Reuses the helpers of iec_test.py. For each video standard and drive the
DolffyDOS ROM and the stock KERNAL each do one 16 KiB LOAD and SAVE in VICE
(emulated time, CIA TOD). Every transfer is classified:

  JIFFY-FAST    the DolffyDOS JiffyDOS routines ran (VICE trace checkpoints on
                the detection and the fast send/receive routines hit)
  IEC-FALLBACK  none of them ran: standard IEC serial

The classification uses the checkpoint hits, not the speed. Addresses come from
an acme label dump of the DolffyDOS source (see tools/dolffydos-baseline.sh).

Usage: baseline_throughput.py --kernal ROM --symbols FILE --out DIR
"""

import argparse
import os
import re
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import iec_test  # noqa: E402

# Routines that only run on the JiffyDOS path: probe answered, fast send, fast receive.
FAST_LABELS = ("JD_HIT", "JS_TX", "JT_RX")


def read_symbols(path, labels):
    syms = {}
    for line in open(path):
        m = re.match(r"\s*(\w+)\s*=\s*\$([0-9a-fA-F]+)", line)
        if m and m.group(1) in labels:
            syms[m.group(1)] = int(m.group(2), 16)
    missing = [l for l in labels if l not in syms]
    if missing:
        sys.exit(f"labels not in {path}: {', '.join(missing)}")
    return syms


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--kernal", required=True, help="DolffyDOS Plain ROM")
    ap.add_argument("--symbols", required=True, help="acme label dump of that ROM")
    ap.add_argument("--stock", help="stock 901227-03 KERNAL (default: from the VICE data folder)")
    ap.add_argument("--out", required=True, help="output folder for throughput.csv and throughput.md")
    ap.add_argument("--videos", default="pal,ntsc")
    ap.add_argument("--drives", default=",".join(iec_test.DRIVES))
    ap.add_argument("--cycles", type=int, default=400_000_000)
    args = ap.parse_args()

    args.kernal = os.path.abspath(args.kernal)
    stock = iec_test.find_stock(args.stock)
    trace = read_symbols(args.symbols, FAST_LABELS)
    os.makedirs(args.out, exist_ok=True)
    work = tempfile.mkdtemp(prefix="baseline-")
    iec_test.make_disks(work)

    rows = []
    failed = False
    for video in args.videos.split(","):
        for drive in args.drives.split(","):
            res = {}
            for label, rom, tr in (("dolffy", args.kernal, trace), ("stock", stock, None)):
                r = iec_test.run_case(work, f"{video}-{drive}-{label}", rom, drive, args.cycles, video, tr)
                res[label] = r
                if not r["ok"]:
                    failed = True
                    print(f"{video} {drive} {label}: FAIL {r['error']}", file=sys.stderr)
            d, s = res["dolffy"], res["stock"]
            if not (d["ok"] and s["ok"]):
                rows.append((video, drive, "FAIL", None, None, None, None, None, None))
                continue
            hits = d["hits"]
            kind = "JIFFY-FAST" if hits["JS_TX"] and hits["JT_RX"] else "IEC-FALLBACK"
            if kind == "IEC-FALLBACK" and any(hits.values()):
                kind = "PARTIAL"
            rows.append((video, drive, kind, d["load"], d["save"], s["load"], s["save"],
                         hits, None))
            print(f"{video:5} {drive:7} {kind:12} dolffy {d['load']:5.1f}/{d['save']:5.1f}s "
                  f"stock {s['load']:5.1f}/{s['save']:5.1f}s hits {hits}")

    size = iec_test.DATA_SIZE
    with open(os.path.join(args.out, "throughput.csv"), "w") as f:
        f.write("video,drive,class,dolffy_load_s,dolffy_save_s,stock_load_s,stock_save_s,"
                "dolffy_load_Bps,dolffy_save_Bps,stock_load_Bps,stock_save_Bps,"
                "load_speedup,save_speedup,hits_JD_HIT,hits_JS_TX,hits_JT_RX\n")
        for v, dr, k, dl, ds, sl, ss, h, _ in rows:
            if dl is None:
                f.write(f"{v},{dr},FAIL\n")
                continue
            f.write(f"{v},{dr},{k},{dl},{ds},{sl},{ss},{size/dl:.0f},{size/ds:.0f},"
                    f"{size/sl:.0f},{size/ss:.0f},{sl/dl:.2f},{ss/ds:.2f},"
                    f"{h['JD_HIT']},{h['JS_TX']},{h['JT_RX']}\n")
    with open(os.path.join(args.out, "throughput.md"), "w") as f:
        f.write("| video | drive | class | LOAD s (Dolffy / stock) | SAVE s (Dolffy / stock) "
                "| LOAD B/s | SAVE B/s | LOAD speedup | SAVE speedup |\n|---|---|---|---|---|---|---|---|---|\n")
        for v, dr, k, dl, ds, sl, ss, h, _ in rows:
            if dl is None:
                f.write(f"| {v} | {dr} | FAIL | | | | | | |\n")
                continue
            f.write(f"| {v} | {dr} | {k} | {dl:.1f} / {sl:.1f} | {ds:.1f} / {ss:.1f} | "
                    f"{size/dl:.0f} | {size/ds:.0f} | {sl/dl:.1f}x | {ss/ds:.1f}x |\n")
    shutil.rmtree(work)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
