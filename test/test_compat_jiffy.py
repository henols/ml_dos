"""KERNAL-026: prove which IEC protocol a transfer really used.

Counting (non-stopping) VICE checkpoints sit on the JiffyDOS routines of the jiffy-send KERNAL:
JT_RX (fast receive, one hit per byte) and JS_TX (fast send, one hit per byte). With a JiffyDOS
drive the whole transfer must go through them; with a stock drive neither may run (standard
fallback). Cells that need the JiffyDOS drive ROM are SKIPPED without JIFFY_DRIVE_ROM.
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from compat import Cell, need_tools, labels  # noqa: E402
from harness import disk, ram, scenario as sc  # noqa: E402

BASE = 0x2000
N = 1500


class Protocol(Cell):
    def counters(self, v):
        lb = labels()
        return {k: v.count_exec(lb[k]) for k in ("JT_RX", "JS_TX")}

    def delta(self, v, ctr, before=None):
        now = {k: v.hits(n) for k, n in ctr.items()}
        return now if before is None else {k: now[k] - before[k] for k in now}

    def test_load_protocol(self):
        p = sc.seeded(11, N)
        with self.session({"A": sc.prg(BASE, p)}) as (v, _):
            ctr = self.counters(v)
            b = self.delta(v, ctr)
            self.load_checked(v, "A", BASE, p)
            d = self.delta(v, ctr, b)
            if self.DRIVE == "jiffy":
                self.assertGreaterEqual(d["JT_RX"], N, "fast receive not used for every byte")
            else:
                self.assertEqual(d["JT_RX"], 0, "fast receive used with a stock drive")
            # JS_TX may run for the OPEN/filename handshake, but never for the payload
            self.assertLess(d["JS_TX"], 16)

    def test_save_protocol(self):
        p = sc.seeded(12, N)
        with self.session({}) as (v, img):
            ctr = self.counters(v)
            b = self.delta(v, ctr)
            ram.inject_ram(v, BASE, p)
            text = sc.save_range(v, "S", BASE, BASE + N)
            self.assertNotIn("ERROR", text, text)
            d = self.delta(v, ctr, b)          # before quit_flush ends the VICE session
            v.quit_flush()
            data, why = disk.read_disk_file(img, "S")
            self.assertEqual(data[2:] if data else data, p, why)
            if self.DRIVE == "jiffy":
                self.assertGreaterEqual(d["JS_TX"], N, "fast send not used for every byte")
            else:
                self.assertEqual(d["JS_TX"], 0, "fast send used with a stock drive")

    def test_protocol_selection_per_device(self):
        """Drive 8 uses the cell's protocol, a stock drive 9 always the standard one."""
        a, b9 = sc.seeded(13, N), sc.seeded(14, N)
        with tempfile.TemporaryDirectory() as d:
            img9 = os.path.join(d, "d9.d64")
            sc.make_multi_disk(img9, {"B": sc.prg(BASE + 0x1000, b9)})
            extra = sc.DRIVE9_ARGS + ["-9", img9]
            with self.session({"A": sc.prg(BASE, a)}, extra=extra) as (v, _):
                ctr = self.counters(v)
                for _ in range(2):
                    b = self.delta(v, ctr)
                    self.load_checked(v, "A", BASE, a)
                    d8 = self.delta(v, ctr, b)
                    ram.inject_ram(v, BASE + 0x1000 - 16, bytes([sc.CANARY]) * (N + 32))
                    b = self.delta(v, ctr)
                    text, end = sc.load_at(v, "B", dev=9)
                    d9 = self.delta(v, ctr, b)
                    self.assertNotIn("ERROR", text, text)
                    ok, msg = sc.guard_compare(v, BASE + 0x1000, b9)
                    self.assertTrue(ok, msg)
                    self.assertEqual(d9["JT_RX"], 0, "fast receive used for stock drive 9")
                    self.assertFalse(v.g(0x9E) & 0x80, "JFLAG still set after a stock drive")
                    if self.DRIVE == "jiffy":
                        self.assertGreaterEqual(d8["JT_RX"], N)
                    else:
                        self.assertEqual(d8["JT_RX"], 0)


def cells():
    out = {}
    for drive in ("stock", "jiffy"):
        for video in ("pal", "ntsc"):
            name = f"Protocol{drive.capitalize()}{video.upper()}"
            out[name] = need_tools(type(name, (Protocol, unittest.TestCase),
                                        {"DRIVE": drive, "VIDEO": video}))
    return out


globals().update(cells())

if __name__ == "__main__":
    unittest.main(verbosity=2)
