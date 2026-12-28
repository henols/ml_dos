"""Shared plumbing for the compatibility matrix tests (KERNAL-026).

A matrix cell is (KERNAL image, drive firmware, video standard). The KERNAL under test is
build/jiffy-send/kernal.bin (the image with every JiffyDOS path armed). Drive firmware is the
stock 1541 ROM that VICE ships or, when JIFFY_DRIVE_ROM points at a licensed JiffyDOS drive
ROM, that ROM. A cell whose ROM is missing is SKIPPED, never PASS.
"""
import contextlib
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import config, disk, ram, scenario as sc  # noqa: E402
from harness.vice import Vice, ViceError  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KERNAL = os.path.join(ROOT, "build", "jiffy-send", "kernal.bin")
LABELS = os.path.join(ROOT, "build", "jiffy-send", "rom.lbl")
JIFFY_ROM = os.environ.get("JIFFY_DRIVE_ROM", "")

need_tools = unittest.skipUnless(
    config.X64SC and config.C1541 and os.path.exists(KERNAL),
    "x64sc, c1541 and build/jiffy-send/kernal.bin (make jiffy-send-config)")


def labels():
    """{name: address} from the jiffy-send build's label file."""
    out = {}
    with open(LABELS) as f:
        for line in f:
            parts = line.split()
            if len(parts) == 3 and parts[0] == "al":
                out[parts[2].lstrip(".")] = int(parts[1], 16)
    return out


INFRA_RETRIES = 2


def _retry_infra(fn):
    """Re-run a test when the emulator process itself died (monitor closed, broken pipe).

    A VICE crash on an overloaded host is not a KERNAL result. Assertion failures are never retried.
    """
    import functools

    @functools.wraps(fn)
    def run(self, *a, **kw):
        for attempt in range(INFRA_RETRIES + 1):
            try:
                return fn(self, *a, **kw)
            except (ViceError, BrokenPipeError, ConnectionError):
                if attempt == INFRA_RETRIES:
                    raise
    return run


class Cell:
    """Mixin: concrete subclasses set DRIVE ('stock' or 'jiffy') and optionally VIDEO."""
    DRIVE = "stock"
    VIDEO = "pal"

    def __init_subclass__(cls, **kw):
        super().__init_subclass__(**kw)
        for name, fn in list(vars(cls).items()):
            if name.startswith("test_") and callable(fn):
                setattr(cls, name, _retry_infra(fn))

    @contextlib.contextmanager
    def subTest(self, *a, **kw):
        """unittest's subTest swallows every exception; let a dead VICE reach _retry_infra instead."""
        infra = []
        with super().subTest(*a, **kw):
            try:
                yield
            except (ViceError, BrokenPipeError, ConnectionError) as e:
                infra.append(e)
        if infra:
            raise infra[0]

    def setUp(self):
        if self.DRIVE == "jiffy" and not os.path.isfile(JIFFY_ROM):
            self.skipTest("JIFFY_DRIVE_ROM not set: SKIPPED")

    @property
    def drive_args(self):
        return ["-dos1541", JIFFY_ROM] if self.DRIVE == "jiffy" else []

    @contextlib.contextmanager
    def session(self, files, extra=None):
        """A booted VICE with a D64 holding `files`; yields (vice, d64 path)."""
        with tempfile.TemporaryDirectory() as d:
            img = os.path.join(d, "c.d64")
            sc.make_multi_disk(img, files)
            v = Vice(disk=img, kernal=KERNAL, video=self.VIDEO, log=os.environ.get("COMPAT_VICE_LOG"),
                     extra_args=self.drive_args + list(extra or []))
            try:
                yield v, img
            finally:
                v.close()

    def load_checked(self, v, name, addr, payload, margin=16):
        """LOAD `name` (own address) onto a canary-filled region and verify it byte for byte."""
        lo = max(0x0334, addr - 16)
        hi = addr + len(payload) + margin
        ram.inject_ram(v, lo, bytes([sc.CANARY]) * (hi - lo))
        text, end = sc.load_at(v, name)
        self.assertIn("READY.", text)
        # BASIC's post-LOAD CLR reports OUT OF MEMORY when the end lies above MEMSIZ ($A000);
        # the data is still loaded, so that one message is expected there.
        oom = addr + len(payload) > 0xA000
        if oom:
            text = text.replace("?OUT OF MEMORY  ERROR", "")
        self.assertNotIn("ERROR", text, text)
        if not oom:     # the error handler rewrites $AE/$AF
            self.assertEqual(end, addr + len(payload), "end pointer $AE/$AF")
        if payload:
            ok, msg = sc.guard_compare(v, addr, payload, margin=margin)
            self.assertTrue(ok, msg)
        else:
            self.assertEqual(ram.read_ram(v, lo, hi - lo), bytes([sc.CANARY]) * (hi - lo))

    def save_files(self, v, img, cases):
        """SAVE each (name, addr, payload) from RAM, then return {name: bytes} read from disk."""
        for name, addr, payload in cases:
            ram.inject_ram(v, addr, payload)
            text = sc.save_range(v, name, addr, addr + len(payload))
            self.assertNotIn("ERROR", text, text)
        v.quit_flush()
        out = {}
        for name, addr, payload in cases:
            data, why = disk.read_disk_file(img, name)
            out[name] = (data, why)
        return out


def mark_known_defects(cls, names):
    """Mark tests of a JiffyDOS-drive cell as expected failures (documented in
    docs/COMPAT_MATRIX.md, "Findings"). They stay in the report as EXPECTED FAIL and turn into a
    FAIL as soon as the KERNAL is fixed, so the marker must then be removed."""
    import types
    if cls.DRIVE != "jiffy":
        return cls
    for n in names:
        fn = getattr(cls, n)
        copy = types.FunctionType(fn.__code__, fn.__globals__, fn.__name__, fn.__defaults__, fn.__closure__)
        copy.__doc__ = fn.__doc__
        setattr(cls, n, unittest.expectedFailure(copy))
    return cls
