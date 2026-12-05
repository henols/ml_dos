FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive

# Required toolchain: cc65 (ca65, ld65), ACME, make, Python 3 + venv, crc32,
# VICE (x64sc, c1541), hex tools, Xvfb for headless VICE, git and GitHub CLI.
RUN apt-get update && apt-get install -y --no-install-recommends \
      acme bsdextrautils ca-certificates cc65 curl gh git libarchive-zip-perl \
      make netcat-openbsd procps python3 python3-pip python3-venv vice xvfb xxd \
    && rm -rf /var/lib/apt/lists/*

# Non-root user (the ubuntu:24.04 image ships an "ubuntu" user with uid 1000).
RUN usermod -l vscode -d /home/vscode -m ubuntu && groupmod -n vscode ubuntu
USER vscode
ENV DISPLAY=:99
