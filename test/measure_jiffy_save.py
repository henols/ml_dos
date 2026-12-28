#!/usr/bin/env python3
"""KERNAL-023: SAVE throughput in emulated time (CIA1 time-of-day, unaffected by masked IRQs).

Not a pass/fail test: prints seconds and cycles per byte for the STOCK kernal and the fast-send
kernal on a standard 1541 and, when JIFFY_DRIVE_ROM is set, on a JiffyDOS drive.
"""
import os, sys, tempfile, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import disk, ram  # noqa: E402
from harness.vice import Vice  # noqa: E402
import test_jiffy_save_vice as t  # noqa: E402

N = 0x1800
PAL_HZ = 985248


def tod(v):
    h, m, s, d = (v.g(0xDC0B), v.g(0xDC0A), v.g(0xDC09), v.g(0xDC08))   # reading tenths releases the latch

    def bcd(x):
        return (x >> 4) * 10 + (x & 15)
    return bcd(h & 0x1F) * 3600 + bcd(m) * 60 + bcd(s) + bcd(d) / 10


def run(kernal, extra, jflag):
    p = t.pattern(N, 0x21)
    with tempfile.TemporaryDirectory() as d:
        img = os.path.join(d, "m.d64")
        disk.make_disk(img, b"", "t")
        v = Vice(disk=img, kernal=kernal, extra_args=extra)
        try:
            v.memset(t.JFLAG, bytes([jflag]))
            ram.inject_ram(v, 0x0801, p)
            v.memset(0x2B, b"\x01\x08")
            end = 0x0801 + N
            v.memset(0x2D, bytes([end & 0xFF, end >> 8]))
            v.memset(t.DONE, b"\x00")
            v.memset(0xDC0B, b"\x00")
            v.memset(0xDC0A, b"\x00")
            v.memset(0xDC09, b"\x00")
            v.memset(0xDC08, b"\x00")
            v.type_line('SAVE"M",8:POKE%d,1' % t.DONE)
            if not t.wait_done(v, 300):
                raise TimeoutError("SAVE did not return")
            secs = tod(v)
            v.quit_flush()
        finally:
            v.close()
    return secs


def main():
    rows = [("standard 1541, STOCK kernal", t.STOCK, None, 0),
            ("standard 1541, fast-send kernal (unarmed)", t.KERNAL, None, 0)]
    if os.path.isfile(t.DRIVE_ROM):
        rows += [("JiffyDOS drive, STOCK kernal", t.STOCK, ["-dos1541", t.DRIVE_ROM], 0),
                 ("JiffyDOS drive, fast-send kernal (armed)", t.KERNAL, ["-dos1541", t.DRIVE_ROM], 0x80)]
    else:
        print("JIFFY_DRIVE_ROM not set: JiffyDOS rows SKIPPED")
    print("%d bytes; TOD includes the typed command and the open/close (a few 0.1 s)" % N)
    for name, k, extra, jf in rows:
        secs = run(k, extra, jf)
        print("%-44s %6.1f s  %7.0f cycles/byte" % (name, secs, secs * PAL_HZ / N))


if __name__ == "__main__":
    main()
