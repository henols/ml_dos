#!/usr/bin/env python3
"""KERNAL-037: default device for LOAD/SAVE/VERIFY (build/defdev/kernal.bin, true 1541 in VICE).
See docs/DEFAULT_DEVICE.md.

Proves: with no default set LOAD behaves as stock; after `@8` LOAD, SAVE and VERIFY without a device
use device 8; an explicit device number (,8 / ,9 / ,4) always wins; `@0` returns to stock; STOCK and
the other configurations contain no defdev_ code.
Run: make defdev-test
"""
import os, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import config, disk  # noqa: E402
from harness.vice import Vice  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KERNAL = os.path.join(ROOT, "build", "defdev", "kernal.bin")
need = unittest.skipUnless(config.X64SC and config.C1541 and os.path.exists(KERNAL),
                           "x64sc, c1541 and build/defdev/kernal.bin (make defdev-config)")

PRG = disk.ramp_prg(0x0801, 16)
BODY = PRG[2:]
FA = 0xBA


def run(v, line, secs=4):
    v.type_line(line)
    v.free_run(secs)
    v.resume()
    return v.screen_text()


class DefaultDevice(unittest.TestCase):
    def with_vice(self, fn):
        with tempfile.TemporaryDirectory() as d:
            img = os.path.join(d, "d.d64")
            disk.make_disk(img, PRG, "hello")
            v = Vice(disk=img, kernal=KERNAL)
            try:
                return fn(v)
            finally:
                v.close()

    def loaded(self, v):
        # BASIC relinks the program after LOAD and rewrites the first two bytes (the link pointer)
        return bytes(v.memget(0x0803, 0x0801 + len(BODY) - 1)) == BODY[2:]

    @need
    def test_unset_is_stock(self):
        def go(v):
            run(v, 'LOAD"HELLO"')
            return self.loaded(v), v.memget(FA, FA)[0]
        loaded, fa = self.with_vice(go)
        self.assertFalse(loaded)
        self.assertEqual(fa, 1)

    @need
    def test_default_load(self):
        def go(v):
            run(v, "@8", 2)
            run(v, 'LOAD"HELLO"')
            return self.loaded(v), v.memget(FA, FA)[0]
        loaded, fa = self.with_vice(go)
        self.assertTrue(loaded)
        self.assertEqual(fa, 8)

    @need
    def test_default_save_and_verify(self):
        def go(v):
            run(v, "@8", 2)
            v.type_line("10 REM X")
            v.free_run(1)
            run(v, 'SAVE"NEW"', 6)
            a = run(v, 'VERIFY"NEW"', 6)
            b = run(v, "@$", 5)
            return a, b
        a, b = self.with_vice(go)
        self.assertIn("VERIFYING", a.upper())
        self.assertNotIn("ERROR", a.upper())
        self.assertIn('"NEW"', b.upper())

    @need
    def test_explicit_device_wins(self):
        def go(v):
            run(v, "@8", 2)
            a = run(v, 'LOAD"HELLO",9')
            fa9 = v.memget(FA, FA)[0]
            ok9 = self.loaded(v)
            b = run(v, 'SAVE"X",4')
            return a, fa9, ok9, b, v.memget(FA, FA)[0]
        a, fa9, ok9, b, fa4 = self.with_vice(go)
        self.assertIn("DEVICE NOT PRESENT", a.upper())
        self.assertEqual(fa9, 9)
        self.assertFalse(ok9)
        self.assertIn("DEVICE NOT PRESENT", b.upper())
        self.assertEqual(fa4, 4)

    @need
    def test_explicit_8_without_default(self):
        def go(v):
            run(v, 'LOAD"HELLO",8')
            return self.loaded(v)
        self.assertTrue(self.with_vice(go))

    @need
    def test_at_zero_resets_default(self):
        def go(v):
            run(v, "@8", 2)
            run(v, "@0", 2)
            run(v, 'LOAD"HELLO"')
            return self.loaded(v), v.memget(0x0313, 0x0313)[0]
        loaded, dev = self.with_vice(go)
        self.assertFalse(loaded)
        self.assertEqual(dev, 0)


class NoLeak(unittest.TestCase):
    def test_defdev_only_in_defdev_build(self):
        found = {}
        for cfg in ("wedge", "jiffy", "jiffy-send", "notape"):
            p = os.path.join(ROOT, "build", cfg, "rom.lbl")
            if os.path.exists(p):
                with open(p) as f:
                    found[cfg] = "defdev_" in f.read()
        for cfg, has in found.items():
            self.assertFalse(has, cfg)
        p = os.path.join(ROOT, "build", "defdev", "rom.lbl")
        if os.path.exists(p):
            with open(p) as f:
                self.assertIn("defdev_load", f.read())


if __name__ == "__main__":
    unittest.main()
