#!/usr/bin/env python3
"""KERNAL-026 data and boundary matrix: LOAD, SAVE and sequential reads in headless VICE.

Covers all 256 byte values, repeating and alternating bit patterns, seeded random payloads,
page-boundary crossings, file sizes around the 254-byte sector payload, PRG load-address
boundaries, sequential-file block boundaries, the EOI flag on the final byte and repeated
transfers. Cells: stock 1541 drive always; JiffyDOS drive when JIFFY_DRIVE_ROM is set (else
SKIPPED). Run: make compat-test
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import compat  # noqa: E402
from compat import Cell, need_tools  # noqa: E402
from harness import ram, scenario as sc  # noqa: E402

BASE = 0x2000

PATTERNS = {
    "all256": sc.all_values()[:1024],
    "z00": sc.fill(0x00, 512), "ff": sc.fill(0xFF, 512),
    "p55": sc.fill(0x55, 512), "aa": sc.fill(0xAA, 512),
    "p0f": sc.fill(0x0F, 512), "f0": sc.fill(0xF0, 512),
    "p33": sc.fill(0x33, 512), "cc": sc.fill(0xCC, 512),
    "walk1": sc.walking(True, 600), "walk0": sc.walking(False, 600),
    "alt": sc.alternating(513),
    "rnd1": sc.seeded(1, 2048), "rnd5eed": sc.seeded(0x5EED, 2048),
    "rndc64": sc.seeded(0xC64, 2048),
}

# Size 0 (a PRG holding only its load address) is not covered: the stock 901227-03 KERNAL never
# returns to READY. on it, so there is no behaviour to pin down (docs/COMPAT_MATRIX.md).
SIZES = [1, 2, 253, 254, 255, 256, 257, 508, 509, 510, 511, 512, 513, 1024, 4096]

# (name, load address, size, canary margin after the end)
ADDRESSES = [
    ("a0801", 0x0801, 8, 16), ("a0334", 0x0334, 192, 8), ("a20ff", 0x20FF, 257, 16),
    ("a2100", 0x2100, 256, 16), ("a9f00", 0x9F00, 256, 0),   # ends exactly at $A000
    ("ac000", 0xC000, 0x0FF0, 16), ("ac100", 0xC0FF, 2, 16),
]

SEQ_SIZES = [253, 254, 255, 256, 257, 508, 509, 510]


def seq_read(v, name, n):
    """Read SEQ file `name` with GET#: data at $C000, ST after each byte at $C800."""
    v.erase(0xC000, 0xC000 + 2 * n + 0x900, 0xEE)
    # GET# is illegal in direct mode, so run it as a program. Entering a program line and RUN
    # both CLR (closing files): enter the line first, then OPEN, then GOTO.
    v.type_line("10FORI=0TON-1:GET#1,A$:POKE49152+I,ASC(A$+CHR$(0)):POKE51200+I,ST:NEXT")
    v.free_run(0.5)
    sc.run_command(v, f'N={n}:OPEN1,8,2,"{name},S,R"')
    sc.run_command(v, "GOTO10", budget=120)
    sc.run_command(v, "CLOSE1")
    return ram.read_ram(v, 0xC000, n), ram.read_ram(v, 0xC800, n)


