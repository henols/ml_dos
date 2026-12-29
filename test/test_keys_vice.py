#!/usr/bin/env python3
"""KERNAL-036: function key shortcuts (build/keys/kernal.bin, true 1541 in VICE).
See docs/KEYBOARD_SHORTCUTS.md.

Proves: F1/F2/F5/F3 run their mapped text at the BASIC prompt; an unmapped key does nothing; GET and
INPUT receive the raw key code (applications are not interfered with); ordinary typing is unchanged;
an entry longer than the 10 byte keyboard queue is refused at assembly time; a map in another
directory (KEYMAP_DIR) changes the behaviour.
Run: make keys-test
"""
import os, shutil, subprocess, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import config, disk  # noqa: E402
from harness.vice import Vice, KEYBUF, KEYBUF_LEN  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KERNAL = os.path.join(ROOT, "build", "keys", "kernal.bin")
need = unittest.skipUnless(config.X64SC and config.C1541 and os.path.exists(KERNAL),
                           "x64sc, c1541 and build/keys/kernal.bin (make keys-config): SKIPPED")

F1, F2, F3, F5, F7 = 0x85, 0x89, 0x86, 0x87, 0x88
NDX = 0xC6


def press(v, code, secs=4):
    """Put one key code into the keyboard queue, as the keyboard scan does, and let it run."""
    v.memset(KEYBUF, bytes([code]))
    v.memset(KEYBUF_LEN, b"\x01")
    v.free_run(secs)
    v.resume()
    return v.screen_text()


class Keys(unittest.TestCase):
    kernal = KERNAL

    def with_vice(self, fn):
        d = tempfile.TemporaryDirectory()
        img = os.path.join(d.name, "k.d64")
        disk.make_disk(img, b"", "keysdisk")
        v = Vice(disk=img, kernal=self.kernal)
        try:
            return fn(v)
        finally:
            v.close()
            d.cleanup()

    @need
    def test_f1_directory(self):
        scr = self.with_vice(lambda v: press(v, F1)).upper()
        self.assertIn("KEYSDISK", scr)
        self.assertIn("BLOCKS FREE", scr)

    @need
    def test_f2_status(self):
        self.assertRegex(self.with_vice(lambda v: press(v, F2, 3)), r"(00, OK|73,[^\n]*1541),00,00")

    @need
    def test_f5_runs_program(self):
        def go(v):
            v.type_line('10 PRINT "HELLO KEYS"')
            v.free_run(1)
            return press(v, F5, 2)
        self.assertIn("HELLO KEYS", self.with_vice(go).replace("\n10 PRINT", ""))

    @need
    def test_f3_ten_bytes_intact(self):
        # LOAD"*",8 is 9 bytes plus RETURN = the whole queue; it must arrive complete
        scr = self.with_vice(lambda v: press(v, F3, 4)).upper()
        self.assertTrue("SEARCHING FOR *" in scr or "FILE NOT FOUND" in scr, scr)

    @need
    def test_unmapped_key_does_nothing(self):
        def go(v):
            before = v.screen_text()
            after = press(v, F7, 1)
            return before, after, v.g(NDX)
        before, after, ndx = self.with_vice(go)
        self.assertEqual(before, after)
        self.assertEqual(ndx, 0)   # the key was consumed by the editor, not executed

    @need
    def test_get_receives_raw_code(self):
        def go(v):
            v.type_line('10 GET A$:IF A$="" THEN 10')
            v.type_line("20 PRINT ASC(A$)")
            v.type_line("RUN")
            v.free_run(1)
            return press(v, F1, 2)
        scr = self.with_vice(go)
        self.assertIn("133", scr)
        self.assertNotIn("BLOCKS FREE", scr.upper())

    @need
    def test_input_not_intercepted(self):
        def go(v):
            v.type_line("10 INPUT A$:PRINT LEN(A$)")
            v.type_line("RUN")
            v.free_run(1)
            return press(v, F1, 2)
        self.assertNotIn("BLOCKS FREE", self.with_vice(go).upper())

    @need
    def test_normal_typing(self):
        scr = self.with_vice(lambda v: (v.type_line("PRINT 6*7"), v.free_run(1), v.resume(), v.screen_text())[3])
        self.assertIn("42", scr)


class KeymapBuild(unittest.TestCase):
    def _map(self, body):
        d = tempfile.mkdtemp()
        shutil.copy(os.path.join(ROOT, "kernal", "extensions", "keymap", "keymap.inc"), d)
        with open(os.path.join(d, "keymap.inc"), "w") as f:
            f.write(body)
        self.addCleanup(shutil.rmtree, d, True)
        return d

    @unittest.skipUnless(shutil.which("ca65"), "ca65 not found: SKIPPED")
    def test_overlong_entry_fails_assembly(self):
        d = self._map('fkey "12345678901", 1\n' + 'fkey ""\n' * 7)
        out = os.path.join(d, "k.o")
        r = subprocess.run(["ca65", "-D", "NOTAPE", "-D", "WEDGE", "-D", "KEYS", "-I", d,
                            os.path.join(ROOT, "kernal", "kernal.s"), "-o", out],
                           capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("10 byte keyboard queue", r.stdout + r.stderr)

    @unittest.skipUnless(config.X64SC and config.C1541 and shutil.which("ca65"), "x64sc, c1541, ca65: SKIPPED")
    def test_keymap_dir_remaps_f1(self):
        d = self._map('fkey "@", 1\n' + 'fkey ""\n' * 7)   # F1 now shows the drive status
        try:
            subprocess.run(["make", "-C", ROOT, "keys-config", "KEYMAP_DIR=" + d], check=True, capture_output=True)
            img_d = tempfile.TemporaryDirectory()
            img = os.path.join(img_d.name, "k.d64")
            disk.make_disk(img, b"", "keysdisk")
            v = Vice(disk=img, kernal=KERNAL)
            try:
                scr = press(v, F1, 3)
            finally:
                v.close()
                img_d.cleanup()
            self.assertRegex(scr, r"(00, OK|73,[^\n]*1541),00,00")
            self.assertNotIn("BLOCKS FREE", scr.upper())
        finally:
            subprocess.run(["make", "-C", ROOT, "keys-config"], check=True, capture_output=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
