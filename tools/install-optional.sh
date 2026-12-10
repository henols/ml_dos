#!/bin/sh
# Optional tools (logic analysis and serial): not part of the base image.
set -e
if [ "$(id -u)" -eq 0 ]; then
	SUDO=
elif command -v sudo >/dev/null 2>&1; then
	SUDO=sudo
else
	echo "needs root or sudo to install packages" >&2
	exit 1
fi
$SUDO apt-get update
$SUDO apt-get install -y --no-install-recommends sigrok-cli pulseview picocom minicom
