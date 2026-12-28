#!/usr/bin/env python3
"""KERNAL-016: assemble the ca65 JiffyDOS port and compare it with the upstream ACME build.

1. Builds the pinned upstream DolffyDOS plain ROM (acme, references/dolffydos @66fa51d) unless
   --ref-rom is given.
2. Generates stock_syms.inc from the stock build (tools/gen-stock-syms.py).
3. Assembles every kernal/jiffy/*.s except NOT_PORTED (new code with no upstream) with ca65 and links the segments at their upstream
   DolffyDOS addresses (generated ld65 config, 8 KiB image based at $E000).
4. Compares each ported segment byte for byte with the same address range of the upstream ROM.
   Differences are only accepted where tools/jiffy-diffs.txt lists them (stock exits that
   replaced DolphinDOS code). Every accepted difference is a jmp operand; an absolute jmp costs
   3 cycles whatever its target, so byte equality elsewhere means cycle equality.

Exit status 0 = port matches. Usage: jiffy_compare.py [--src DIR] [--out DIR] [--ref-rom FILE]
"""
import argparse
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# segment -> upstream address (docs/JIFFY_EXTRACTION.md section 2.1), ascending
SEGMENTS = [
    ("JIFFY_LOAD", 0xF005),    # JT_GATE .. JT_GSTK
    ("JIFFY_PREP", 0xF032),    # JS_PREP
    ("JIFFY_TX", 0xF42B),      # JS_TX, JS_WAIT, JS_RG, JS_RP
    ("JIFFY_DETECT", 0xF9E2),  # JD_LOOPCHK .. JD_CAP
    ("JIFFY_GATE", 0xFAC0),    # JS_GATE, JS_STOCK
    ("JIFFY_TAB", 0xFAD7),     # JS_T3, JS_T4
    ("JIFFY_JDBANK", 0xFB2E),  # JD_BANKSET
    ("JIFFY_JSBANK", 0xFB51),  # JS_BANKSET
    ("JIFFY_RECV", 0xFBA6),    # JDISP, JR_ONE, JR_MORE, JT_RX
    ("JIFFY_STUB", 0xFC80),    # stock exits (no upstream counterpart; placed in free space)
    ("JIFFY_ERR", 0xFD00),     # JE_RECOVER (KERNAL-024, new code; placed in free space)
]
NO_REFERENCE = {"JIFFY_STUB", "JIFFY_ERR"}
# New code in kernal/jiffy that is not part of the port, so upstream has nothing to compare it with
NOT_PORTED = {"iecstate.s", "jiffy_sendgate.s"}


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode:
        sys.exit(f"command failed: {' '.join(cmd)}\n{r.stdout}{r.stderr}")
    return r


def build_reference(out):
    ref = os.path.join(out, "ref")
    os.makedirs(os.path.join(ref, "rom"), exist_ok=True)
    src = os.path.join(ROOT, "references", "dolffydos", "kernal")
    if not os.path.exists(os.path.join(src, "kernal.asm")):
        sys.exit("references/dolffydos is not checked out (git submodule update --init references/dolffydos)")
    run(["cp", "-R", src + "/.", ref])
    run(["acme", "-DULTIMATE_BUILD=0", "-o", "rom/d.rom", "kernal.asm"], cwd=ref)
    return os.path.join(ref, "rom", "d.rom")


def load_allowed():
    allowed = {}
    for line in open(os.path.join(ROOT, "tools", "jiffy-diffs.txt")):
        line = line.split("#")[0].strip()
        if line:
            seg, off, length, *_ = line.split()
            allowed.setdefault(seg, set()).update(range(int(off, 0), int(off, 0) + int(length, 0)))
    return allowed


def build_port(src, out):
    """Assemble kernal/jiffy at the upstream addresses. Returns (port bytes, map file); also writes
    out/port.lbl (ld65 -Ln) so tools can resolve exported labels."""
    syms = os.path.join(out, "stock_syms.inc")
    run([sys.executable, os.path.join(ROOT, "tools", "gen-stock-syms.py"),
         os.path.join(ROOT, "rom.txt"), os.path.join(ROOT, "kernal.bin"), syms])

    objs = []
    for name in sorted(os.listdir(src)):
        if name.endswith(".s") and name not in NOT_PORTED:
            obj = os.path.join(out, name[:-2] + ".o")
            # upstream always probes LISTEN; the ml_dos build only does so with the send path
            defs = ["-D", "JIFFY_DETECT_LISTEN"] if name == "jiffy_detect.s" else []
            run(["ca65"] + defs + ["-I", src, "-I", out, "-o", obj, os.path.join(src, name)])
            objs.append(obj)

    cfg = os.path.join(out, "port.cfg")
    with open(cfg, "w") as f:
        f.write("MEMORY { ROM: start=$E000, size=$2000, file=\"%s\", fill=yes, fillval=$00; }\n"
                % os.path.join(out, "port.bin"))
        f.write("SEGMENTS {\n")
        for seg, addr in SEGMENTS:
            f.write(f"    {seg}: load=ROM, type=ro, start=${addr:04X};\n")
        f.write("}\n")
    mapf = os.path.join(out, "port.map")
    run(["ld65", "-C", cfg, "-Ln", os.path.join(out, "port.lbl"), "-m", mapf, "-o", os.path.join(out, "port.bin")] + objs)
    return open(os.path.join(out, "port.bin"), "rb").read(), mapf


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=os.path.join(ROOT, "kernal", "jiffy"))
    ap.add_argument("--out", default=os.path.join(ROOT, "build", "jiffy"))
    ap.add_argument("--ref-rom")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    ref_rom = args.ref_rom or build_reference(args.out)
    ref = open(ref_rom, "rb").read()
    if len(ref) != 0x2000:
        sys.exit(f"reference ROM is {len(ref)} bytes, expected 8192")

    port, mapf = build_port(args.src, args.out)

    sizes = {}
    for m in re.finditer(r"^(JIFFY_\w+)\s+([0-9A-F]{6})\s+([0-9A-F]{6})\s+([0-9A-F]{6})", open(mapf).read(), re.M):
        sizes[m.group(1)] = (int(m.group(2), 16), int(m.group(4), 16))

    allowed = load_allowed()
    bad = 0
    for seg, addr in SEGMENTS:
        start, size = sizes[seg]
        if seg in NO_REFERENCE:
            print(f"{seg:13} ${start:04X} {size:4} bytes  no upstream counterpart")
            continue
        a = port[start - 0xE000:start - 0xE000 + size]
        b = ref[start - 0xE000:start - 0xE000 + size]
        diffs = [i for i in range(size) if a[i] != b[i]]
        extra = [i for i in diffs if i not in allowed.get(seg, ())]
        ok = "identical" if not diffs else ("allowed diffs at %s" % diffs if not extra else "UNEXPECTED diffs at %s" % extra)
        print(f"{seg:13} ${start:04X} {size:4} bytes  {ok}")
        bad += bool(extra)
    unused = {s: o for s, o in allowed.items() if not any(s == x for x, _ in SEGMENTS)}
    if unused:
        sys.exit(f"jiffy-diffs.txt lists unknown segments: {sorted(unused)}")
    if bad:
        sys.exit("jiffy port differs from the upstream build")
    print("jiffy port matches the upstream build (differences only where jiffy-diffs.txt allows)")


if __name__ == "__main__":
    main()
