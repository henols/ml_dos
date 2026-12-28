"""Host test for the fast IEC send (KERNAL-021): encoding tables, isour splice, ROM layout.

Needs build/jiffy-send/ (make jiffy-send-config). Decodes the four $DD00 slot values that
JS_PREP derives from BSOUR (formula mirrored from kernal/jiffy/jiffy_send.s, tables read from the
built ROM) and checks that all 256 byte values round-trip in all four VIC banks.
"""
import os, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
B = os.path.join(ROOT, 'build/jiffy-send')


def load():
    rom = open(os.path.join(B, 'kernal.bin'), 'rb').read()
    lbl = {}
    for ln in open(os.path.join(B, 'rom.lbl')):
        p = ln.split()
        lbl[p[2].lstrip('.')] = int(p[1], 16)
    return rom, lbl


ROM, LBL = load()
at = lambda a, n=1: ROM[a - 0xE000:a - 0xE000 + n]


def slots(byte, bank):
    t3 = at(LBL['JS_T3'], 16)
    t4 = at(LBL['JS_T4'], 16)
    edge = 0x04 | bank
    n = byte & 0x0F
    return [(byte & 0x30) | edge, ((byte >> 2) & 0x30) | edge,
            (t3[n] & 0x30) | edge, (t4[n] & 0x30) | edge]


def decode(s):
    """Slot values -> byte (CLK/DATA bit pairs: b4/b5, b6/b7, b3/b1, b2/b0 of the byte)."""
    bit = lambda v, n: (v >> n) & 1
    r = 0
    for (slot, clk, data), (cb, db) in zip(zip(s, (4, 4, 4, 4), (5, 5, 5, 5)),
                                           ((4, 5), (6, 7), (3, 1), (2, 0))):
        r |= bit(slot, clk) << cb | bit(slot, data) << db
    return r


class Send(unittest.TestCase):
    def test_all_values_all_banks(self):
        for bank in range(4):
            for b in range(256):
                s = slots(b, bank)
                self.assertEqual(decode(s), b, (b, bank))
                for v in s:
                    self.assertEqual(v & 0x03, bank)      # VIC bank preserved
                    self.assertEqual(v & 0x08, 0)         # ATN never asserted
                    self.assertEqual(v & 0xC0, 0)         # input bits not driven

    def test_splice(self):
        # isour: sei ; jmp JS_ENTRY ; isour_go (stock continues at the old jsr-datahi successor)
        self.assertEqual(at(LBL['isour'], 1), b'\x78')
        e = LBL['JS_ENTRY']
        self.assertEqual(at(LBL['isour'] + 1, 3), bytes([0x4C, e & 255, e >> 8]))
        self.assertEqual(LBL['isour_go'], LBL['isour'] + 4)

    def test_layout(self):
        self.assertEqual(len(ROM), 8192)
        tx = LBL['JS_TX']
        self.assertEqual(tx >> 8, (tx + 0x5C) >> 8, 'JS_TX must not cross a page')

    def test_command_and_unarmed_fall_back(self):
        # JS_ENTRY: lda JFLAG / bmi armed / jmp JS_GATE ; armed: lda D2PRA / and #8 / bne -> gate
        e = LBL['JS_ENTRY']
        self.assertEqual(at(e, 1), b'\xA5')
        self.assertEqual(at(e + 2, 1), b'\x30')
        self.assertEqual(at(e + 4, 3), bytes([0x4C, LBL['JS_GATE'] & 255, LBL['JS_GATE'] >> 8]))
        self.assertEqual(at(LBL['JS_ARMED'], 5), bytes([0xAD, 0x00, 0xDD, 0x29, 0x08]))

    def test_timeout_exit(self):
        # JS_ENTRY ends in lda #1 / jmp JE_RECOVER (ST=1 write timeout, bus released, pending byte
        # dropped; KERNAL-024)
        f = LBL["JE_RECOVER"]
        end = LBL['JS_BUSY'] + 10
        self.assertEqual(at(end, 5), bytes([0xA9, 0x01, 0x4C, f & 255, f >> 8]))


if __name__ == '__main__':
    unittest.main()
