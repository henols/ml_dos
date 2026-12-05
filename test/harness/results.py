"""Structured test results, a watchdog runner and text/JSON logging.

Provenance: new code for this project (the upstream harness only printed a table).
"""
import enum
import json
import threading
import time

from . import config, vice


class Status(str, enum.Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    SKIPPED = "SKIPPED"
    BLOCKED = "BLOCKED"
    NOT_APPLICABLE = "NOT APPLICABLE"


class Skip(Exception):
    """Raise from a test to report SKIPPED."""


class Blocked(Exception):
    """Raise from a test when a tool or ROM it needs is unavailable."""


class NotApplicable(Exception):
    """Raise from a test that does not apply to this configuration."""


class Result:
    def __init__(self, name, status, detail="", seconds=0.0):
        self.name, self.status, self.detail, self.seconds = name, Status(status), detail, seconds

    def as_dict(self):
        return {"name": self.name, "status": self.status.value,
                "detail": self.detail, "seconds": round(self.seconds, 2)}

    def __str__(self):
        d = f" - {self.detail}" if self.detail else ""
        return f"{self.status.value:<14} {self.name} ({self.seconds:.1f}s){d}"


def run_test(name, fn, timeout=None):
    """Run fn() under a deadline. fn returns None/str (PASS, detail) or a (Status, detail) tuple.

    On timeout every VICE is killed, so the test thread unblocks and the run never hangs.
    """
    timeout = timeout or config.TEST_TIMEOUT
    box = {}

    def target():
        try:
            box["r"] = fn()
        except BaseException as e:  # noqa: BLE001 - report everything as a result
            box["e"] = e

    t0 = time.time()
    th = threading.Thread(target=target, daemon=True)
    th.start()
    th.join(timeout)
    secs = time.time() - t0
    if th.is_alive():
        vice.kill_all()
        th.join(5)
        return Result(name, Status.FAIL, f"timed out after {timeout:g}s", secs)
    e = box.get("e")
    if isinstance(e, Skip):
        return Result(name, Status.SKIPPED, str(e), secs)
    if isinstance(e, Blocked):
        return Result(name, Status.BLOCKED, str(e), secs)
    if isinstance(e, NotApplicable):
        return Result(name, Status.NOT_APPLICABLE, str(e), secs)
    if isinstance(e, TimeoutError):
        return Result(name, Status.FAIL, f"timeout: {e}", secs)
    if e is not None:
        return Result(name, Status.FAIL, f"{type(e).__name__}: {e}", secs)
    r = box.get("r")
    if isinstance(r, tuple):
        return Result(name, r[0], r[1], secs)
    return Result(name, Status.PASS, r or "", secs)


def report(results, json_path=None, out=print):
    """Print a table and optional JSON log; return the exit code (1 if any FAIL, 2 if only BLOCKED)."""
    for r in results:
        out(str(r))
    counts = {s.value: sum(r.status is s for r in results) for s in Status}
    out("summary: " + ", ".join(f"{k}={v}" for k, v in counts.items() if v))
    if json_path:
        with open(json_path, "w") as f:
            json.dump({"results": [r.as_dict() for r in results], "summary": counts}, f, indent=2)
    if counts["FAIL"]:
        return 1
    return 2 if counts["BLOCKED"] else 0
