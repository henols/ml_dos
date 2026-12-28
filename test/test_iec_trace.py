#!/usr/bin/env python3
"""KERNAL-027: decoder and comparison tests on synthetic IEC traces (no VICE, no proprietary ROM).

The traces are built from the documented protocol (docs/JIFFYDOS.md 3, 5.4, 6.3). Classification
must not depend on elapsed time: every test of structure is repeated with the timestamps scaled.
Run: python3 test/test_iec_trace.py -v
"""
import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import iec_decode as D  # noqa: E402
import iec_trace as T  # noqa: E402

ATN, CLK, DATA, CLK_IN, DATA_IN = D.ATN, D.CLK, D.DATA, D.CLK_IN, D.DATA_IN


class Tr:
    """Builds a host-side $DD00 trace with a running cycle counter."""

    def __init__(self, bank=3):
        self.ev, self.t, self.bank = [], 1000, bank

    def _add(self, op, val, dt):
        self.t += dt
        self.ev.append({"cyc": self.t, "side": "host", "op": op, "addr": D.HOST, "val": val, "pc": 0xEE00})

    def w(self, val, dt=6):
        self._add("w", val | self.bank, dt)

    def r(self, val, dt=4):
        self._add("r", val | self.bank, dt)

    def atn_byte(self, cmd, probe=None):
        """Standard ATN byte; probe None = no poll loop, False = poll all high (miss), True = hit."""
        self.w(ATN | CLK)
        self.w(ATN, 40)
        for k in range(8):
            bit = (cmd >> k) & 1
            if k == 7 and probe is not None:
                for n in range(8):
                    low = probe and 2 <= n <= 4
                    self.r(0 if low else DATA_IN, 13)
            self.w(ATN | CLK | (0 if bit else DATA), 20)
            self.w(ATN | (0 if bit else DATA), 20)

    def frame(self, cmd, probe):
        self.w(ATN | CLK)
        self.atn_byte(cmd, probe)
        self.w(CLK | DATA)  # ATN released

    def fast_rx(self, byte, eoi=False, scale=1):
        self.w(0xC4 & ~3, 100)
        base = self.t
        pairs = [(byte >> (2 * k)) & 3 for k in range(4)]
        for off, p in zip((16, 26, 36, 48), pairs):
            self.t = base + off * scale - 4
            self.r((CLK_IN if p & 1 else 0) | (DATA_IN if p & 2 else 0), 4)
        self.t = base + 59 * scale - 4
        self.r(CLK_IN if eoi else DATA_IN, 4)
        self.t = base + 63 * scale - 6
        self.w(0xE4 & ~3, 6)

    def fast_tx(self, byte, eoi=False, scale=1):
        self.r(DATA_IN, 20)             # host waits for the device to release DATA
        base = self.t + 100
        self.t = base - 6
        self.w(0xC4 & ~3, 6)
        base = self.t
        for off, (cb, db) in zip((11, 23, 35, 47), ((4, 5), (6, 7), (3, 1), (2, 0))):
            self.t = base + off * scale - 6
            self.w((((byte >> cb) & 1) << 4) | (((byte >> db) & 1) << 5), 6)
        if eoi:
            self.t = base + 60 * scale - 6
            self.w(0, 6)
            self.t = base + 78 * scale - 6
        else:
            self.t = base + 61 * scale - 6
        self.w(DATA, 6)


def dec(tr):
    return D.decode(tr.ev)


def kinds(d):
    return [g["kind"] for g in d["groups"]]


def jiffy_session(scale=1):
    t = Tr()
    t.frame(0x48, True)
    t.fast_rx(0xA5, scale=scale)
    t.fast_rx(0x3C, eoi=True, scale=scale)
    return t


