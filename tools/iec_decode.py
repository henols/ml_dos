#!/usr/bin/env python3
"""KERNAL-027: structural IEC trace decoder and trace comparison.

Reads canonical JSON-lines events (tools/iec_trace.py) and classifies host bus traffic.

Classification uses event ORDER and edge structure only, never elapsed time:
  fast receive : write(edge) + exactly 5 reads + write(park), outside ATN, with no other host
                 access between. The 4 reads carry the byte (5.4 of docs/JIFFYDOS.md), the 5th is
                 the terminal sample (CLK H/DATA L = EOI, CLK L/DATA H = more).
  fast send    : a run of 6 (no EOI) or 7 (EOI marker) consecutive host writes with no read
                 between (edge, 4 slots, [EOI marker], re-park), outside ATN. The slots carry the
                 byte (docs/JIFFYDOS.md 6.3; mirrored in test/test_jiffy_send.py).
  standard byte: 9 CLK release edges (1 ready + 8 bits) of the host (send) or of the bus (receive).
  negotiation  : under ATN, between the 7th and 8th data bit of a command byte, a poll loop (5 or more
                 consecutive reads, no write between) is the host probe; DATA-in going low and back
                 high inside it is a hit (docs/JIFFYDOS.md 3.2); all high is a miss (stock drive).
                 No poll loop = host without the probe.
Timing is a separate, optional report (offsets from the sync edge) checked against tolerances.

Register conventions ($DD00): out bits 3 ATN, 4 CLK, 5 DATA (1 = asserted); in bits 6 CLK, 7 DATA
(1 = bus high); bits 0-1 VIC bank.

Usage:
  iec_decode.py decode trace.jsonl [-o decoded.json]
  iec_decode.py compare decoded-or-trace A B [--tol N] [--no-timing]
Exit codes: 0 ok / match, 1 findings / mismatch, 2 SKIPPED (input missing).
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from iec_trace import read_jsonl  # noqa: E402

ATN, CLK, DATA = 0x08, 0x10, 0x20
CLK_IN, DATA_IN = 0x40, 0x80
HOST = 0xDD00

# Nominal offsets in 6510 cycles from the sync edge write (docs/JIFFY_TIMING.md).
NOMINAL_RX = [16, 26, 36, 48, 59, 63]            # read0..read3, terminal, ACK write
NOMINAL_TX = {"noeoi": [11, 23, 35, 47, 61], "eoi": [11, 23, 35, 47, 60, 78]}
# Allowed deviation of one measured offset from nominal or from a reference trace. The trace
# stamps the instruction start, so a constant bias cancels in offsets from the edge; +-4 cycles
# covers one store/load instruction of jitter. Exceeding a budget is KERNAL-019's job, not this.
DEFAULT_TOL = 4
# stock isour reads the port at most 3 times in a row (loop-top lda;cmp, then the read of a clklo/datahi RMW)
PROBE_MIN_RUN = 5


def host_ops(events):
    return [e for e in events if e["side"] == "host" and e["addr"] == HOST]


def rx_byte(reads):
    v = 0
    for k, r in enumerate(reads[:4]):
        v |= (1 if r & CLK_IN else 0) << (2 * k)
        v |= (1 if r & DATA_IN else 0) << (2 * k + 1)
    return v


def tx_byte(slots):
    v = 0
    for s, (cb, db) in zip(slots, ((4, 5), (6, 7), (3, 1), (2, 0))):
        v |= ((s >> 4) & 1) << cb | ((s >> 5) & 1) << db
    return v


def decode(events):
    """-> {"groups": [...], "findings": [...]} for the host side of one trace."""
    ops = [e for e in host_ops(events) if e["val"] is not None]
    drive = [e for e in events if e["side"] == "drive" and e["op"] == "w" and e["val"] is not None]
    groups, findings = [], []
    i, n = 0, len(ops)
    atn = False
    negotiated = False        # a probe hit since the last TALK/LISTEN frame
    std_edges, std_bits, last_clk = 0, 0, None
    runs, cur = [], []        # read-only runs between the 7th and 8th data bit of an ATN byte
    byte_start = None

    def finding(kind, at, msg):
        findings.append({"kind": kind, "cyc": at, "msg": msg})

    while i < n:
        e = ops[i]
        v = e["val"]
        if e["op"] == "w":
            was = atn
            atn = bool(v & ATN)
            if atn != was:
                groups.append({"kind": "atn_assert" if atn else "atn_release", "cyc": e["cyc"]})
                std_edges = std_bits = 0
                last_clk = None
                i += 1
                continue
        if atn:
            # standard byte under ATN: host CLK release edges (first = ready, next 8 = bits)
            if e["op"] == "w":
                if cur:
                    runs.append(cur)
                    cur = []
                clk = bool(v & CLK)
                if last_clk and not clk:
                    std_edges += 1
                    if std_edges == 1:
                        byte_start = e["cyc"]
                    if std_edges == 8:
                        runs = []
                    if 2 <= std_edges <= 9:
                        std_bits |= (0 if v & DATA else 1) << (std_edges - 2)
                    if std_edges == 9:
                        cmd = std_bits & 0xFF
                        probed = (0x20 <= cmd <= 0x5F)
                        # the probe is a poll loop: 5 or more consecutive reads of the port with
                        # no write between; stock isour reads at most 3 times in a row
                        poll = max((r for r in runs if len(r) >= PROBE_MIN_RUN), key=len, default=None)
                        hit = bool(poll) and any(not (x & DATA_IN) for x in poll) and bool(poll[-1] & DATA_IN)
                        groups.append({"kind": "atn_byte", "cyc": byte_start, "val": cmd,
                                       "probe_hit": hit})
                        if poll and not probed:
                            finding("probe_on_other_command", e["cyc"],
                                    f"poll loop in command ${cmd:02X} (only TALK/LISTEN class is probed)")
                        if probed or poll:
                            negotiated = hit
                            groups.append({"kind": "negotiation", "cyc": e["cyc"], "cmd": cmd,
                                           "result": "jiffy" if hit else ("stock" if poll else "no_probe")})
                        std_edges = std_bits = 0
                        runs, cur = [], []
                last_clk = clk
            elif std_edges == 8:
                cur.append(v)
            i += 1
            continue

        # ---- outside ATN ----
        if e["op"] == "w":
            # fast send: a run of writes with no read between
            j = i
            while j < n and ops[j]["op"] == "w" and not (ops[j]["val"] & ATN):
                j += 1
            run = ops[i:j]
            run_start = i == 0 or ops[i - 1]["op"] == "r" or bool(ops[i - 1]["val"] & ATN)
            if run_start and len(run) in (6, 7):
                eoi = len(run) == 7
                slots = [r["val"] for r in run[1:5]]
                byte = tx_byte(slots)
                bank = {r["val"] & 3 for r in run}
                g = {"kind": "fast_tx", "cyc": run[0]["cyc"], "val": byte, "eoi": eoi,
                     "offsets": [r["cyc"] - run[0]["cyc"] for r in run[1:]]}
                if len(bank) != 1:
                    finding("bank_changed", run[0]["cyc"], "VIC bank bits differ inside a fast send")
                if not (run[-1]["val"] & DATA):
                    finding("send_not_parked", run[-1]["cyc"], "fast send ended without DATA parked")
                if eoi and (run[5]["val"] & (CLK | DATA)):
                    finding("bad_eoi_marker", run[5]["cyc"], "EOI marker must release CLK and DATA")
                if not negotiated:
                    finding("fast_without_negotiation", run[0]["cyc"], "fast send without probe hit")
                groups.append(g)
                i = j
                continue
            # fast receive (below): write(edge), 5 reads, write(park)
        if e["op"] == "w" and i + 6 < n:
            reads = ops[i + 1:i + 6]
            park = ops[i + 6]
            if (all(r["op"] == "r" for r in reads) and park["op"] == "w"
                    and not (e["val"] & (ATN | CLK | DATA)) and (park["val"] & DATA)
                    and not (park["val"] & (ATN | CLK))
                    and (i + 7 >= n or ops[i + 7]["op"] != "r")):
                # a stock bit loop reads CLK many times between writes; exactly 5 is the fast core
                rv = [r["val"] for r in reads]
                term = rv[4]
                tc, td = bool(term & CLK_IN), bool(term & DATA_IN)
                if tc and not td:
                    t = "eoi"
                elif td and not tc:
                    t = "more"
                else:
                    t = "bad"
                    finding("bad_terminal", reads[4]["cyc"],
                            f"terminal sample ${term:02X}: CLK/DATA must differ")
                bank = {r & 3 for r in rv} | {e["val"] & 3, park["val"] & 3}
                if len(bank) != 1:
                    finding("bank_changed", e["cyc"], "VIC bank bits differ inside a fast receive")
                if not negotiated:
                    finding("fast_without_negotiation", e["cyc"], "fast receive without probe hit")
                groups.append({"kind": "fast_rx", "cyc": e["cyc"], "val": rx_byte(rv[:4]),
                               "terminal": t,
                               "offsets": [r["cyc"] - e["cyc"] for r in reads] + [park["cyc"] - e["cyc"]]})
                i += 7
                continue
        # standard traffic outside ATN: count CLK edges only, one group per 9 release edges
        if e["op"] == "w":
            clk = bool(v & CLK)
            if last_clk and not clk:
                std_edges += 1
                if std_edges == 1:
                    byte_start = e["cyc"]
                if 2 <= std_edges <= 9:
                    std_bits |= (0 if v & DATA else 1) << (std_edges - 2)
                if std_edges == 9:
                    groups.append({"kind": "std_tx", "cyc": byte_start, "val": std_bits & 0xFF})
                    if negotiated:
                        finding("negotiated_but_standard", byte_start,
                                "standard-speed send after a probe hit")
                    std_edges = std_bits = 0
            last_clk = clk
        i += 1
    return {"groups": groups, "findings": findings, "drive_writes": len(drive)}


def strip_time(decoded):
    """Structural projection of a decode: kinds and payloads, no cycles."""
    keep = ("kind", "val", "eoi", "terminal", "cmd", "result", "probe_hit")
    return [{k: g[k] for k in keep if k in g} for g in decoded["groups"]]


def timing_report(decoded, tol=DEFAULT_TOL):
    """Per fast group: offsets from the edge vs the nominal table; list of out-of-tolerance ones."""
    bad = []
    for g in decoded["groups"]:
        if g["kind"] == "fast_rx":
            nom = NOMINAL_RX
        elif g["kind"] == "fast_tx":
            nom = NOMINAL_TX["eoi" if g["eoi"] else "noeoi"]
        else:
            continue
        for k, (m, nv) in enumerate(zip(g["offsets"], nom)):
            if abs(m - nv) > tol:
                bad.append({"cyc": g["cyc"], "kind": g["kind"], "index": k, "measured": m,
                            "nominal": nv, "tol": tol})
    return bad


def compare(a, b, tol=DEFAULT_TOL, timing=True):
    """Two decodes -> list of differences (empty = equivalent)."""
    diffs = []
    sa, sb = strip_time(a), strip_time(b)
    if len(sa) != len(sb):
        diffs.append({"what": "group count", "a": len(sa), "b": len(sb)})
    for k, (x, y) in enumerate(zip(sa, sb)):
        if x != y:
            diffs.append({"what": "group", "index": k, "a": x, "b": y})
    fa = sorted(f["kind"] for f in a["findings"])
    fb = sorted(f["kind"] for f in b["findings"])
    if fa != fb:
        diffs.append({"what": "findings", "a": fa, "b": fb})
    if timing:
        for k, (x, y) in enumerate(zip(a["groups"], b["groups"])):
            if "offsets" in x and "offsets" in y and len(x["offsets"]) == len(y["offsets"]):
                for j, (p, q) in enumerate(zip(x["offsets"], y["offsets"])):
                    if abs(p - q) > tol:
                        diffs.append({"what": "timing", "index": k, "offset": j, "a": p, "b": q,
                                      "tol": tol})
    return diffs


def load_decoded(path):
    if path.endswith(".json"):
        with open(path) as f:
            return json.load(f)
    return decode(read_jsonl(path))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("decode")
    d.add_argument("trace")
    d.add_argument("-o", default="-")
    d.add_argument("--tol", type=int, default=DEFAULT_TOL)
    c = sub.add_parser("compare")
    c.add_argument("a")
    c.add_argument("b")
    c.add_argument("--tol", type=int, default=DEFAULT_TOL)
    c.add_argument("--no-timing", action="store_true")
    args = ap.parse_args(argv)
    paths = [args.trace] if args.cmd == "decode" else [args.a, args.b]
    for p in paths:
        if not os.path.isfile(p):
            print(f"SKIPPED: {p} not found", file=sys.stderr)
            return 2
    if args.cmd == "decode":
        dec = decode(read_jsonl(args.trace))
        dec["timing_out_of_tolerance"] = timing_report(dec, args.tol)
        text = json.dumps(dec, indent=1, sort_keys=True) + "\n"
        (sys.stdout if args.o == "-" else open(args.o, "w")).write(text)
        return 1 if dec["findings"] else 0
    diffs = compare(load_decoded(args.a), load_decoded(args.b), args.tol, not args.no_timing)
    print(json.dumps(diffs, indent=1, sort_keys=True))
    return 1 if diffs else 0


if __name__ == "__main__":
    sys.exit(main())
