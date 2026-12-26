#!/bin/sh
# KERNAL-014: size of each JiffyDOS routine in the pinned plain DolffyDOS build.
# Size = distance from a JD_/JT_/JS_/JR_/DC_ label (or J* helper) to the next label of any kind.
# Estimate only: data tables and fall-through code are attributed to the preceding label.
# Usage: tools/jiffy-sizes.sh     (ACME=/path/to/acme overrides the assembler)
set -e
cd "$(dirname "$0")/.."
acme=${ACME:-acme}
command -v "$acme" >/dev/null || { echo "acme not found (see docs/TOOLCHAIN.md)" >&2; exit 1; }
git submodule update --init references/dolffydos
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cp -R references/dolffydos/kernal "$tmp/kernal"
mkdir -p "$tmp/kernal/rom"
(cd "$tmp/kernal" && "$acme" -DULTIMATE_BUILD=0 --vicelabels "$tmp/labels.lbl" -o rom/dolffy.rom kernal.asm >/dev/null)
sed -n 's/^al C:\([0-9a-fA-F]*\) \.\(.*\)$/\1 \2/p' "$tmp/labels.lbl" | sort > "$tmp/all"
python3 - "$tmp/all" <<'PY'
import re, sys
rows = sorted((int(a, 16), n) for a, n in (l.split() for l in open(sys.argv[1])))
total = 0
for (a, n), (b, _) in zip(rows, rows[1:]):
    if re.match(r"(JD_|JT_|JS_|JR_|DC_)", n) and a >= 0xE000 and b > a:
        print("%-14s $%04X %4d" % (n, a, b - a))
        total += b - a
print("total %d bytes in JD_/JT_/JS_/JR_/DC_ labelled routines" % total)
PY
