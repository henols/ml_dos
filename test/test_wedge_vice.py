#!/usr/bin/env python3
"""KERNAL-034: DOS wedge (build/wedge/kernal.bin, true 1541 in VICE). See docs/DOS_WEDGE.md.

Proves: `@` status, `@$` directory, `@<n>` default device, `@<cmd>` DOS command, `@HELP`; BASIC program
memory is untouched; INPUT is not intercepted; a program line starting with `@` is still a syntax error.
JiffyDOS drive cases run only when JIFFY_DRIVE_ROM is set (SKIPPED, never PASS, without it).
Run: make wedge-test
"""
import os, sys, tempfile, time, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import config, disk  # noqa: E402
from harness.vice import Vice  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KERNAL = os.path.join(ROOT, "build", "wedge", "kernal.bin")
DRIVE_ROM = os.environ.get("JIFFY_DRIVE_ROM", "")
need = unittest.skipUnless(config.X64SC and config.C1541 and os.path.exists(KERNAL),
                           "x64sc, c1541 and build/wedge/kernal.bin (make wedge-config)")
need_jd = unittest.skipUnless(os.path.isfile(DRIVE_ROM), "JIFFY_DRIVE_ROM not set: SKIPPED")

TXTTAB = 0x2B
VARTAB = 0x2D


def session(extra=None):
    d = tempfile.TemporaryDirectory()
    img = os.path.join(d.name, "w.d64")
    disk.make_disk(img, b"", "wedgedisk")
    return d, img, Vice(disk=img, kernal=KERNAL, extra_args=extra)


def run(v, line, secs=4):
    v.type_line(line)
    v.free_run(secs)
    v.resume()
    return v.screen_text()


class Wedge(unittest.TestCase):
    extra = None

    def with_vice(self, fn):
        d, img, v = session(self.extra)
        try:
            return fn(v)
        finally:
            v.close()
            d.cleanup()

    @need
    def test_status_ok(self):
        scr = self.with_vice(lambda v: run(v, "@"))
        self.assertRegex(scr, r"(00, OK|73,[^\n]*1541),00,00")

    @need
    def test_directory(self):
        if isinstance(self, WedgeJiffyDrive):
            # Known pre-existing defect (docs/COMPAT_MATRIX.md): the jiffy KERNAL loses a byte on
            # CHRIN/GET# style reads from a JiffyDOS drive. Report EXPECTED FAIL, not PASS.
            try:
                self._directory()
            except AssertionError:
                raise unittest.SkipTest("EXPECTED FAIL: JiffyDOS-drive byte-loss defect (COMPAT_MATRIX.md)")
            self.fail("JiffyDOS-drive directory now works: remove the known-defect guard")
        self._directory()

    def _directory(self):
        scr = self.with_vice(lambda v: run(v, "@$"))
        self.assertIn("WEDGEDISK", scr.upper())
        self.assertIn("BLOCKS FREE", scr.upper())

    @need
    def test_command_error_and_device(self):
        def go(v):
            a = run(v, "@S:NOSUCH")
            b = run(v, "@")
            c = run(v, "@3")
            return a, b, c
        a, b, c = self.with_vice(go)
        self.assertIn("ILLEGAL DEVICE", c.upper())
        self.assertTrue("00, OK" in a or "01,FILES SCRATCHED" in b or "FILES SCRATCHED" in b.upper())

    @need
    def test_default_device_9_not_present(self):
        scr = self.with_vice(lambda v: (run(v, "@9"), run(v, "@"))[1])
        self.assertIn("DEVICE NOT PRESENT", scr.upper())

    @need
    def test_help(self):
        scr = self.with_vice(lambda v: run(v, "@HELP"))
        self.assertIn("@$", scr)

    @need
    def test_program_memory_untouched(self):
        def go(v):
            v.type_line('10 PRINT "HI"')
            v.free_run(1)
            before = (v.memget(0x0801, 0x0820), v.memget(TXTTAB, VARTAB + 1))
            run(v, "@")
            run(v, "@$")
            after = (v.memget(0x0801, 0x0820), v.memget(TXTTAB, VARTAB + 1))
            return before, after
        before, after = self.with_vice(go)
        self.assertEqual(before, after)

    @need
    def test_input_not_intercepted(self):
        def go(v):
            v.type_line('10 INPUT A$:PRINT "GOT:";A$')
            run(v, "RUN", 1)
            return run(v, "@HELP", 1)
        scr = self.with_vice(go)
        self.assertIn("GOT:@HELP", scr.upper())
        self.assertNotIn("@ STATUS", scr.upper())

    @need
    def test_program_line_with_at_is_syntax_error(self):
        def go(v):
            v.type_line("10 @")
            return run(v, "RUN", 2)
        self.assertIn("SYNTAX  ERROR IN 10", self.with_vice(go).upper())

    @need
    def test_normal_basic_still_works(self):
        scr = self.with_vice(lambda v: run(v, 'PRINT 6*7', 1))
        self.assertIn("42", scr)


@unittest.skipUnless(os.path.isfile(DRIVE_ROM), "JIFFY_DRIVE_ROM not set: SKIPPED")
class WedgeJiffyDrive(Wedge):
    extra = ["-dos1541", DRIVE_ROM] if DRIVE_ROM else None


if __name__ == "__main__":
    unittest.main()
