#!/bin/sh
# Reference baseline of the unmodified DolffyDOS Plain ROM (KERNAL-006).
# Writes everything to build/dolffydos-baseline/: manifest.txt, regress-{pal,ntsc}.txt,
# throughput.{csv,md}, summary.txt. Exits non-zero if any step fails.
#
# A licensed JiffyDOS 1541 drive ROM enables the jiffy-serial regression tests:
#   JIFFY_DRIVE_ROM=/path/to/JiffyDOS_C1541.bin tools/dolffydos-baseline.sh
# It is read from your environment only; it is never copied or committed. Only
# its size and hash go into the local build/dolffydos-baseline/manifest.txt.
cd "$(dirname "$0")/.." || exit 1
out=build/dolffydos-baseline
rm -rf "$out"
mkdir -p "$out"
fail=0

# 1. Build, and prove the build reproduces.
sh tools/dolffydos.sh > "$out/build.txt" 2>&1 || { cat "$out/build.txt"; exit 1; }
rom=build/dolffydos/kernal/rom/dolffy.rom
sum1=$(sha256sum "$rom" | cut -d' ' -f1)
sh tools/dolffydos.sh > /dev/null 2>&1 || exit 1
sum2=$(sha256sum "$rom" | cut -d' ' -f1)
if [ "$sum1" = "$sum2" ]; then repro=yes; else repro=NO; fail=1; fi
# Label dump of the same source; the throughput test uses it to find the fast-path routines.
(cd build/dolffydos/kernal && acme -DULTIMATE_BUILD=0 -l ../../dolffydos-baseline/dolffy.sym -o ../../dolffydos-baseline/dolffy-check.rom kernal.asm 2>/dev/null)
mv build/dolffydos-baseline/dolffy-check.rom "$out/.check.rom" 2>/dev/null
cmp -s "$out/.check.rom" "$rom" || { echo "label dump build differs from $rom" >&2; fail=1; }
rm -f "$out/.check.rom"

# 2. Manifest.
vicedir=/opt/vice/share/vice
for d in "$(dirname "$(command -v x64sc)")/../share/vice" /usr/local/share/vice /usr/share/vice /usr/lib/vice; do
	[ -f "$d/C64/kernal-901227-03.bin" ] && { vicedir=$d; break; }
done
{
	echo "date: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
	echo "dolffydos submodule: $(git -C references/dolffydos rev-parse HEAD)"
	echo "dolffydos pinned:    $(git ls-tree HEAD references/dolffydos | awk '{print $3}')"
	echo "acme: $(acme --version 2>&1 | head -n 1)"
	echo "vice: $(x64sc --version 2>&1 | head -n 1)"
	echo "build reproducible (two builds, same sha256): $repro"
	for f in dolffy dolffy-quickrun dolffy-hyper dolffy-hyper-quickrun dolffy-ultimate; do
		p=build/dolffydos/kernal/rom/$f.rom
		[ -f "$p" ] || continue
		echo "rom $f.rom: $(wc -c < "$p") bytes crc32 $(crc32 "$p") sha256 $(sha256sum "$p" | cut -d' ' -f1)"
	done
	echo "dolffy.rom md5: $(md5sum "$rom" | cut -d' ' -f1)"
	for p in "$vicedir/C64/kernal-901227-03.bin" "$vicedir/DRIVES/dos1541-325302-01+901229-05.bin" \
		"$vicedir/DRIVES/dos2000-cs-33cc6f.bin" "$vicedir/DRIVES/dos4000-fd-350022.bin"; do
		echo "vice rom $(basename "$p"): $(wc -c < "$p") bytes sha256 $(sha256sum "$p" | cut -d' ' -f1)"
	done
	if [ -n "$JIFFY_DRIVE_ROM" ] && [ -f "$JIFFY_DRIVE_ROM" ]; then
		echo "supplied JiffyDOS drive ROM: $(wc -c < "$JIFFY_DRIVE_ROM") bytes sha256 $(sha256sum "$JIFFY_DRIVE_ROM" | cut -d' ' -f1) (local only, do not publish)"
	else
		echo "supplied JiffyDOS drive ROM: none"
	fi
} > "$out/manifest.txt"
git -C references/dolffydos rev-parse HEAD | grep -q "^$(git ls-tree HEAD references/dolffydos | awk '{print $3}')$" || {
	echo "dolffydos checkout differs from the pinned commit" >&2; fail=1; }

# 3. DolffyDOS's own regression tests. stock-serial needs no external ROM;
# jiffy-serial is SKIPPED (not passed) without JIFFY_DRIVE_ROM; dolphin-parallel
# needs the proprietary DolphinDOS drive ROM and is not run.
run() { if [ -z "$DISPLAY" ] && command -v xvfb-run >/dev/null 2>&1; then xvfb-run -a "$@"; else "$@"; fi; }
export PYTHONDONTWRITEBYTECODE=1
export DOLFFY_ROM="$PWD/$rom"
export VICE_C64_DIR="$vicedir/C64"
for video in pal ntsc; do
	(cd references/dolffydos/test && run python3 regress.py stock-serial jiffy-serial --$video) \
		> "$out/regress-$video.txt" 2>&1 || { echo "regress $video: FAILED (see $out/regress-$video.txt)" >&2; fail=1; }
done

# 4. Throughput and fast-path classification.
run python3 test/baseline_throughput.py --kernal "$rom" --symbols "$out/dolffy.sym" --out "$out" \
	> "$out/throughput.txt" 2>&1 || { echo "throughput: FAILED (see $out/throughput.txt)" >&2; fail=1; }

{
	echo "== manifest =="; cat "$out/manifest.txt"
	for video in pal ntsc; do echo; echo "== regress $video =="; grep -E '^ +[✓✗-]|checks,' "$out/regress-$video.txt"; done
	echo; echo "== throughput =="; cat "$out/throughput.md" 2>/dev/null
} | tee "$out/summary.txt"
[ "$fail" -eq 0 ] && echo "baseline: OK" || echo "baseline: FAILED"
exit "$fail"