class DecoderTests(unittest.TestCase):
    def test_negotiation_hit_miss_and_absent(self):
        for probe, res in ((True, "jiffy"), (False, "stock"), (None, "no_probe")):
            t = Tr()
            t.frame(0x48, probe)
            neg = [g for g in dec(t)["groups"] if g["kind"] == "negotiation"]
            self.assertEqual([g["result"] for g in neg], [res])

    def test_fast_receive_all_values_and_eoi(self):
        t = Tr()
        t.frame(0x48, True)
        for b in range(256):
            t.fast_rx(b, eoi=(b == 255))
        d = dec(t)
        rx = [g for g in d["groups"] if g["kind"] == "fast_rx"]
        self.assertEqual([g["val"] for g in rx], list(range(256)))
        self.assertEqual([g["terminal"] for g in rx], ["more"] * 255 + ["eoi"])
        self.assertEqual(d["findings"], [])

    def test_fast_send_all_values_and_eoi(self):
        t = Tr()
        t.frame(0x28, True)
        for b in range(256):
            t.fast_tx(b, eoi=(b % 2 == 1))
        d = dec(t)
        tx = [g for g in d["groups"] if g["kind"] == "fast_tx"]
        self.assertEqual([g["val"] for g in tx], list(range(256)))
        self.assertEqual([g["eoi"] for g in tx], [b % 2 == 1 for b in range(256)])
        self.assertEqual(d["findings"], [])

    def test_classification_independent_of_time(self):
        base = D.strip_time(dec(jiffy_session(1)))
        for scale in (0.5, 3, 10):
            t = jiffy_session(scale)
            for e in t.ev:           # also stretch the whole trace
                e["cyc"] = int(e["cyc"] * scale)
            self.assertEqual(D.strip_time(dec(t)), base, scale)

    def test_slow_trace_is_still_fast_but_out_of_tolerance(self):
        d = dec(jiffy_session(3))
        self.assertIn("fast_rx", kinds(d))
        self.assertTrue(D.timing_report(d))
        self.assertEqual(D.timing_report(dec(jiffy_session(1))), [])

    def test_fast_without_negotiation_is_detected(self):
        t = Tr()
        t.frame(0x48, False)
        t.fast_rx(0x11)
        self.assertIn("fast_without_negotiation", [f["kind"] for f in dec(t)["findings"]])

    def test_standard_send_after_hit_is_detected(self):
        t = Tr()
        t.frame(0x28, True)
        t.w(CLK | DATA)
        t.w(CLK)
        for k in range(9):
            t.w(CLK, 20)
            t.w(0, 20)
        self.assertIn("negotiated_but_standard", [f["kind"] for f in dec(t)["findings"]])

    def test_bad_terminal_sample(self):
        t = Tr()
        t.frame(0x48, True)
        t.w(0xC4 & ~3, 100)
        for _ in range(4):
            t.r(CLK_IN | DATA_IN)
        t.r(CLK_IN | DATA_IN)
        t.w(0xE4 & ~3)
        self.assertIn("bad_terminal", [f["kind"] for f in dec(t)["findings"]])

    def test_bad_eoi_marker_and_bank_change(self):
        t = Tr()
        t.frame(0x28, True)
        t.fast_tx(0x55, eoi=True)
        t.ev[-2]["val"] |= DATA              # EOI marker leaves DATA asserted
        t.ev[-4]["val"] ^= 1                 # a slot changes the VIC bank bits
        found = [f["kind"] for f in dec(t)["findings"]]
        self.assertIn("bad_eoi_marker", found)
        self.assertIn("bank_changed", found)

    def test_standard_byte_value(self):
        t = Tr()
        t.frame(0x3F, None)
        d = dec(t)
        self.assertEqual([g["val"] for g in d["groups"] if g["kind"] == "atn_byte"], [0x3F])

    def test_compare(self):
        a, b = dec(jiffy_session(1)), dec(jiffy_session(1))
        self.assertEqual(D.compare(a, b), [])
        slow = dec(jiffy_session(3))
        self.assertEqual(D.compare(a, slow, timing=False), [])
        self.assertTrue(D.compare(a, slow))
        t = Tr()
        t.frame(0x48, True)
        t.fast_rx(0xA4)
        t.fast_rx(0x3C, eoi=True)
        self.assertTrue(D.compare(a, dec(t), timing=False))

    def test_deterministic_output(self):
        a = json.dumps(dec(jiffy_session()), sort_keys=True)
        self.assertEqual(a, json.dumps(dec(jiffy_session()), sort_keys=True))

    def test_stock_trace_has_no_negotiation(self):
        t = Tr()
        t.frame(0x48, None)
        t.frame(0x60, None)
        d = dec(t)
        self.assertNotIn("jiffy", [g.get("result") for g in d["groups"]])
        self.assertEqual(d["findings"], [])


class FormatAndCliTests(unittest.TestCase):
    LOG = (
        "#1 (Trace store dd00) 100/$a\n"
        ".C:ee93  8D 00 DD    STA $DD00 - A:57 X:00 Y:00 SP:f6 ..-....Z  120\n"
        "#2 (Trace load dd00) 100/$b\n"
        ".C:ee8e  AD 00 DD    LDA $DD00 - A:47 X:00 Y:00 SP:f6 ..-....Z  130\n"
        ">C:dd00  97\n"
    )

    def test_parse_log(self):
        ev = T.parse_log(self.LOG.splitlines())
        self.assertEqual([(e["op"], e["val"]) for e in ev], [("w", 0x57), ("r", 0x97)])

    def test_cli_exit_codes(self):
        tool = os.path.join(ROOT, "tools", "iec_decode.py")
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "t.jsonl")
            T.write_jsonl(jiffy_session().ev, p)
            r = subprocess.run([sys.executable, tool, "decode", p], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(json.loads(r.stdout)["timing_out_of_tolerance"], [])
            r = subprocess.run([sys.executable, tool, "compare", p, p], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0)
            r = subprocess.run([sys.executable, tool, "decode", os.path.join(d, "none")],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 2)
            self.assertIn("SKIPPED", r.stderr)


if __name__ == "__main__":
    unittest.main()
