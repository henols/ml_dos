#!/usr/bin/env python3
"""Static public-API conformance of every built KERNAL image (KERNAL-025). No emulator.

Checks the jump table $FF81-$FFF3, the hardware vectors, the default RAM vectors (vectss)
and the signature bytes of each image against the stock 901227-03 baseline, and that the
table in docs/KERNAL_API.md matches the ROM. Images that are not built are skipped.
The behavioural part (registers, flags, stack, RAM vectors, IRQ/NMI) is test/api_suite.py.
"""
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = 0xE000
IMAGES = {
    "STOCK": os.path.join(ROOT, "kernal.bin"),
    "JIFFY": os.path.join(ROOT, "build", "jiffy", "kernal.bin"),
    "JIFFY_SEND": os.path.join(ROOT, "build", "jiffy-send", "kernal.bin"),
}
VECTSS = 0xFD30     # default RAM vectors $0314-$0333 (32 bytes), copied by RESTOR/VECTOR
JMP_ABS, JMP_IND = 0x4C, 0x6C

# The public entry points: address -> (name, RAM vector slot or None). The slot is the
# indirect JMP operand for the calls an application can hook through $0314-$0333.
API = {
    0xFF81: ("CINT", None), 0xFF84: ("IOINIT", None), 0xFF87: ("RAMTAS", None),
    0xFF8A: ("RESTOR", None), 0xFF8D: ("VECTOR", None), 0xFF90: ("SETMSG", None),
    0xFF93: ("SECOND", None), 0xFF96: ("TKSA", None), 0xFF99: ("MEMTOP", None),
    0xFF9C: ("MEMBOT", None), 0xFF9F: ("SCNKEY", None), 0xFFA2: ("SETTMO", None),
    0xFFA5: ("ACPTR", None), 0xFFA8: ("CIOUT", None), 0xFFAB: ("UNTLK", None),
    0xFFAE: ("UNLSN", None), 0xFFB1: ("LISTEN", None), 0xFFB4: ("TALK", None),
    0xFFB7: ("READST", None), 0xFFBA: ("SETLFS", None), 0xFFBD: ("SETNAM", None),
    0xFFC0: ("OPEN", 0x031A), 0xFFC3: ("CLOSE", 0x031C), 0xFFC6: ("CHKIN", 0x031E),
    0xFFC9: ("CHKOUT", 0x0320), 0xFFCC: ("CLRCHN", 0x0322), 0xFFCF: ("CHRIN", 0x0324),
    0xFFD2: ("CHROUT", 0x0326), 0xFFD5: ("LOAD", None), 0xFFD8: ("SAVE", None),
    0xFFDB: ("SETTIM", None), 0xFFDE: ("RDTIM", None), 0xFFE1: ("STOP", 0x0328),
    0xFFE4: ("GETIN", 0x032A), 0xFFE7: ("CLALL", 0x032C), 0xFFEA: ("UDTIM", None),
    0xFFED: ("SCREEN", None), 0xFFF0: ("PLOT", None), 0xFFF3: ("IOBASE", None),
}
# LOAD and SAVE jump to the routine that does `jmp ($0330)` / `jmp ($0332)` themselves.
LOAD_SAVE_VECTORS = {0xFFD5: 0x0330, 0xFFD8: 0x0332}

# Entries the issue names explicitly.
NAMED = ["SECOND", "TKSA", "ACPTR", "CIOUT", "UNTLK", "UNLSN", "LISTEN", "TALK", "READST",
         "SETLFS", "SETNAM", "OPEN", "CLOSE", "CHKIN", "CHKOUT", "CLRCHN", "CHRIN", "CHROUT",
         "LOAD", "SAVE", "STOP", "GETIN", "CLALL"]

# Image bytes that may differ from the stock image in the API area ($FF80-$FFFF).
# Keyed by config name; empty = none. A deviation must also be listed in docs/KERNAL_API.md.
ALLOWED_API_DEVIATIONS = {"STOCK": set(), "JIFFY": set(), "JIFFY_SEND": set()}


def read_baseline():
    table, vectors = {}, {}
    with open(os.path.join(ROOT, "baseline", "kernal-jumptable.txt")) as f:
        for line in f:
            line = line.split("#")[0].split()
            if len(line) != 2:
                continue
            addr, data = int(line[0], 16), bytes.fromhex(line[1])
            (table if len(data) == 3 else vectors)[addr] = data
    return table, vectors


def read_entry_points():
    out = {}
    with open(os.path.join(ROOT, "baseline", "entry-points.txt")) as f:
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            key, _, value = line.partition(" ")
            out[key.strip()] = value.strip()
    return out


def load(path):
    with open(path, "rb") as f:
        return f.read()


def at(image, addr, n=1):
    return image[addr - BASE:addr - BASE + n]


TABLE, VECTORS = read_baseline()
ENTRY_POINTS = read_entry_points()


