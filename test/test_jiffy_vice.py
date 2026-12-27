#!/usr/bin/env python3
"""KERNAL-019: cycle counts of the JiffyDOS transfer windows measured in VICE, PAL and NTSC.

The contiguous, branch-free windows of JT_RX (edge -> ACK) and JS_TX (edge -> slot 4) are copied
to RAM and run between two reads of a free-running CIA1 timer, with the screen blanked (no
badlines). The measured count must equal the static count of tools/jiffy_timing.py on both video
standards (the 6510 cycle count does not depend on PAL/NTSC; only the cycle length in us does).
A second run with all eight sprites enabled is recorded and printed: sprite DMA steals cycles, which
the transfer cores do not compensate (docs/JIFFY_TIMING.md, "Known limitations").
A full drive-side transfer needs the proprietary JiffyDOS drive ROM and is covered by the
baseline tests; this test needs only x64sc. SKIPPED (never PASS) without x64sc.
Run: python3 test/test_jiffy_vice.py -v
"""
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))

from harness import config  # noqa: E402
from harness.vice import Vice  # noqa: E402
import jiffy_compare  # noqa: E402
import jiffy_timing as jt  # noqa: E402

need = unittest.skipUnless(config.X64SC and os.path.exists(config.DEFAULT_KERNAL),
                           "x64sc and a KERNAL image (make) are required")
BASE = 0xC000
RESULT = 0xC300


def prologue(sprites):
    c = bytes([0x78,                                  # sei
               0xA9, 0x3F, 0x8D, 0x02, 0xDD,          # DDRA = $3F
               0xA9, 0x00, 0x8D, 0x15, 0xD0,          # no sprites
               0xAD, 0x12, 0xD0, 0xC9, 0x00, 0xD0, 0xF9,        # wait raster line 0
               0xAD, 0x11, 0xD0, 0x29, 0xEF, 0x8D, 0x11, 0xD0,  # blank screen (DEN off next frame)
               0xAD, 0x12, 0xD0, 0xC9, 0x60, 0xD0, 0xF9])       # wait raster line $60
    if sprites:
        c += bytes([0xA2, 0x0F, 0xA9, 0x61, 0x9D, 0x00, 0xD0, 0xCA, 0xCA, 0x10, 0xF9,   # Y = $61
                    0xA9, 0xFF, 0x8D, 0x15, 0xD0])                                      # enable all
    return c + bytes([0xA9, 0x00, 0x8D, 0x0E, 0xDC,   # stop timer A
                      0xA9, 0xFF, 0x8D, 0x04, 0xDC, 0x8D, 0x05, 0xDC,
                      0xA2, 0x00, 0xA0, 0x00, 0xA9, 0x07,
                      0xA9, 0x11])                    # (A reloaded below)


def program(window, sprites):
    c = prologue(sprites)[:-2]
    c += bytes([0xA9, 0x11, 0x8D, 0x0E, 0xDC, 0xA9, 0x07])      # start timer, A = $07
    c += window
    c += bytes([0xAD, 0x04, 0xDC, 0x8D, 0x00, 0xC3, 0xAD, 0x05, 0xDC, 0x8D, 0x01, 0xC3,
                0xA9, 0x00, 0x8D, 0x15, 0xD0, 0xA9, 0x1B, 0x8D, 0x11, 0xD0,
                0xA9, 0x01, 0x8D, 0x02, 0xC3,           # done flag
                0x58, 0x60])                            # cli, rts
    return c


class Windows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = tempfile.mkdtemp()
        cls.port, _ = jiffy_compare.build_port(os.path.join(ROOT, "kernal", "jiffy"), cls.out)
        cls.lab = jt.read_labels(os.path.join(cls.out, "port.lbl"))

    def window(self, a, b):
        """Machine code from marker a up to and including the instruction at marker b."""
        s, e = self.lab[a], self.lab[b]
        _, mode, cyc, _ = jt.OPS[self.port[e - 0xE000]]
        end = e + jt.LENGTH[mode]
        code = self.port[s - 0xE000:end - 0xE000]
        return code, jt.walk(self.port, 0xE000, s, e)[0] + cyc

    def measure(self, video, code, sprites):
        with Vice(video=video) as v:
            v.memset(0x0334, bytes([0x07]) * 11)      # scratch vars: bus released, bank 3
            v.memset(BASE, program(code, sprites))
            v.memset(0xC302, b"\x00")
            v.type_line("SYS%d" % BASE)
            for _ in range(40):
                v.free_run(0.25)
                v.resume()
                if v.g(0xC302) == 1:
                    break
            self.assertEqual(v.g(0xC302), 1, "test program did not finish")
            lo, hi = v.memget(RESULT, RESULT + 1)
            return 0xFFFF - (lo | hi << 8)

    def check(self, a, b):
        code, expect = self.window(a, b)
        nops = bytes([0xEA]) * (expect // 2) if expect % 2 == 0 else bytes([0xEA]) * (expect // 2 - 1) + b"\xA5\x00"
        results = {}
        for video in ("pal", "ntsc"):
            ref = self.measure(video, nops, False)
            got = self.measure(video, code, False)
            spr = self.measure(video, code, True)
            results[video] = (got - ref, spr - ref)
            self.assertEqual(got - ref, 0, f"{a}->{b} {video}: {got - ref:+d} cycles vs static {expect}")
        print(f"\n{a}->{b}: static {expect} cycles; sprites off/on delta PAL {results['pal'][1]:+d}, "
              f"NTSC {results['ntsc'][1]:+d} cycles")

    @need
    def test_receive_edge_to_ack(self):
        self.check("JT_MK_T0", "JT_MK_ACK")

    @need
    def test_send_edge_to_slot4(self):
        self.check("JS_MK_T0", "JS_MK_SL4")


if __name__ == "__main__":
    unittest.main()
