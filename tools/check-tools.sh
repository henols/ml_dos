#!/bin/sh
# Check that every required tool is installed and record its version.
# Writes build/tool-versions.txt; exits non-zero if a required tool is missing.
cd "$(dirname "$0")/.." || exit 1
mkdir -p build
out=build/tool-versions.txt
: > "$out"
missing=0

# check <command> [version command...]; the version command defaults to "<command> --version".
check() {
	cmd=$1
	shift
	if ! command -v "$cmd" >/dev/null 2>&1; then
		echo "MISSING  $cmd" | tee -a "$out"
		missing=1
		return
	fi
	if [ $# -eq 0 ]; then
		set -- "$cmd" --version
	fi
	ver=$("$@" 2>&1 | head -n 1)
	echo "$cmd: $ver" | tee -a "$out"
}

# package <command> <deb package>: version of the package that provides a tool without a version flag.
package() {
	cmd=$1
	pkg=$2
	if ! command -v "$cmd" >/dev/null 2>&1; then
		echo "MISSING  $cmd" | tee -a "$out"
		missing=1
		return
	fi
	echo "$cmd: $pkg $(dpkg-query -W -f='${Version}' "$pkg" 2>/dev/null)" | tee -a "$out"
}

check git
check gh
check ca65
check ld65
check acme
check make
check python3
python3 -c 'import venv, ensurepip' 2>/dev/null || { echo "MISSING  python3 venv/ensurepip" | tee -a "$out"; missing=1; }
package crc32 libarchive-zip-perl
check x64sc x64sc --version
package c1541 vice
package Xvfb xvfb
package xxd xxd
package hexdump bsdextrautils
package nc netcat-openbsd

exit $missing
