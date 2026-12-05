#!/usr/bin/env python3
"""Self-tests for the VICE harness. Tests needing VICE report BLOCKED-style skips when it is absent."""
import json
import os
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from harness import config, disk, ram, results  # noqa: E402
from harness.results import Status  # noqa: E402
from harness.vice import Vice  # noqa: E402

STOCK = config.stock_kernal()
need_vice = unittest.skipUnless(config.X64SC and config.C1541 and STOCK,
                                "x64sc, c1541 and the stock KERNAL are required")


@need_vice
class ViceTests(unittest.TestCase):
    def test_ram_roundtrip_and_basic(self):
        with Vice(kernal=STOCK) as v:
            data = bytes(range(256)) * 3
            ram.inject_ram(v, 0x4001, data)
            self.assertEqual(ram.compare_ram(v, 0x4001, data), (True, 0, None))
            ok, bad, first = ram.compare_ram(v, 0x4001, data[:-1] + b"\x00")
            self.assertFalse(ok)
            self.assertEqual((bad, first), (1, 0x4001 + len(data) - 1))
            v.type_line("POKE 49152,66")
            v.resume()
            time.sleep(0.5)
            self.assertEqual(v.g(0xC000), 66)

    def test_arbitrary_kernal_boots(self):
        if config.check_kernal(config.DEFAULT_KERNAL):
            self.skipTest("kernal.bin not built")
        with Vice(kernal=config.DEFAULT_KERNAL) as v:
            self.assertIn("READY.", v.screen_text())

    def test_process_killed_on_close(self):
        v = Vice(kernal=STOCK)
        v.close()
        self.assertIsNotNone(v.proc.poll())


class DiskTests(unittest.TestCase):
    @unittest.skipUnless(config.C1541, "c1541 required")
    def test_d64(self):
        with tempfile.TemporaryDirectory() as d:
            img = os.path.join(d, "a.d64")
            prg = disk.ramp_prg(0x4001, 500)
            disk.make_disk(img, prg, "hello")
            names = [e[1] for e in disk.list_disk(img)]
            self.assertIn("hello", names)
            data, why = disk.read_disk_file(img, "hello")
            self.assertEqual(data, prg, why)
            self.assertIsNone(disk.read_disk_file(img, "nope", tries=1)[0])


class ResultsTests(unittest.TestCase):
    def test_statuses(self):
        def raises(e):
            def f():
                raise e
            return f
        R = results
        self.assertEqual(R.run_test("a", lambda: "ok").status, Status.PASS)
        self.assertEqual(R.run_test("a", raises(R.Skip("s"))).status, Status.SKIPPED)
        self.assertEqual(R.run_test("a", raises(R.Blocked("b"))).status, Status.BLOCKED)
        self.assertEqual(R.run_test("a", raises(R.NotApplicable("n"))).status, Status.NOT_APPLICABLE)
        self.assertEqual(R.run_test("a", raises(ValueError("x"))).status, Status.FAIL)
        self.assertEqual(R.run_test("a", lambda: (Status.FAIL, "d")).status, Status.FAIL)
        self.assertEqual(Status.NOT_APPLICABLE.value, "NOT APPLICABLE")

    def test_watchdog_timeout(self):
        t0 = time.time()
        r = results.run_test("hang", lambda: time.sleep(30), timeout=1)
        self.assertEqual(r.status, Status.FAIL)
        self.assertIn("timed out", r.detail)
        self.assertLess(time.time() - t0, 15)

    @need_vice
    def test_watchdog_kills_vice(self):
        holder = []

        def hang():
            holder.append(Vice(kernal=STOCK))
            time.sleep(60)
        r = results.run_test("hang", hang, timeout=8)
        self.assertEqual(r.status, Status.FAIL)
        self.assertIsNotNone(holder[0].proc.poll())

    def test_json_log_and_exit_code(self):
        rs = [results.Result("a", Status.PASS), results.Result("b", Status.BLOCKED, "no tool")]
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "r.json")
            rc = results.report(rs, p, out=lambda *_: None)
            with open(p) as f:
                data = json.load(f)
        self.assertEqual(rc, 2)
        self.assertEqual([r["status"] for r in data["results"]], ["PASS", "BLOCKED"])
        self.assertEqual(data["summary"]["BLOCKED"], 1)

    def test_check_kernal(self):
        self.assertIn("not found", config.check_kernal("/nonexistent"))
        with tempfile.NamedTemporaryFile() as f:
            f.write(b"x")
            f.flush()
            self.assertIn("8192", config.check_kernal(f.name))


if __name__ == "__main__":
    unittest.main()
