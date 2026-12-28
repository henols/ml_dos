#!/bin/sh
# Collect the files CI may upload into build/ci-artifacts and refuse anything that could be a
# proprietary ROM. Upload only that directory, never build/ itself.
#
#   tools/ci-guard.sh          (BUILD_DIR=build by default; JIFFY_DRIVE_ROM is read only to
#                               learn its hash for the denylist)
#
# Allowlist: reports, symbol maps, logs and performance tables (text only). Binary images
# (kernal.bin, basic.bin, *.rom, *.d64 ...) are never copied. The manifest line about the
# supplied JiffyDOS ROM is reduced to "yes" or "no". Exits 1 if a denied file is found.
cd "$(dirname "$0")/.." || exit 1
b=${BUILD_DIR:-build}
out=$b/ci-artifacts
rm -rf "$out"
mkdir -p "$out"

copy() { # copy SRC [DESTNAME]
	[ -f "$1" ] || return 0
	mkdir -p "$out/$(dirname "${2:-$1}" | sed "s#^$b/*##")" 2>/dev/null
	cp "$1" "$out/$(echo "${2:-$1}" | sed "s#^$b/*##")"
}
for f in tool-versions.txt ci/report.md ci/report.json compat/report.md compat/report.json baseline/hashes.txt baseline/memory-map.txt \
	baseline/rom.map baseline/rom.sym dolffydos-baseline/summary.txt dolffydos-baseline/build.txt \
	dolffydos-baseline/regress-pal.txt dolffydos-baseline/regress-ntsc.txt \
	dolffydos-baseline/throughput.txt dolffydos-baseline/throughput.csv \
	dolffydos-baseline/throughput.md dolffydos-baseline/dolffy.sym; do
	copy "$b/$f"
done
for f in "$b"/stock-suite/*.json "$b"/stock-suite/*.txt "$b"/perf/*.csv "$b"/perf/*.md; do
	copy "$f"
done
if [ -f "$b/dolffydos-baseline/manifest.txt" ]; then
	mkdir -p "$out/dolffydos-baseline"
	sed -E 's/^supplied JiffyDOS drive ROM: none.*/supplied JiffyDOS drive ROM: no/;
		s/^supplied JiffyDOS drive ROM: [0-9].*/supplied JiffyDOS drive ROM: yes/' \
		"$b/dolffydos-baseline/manifest.txt" > "$out/dolffydos-baseline/manifest.txt"
fi

# Denylist: hashes of ROMs that must never be uploaded.
deny=$(mktemp)
trap 'rm -f "$deny"' EXIT
# VICE data dir: $VICE_DATA_DIR, else the known install locations (source build, apt).
for vice in ${VICE_DATA_DIR:-/opt/vice/share/vice /usr/share/vice /usr/local/share/vice}; do
	for r in "$vice"/C64/*.bin "$vice"/DRIVES/*.bin; do
		[ -f "$r" ] && sha256sum "$r" | cut -d' ' -f1 >> "$deny"
	done
done
[ -z "$JIFFY_DRIVE_ROM" ] || [ ! -f "$JIFFY_DRIVE_ROM" ] || sha256sum "$JIFFY_DRIVE_ROM" | cut -d' ' -f1 >> "$deny"
grep -E '^[0-9a-f]{64} ' baseline/stock.sha256 | cut -d' ' -f1 >> "$deny"

bad=0
find "$out" -type f | while read -r f; do
	if ! grep -Iq . "$f" && [ -s "$f" ]; then echo "ci-guard: binary file in artifacts: $f" >&2; echo x; continue; fi
	h=$(sha256sum "$f" | cut -d' ' -f1)
	if grep -qx "$h" "$deny"; then echo "ci-guard: ROM image in artifacts: $f" >&2; echo x; fi
done > "$deny.bad"
[ -s "$deny.bad" ] && bad=1
rm -f "$deny.bad"
if [ "$bad" -ne 0 ]; then rm -rf "$out"; echo "ci-guard: FAILED, artifacts removed" >&2; exit 1; fi
echo "ci-guard: OK, $(find "$out" -type f | wc -l) file(s) in $out"
