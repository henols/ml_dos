#!/usr/bin/env python3
"""Check that a running x64sc booted to the BASIC READY prompt and runs the given ROMs.

Usage: vice-boot.py <kernal.bin> <basic.bin> [screen-output-file]
Reads screen RAM and both ROM windows through the remote monitor (127.0.0.1:6510).
"""
import re
import socket
import sys
import time

HOST, PORT = "127.0.0.1", 6510


def connect(timeout=30):
    deadline = time.time() + timeout
    while True:
        try:
            return socket.create_connection((HOST, PORT), timeout=5)
        except OSError:
            if time.time() > deadline:
                sys.exit("VICE remote monitor not reachable on %s:%d" % (HOST, PORT))
            time.sleep(0.5)


def command(sock, text, wait=0.5):
    sock.sendall(text.encode() + b"\n")
    time.sleep(wait)
    # Read until the monitor prompt "(C:$xxxx)" returns, so a slow emulator (CI) cannot truncate the reply.
    deadline = time.time() + 15
    data = b""
    sock.settimeout(1)
    while time.time() < deadline:
        try:
            chunk = sock.recv(65536)
        except socket.timeout:
            if re.search(rb"\(C:\$[0-9a-f]{4}\)\s*$", data):
                break
            continue
        if not chunk:
            break
        data += chunk
        if re.search(rb"\(C:\$[0-9a-f]{4}\)\s*$", data):
            break
    return data.decode(errors="replace")


def dump(sock, start, end):
    """Read memory with the monitor's `m` command, return bytes."""
    out = b""
    addr = start
    while addr <= end:
        stop = min(addr + 0x3FF, end)
        text = command(sock, "m %04x %04x" % (addr, stop), 0.3)
        got = {}
        for line in text.splitlines():
            m = re.search(r">C:([0-9a-f]{4})((?:\s+[0-9a-f]{2}){1,16})", line)
            if m:
                a = int(m.group(1), 16)
                # The ASCII column after the bytes can look like hex, so keep only requested addresses.
                for i, h in enumerate(m.group(2).split()):
                    if a + i <= stop:
                        got[a + i] = int(h, 16)
        for a in range(addr, stop + 1):
            if a not in got:
                sys.exit("monitor returned no data for $%04X" % a)
            out += bytes([got[a]])
        addr = stop + 1
    return out


def screen_text(mem):
    chars = []
    for b in mem:
        b &= 0x7F
        chars.append(chr(b + 64) if b < 32 else chr(b) if b < 64 else " ")
    return "\n".join("".join(chars[i:i + 40]).rstrip() for i in range(0, 1000, 40))


def main():
    kernal = open(sys.argv[1], "rb").read()
    basic = open(sys.argv[2], "rb").read()
    sock = connect()
    command(sock, "")
    # Connecting halts the emulator. A fast machine may already be at the prompt, and the BASIC input loop
    # ($A480) is not reached again then, so only break and resume when READY. is not on screen yet.
    if "READY." not in screen_text(dump(sock, 0x0400, 0x0400 + 999)):
        command(sock, "break a480")
        sock.sendall(b"x\n")
        sock.settimeout(60)
        seen = b""
        try:
            while b"a480" not in seen.lower():
                chunk = sock.recv(4096)
                if not chunk:
                    sys.exit("VICE monitor closed before the BASIC prompt")
                seen += chunk
        except socket.timeout:
            sys.exit("VICE did not reach the BASIC input loop within 60 s")
    text = screen_text(dump(sock, 0x0400, 0x0400 + 999))
    if "READY." not in text:
        sys.exit("no READY. prompt on screen:\n" + text)
    print(text)
    if len(sys.argv) > 3:
        open(sys.argv[3], "w").write(text + "\n")
    if "COMMODORE 64 BASIC V2" not in text:
        sys.exit("BASIC V2 banner not on screen")
    # With a bank-switch of $01 = $37 the ROMs are visible; compare them to the files.
    if dump(sock, 0xA000, 0xBFFF) != basic:
        sys.exit("BASIC ROM seen by the emulator differs from the file")
    if dump(sock, 0xE000, 0xFFFF) != kernal:
        sys.exit("KERNAL ROM seen by the emulator differs from the file")
    command(sock, "quit")
    print("OK: booted to READY.; $A000-$BFFF and $E000-$FFFF match the ROM files")


main()
