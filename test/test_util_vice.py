#!/usr/bin/env python3
"""KERNAL-040: external utility launcher "@!<name>" (build/util/kernal.bin, true 1541 in VICE).

See docs/UTILITIES.md. Proves: a utility is loaded from /SYSTEM/<NAME>.PRG at $C000 and run, returns to
BASIC; replacing the file changes the behaviour without a ROM rebuild; a missing file or a missing
drive gives an error and the prompt returns; invalid names give ?SYNTAX ERROR; a file over 4 KB is
refused and not run; BASIC program memory is untouched; the default device is honoured.
Run: make util-test
"""
import os, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import config, disk  # noqa: E402
from harness.vice import Vice  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KERNAL = os.path.join(ROOT, "build", "util", "kernal.bin")
need = unittest.skipUnless(config.X64SC and config.C1541 and os.path.exists(KERNAL),
                           "x64sc, c1541 and build/util/kernal.bin (make util-config)")

MARK = 0x02A7          # unused RAM the test utilities write to
TXTTAB, VARTAB = 0x2B, 0x2D


def util(value, load=0xC000):
    """A utility: LDA #value, STA $02A7, RTS, with the given PRG load address."""
    return bytes([load & 0xFF, load >> 8, 0xA9, value, 0x8D, MARK & 0xFF, MARK >> 8, 0x60])


def write_files(img, files):
    """Write {name: bytes} into the image. Lower-case ASCII names become the unshifted PETSCII the ROM sends."""
    args = ["-attach", img]
    tmps = []
    for i, (name, data) in enumerate(files.items()):
        t = "%s.%d.prg" % (img, i)
        with open(t, "wb") as f:
            f.write(data)
        tmps.append(t)
        args += ["-write", t, name]
    disk._c1541(*args)
    for t in tmps:
        os.remove(t)


def run(v, line, secs=4):
    v.type_line(line)
    v.free_run(secs)
    v.resume()
    return v.screen_text().upper()


class Utility(unittest.TestCase):
    def with_vice(self, files, fn, extra=None, formatted=True):
        d = tempfile.TemporaryDirectory()
        img = os.path.join(d.name, "u.d64")
        disk.make_disk(img, b"", "utildisk")
        write_files(img, files)
        v = Vice(disk=img, kernal=KERNAL, extra_args=extra)
        try:
            v.free_run(1)
            v.memset(MARK, b"\x00")
            return fn(v)
        finally:
            v.close()
            d.cleanup()

    def mark(self, v):
        return v.memget(MARK, MARK + 1)[0]

    @need
    def test_runs_utility_and_returns_to_basic(self):
        def go(v):
            scr = run(v, "@!TEST")
            return self.mark(v), scr, run(v, "PRINT 6*7", 1)
        m, scr, after = self.with_vice({"/system/test.prg": util(0x42)}, go)
        self.assertEqual(m, 0x42)
        self.assertIn("READY.", scr)
        self.assertIn("42", after)

    @need
    def test_utility_updated_without_rom_rebuild(self):
        marks = []
        for value in (0x11, 0x22):
            marks.append(self.with_vice({"/system/test.prg": util(value)},
                                        lambda v: (run(v, "@!TEST"), self.mark(v))[1]))
        self.assertEqual(marks, [0x11, 0x22])

    @need
    def test_load_address_in_header_is_ignored(self):
        # the file says $0900; the launcher loads it at $C000 regardless
        m = self.with_vice({"/system/test.prg": util(0x33, load=0x0900)},
                           lambda v: (run(v, "@!TEST"), self.mark(v))[1])
        self.assertEqual(m, 0x33)

    @need
    def test_missing_file(self):
        def go(v):
            scr = run(v, "@!NOPE", 6)
            return self.mark(v), scr, run(v, "PRINT 6*7", 1)
        m, scr, after = self.with_vice({"/system/test.prg": util(0x42)}, go)
        self.assertEqual(m, 0)
        self.assertIn("FILE NOT FOUND", scr)
        self.assertIn("42", after)

    @need
    def test_no_drive(self):
        def go(v):
            scr = run(v, "@!TEST", 8)
            return self.mark(v), scr, run(v, "PRINT 6*7", 1)
        d = tempfile.TemporaryDirectory()
        v = Vice(kernal=KERNAL, extra_args=["-drive8type", "0"])
        try:
            v.free_run(1)
            v.memset(MARK, b"\x00")
            m, scr, after = go(v)
        finally:
            v.close()
            d.cleanup()
        self.assertEqual(m, 0)
        self.assertIn("DEVICE NOT PRESENT", scr)
        self.assertIn("42", after)

    @need
    def test_invalid_names(self):
        files = {"/system/test.prg": util(0x42)}

        def go(v):
            out = []
            for line in ("@!", "@!A/B", "@!../X", "@!ABCDEFGHI", "@!A B", "@!TE.ST"):
                out.append((line, run(v, line, 2), self.mark(v)))
            return out
        for line, scr, m in self.with_vice(files, go):
            self.assertIn("SYNTAX  ERROR", scr, line)
            self.assertEqual(m, 0, line)

    @need
    def test_oversize_refused(self):
        big = util(0x42) + b"\x60" * 5000

        def go(v):
            scr = run(v, "@!BIG", 15)
            return self.mark(v), scr
        m, scr = self.with_vice({"/system/big.prg": big}, go)
        self.assertIn("OUT OF MEMORY", scr)
        self.assertEqual(m, 0)

    @need
    def test_basic_program_untouched(self):
        def go(v):
            v.type_line('10 PRINT "HI"')
            v.free_run(1)
            before = (v.memget(0x0801, 0x0820), v.memget(TXTTAB, VARTAB + 1))
            run(v, "@!TEST")
            after = (v.memget(0x0801, 0x0820), v.memget(TXTTAB, VARTAB + 1))
            return before, after, self.mark(v), run(v, "RUN", 2)
        before, after, m, scr = self.with_vice({"/system/test.prg": util(0x42)}, go)
        self.assertEqual(m, 0x42)
        self.assertEqual(before, after)
        self.assertIn("HI", scr)

    @need
    def test_default_device_is_used(self):
        def go(v):
            run(v, "@9", 1)
            scr = run(v, "@!TEST", 8)
            return self.mark(v), scr
        m, scr = self.with_vice({"/system/test.prg": util(0x42)}, go)
        self.assertEqual(m, 0)
        self.assertIn("DEVICE NOT PRESENT", scr)

    @need
    def test_other_wedge_commands_unchanged(self):
        def go(v):
            return run(v, "@HELP", 1), run(v, "@$", 5)
        h, d = self.with_vice({"/system/test.prg": util(0x42)}, go)
        self.assertIn("@ STATUS", h)
        self.assertIn("UTILDISK", d)


if __name__ == "__main__":
    unittest.main()
