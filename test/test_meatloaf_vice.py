#!/usr/bin/env python3
"""KERNAL-039: Meatloaf wedge commands (build/meatloaf/kernal.bin, true 1541 in VICE).

See docs/MEATLOAF_COMMANDS.md. A 1541 is not a Meatloaf, so what is proved here is what the KERNAL
sends: the drive's own command buffer ($0200 in drive RAM) is read after each command. @INFO sends UI,
which a 1541 answers with its power-up message (73). @IP, @FAST and @FB send nothing. Commands that
are not aliases, and words that only start like one, reach the drive unchanged.
Run: make meatloaf-test
"""
import os, struct, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import config, disk  # noqa: E402
from harness.vice import Vice, CMD_MEM_GET  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KERNAL = os.path.join(ROOT, "build", "meatloaf", "kernal.bin")
need = unittest.skipUnless(config.X64SC and config.C1541 and os.path.exists(KERNAL),
                           "x64sc, c1541 and build/meatloaf/kernal.bin (make meatloaf-config)")
DEFDEV = 0x0313


def wedge_buf(v, n=64):
    """The wedge line buffer at $0200: a status reply overwrites only its own first bytes, so the
    tail of a long command is still what the KERNAL sent."""
    return bytes(v.memget(0x0200, 0x0200 + n - 1))


def reply(scr, cmd):
    """The status line the drive printed for the command line `cmd`."""
    line = [ln for ln in scr.splitlines() if ln.startswith(cmd.upper())]
    return line[-1][len(cmd):].strip() if line else None


def run(v, line, secs=3):
    v.type_line(line)
    v.free_run(secs)
    v.resume()
    return v.screen_text().upper()


class Meatloaf(unittest.TestCase):
    def with_vice(self, fn, extra=None):
        d = tempfile.TemporaryDirectory()
        img = os.path.join(d.name, "m.d64")
        disk.make_disk(img, b"", "mldisk")
        v = Vice(disk=img, kernal=KERNAL, extra_args=extra)
        try:
            v.free_run(1)
            return fn(v)
        finally:
            v.close()
            d.cleanup()

    def sent(self, line):
        def go(v):
            scr = run(v, line)
            return reply(scr, line), wedge_buf(v), scr
        return self.with_vice(go)

    LONG = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"

    @need
    def test_aliases_send_the_right_command(self):
        # a 1541 answers "CD:..." with an error that depends on the text, so alias and literal must agree
        for alias, literal in [("@MOUNT X.D64", "@CD:X.D64"), ("@MOUNT:Y.D64", "@CD:Y.D64"),
                               ("@UMOUNT", "@CD:.."), ("@TIME", "@T-RA")]:
            self.assertEqual(self.sent(alias)[0], self.sent(literal)[0], alias)
        self.assertIsNotNone(self.sent("@UMOUNT")[0])

    @need
    def test_argument_is_appended_intact(self):
        for line in ("@MOUNT " + self.LONG, "@MOUNT:" + self.LONG):
            _, buf, _ = self.sent(line)
            self.assertEqual(buf[30:39], (b"CD:" + self.LONG.encode())[30:39], line)
            self.assertEqual(buf[39], 0, line)

    @need
    def test_info_sends_ui(self):
        _, _, scr = self.sent("@INFO")
        self.assertIn("73,CBM DOS V2.6 1541", scr)

    @need
    def test_unsupported_words_send_nothing(self):
        for w in ("@IP", "@FAST", "@FB"):
            _, _, scr = self.sent(w)
            self.assertIn("NOT SUPPORTED", scr, w)
            self.assertNotIn("SYNTAX ERROR", scr, w)

    @need
    def test_other_commands_pass_unchanged(self):
        for line in ("@MOUNTX", "@INFOX", "@UMOUNTX", "@TIMEX", "@S:", "@N:"):
            line += self.LONG
            _, buf, scr = self.sent(line)
            self.assertEqual(buf[30:38], line[1:].upper().encode()[30:38], line)
            self.assertNotIn("NOT SUPPORTED", scr, line)
        _, _, scr = self.sent("@CD:..")
        self.assertNotIn("NOT SUPPORTED", scr)

    @need
    def test_wedge_basics_unchanged(self):
        def go(v):
            st = run(v, "@")
            d = run(v, "@$")
            dev = run(v, "@9")
            gone = run(v, "@MOUNT X")
            return st, d, dev, gone, v.memget(DEFDEV, DEFDEV)[0]
        st, d, dev, gone, df = self.with_vice(go)
        self.assertTrue("00, OK" in st or "73,CBM DOS" in st, st)
        self.assertIn("BLOCKS FREE", d)
        self.assertIn("?DEVICE NOT PRESENT", gone if df == 9 else dev + gone)

    @need
    def test_basic_still_works(self):
        def go(v):
            run(v, "10 PRINT 6*7")
            return run(v, "RUN", 1)
        self.assertIn("42", self.with_vice(go))


class Static(unittest.TestCase):
    def test_rom_size_and_no_ml_labels_elsewhere(self):
        self.assertTrue(os.path.exists(KERNAL), "make meatloaf-config first")
        self.assertEqual(os.path.getsize(KERNAL), 8192)
        for cfg in ("wedge", "util", "keys", "defdev", "jiffy"):
            lbl = os.path.join(ROOT, "build", cfg, "rom.lbl")
            if os.path.exists(lbl):
                with open(lbl) as f:
                    self.assertNotIn(".ml_", f.read(), cfg)
        stock = os.path.join(ROOT, "kernal.bin")
        if os.path.exists(stock):
            self.assertEqual(os.path.getsize(stock), 8192)


if __name__ == "__main__":
    unittest.main(verbosity=2)
