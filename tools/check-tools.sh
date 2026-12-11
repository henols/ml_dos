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

check git
check gh
check ca65
check ld65
check acme
check make
check python3
# venv is only needed for the optional `make venv`; warn rather than fail.
python3 -c 'import venv, ensurepip' 2>/dev/null || echo "WARN     python3 venv/ensurepip missing (only needed for make venv)" | tee -a "$out"
command -v crc32 >/dev/null 2>&1 && echo "crc32: $(command -v crc32)" | tee -a "$out" || { echo "MISSING  crc32" | tee -a "$out"; missing=1; }
check x64sc x64sc --version
check c1541 c1541 -silent -version
check nc nc -h
if command -v xxd >/dev/null 2>&1; then
	check xxd xxd -v
elif command -v od >/dev/null 2>&1; then
	check od od --version
else
	echo "MISSING  xxd or od" | tee -a "$out"
	missing=1
fi

exit $missing
