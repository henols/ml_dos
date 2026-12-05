#!/bin/sh
# Optional tools (logic analysis and serial): not part of the base image.
set -e
sudo apt-get update
sudo apt-get install -y --no-install-recommends sigrok-cli pulseview picocom minicom
