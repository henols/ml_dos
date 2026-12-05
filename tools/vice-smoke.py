#!/usr/bin/env python3
"""Control a running x64sc through its text remote monitor.

Reads the KERNAL reset vector ($FFFC/$FFFD) from emulated memory and checks it
against the kernal ROM file given on the command line (default kernal.bin).
"""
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


def command(sock, text):
    sock.sendall(text.encode() + b"\n")
    time.sleep(0.5)
    sock.settimeout(2)
    data = b""
    try:
        while True:
            chunk = sock.recv(4096)
            if not chunk:
                break
            data += chunk
    except socket.timeout:
        pass
    return data.decode(errors="replace")


def main():
    rom = open(sys.argv[1] if len(sys.argv) > 1 else "kernal.bin", "rb").read()
    expected = "%02x %02x" % (rom[0x1FFC], rom[0x1FFD])
    sock = connect()
    command(sock, "")
    out = command(sock, "m fffc fffd")
    print(out)
    command(sock, "quit")
    if expected not in out.lower():
        sys.exit("reset vector %s not found in monitor output" % expected)
    print("OK: reset vector bytes %s read from the running emulator" % expected)


main()
