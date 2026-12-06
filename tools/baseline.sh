#!/bin/sh
# Build and verify the stock ROM baseline, then boot it in headless VICE.
# Everything goes to build/baseline/. Exits non-zero if any check fails.
cd "$(dirname "$0")/.." || exit 1
python3 tools/baseline.py || exit 1
trap 'tools/vice-headless.sh stop' EXIT
tools/vice-headless.sh start build/baseline/kernal.bin build/baseline/basic.bin
python3 tools/vice-boot.py build/baseline/kernal.bin build/baseline/basic.bin build/baseline/boot.txt || exit 1
echo "OK: stock ROM baseline verified (see build/baseline/)"