class DataMatrix(Cell):
    def test_patterns_load(self):
        files = {f"P{i}": sc.prg(BASE, p) for i, p in enumerate(PATTERNS.values())}
        with self.session(files) as (v, _):
            for i, (label, p) in enumerate(PATTERNS.items()):
                with self.subTest(pattern=label):
                    self.load_checked(v, f"P{i}", BASE, p)

    def test_patterns_save_roundtrip(self):
        cases = [(f"S{i}", BASE, p) for i, p in enumerate(PATTERNS.values())]
        with self.session({}) as (v, img):
            got = self.save_files(v, img, cases)
        for (name, addr, p), label in zip(cases, PATTERNS):
            with self.subTest(pattern=label):
                data, why = got[name]
                self.assertIsNotNone(data, why)
                self.assertEqual(data[:2], bytes([addr & 0xFF, addr >> 8]))
                self.assertEqual(data[2:], p)

    def test_sizes_load(self):
        pay = {n: sc.seeded(n + 7, n) for n in SIZES}
        files = {f"Z{n}": sc.prg(BASE, pay[n]) for n in SIZES}
        with self.session(files) as (v, _):
            for n in SIZES:
                with self.subTest(size=n):
                    self.load_checked(v, f"Z{n}", BASE, pay[n])

    def test_sizes_save(self):
        sizes = [n for n in SIZES if n]
        cases = [(f"Y{n}", BASE, sc.seeded(n + 9, n)) for n in sizes]
        with self.session({}) as (v, img):
            got = self.save_files(v, img, cases)
        for (name, addr, p), n in zip(cases, sizes):
            with self.subTest(size=n):
                data, why = got[name]
                self.assertIsNotNone(data, why)
                self.assertEqual(data[2:], p)

    def test_load_address_boundaries(self):
        pay = {nm: sc.seeded(a, n) for nm, a, n, _ in ADDRESSES}
        # A BASIC program at $0801: LOAD relinks it, so it has to be a valid one ("10 END").
        pay["a0801"] = bytes([0x07, 0x08, 0x0A, 0x00, 0x80, 0x00, 0x00, 0x00])
        files = {nm.upper(): sc.prg(a, pay[nm]) for nm, a, n, _ in ADDRESSES}
        for nm, a, n, margin in ADDRESSES:
            with self.subTest(addr=hex(a)):
                if self.DRIVE == "jiffy" and a == 0x0334:
                    # JT_TERM ($0334) is KERNAL-020's scratch byte (kernal/jiffy/jiffy_vars.inc),
                    # so a JiffyDOS LOAD cannot target the start of the tape buffer.
                    continue
                # one session each: a LOAD above MEMSIZ leaves BASIC in an error state
                with self.session({nm.upper(): files[nm.upper()]}) as (v, _):
                    self.load_checked(v, nm.upper(), a, pay[nm], margin=margin)

    def test_relocated_load(self):
        # BASIC relinks the program at $0801 after LOAD, so start with a valid "10 END" line
        p = bytes([0x07, 0x08, 0x0A, 0x00, 0x80, 0x00, 0x00, 0x00]) + sc.seeded(77, 692)
        with self.session({"R": sc.prg(0x4000, p)}) as (v, _):
            ram.inject_ram(v, 0x07F1, bytes([sc.CANARY]) * (700 + 32))
            text, end = sc.load_at(v, "R", secondary=0)
            self.assertNotIn("ERROR", text)
            # secondary 0 loads to the BASIC start ($0801), not the file's address
            self.assertEqual(end, 0x0801 + 700)
            ok, msg = sc.guard_compare(v, 0x0801, p, margin=16)
            self.assertTrue(ok, msg)

    def test_repeated_loads(self):
        p = sc.seeded(4242, 1500)
        with self.session({"RP": sc.prg(BASE, p)}) as (v, _):
            for i in range(20):
                with self.subTest(repeat=i):
                    self.load_checked(v, "RP", BASE, p)

    def test_sequential_boundaries_and_eoi(self):
        pay = {n: sc.seeded(n * 3, n) for n in SEQ_SIZES}
        files = {f"Q{n},S": pay[n] for n in SEQ_SIZES}
        with self.session(files) as (v, _):
            for n in SEQ_SIZES:
                with self.subTest(size=n):
                    data, st = seq_read(v, f"Q{n}", n)
                    self.assertEqual(data, pay[n])
                    self.assertEqual(set(st[:-1]), {0}, "no status before the last byte")
                    self.assertEqual(st[-1], 0x40, "EOI (ST=64) on the final byte")

    def test_file_after_file(self):
        """Back-to-back files: one file's tail must not leak into the next."""
        a, b = sc.seeded(11, 300), sc.seeded(12, 511)
        with self.session({"A": sc.prg(BASE, a), "B": sc.prg(BASE + 0x800, b)}) as (v, _):
            self.load_checked(v, "A", BASE, a)
            self.load_checked(v, "B", BASE + 0x800, b)
            self.load_checked(v, "A", BASE, a)


@need_tools
class StockDriveData(DataMatrix, unittest.TestCase):
    DRIVE = "stock"


@need_tools
class JiffyDriveData(DataMatrix, unittest.TestCase):
    DRIVE = "jiffy"

    # KNOWN DEFECT (docs/COMPAT_MATRIX.md, "Findings"): with a JiffyDOS drive the jiffy-send
    # KERNAL drops a byte during GET#/CHRIN reads of a sequential file (a stock KERNAL with the
    # same drive reads it correctly). The matrix records it as an expected failure so it stays
    # visible; remove the decorator when the KERNAL is fixed.
    @unittest.expectedFailure
    def test_sequential_boundaries_and_eoi(self):
        super().test_sequential_boundaries_and_eoi()


if __name__ == "__main__":
    unittest.main(verbosity=2)
