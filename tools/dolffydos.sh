#!/bin/sh
# Assemble the DolffyDOS reference (all five ROM variants) out of tree.
# references/ is read-only, so the sources are copied to build/dolffydos/ first.
set -e
cd "$(dirname "$0")/.."
git submodule update --init references/dolffydos
rm -rf build/dolffydos
mkdir -p build/dolffydos
cp -R references/dolffydos/kernal build/dolffydos/kernal
make -C build/dolffydos/kernal all >/dev/null
for rom in dolffy dolffy-quickrun dolffy-hyper dolffy-hyper-quickrun dolffy-ultimate; do
	f=build/dolffydos/kernal/rom/$rom.rom
	test "$(wc -c < "$f")" -eq 8192 || { echo "$f missing or not 8192 bytes" >&2; exit 1; }
	echo "$rom.rom: $(crc32 "$f")"
done
# Informational: the plain build diverges from the upstream DolphinDOS 2 image as Dolffy changes.
ref=$(sed -n 's/^REF_MD5 *= *//p' build/dolffydos/kernal/Makefile)
got=$(md5sum build/dolffydos/kernal/rom/dolffy.rom | cut -d' ' -f1)
echo "dolffy.rom md5: $got (upstream Makefile REF_MD5: $ref)"
