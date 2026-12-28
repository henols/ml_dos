#!/usr/bin/env python3
"""KERNAL-027: IEC bus trace capture and canonical event format (optional, off by default).

Parses the VICE 3.10 monitor log produced by trace checkpoints on the host CIA2 port A ($DD00)
and, optionally, the drive VIA port B ($1800), into canonical JSON-lines events:

    {"cyc": 2060417, "side": "host", "op": "r", "addr": 56576, "val": 151, "pc": 61070}

side  host | drive      op  r | w      cyc  CPU cycle stamp of the traced CPU (PAL/NTSC independent)
val   the byte read or written; null when the log does not show it (a read without value dump).

How values are obtained (see docs/PROTOCOL_TRACE.md "VICE capabilities"):
  * stores: the register named by the store instruction (STA/STX/STY) before the instruction;
  * loads: the byte shown by a checkpoint command "m ADDR ADDR" that capture mode adds to the
    load trace point. The trace log itself does not show the loaded value.

Usage:
  iec_trace.py capture --kernal K.bin [--drive-rom R] [--disk D.d64] [--keys 'load"x",8\\n']
                       [--cycles N] [--drive] -o trace.jsonl
  iec_trace.py parse vice.log [-o trace.jsonl]
Capture needs x64sc; without it the tool exits 2 (SKIPPED), never 0.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HOST_ADDR = 0xDD00
DRIVE_ADDR = 0x1800

_HDR = re.compile(r"^#\d+ \(Trace\s+(load|store)\s+([0-9a-fA-F]+)\)")
_INS = re.compile(r"^\.([C8]):([0-9a-fA-F]{4})\s+((?:[0-9A-F]{2} ?)+?)\s+(\w{3})\s.*?-\s+"
                  r"A:([0-9a-fA-F]{2}) X:([0-9a-fA-F]{2}) Y:([0-9a-fA-F]{2}) .*?\s(\d+)\s*$")
_DUMP = re.compile(r"^>([C8]):([0-9a-fA-F]{4})\s+([0-9a-fA-F]{2})\b")
_STORE_REG = {"STA": 4, "STX": 5, "STY": 6}


def parse_log(lines):
    """VICE monitor log lines -> list of canonical events (log order)."""
    events = []
    hdr = None
    last = None
    for ln in lines:
        ln = ln.rstrip("\n")
        m = _HDR.match(ln)
        if m:
            hdr = (m.group(1), int(m.group(2), 16))
            continue
        m = _INS.match(ln)
        if m and hdr:
            space, pc, _b, mnem, a, x, y, cyc = m.groups()
            op, addr = ("r", hdr[1]) if hdr[0] == "load" else ("w", hdr[1])
            val = None
            if op == "w":
                reg = {"STA": a, "STX": x, "STY": y}.get(mnem)
                val = int(reg, 16) if reg else None
            last = {"cyc": int(cyc), "side": "host" if space == "C" else "drive", "op": op,
                    "addr": addr, "val": val, "pc": int(pc, 16)}
            events.append(last)
            hdr = None
            continue
        m = _DUMP.match(ln)
        if m and last and last["op"] == "r" and last["val"] is None and \
                int(m.group(2), 16) == last["addr"]:
            last["val"] = int(m.group(3), 16)
    return events


def write_jsonl(events, path):
    out = sys.stdout if path in (None, "-") else open(path, "w")
    for e in events:
        out.write(json.dumps(e, sort_keys=True) + "\n")
    if out is not sys.stdout:
        out.close()


def read_jsonl(path):
    with open(path) as f:
        return [json.loads(ln) for ln in f if ln.strip()]


HOST_MON = 'trace store dd00\ntrace load dd00\ncommand 2 "m dd00 dd00"\nx\n'
# Combining drive and host checkpoints in one run stops the host trace, and a dump command on a
# drive load point re-triggers itself forever. So the drive side is a second, store-only run.
DRIVE_MON = "device 8:\ntrace store 1800\ndevice c:\nx\n"


def run_vice(x64sc, args, mon_text):
    with tempfile.TemporaryDirectory() as d:
        mon = os.path.join(d, "trace.mon")
        open(mon, "w").write(mon_text)
        cmd = [x64sc, "-console", "-default", "-sounddev", "dummy", "-warp", "-pal",
               "-kernal", args.kernal, "-moncommands", mon, "-limitcycles", str(args.cycles)]
        if args.disk:
            cmd += ["-drive8type", "1541", "-drive8truedrive", "-8", args.disk]
        if args.drive_rom:
            cmd += ["-dos1541", args.drive_rom]
        if args.keys:
            cmd += ["-keybuf", args.keys.encode().decode("unicode_escape")]
        # with -console the monitor log (trace hits and dumps) goes to stdout
        out = os.path.join(d, "vice.out")
        with open(out, "wb") as f:
            subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, timeout=args.timeout)
        with open(out, encoding="latin-1") as f:
            return parse_log(f)


def capture(args):
    x64sc = shutil.which("x64sc") or ("/opt/vice/bin/x64sc" if os.path.exists("/opt/vice/bin/x64sc") else None)
    if not x64sc or not os.path.isfile(args.kernal):
        print("SKIPPED: x64sc or the KERNAL image is missing", file=sys.stderr)
        return 2
    events = run_vice(x64sc, args, HOST_MON)
    if args.drive:
        # the two runs are separate emulations of the same deterministic start, so the CPU
        # cycle stamps line up closely but not exactly; cross-CPU order is approximate
        events = sorted(events + run_vice(x64sc, args, DRIVE_MON), key=lambda e: e["cyc"])
    write_jsonl(events, args.o)
    print(f"{len(events)} events", file=sys.stderr)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("capture")
    c.add_argument("--kernal", required=True)
    c.add_argument("--drive-rom")
    c.add_argument("--disk")
    c.add_argument("--keys")
    c.add_argument("--cycles", type=int, default=6_000_000)
    c.add_argument("--timeout", type=int, default=300)
    c.add_argument("--drive", action="store_true", help="also record drive $1800 stores")
    c.add_argument("-o", default="-")
    p = sub.add_parser("parse")
    p.add_argument("log")
    p.add_argument("-o", default="-")
    args = ap.parse_args(argv)
    if args.cmd == "capture":
        return capture(args)
    with open(args.log, errors="replace") as f:
        write_jsonl(parse_log(f), args.o)
    return 0


if __name__ == "__main__":
    sys.exit(main())
