#!/bin/sh
# Start or stop a headless x64sc with the text remote monitor on 127.0.0.1:6510.
# Usage: tools/vice-headless.sh start [kernal.rom [basic.rom]] | stop
cd "$(dirname "$0")/.." || exit 1
mkdir -p build
case "$1" in
start)
	kernal=${2:-kernal.bin}
	basic=${3:+-basic $3}
	x64sc -sounddev dummy -warp -kernal "$kernal" $basic \
		-remotemonitor -remotemonitoraddress 127.0.0.1:6510 \
		>build/vice.log 2>&1 &
	echo $! > build/vice.pid
	;;
stop)
	[ -f build/vice.pid ] && kill "$(cat build/vice.pid)" 2>/dev/null
	rm -f build/vice.pid
	;;
*)
	echo "Usage: $0 start [kernal.rom [basic.rom]] | stop" >&2
	exit 1
	;;
esac
