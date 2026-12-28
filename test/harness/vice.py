"""Control an x64sc session through VICE's binary monitor.

Provenance: adapted from wallneradam/dolffydos test/harness.py class Vice
(commit 66fa51d7f4fefc812c14625bd1e87ce5e8ae46ad, MIT, Copyright (c) 2026 Adam Wallner;
see test/LICENSE.dolffydos). Changes: DolphinDOS/Jiffy drive options removed; arbitrary
KERNAL ROM; free port probing; responses matched by request id; every wait has a
deadline and raises TimeoutError; VICE runs in its own process group and is always killed.
"""
import os
import signal
import socket
import struct
import subprocess
import time

from . import config

STX = 0x02
API = 0x02
CMD_MEM_GET = 0x01
CMD_MEM_SET = 0x02
CMD_CHECKPOINT_GET = 0x11
CMD_CHECKPOINT_SET = 0x12
CMD_REGISTERS_GET = 0x31
CMD_EXIT = 0xAA      # leave the monitor: resume emulation
CMD_QUIT = 0xBB      # quit VICE
EVENT_ID = 0xFFFFFFFF
HEADER = 12
KEYBUF = 0x0277
KEYBUF_LEN = 0x00C6
BOOT_TIMEOUT = 30


LIVE = set()


def kill_all():
    """Kill every VICE started by this process (used by the test watchdog)."""
    for v in list(LIVE):
        v.close()


