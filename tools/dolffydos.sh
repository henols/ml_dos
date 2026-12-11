#!/bin/sh
# Assemble the DolffyDOS reference out of tree. By default only the plain dolffy ROM (the one the
# project compares against); DOLFFY_VARIANTS=all builds all five, or give a list of upstream make
# targets (plain ultimate quickrun hyper hyper-quickrun).
# references/ is read-only, so the sources are copied to build/dolffydos/ first.
set -e
cd "$(dirname "$0")/.."
targets=${DOLFFY_VARIANTS:-plain}
[ "$targets" = all ] && targets="plain quickrun hyper hyper-quickrun ultimate"
if [ ! -f references/dolffydos/kernal/Makefile ]; then
	git submodule update --init references/dolffydos || {
		echo "Cannot fetch references/dolffydos (offline?). Run 'git submodule update --init references/dolffydos' with network access." >&2
		exit 1
	}
fi
rm -rf build/dolffydos
mkdir -p build/dolffydos
cp -R references/dolffydos/kernal build/dolffydos/kernal
for t in $targets; do
	make -C build/dolffydos/kernal "$t" >/dev/null
	case $t in plain) rom=dolffy ;; *) rom=dolffy-$t ;; esac
	f=build/dolffydos/kernal/rom/$rom.rom
	test "$(wc -c < "$f")" -eq 8192 || { echo "$f missing or not 8192 bytes" >&2; exit 1; }
	echo "$rom.rom: $(crc32 "$f")"
done
# Informational: the plain build diverges from the upstream DolphinDOS 2 image as Dolffy changes.
if [ -f build/dolffydos/kernal/rom/dolffy.rom ]; then
	ref=$(sed -n 's/^REF_MD5 *= *//p' build/dolffydos/kernal/Makefile)
	got=$(md5sum build/dolffydos/kernal/rom/dolffy.rom | cut -d' ' -f1)
	echo "dolffy.rom md5: $got (upstream Makefile REF_MD5: $ref)"
fi
