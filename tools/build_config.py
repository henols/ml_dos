#!/usr/bin/env python3
"""KERNAL-015: build one ROM configuration into build/<CONFIG>/.

  tools/build_config.py STOCK|JIFFY|MEATLOAF|DEBUG [--out DIR] [--quiet]

Assembles basic and kernal with the configuration's -D flags, links with rom.cfg, applies the
checksum adjustment, then checks: both images are 8192 bytes, layout (check-layout.py), ROM budget
(rom_budget.py --check), the STOCK hash, and that no feature symbol of a disabled feature is in the
label file. Writes features.txt (per-feature ROM consumption) and config.txt. Only stdlib is used.
Exit status: 0 ok, 1 a check failed.
"""
import argparse
import hashlib
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIZE = 8192
BASIC_PRE_CRC = 0xCFDEBFF8  # unmodified BASIC image before checksum: use the old algorithm (see Makefile)

# name -> feature flags it enables. The flag CONFIG_<FEATURE> is defined to 1.
CONFIGS = {
    "STOCK": [],
    "JIFFY": ["JIFFY"],
    "MEATLOAF": ["MEATLOAF"],
    "DEBUG": ["DEBUG"],
}
# feature -> (label prefixes only that feature may define, linker segments that are its ROM budget)
FEATURES = {
    "JIFFY": (("jiffy_", "jd_"), ("JIFFY",)),
    "MEATLOAF": (("meatloaf_", "ml_"), ("EXTENSION",)),
    "DEBUG": (("dbg_", "debug_"), ()),
}


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run(cmd, cwd):
    r = subprocess.run(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    if r.returncode:
        raise SystemExit("FAIL: %s\n%s" % (" ".join(cmd), r.stdout))
    return r.stdout


def byte_sum(data, old):
    a = c = 0
    for b in data:
        a = a + b + c
        c = 0
        if a > 255:
            a -= 256
            c = 1
    return a if old else a + c


def adjust(path, old, desired, offset):
    """Same adjustment as checksum.py."""
    data = bytearray(open(path, "rb").read())
    s = byte_sum(data, old)
    data[offset] = desired - s if s < desired else 0xFF - (s - desired)
    open(path, "wb").write(data)


def contamination(labels, enabled):
    """Findings for labels of features that this configuration does not enable."""
    out = []
    for feat, (prefixes, _segs) in FEATURES.items():
        if feat in enabled:
            continue
        for name in sorted(labels):
            if name.lower().startswith(prefixes):
                out.append("label %s belongs to disabled feature %s" % (name, feat))
    return out


def report(config, sizes, areas, segments, out_dir):
    """Per-feature ROM consumption text (and the stock remainder)."""
    enabled = CONFIGS[config]
    feat_segs = {s for _p, segs in FEATURES.values() for s in segs}
    lines = ["Configuration %s (features: %s)" % (config, ", ".join(enabled) or "none"), ""]
    lines.append("%-10s %-10s %6s %6s" % ("Feature", "Segment", "Used", "Budget"))
    for feat, (_p, segs) in FEATURES.items():
        for s in segs:
            used = sizes.get(s, (0, 0))[1]
            budget = areas[segments[s]][1] if s in segments else 0
            lines.append("%-10s %-10s %6d %6d%s" % (feat, s, used, budget,
                                                    "" if feat in enabled or not used else "  UNEXPECTED"))
    stock = sum(sz for n, (_a, sz) in sizes.items() if n in segments and n not in feat_segs
                and areas[segments[n]][0] >= 0xE000)
    feature = sum(sizes.get(s, (0, 0))[1] for s in feat_segs)
    lines += ["", "Stock KERNAL segments: %d bytes" % stock, "Feature segments:       %d bytes" % feature,
              "Free (of %d):         %d bytes" % (SIZE, SIZE - stock - feature)]
    text = "\n".join(lines) + "\n"
    with open(os.path.join(out_dir, "features.txt"), "w") as f:
        f.write(text)
    return text


def build(config, out_dir, quiet=False):
    """Build and check. Returns a list of failure strings (empty = ok)."""
    if config not in CONFIGS:
        raise SystemExit("unknown configuration %s (one of %s)" % (config, ", ".join(CONFIGS)))
    enabled = CONFIGS[config]
    out_dir = os.path.abspath(out_dir)
    shutil.rmtree(out_dir, ignore_errors=True)
    os.makedirs(out_dir)
    defs = []
    for feat in enabled:
        defs += ["-D", "CONFIG_%s=1" % feat]
    for src in ("basic", "kernal"):
        run(["ca65", "-g"] + defs + [os.path.join(ROOT, src, src + ".s"), "-o", src + ".o"], out_dir)
    run(["ld65", "-C", os.path.join(ROOT, "rom.cfg"), "-o", "rom.bin", "basic.o", "kernal.o",
         "-m", "rom.map", "-Ln", "rom.txt"], out_dir)
    basic = os.path.join(out_dir, "basic.bin")
    old = zlib.crc32(open(basic, "rb").read()) == BASIC_PRE_CRC
    adjust(basic, old, 0xA0, 0x1F52)
    adjust(os.path.join(out_dir, "kernal.bin"), False, 0xE0, 0x4AC)
    with open(os.path.join(out_dir, "config.txt"), "w") as f:
        f.write("config=%s\nflags=%s\n" % (config, " ".join("CONFIG_" + e for e in enabled)))

    failures = []
    for n in ("basic.bin", "kernal.bin"):
        size = os.path.getsize(os.path.join(out_dir, n))
        if size != SIZE:
            failures.append("%s is %d bytes, expected %d" % (n, size, SIZE))
    kb, bb = os.path.join(out_dir, "kernal.bin"), os.path.join(out_dir, "basic.bin")
    cmd = [sys.executable, os.path.join(ROOT, "tools", "check-layout.py"), "--kernal", kb, "--basic", bb]
    if config == "STOCK":
        cmd.append("--stock")
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    if r.returncode:
        failures.append("layout check: " + r.stdout.strip())
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "rom_budget.py"), "--check",
                        "--map", os.path.join(out_dir, "rom.map"), "--bin", kb,
                        "--labels", os.path.join(out_dir, "rom.txt")],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    if r.returncode:
        failures.append("rom-budget: " + r.stdout.strip())
    rb = load("rom_budget", os.path.join(ROOT, "tools", "rom_budget.py"))
    labels = rb.parse_labels(os.path.join(out_dir, "rom.txt"))
    failures += contamination(labels, enabled)
    areas, segments = rb.parse_cfg(os.path.join(ROOT, "rom.cfg"))
    sizes = rb.parse_map(os.path.join(out_dir, "rom.map"))
    for feat, (_p, segs) in FEATURES.items():
        if feat not in enabled:
            for s in segs:
                if sizes.get(s, (0, 0))[1]:
                    failures.append("segment %s has %d bytes in a build without %s"
                                    % (s, sizes[s][1], feat))
    text = report(config, sizes, areas, segments, out_dir)
    if not quiet:
        print(text, end="")
        for n in ("kernal.bin", "basic.bin"):
            print("%s sha256 %s" % (n, hashlib.sha256(open(os.path.join(out_dir, n), "rb").read()).hexdigest()))
    return failures


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("config", choices=sorted(CONFIGS))
    ap.add_argument("--out", help="output directory (default build/<CONFIG>)")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    failures = build(a.config, a.out or os.path.join(ROOT, "build", a.config), a.quiet)
    for f in failures:
        print("CONFIG FAIL [%s]: %s" % (a.config, f))
    if failures:
        return 1
    print("config %s: OK" % a.config)
    return 0


if __name__ == "__main__":
    sys.exit(main())