class ViceError(RuntimeError):
    pass


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Vice:
    """One x64sc session. Use as a context manager so VICE is always cleaned up."""

    def __init__(self, disk=None, kernal=None, video=None, extra_args=None,
                 timeout=30, boot_wait=BOOT_TIMEOUT, log=None):
        if not config.X64SC:
            raise ViceError("x64sc not found (set X64SC)")
        self.timeout = timeout
        self.port = free_port()
        self.kernal = kernal or config.DEFAULT_KERNAL
        self.disk = disk
        args = [config.X64SC, "-default", "-kernal", self.kernal,
                "-ntsc" if (video or config.VIDEO) == "ntsc" else "-pal"]
        d = config.vice_c64_dir()
        if d:
            args += ["-basic", os.path.join(d, "basic-901226-01.bin"),
                     "-chargen", os.path.join(d, "chargen-901225-01.bin")]
        args += ["-drive8type", "1541", "-drive8truedrive"]
        if extra_args:
            args += list(extra_args)
        if disk:
            args += ["-8", disk]
        args += ["-warp", "-sounddev", "dummy", "-binarymonitor",
                 "-binarymonitoraddress", f"ip4://127.0.0.1:{self.port}"]
        if not os.environ.get("DISPLAY"):
            args += ["-console"]
        self.args = args
        self._rid = 0
        self._buf = b""
        self.s = None
        out = open(log, "ab") if log else subprocess.DEVNULL
        self.proc = subprocess.Popen(args, stdout=out, stderr=subprocess.STDOUT,
                                     start_new_session=True)
        LIVE.add(self)
        try:
            self.s = self._connect(boot_wait)
            self.wait_ready(boot_wait)
        except BaseException:
            self.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def _connect(self, wait):
        deadline = time.time() + wait
        while time.time() < deadline:
            if self.proc.poll() is not None:
                raise ViceError(f"VICE exited with status {self.proc.returncode} before the monitor came up")
            try:
                return socket.create_connection(("127.0.0.1", self.port), timeout=0.5)
            except OSError:
                time.sleep(0.1)
        raise TimeoutError(f"no monitor connection on :{self.port} after {wait}s")

    def _frame(self, deadline):
        """Next complete response frame as (type, error, request id, body)."""
        while True:
            if len(self._buf) >= HEADER:
                if self._buf[0] != STX:
                    raise ViceError("binary monitor stream out of sync")
                ln = struct.unpack("<I", self._buf[2:6])[0]
                if len(self._buf) >= HEADER + ln:
                    rtype, err = self._buf[6], self._buf[7]
                    rid = struct.unpack("<I", self._buf[8:12])[0]
                    body = self._buf[HEADER:HEADER + ln]
                    self._buf = self._buf[HEADER + ln:]
                    return rtype, err, rid, body
            left = deadline - time.time()
            if left <= 0:
                raise TimeoutError("timed out waiting for the VICE monitor")
            self.s.settimeout(left)
            try:
                chunk = self.s.recv(65536)
            except socket.timeout:
                raise TimeoutError("timed out waiting for the VICE monitor")
            if not chunk:
                raise ViceError("VICE closed the monitor connection")
            self._buf += chunk

    def request(self, ct, body=b"", timeout=None):
        """Send one command and return the body of its response (events are skipped)."""
        self._rid += 1
        rid = self._rid
        self.s.sendall(struct.pack("<BBIIB", STX, API, len(body), rid, ct) + body)
        deadline = time.time() + (timeout or self.timeout)
        while True:
            _, err, got, data = self._frame(deadline)
            if got == rid:
                if err:
                    raise ViceError(f"monitor command 0x{ct:02x} failed with error 0x{err:02x}")
                return data

    def memset(self, a, d):
        """Write bytes `d` to RAM at `a`."""
        self.request(CMD_MEM_SET, struct.pack("<BHHBH", 0, a, a + len(d) - 1, 0, 0) + d)

    def memget(self, a0, a1):
        """Read RAM $a0..$a1 inclusive."""
        body = self.request(CMD_MEM_GET, struct.pack("<BHHBH", 0, a0, a1, 0, 0))
        n = struct.unpack("<H", body[0:2])[0]
        return body[2:2 + n]

    def count_exec(self, addr, end=None):
        """Counting (non-stopping) execute checkpoint at addr..end: returns its number.

        Read the hit count with hits(). Counting never stops the CPU, so cycle-exact
        transfer loops are not disturbed.
        """
        end = addr if end is None else end
        body = struct.pack("<HHBBBBB", addr, end, 0, 1, 0x04, 0, 0)
        info = self.request(CMD_CHECKPOINT_SET, body)
        return struct.unpack("<I", info[0:4])[0]

    def hits(self, number):
        """Hit count of a checkpoint made by count_exec()."""
        info = self.request(CMD_CHECKPOINT_GET, struct.pack("<I", number))
        return struct.unpack("<I", info[13:17])[0]

    def g(self, a):
        return self.memget(a, a)[0]

    def erase(self, lo, hi, fill=0xEE):
        for a in range(lo, hi, 256):
            self.memset(a, bytes([fill]) * min(256, hi - a))

    def resume(self):
        self.request(CMD_EXIT)

    def screen(self):
        return bytes(self.memget(0x0400, 0x07E7))

    def screen_text(self):
        """Screen RAM as text (screen codes mapped to ASCII, 25 lines)."""
        raw = self.screen()
        out = []
        for c in raw:
            c &= 0x7F
            out.append(chr(c + 64) if c < 32 else chr(c) if c < 64 else "?")
        return "\n".join("".join(out[i:i + 40]).rstrip() for i in range(0, 1000, 40))

    def wait_ready(self, timeout=BOOT_TIMEOUT):
        """Run until the BASIC READY. prompt is on screen."""
        deadline = time.time() + timeout
        while time.time() < deadline:
            self.resume()
            time.sleep(0.3)
            if "READY." in self.screen_text():
                return
        raise TimeoutError(f"BASIC READY. not seen within {timeout}s")

    def type_line(self, text, timeout=20):
        """Inject a BASIC line via the keyboard buffer, waiting for each chunk to drain."""
        data = (text + "\r").encode("ascii")
        deadline = time.time() + timeout
        for i in range(0, len(data), 9):
            ch = data[i:i + 9]
            self.memset(KEYBUF, ch)
            self.memset(KEYBUF_LEN, bytes([len(ch)]))
            while True:
                self.resume()
                time.sleep(0.04)
                if self.g(KEYBUF_LEN) == 0:
                    break
                if time.time() > deadline:
                    raise TimeoutError("keyboard buffer did not drain")

    def free_run(self, seconds):
        """Resume and run undisturbed: needed for cycle-critical IEC transfers."""
        self.resume()
        time.sleep(seconds)

    def quit_flush(self):
        """Resume, settle, then quit VICE so it writes the D64 back to disk."""
        self.resume()
        time.sleep(1.0)
        try:
            self.request(CMD_QUIT, timeout=5)
        except (OSError, ViceError, TimeoutError):
            pass
        try:
            self.proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.kill()

    def kill(self):
        try:
            os.killpg(self.proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        try:
            self.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pass

    def close(self):
        LIVE.discard(self)
        if self.s:
            try:
                self.s.close()
            except OSError:
                pass
            self.s = None
        if self.proc.poll() is None:
            self.kill()