class BaselineTests(unittest.TestCase):
    def test_api_table_is_the_baseline_table(self):
        self.assertEqual(sorted(API), sorted(TABLE))

    def test_named_entries_exist_in_api(self):
        names = {name for name, _ in API.values()}
        self.assertTrue(set(NAMED) <= names)
        self.assertEqual(len(NAMED), 23)

    def test_baseline_indirection_is_as_documented(self):
        for addr, (name, slot) in API.items():
            data = TABLE[addr]
            if slot is not None:
                self.assertEqual(data, bytes([JMP_IND, slot & 0xFF, slot >> 8]), name)
            else:
                self.assertEqual(data[0], JMP_ABS, name)


class ImageTests(unittest.TestCase):
    pass


def make_tests(config, path):
    def test_size(self):
        self.assertEqual(len(load(path)), 8192)

    def test_jump_table(self):
        image = load(path)
        for addr, expect in sorted(TABLE.items()):
            name = API[addr][0]
            self.assertEqual(at(image, addr, 3), expect,
                             "%s %s $%04X differs from stock" % (config, name, addr))

    def test_table_gaps_and_signature(self):
        image, stock = load(path), load(IMAGES["STOCK"])
        # $FF80 is the KERNAL version byte, $FFF6-$FFF9 the cartridge/ID bytes: unchanged.
        for lo, hi in ((0xFF80, 0xFF81), (0xFFF6, 0xFFFA)):
            self.assertEqual(at(image, lo, hi - lo), at(stock, lo, hi - lo), "%s $%04X" % (config, lo))

    def test_hardware_vectors(self):
        image = load(path)
        for addr, expect in sorted(VECTORS.items()):
            self.assertEqual(at(image, addr, 2), expect, "%s vector $%04X" % (config, addr))

    def test_default_ram_vectors(self):
        image = load(path)
        want = bytes.fromhex(ENTRY_POINTS["vectss"])
        self.assertEqual(len(want), 32)
        self.assertEqual(at(image, VECTSS, 32), want, config + " vectss")
        # every default vector points into the ROM
        for i in range(0, 32, 2):
            target = want[i] | want[i + 1] << 8
            self.assertGreaterEqual(target, BASE, "vector $%04X" % (0x0314 + i))

    def test_ram_vector_targets_in_image_are_code(self):
        # Each default RAM vector must land on an instruction start that is not an erased byte.
        image = load(path)
        for i in range(0, 32, 2):
            target = at(image, VECTSS + i, 1)[0] | at(image, VECTSS + i + 1, 1)[0] << 8
            if target >= BASE:
                self.assertNotEqual(at(image, target, 1), b"\xff",
                                    "%s vector $%04X -> $%04X is erased" % (config, 0x0314 + i, target))

    def test_load_save_resolve_to_ram_vectors(self):
        # $FFD5/$FFD8 jump into ROM routines which must end in the indirect jump.
        image = load(path)
        for entry, slot in LOAD_SAVE_VECTORS.items():
            target = int.from_bytes(at(image, entry + 1, 2), "little")
            window = at(image, target, 24)
            self.assertIn(bytes([0x6C, slot & 0xFF, slot >> 8]), window,
                          "%s %s does not go through ($%04X)" % (config, API[entry][0], slot))

    def test_no_api_deviation_from_stock(self):
        image, stock = load(path), load(IMAGES["STOCK"])
        diff = {BASE + i for i in range(0x1F80, 0x2000) if image[i] != stock[i]}
        self.assertEqual(diff, ALLOWED_API_DEVIATIONS[config],
                         "%s: unlisted differences in $FF80-$FFFF" % config)

    for fn in (test_size, test_jump_table, test_table_gaps_and_signature, test_hardware_vectors,
               test_default_ram_vectors, test_ram_vector_targets_in_image_are_code,
               test_load_save_resolve_to_ram_vectors, test_no_api_deviation_from_stock):
        name = "test_%s_%s" % (config.lower(), fn.__name__[5:])
        setattr(ImageTests, name,
                unittest.skipUnless(os.path.exists(path), "%s not built" % path)(fn))


for _config, _path in IMAGES.items():
    make_tests(_config, _path)


class DocTests(unittest.TestCase):
    DOC = os.path.join(ROOT, "docs", "KERNAL_API.md")

    @unittest.skipUnless(os.path.exists(DOC), "docs/KERNAL_API.md missing")
    def test_doc_table_matches_rom(self):
        text = open(self.DOC).read()
        rows = {}
        for m in re.finditer(r"^\|\s*`\$([0-9A-F]{4})`\s*\|\s*([A-Z]+)\s*\|", text, re.M):
            rows[int(m.group(1), 16)] = m.group(2)
        self.assertEqual(rows, {a: n for a, (n, _) in API.items()})
        for name in NAMED:
            self.assertIn(name, rows.values())


if __name__ == "__main__":
    unittest.main()
