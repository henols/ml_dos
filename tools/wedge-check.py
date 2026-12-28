#!/usr/bin/env python3
"""Check the stock addresses that kernal/extensions/wedge.s hard-codes (KERNAL-034).

Usage: wedge-check.py <rom.lbl>. A change of the BASIC or KERNAL layout then breaks the build
instead of silently retargeting the wedge.
"""
import re
import sys

EXPECT = {"nmain": 0xA483, "error": 0xA437, "linprt": 0xBDCD, "inlin": 0xA560}
labels = {}
for line in open(sys.argv[1]):
    m = re.match(r"al ([0-9A-Fa-f]+) \.(\S+)$", line.strip())
    if m:
        labels[m.group(2)] = int(m.group(1), 16)
bad = [f"{k}: {labels.get(k)} != ${v:04X}" for k, v in EXPECT.items() if labels.get(k) != v]
src = open(__file__.rsplit("/", 1)[0] + "/../kernal/extensions/wedge.s").read()
# wedge_ret = address of the byte before the instruction after "jsr inlin" in nmain
if "wedge_ret    = $A485" not in src or labels["nmain"] + 2 != 0xA485:
    bad.append("wedge_ret does not match nmain+2")
if bad:
    sys.exit("wedge-check FAILED: " + "; ".join(bad))
print("wedge-check OK")
