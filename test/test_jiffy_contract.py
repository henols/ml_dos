#!/usr/bin/env python3
"""KERNAL-019 interrupt/placement contract of the JiffyDOS transfer cores (host test, no emulator).

ACPTR and CIOUT (isour) return with IRQs enabled in the stock KERNAL; the fast paths must too,
and the debug screen-blank scaffold must not be assemblable in a normal build.
"""
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import jiffy_compare  # noqa: E402
import jiffy_timing  # noqa: E402

CLI, RTS = 0x58, 0x60


class Contract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = tempfile.mkdtemp()
        cls.port, _ = jiffy_compare.build_port(os.path.join(ROOT, "kernal", "jiffy"), cls.out)
        cls.lab = jiffy_timing.read_labels(os.path.join(cls.out, "port.lbl"))

    def byte(self, addr):
        return self.port[addr - 0xE000]

    def test_acptr_every_byte_enables_irqs(self):
        # JR_MORE is the join point of the EOI and the non-EOI path: it must start with cli.
        self.assertEqual(self.byte(self.lab["JR_MORE"]), CLI)

    def test_ciout_enables_irqs(self):
        # JS_TX ends re-park; cli; rts (JS_GATE's success path returns straight after it).
        end = self.lab["JS_MK_RP"] + 3          # past `sta D2PRA`
        self.assertEqual((self.byte(end), self.byte(end + 1)), (CLI, RTS))

    def test_blank_scaffold_refused(self):
        inc = os.path.join(ROOT, "kernal", "jiffy")
        src = ".include \"jiffy_cal.inc\"\n"
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "t.s")
            open(f, "w").write(src)
            base = ["ca65", "-I", inc, "-o", os.path.join(d, "t.o"), f]
            self.assertEqual(subprocess.run(base, capture_output=True).returncode, 0)
            cal = open(os.path.join(inc, "jiffy_cal.inc")).read().replace("JT_BLANK = 0 ", "JT_BLANK = 1 ")
            os.makedirs(os.path.join(d, "i"))
            open(os.path.join(d, "i", "jiffy_cal.inc"), "w").write(cal)
            cmd = ["ca65", "-I", os.path.join(d, "i"), "-o", os.path.join(d, "t.o"), f]
            r = subprocess.run(cmd, capture_output=True)
            self.assertNotEqual(r.returncode, 0)
            self.assertEqual(subprocess.run(cmd + ["-D", "JIFFY_DEBUG_BLANK"], capture_output=True).returncode, 0)


if __name__ == "__main__":
    unittest.main()
