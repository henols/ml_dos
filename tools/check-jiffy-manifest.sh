#!/bin/sh
# KERNAL-009: check docs/JIFFY_EXTRACTION.md against the real DolffyDOS build.
# Assembles the pinned upstream plain ROM out of tree with a label dump, then fails if any
# JiffyDOS symbol (JD_*, JT_*, JS_*, JR_*, DC_*, JDISP, JV, JC, JPARK, JEDGE, JSEDGE, JSPARK,
# JRX, DIRCHK) is missing from the manifest table in the document or listed at another address.
# Manifest rows look like:  | `JT_GATE` | `$F005` | ...
# Usage: tools/check-jiffy-manifest.sh [doc]      (ACME=/path/to/acme overrides the assembler)
set -e
cd "$(dirname "$0")/.."
doc=${1:-docs/JIFFY_EXTRACTION.md}
acme=${ACME:-acme}
pin=66fa51d
command -v "$acme" >/dev/null || { echo "acme not found (see docs/TOOLCHAIN.md)" >&2; exit 1; }
test -f "$doc" || { echo "$doc not found" >&2; exit 1; }
git submodule update --init references/dolffydos
got=$(git -C references/dolffydos rev-parse --short HEAD)
test "$got" = "$pin" || { echo "references/dolffydos is at $got, manifest is for $pin" >&2; exit 1; }
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cp -R references/dolffydos/kernal "$tmp/kernal"
mkdir -p "$tmp/kernal/rom"
(cd "$tmp/kernal" && "$acme" -DULTIMATE_BUILD=0 --vicelabels "$tmp/labels.lbl" -o rom/dolffy.rom kernal.asm >/dev/null)
test "$(wc -c < "$tmp/kernal/rom/dolffy.rom")" -eq 8192 || { echo "plain ROM is not 8192 bytes" >&2; exit 1; }
fail=0
n=0
for sym in $(sed -n 's/^al C:[0-9a-fA-F]* \.\(.*\)$/\1/p' "$tmp/labels.lbl" |
	grep -E '^(JD_|JT_|JS_|JR_|DC_)|^(JDISP|JV|JC|JPARK|JEDGE|JSEDGE|JSPARK|JRX|DIRCHK)$'); do
	hex=$(sed -n "s/^al C:\([0-9a-fA-F]*\) \.$sym\$/\1/p" "$tmp/labels.lbl")
	addr=$(printf '$%04X' "0x$hex")
	n=$((n + 1))
	if ! grep -qF "| \`$sym\` | \`$addr\` |" "$doc"; then
		echo "MISSING/MISMATCH: $sym expected at $addr" >&2
		fail=1
	fi
done
test "$n" -gt 0 || { echo "no JiffyDOS symbols found in label dump" >&2; exit 1; }
[ "$fail" -eq 0 ] || exit 1
echo "jiffy manifest OK: $n symbols match $pin plain build"
