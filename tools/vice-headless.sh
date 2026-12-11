#!/bin/sh
# Start or stop a headless x64sc with the text remote monitor on 127.0.0.1:6510.
# A headless VICE build (--enable-headlessui) needs no display. A GUI build without a display gets
# an Xvfb, if one is installed.
# Usage: tools/vice-headless.sh start [kernal.rom [basic.rom]] | stop
cd "$(dirname "$0")/.." || exit 1
mkdir -p build
case "$1" in
start)
	kernal=${2:-kernal.bin}
	basic=${3:+-basic $3}
	if [ -z "$DISPLAY" ] && command -v Xvfb >/dev/null 2>&1; then
		export DISPLAY=:99
		Xvfb "$DISPLAY" -screen 0 800x600x24 >build/xvfb.log 2>&1 &
		echo $! > build/xvfb.pid
		sleep 1
	fi
	x64sc -sounddev dummy -warp -kernal "$kernal" $basic \
		-remotemonitor -remotemonitoraddress 127.0.0.1:6510 \
		>build/vice.log 2>&1 &
	echo $! > build/vice.pid
	i=0
	until nc -z 127.0.0.1 6510 2>/dev/null; do
		i=$((i + 1))
		if [ "$i" -gt 50 ] || ! kill -0 "$(cat build/vice.pid)" 2>/dev/null; then
			echo "VICE remote monitor did not come up; build/vice.log:" >&2
			tail -n 20 build/vice.log >&2
			exit 1
		fi
		sleep 0.2
	done
	;;
stop)
	for p in vice xvfb; do
		[ -f build/$p.pid ] && kill "$(cat build/$p.pid)" 2>/dev/null
		rm -f build/$p.pid
	done
	;;
*)
	echo "Usage: $0 start [kernal.rom [basic.rom]] | stop" >&2
	exit 1
	;;
esac
