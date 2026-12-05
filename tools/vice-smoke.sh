#!/bin/sh
# Start VICE headless, read memory through the remote monitor, check c1541, and shut down.
cd "$(dirname "$0")/.." || exit 1
mkdir -p build
trap 'tools/vice-headless.sh stop' EXIT
c1541 -format smoke,01 d64 build/smoke.d64 >/dev/null || exit 1
test -s build/smoke.d64 || exit 1
echo "OK: c1541 created build/smoke.d64"
tools/vice-headless.sh start kernal.bin
python3 tools/vice-smoke.py kernal.bin
