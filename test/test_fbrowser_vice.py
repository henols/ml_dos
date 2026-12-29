#!/usr/bin/env python3
"""KERNAL-041: file browser PRG (build/fbrowser/fb.prg) on a true 1541 in VICE. See docs/FILE_BROWSER.md.

Cases: F-1 listing, F-2 large listing + paging, F-4 device switching, F-5 PRG load and run,
F-5b non-BASIC PRG gives a SYS hint, F-6 SEQ file feedback, F-7 image on a plain 1541 (no CD support),
F-8 RUN/STOP quits. Runs on the stock KERNAL and on build/wedge, build/jiffy when present.
Run: make fbrowser-test
"""
import os, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import config, disk  # noqa: E402
from harness.vice import Vice  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRG = os.path.join(ROOT, "build", "fbrowser", "fb.prg")
KERNALS = [k for k in (config.stock_kernal(),
                       os.path.join(ROOT, "build", "wedge", "kernal.bin"),
                       os.path.join(ROOT, "build", "jiffy", "kernal.bin")) if k and os.path.exists(k)]
need = unittest.skipUnless(config.X64SC and config.C1541 and os.path.exists(PRG) and KERNALS,
                           "x64sc, c1541, build/fbrowser/fb.prg and a KERNAL image")

KEYBUF, KEYLEN = 0x0277, 0xC6
HELLO = bytes([0x01, 0x08, 0x0F, 0x08, 0x0A, 0x00, 0x99, 0x22]) + b"HELLOFB" + bytes([0x22, 0x00, 0x00, 0x00])


class Session:
    def __init__(self, kernal, files):
        """files: list of (dos name, bytes) written to a fresh D64 named BROWSEDISK."""
        self.d = tempfile.TemporaryDirectory()
        self.img = os.path.join(self.d.name, "b.d64")
        disk.make_disk(self.img, b"", "browsedisk")
        args = ["-attach", self.img]
        for i, (name, data) in enumerate(files):
            tmp = os.path.join(self.d.name, "f%d" % i)
            with open(tmp, "wb") as f:
                f.write(data)
            args += ["-write", tmp, name]
        if files:
            disk._c1541(*args)
        self.v = Vice(disk=self.img, kernal=kernal)
        with open(PRG, "rb") as f:
            body = f.read()[2:]
        self.v.memset(0x0801, body)
        self.v.type_line("SYS 2061")
        self.v.free_run(3)

    def keys(self, data, secs=1.5):
        for i in range(0, len(data), 8):
            ch = bytes(data[i:i + 8])
            self.v.memset(KEYBUF, ch)
            self.v.memset(KEYLEN, bytes([len(ch)]))
            self.v.free_run(secs)
        self.v.resume()

    def screen(self):
        return self.v.screen_text().upper()

    def close(self):
        self.v.close()
        self.d.cleanup()


def many(n):
    return [("file%03d" % i, b"\x01\x08\x00") for i in range(n)]


class Browser:
    kernal = None

    def session(self, files):
        s = Session(self.kernal, files)
        self.addCleanup(s.close)
        return s

    @need
    def test_listing(self):
        s = self.session([("alpha", b"\x01\x08\x00"), ("beta", b"\x01\x08\x00")])
        scr = s.screen()
        self.assertIn("DEV 8  BROWSEDISK", scr)
        self.assertIn("ALPHA", scr)
        self.assertIn("BETA", scr)
        self.assertIn("PRG", scr)
        self.assertIn("2 FILES", scr)

    @need
    def test_empty_disk(self):
        scr = self.session([]).screen()
        self.assertIn("DEV 8  BROWSEDISK", scr)
        self.assertIn("0 FILES", scr)

    @need
    def test_large_listing_paging(self):
        s = self.session(many(100))
        scr = s.screen()
        self.assertIn("FILE000", scr)
        self.assertNotIn("FILE099", scr)
        self.assertIn("100 FILES", scr)
        s.keys([0x85] * 5)           # F1: page down to the end
        scr = s.screen()
        self.assertIn("FILE099", scr)
        self.assertNotIn("FILE000", scr)
        s.keys([0x13])               # HOME
        self.assertIn("FILE000", s.screen())

    @need
    def test_cursor_scroll(self):
        s = self.session(many(30))
        s.keys([0x11] * 25)          # CRSR down past the last visible row
        scr = s.screen()
        self.assertIn("FILE025", scr)
        self.assertNotIn("FILE000", scr)

    @need
    def test_load_and_run_basic(self):
        s = self.session([("hello", HELLO)])
        s.keys([0x0D], 4)
        scr = s.screen()
        self.assertIn("HELLOFB", scr.replace('"', ""))
        self.assertNotIn("DEV 8", scr)

    @need
    def test_nonbasic_prg_gives_sys_hint(self):
        s = self.session([("code", b"\x00\xc0\x60")])
        s.keys([0x0D], 4)
        scr = s.screen()
        self.assertIn("SYS 49152", scr)

    @need
    def test_seq_file_feedback(self):
        s = self.session([("notes,s", b"HELLO")])
        scr = s.screen()
        self.assertIn("SEQ", scr)
        s.keys([0x0D])
        self.assertIn("CANNOT RUN SEQ FILE", s.screen())

    @need
    def test_image_on_plain_1541(self):
        s = self.session([("game.d64", b"\x01\x08\x00")])
        s.keys([0x0D])
        self.assertIn("MOUNT NOT SUPPORTED BY DEVICE", s.screen())

    @need
    def test_device_not_present_keeps_listing(self):
        s = self.session([("alpha", b"\x01\x08\x00")])
        s.keys([0x44, 0x39, 0x0D], 2.5)   # D 9 RETURN
        scr = s.screen()
        self.assertIn("DEVICE NOT PRESENT", scr)
        self.assertIn("DEV 8", scr)
        self.assertIn("ALPHA", scr)

    @need
    def test_bad_device_number(self):
        s = self.session([("alpha", b"\x01\x08\x00")])
        s.keys([0x44, 0x33, 0x0D])
        self.assertIn("DEVICE MUST BE 4-30", s.screen())

    @need
    def test_filter(self):
        s = self.session([("alpha", b"\x01\x08\x00"), ("beta", b"\x01\x08\x00"), ("alps", b"\x01\x08\x00")])
        s.keys([0x2F, 0x41, 0x4C, 0x2A, 0x0D], 2.5)   # / A L * RETURN
        scr = s.screen()
        self.assertIn("ALPHA", scr)
        self.assertIn("ALPS", scr)
        self.assertNotIn("BETA", scr)
        self.assertIn("FILTER AL*", scr)

    @need
    def test_run_stop_quits(self):
        s = self.session([("alpha", b"\x01\x08\x00")])
        s.keys([0x03])
        scr = s.screen()
        self.assertIn("READY.", scr)
        self.assertNotIn("DEV 8", scr)


def make_class(name, kernal):
    return type(name, (Browser, unittest.TestCase), {"kernal": kernal})


for _k in KERNALS:
    _n = "Browser_" + os.path.basename(os.path.dirname(_k)).replace("-", "_").replace(".", "_")
    globals()[_n] = make_class(_n, _k)

if __name__ == "__main__":
    unittest.main(verbosity=2)
