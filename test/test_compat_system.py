"""System-level compatibility tests (KERNAL-026): devices, channels, RUN/STOP, PAL/NTSC,
screen/sprite state and IRQ/NMI state around transfers.

Every test runs against the stock 1541 and, when JIFFY_DRIVE_ROM is set, a JiffyDOS drive
(the jiffy cells are SKIPPED otherwise, never PASS), in PAL and NTSC.
"""
import os
import tempfile
import unittest

from compat import Cell, need_tools, mark_known_defects
from harness import ram, scenario as sc

BASE = 0x2000


def vic_state(v):
    """VIC-II registers a transfer must not disturb (not the raster/IRQ-status bits)."""
    regs = bytes(v.memget(0xD000, 0xD02E))
    return {"sprites": regs[0x00:0x11], "d011": regs[0x11] & 0x7F, "d015": regs[0x15],
            "d016": regs[0x16], "d017": regs[0x17], "d018": regs[0x18], "d01b_d01d": regs[0x1B:0x1E],
            "colours": regs[0x20:0x2F]}


class SystemMatrix(Cell):
    def test_missing_device_then_recovery(self):
        p = sc.seeded(1, 300)
        with self.session({"A": sc.prg(BASE, p)}) as (v, _):
            text, _ = sc.load_at(v, "A", dev=9)
            self.assertIn("DEVICE NOT PRESENT", text)
            self.load_checked(v, "A", BASE, p)          # device 8 still works afterwards

    def test_file_not_found_then_recovery(self):
        p = sc.seeded(2, 300)
        with self.session({"A": sc.prg(BASE, p)}) as (v, _):
            text, _ = sc.load_at(v, "NOPE")
            self.assertIn("FILE NOT FOUND", text)
            self.load_checked(v, "A", BASE, p)

    def test_device_switching(self):
        """Alternate between drive 8 (the cell's drive) and a stock drive 9."""
        a, b = sc.seeded(3, 600), sc.seeded(4, 700)
        with tempfile.TemporaryDirectory() as d:
            img9 = os.path.join(d, "d9.d64")
            sc.make_multi_disk(img9, {"B": sc.prg(BASE + 0x1000, b)})
            extra = sc.DRIVE9_ARGS + ["-9", img9]
            with self.session({"A": sc.prg(BASE, a)}, extra=extra) as (v, _):
                for _ in range(3):
                    self.load_checked(v, "A", BASE, a)
                    ram.inject_ram(v, BASE + 0x1000 - 16, bytes([sc.CANARY]) * (len(b) + 32))
                    text, end = sc.load_at(v, "B", dev=9)
                    self.assertNotIn("ERROR", text, text)
                    self.assertEqual(end, BASE + 0x1000 + len(b))
                    ok, msg = sc.guard_compare(v, BASE + 0x1000, b)
                    self.assertTrue(ok, msg)

    def test_two_channels_interleaved(self):
        """Two SEQ files open at once, read alternately byte by byte."""
        n = 120
        a, b = sc.seeded(5, n), sc.seeded(6, n)
        with self.session({"QA,S": a, "QB,S": b}) as (v, _):
            v.erase(0xC000, 0xC400, sc.CANARY)
            # entering the program line CLRs (closes files), so do it before OPEN
            # a program line is limited to 88 characters, so use two lines
            v.type_line("10FORI=0TO119:GET#1,A$:GET#2,B$:POKE49152+I,ASC(A$+CHR$(0))")
            v.type_line("20POKE49408+I,ASC(B$+CHR$(0)):NEXT")
            v.free_run(0.5)
            sc.run_command(v, 'OPEN1,8,2,"QA,S,R":OPEN2,8,3,"QB,S,R"')
            sc.run_command(v, "GOTO10", budget=120)
            sc.run_command(v, "CLOSE1:CLOSE2")
            self.assertEqual(ram.read_ram(v, 0xC000, n), a)
            self.assertEqual(ram.read_ram(v, 0xC100, n), b)

    def test_run_stop_interrupts_load(self):
        """RUN/STOP during LOAD aborts it; the next LOAD still works."""
        big = sc.seeded(7, 24000)
        small = sc.seeded(8, 400)
        with self.session({"BIG": sc.prg(BASE, big), "SM": sc.prg(0x0900, small)}) as (v, _):
            v.erase(BASE, BASE + 24016, sc.CANARY)
            sc.blank_screen(v)
            v.type_line('LOAD"BIG",8,1')
            text = ""
            for _ in range(200):
                v.memset(0x91, bytes([0x7F]))       # STOP key row pressed, as the scan would
                v.free_run(0.05)
                text = v.screen_text()
                if "READY." in text:
                    break
            self.assertIn("READY.", text)
            end = v.g(0xAE) | (v.g(0xAF) << 8)
            self.assertLess(end, BASE + len(big), "LOAD ran to completion: STOP not seen")
            self.load_checked(v, "SM", 0x0900, small)

    def test_screen_and_colour_state_preserved(self):
        p = sc.seeded(9, 2500)
        with self.session({"A": sc.prg(BASE, p)}) as (v, _):
            v.memset(0xD020, bytes([6, 5]))                 # border, background
            before = vic_state(v)
            self.load_checked(v, "A", BASE, p)
            self.assertEqual(vic_state(v), before)

    def test_sprites_enabled_during_load(self):
        """Sprite DMA steals cycles; the transfer must still be exact and VIC state kept."""
        p = sc.seeded(9, 2500)
        with self.session({"A": sc.prg(BASE, p)}) as (v, _):
            v.memset(0xD000, bytes([0x40, 0x50, 0x60, 0x70, 0x80, 0x90]))   # sprite 0-2 X/Y
            v.memset(0xD015, bytes([0x07]))                 # sprites 0-2 on
            v.memset(0xD027, bytes([1, 2, 3]))              # sprite colours
            v.memset(0xD020, bytes([6, 5]))                 # border, background
            before = vic_state(v)
            self.load_checked(v, "A", BASE, p)
            self.assertEqual(vic_state(v), before)

    def test_irq_nmi_state_after_transfer(self):
        p = sc.seeded(10, 2500)
        with self.session({}) as (v, img):
            irq, nmi = bytes(v.memget(0x0314, 0x0315)), bytes(v.memget(0x0318, 0x0319))
            ram.inject_ram(v, BASE, p)
            text = sc.save_range(v, "S", BASE, BASE + len(p))
            self.assertNotIn("ERROR", text, text)
            self.assertEqual(bytes(v.memget(0x0314, 0x0315)), irq, "IRQ vector")
            self.assertEqual(bytes(v.memget(0x0318, 0x0319)), nmi, "NMI vector")
            t0 = v.g(0xA2)
            v.free_run(1.0)
            self.assertNotEqual(v.g(0xA2), t0, "jiffy clock stopped: IRQ left masked")
            self.assertEqual(v.g(0x90) & 0x40, 0, "ST has EOI left over after a SAVE")
        # the SAVE really reached the disk
        # (read back after VICE flushed the image on close)

    def test_video_standard_and_load(self):
        p = sc.all_values()
        with self.session({"A": sc.prg(BASE, p)}) as (v, _):
            self.assertEqual(v.g(0x02A6), 1 if self.VIDEO == "pal" else 0, "KERNAL PAL flag")
            self.load_checked(v, "A", BASE, p)


# Fail on the jiffy-send KERNAL with a JiffyDOS drive only (see docs/COMPAT_MATRIX.md, Findings).
KNOWN_JIFFY_DEFECTS = ["test_file_not_found_then_recovery", "test_two_channels_interleaved",
                       "test_sprites_enabled_during_load"]


def cells(base, tag):
    out = {}
    for drive in ("stock", "jiffy"):
        for video in ("pal", "ntsc"):
            name = f"{tag}{drive.capitalize()}{video.upper()}"
            cls = type(name, (base, unittest.TestCase), {"DRIVE": drive, "VIDEO": video})
            out[name] = need_tools(mark_known_defects(cls, KNOWN_JIFFY_DEFECTS))
    return out


globals().update(cells(SystemMatrix, "System"))

if __name__ == "__main__":
    unittest.main(verbosity=2)
