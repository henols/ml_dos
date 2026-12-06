#!/usr/bin/env python3
"""Stock KERNAL regression suite.

Runs small machine language programs (test/stock/stock.s) against a 1541 true drive in
headless VICE and records, for every KERNAL call, the registers, the carry flag and the I/O
status byte ($90), plus the data that ended up in memory and on disk. The first run, with
the unmodified 901227-03 ROM, is the baseline (test/stock/expected.json). Every other KERNAL
must reproduce it exactly. Original Commodore behaviour is recorded, never judged: a quirk
that the stock ROM has is part of the baseline and is described in docs/STOCK_QUIRKS.md.

Scenarios: cold boot, warm start, BASIC program, LOAD (own address, relocated), SAVE, VERIFY
(match and mismatch), sequential read and write, directory, OPEN/CLOSE, command channel,
device not present, file not found, several open files. The file scenarios run for every
pattern in test/fixtures.py at every boundary size.

Needs x64sc and c1541 (VICE) and ca65/ld65 (cc65).
"""

import argparse
import concurrent.futures
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fixtures  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STOCK_DIR = os.path.join(ROOT, "test", "stock")
BASELINE = os.path.join(STOCK_DIR, "expected.json")
WORK = os.path.join(ROOT, "build", "stock-test")

VICE_DIRS = ["/opt/vice/bin", "/usr/local/bin", "/usr/bin"]
STOCK_PATHS = [
    "/opt/vice/share/vice/C64/kernal-901227-03.bin",
    "/usr/local/share/vice/C64/kernal-901227-03.bin",
    "/usr/share/vice/C64/kernal-901227-03.bin",
    "/usr/lib/vice/C64/kernal-901227-03.bin",
]
STOCK_CRC32 = 0xDBE3E7C7

LOGBASE = 0xCC00
TEXTBASE = 0xCE00
LOAD_AT = fixtures.LOAD_ADDR        # LOAD with the file's own address
RELOC_AT = 0x2100                   # LOAD with secondary address 0
POISON = 0xE7
DATA_FROM, DATA_TO = 0x2000, 0xB0FF
HIGH_FROM, HIGH_TO = 0xC7F0, 0xCFFF
LOW_FROM, LOW_TO = 0x0000, 0x07FF

SCENARIOS = {"fileops": 0, "dir": 1, "openclose": 2, "cmd": 3, "nodev": 4, "nofile": 5,
             "multi": 6, "warm": 7}
MODE_ABS, MODE_RELOC, MODE_SEQ = 0, 1, 2

BASIC_PROGRAM = """\
10 s=0:for i=1 to 10:s=s+i:next
20 poke 49152,s:poke 49153,peek(43)+256*peek(44)-2049-256*int((peek(43)+256*peek(44)-2049)/256)
30 a$="HELLO"+str$(s):poke 49154,len(a$)
40 open 2,8,2,"basicout,s,w":print#2,a$:close 2:poke 49155,st
50 print fre(0)
"""


class SuiteError(Exception):
    pass


def find_tool(name):
    for d in VICE_DIRS:
        p = os.path.join(d, name)
        if os.access(p, os.X_OK):
            return p
    p = shutil.which(name)
    if p:
        return p
    raise SuiteError("%s not found (install VICE)" % name)


def crc32(data):
    import zlib
    return zlib.crc32(data) & 0xFFFFFFFF


def find_stock():
    for p in STOCK_PATHS:
        if os.path.exists(p):
            return p
    raise SuiteError("stock kernal-901227-03.bin not found; pass --stock")


# ----------------------------------------------------------------------------------------
# Build the test program

def petscii_name(name):
    """Letters of the file name proper become shifted PETSCII, as c1541 writes them; the
    ",P,R" style suffix stays as typed."""
    base, comma, rest = name.partition(",")
    raw = bytes(c + 0x80 if 0x41 <= c <= 0x5A else c for c in base.encode("ascii"))
    return raw + comma.encode() + rest.encode("ascii")


class Program:
    def __init__(self):
        os.makedirs(WORK, exist_ok=True)
        obj = os.path.join(WORK, "stock.o")
        self.path = os.path.join(WORK, "stock.prg")
        lbl = os.path.join(WORK, "stock.lbl")
        for tool in ("ca65", "ld65"):
            if not shutil.which(tool):
                raise SuiteError("%s not found (install cc65)" % tool)
        subprocess.run(["ca65", "-g", "-I", STOCK_DIR, os.path.join(STOCK_DIR, "stock.s"),
                        "-o", obj], check=True)
        subprocess.run(["ld65", "-C", os.path.join(STOCK_DIR, "stock.cfg"), "-o", self.path,
                        obj, "-Ln", lbl], check=True)
        syms = {}
        with open(lbl) as f:
            for line in f:
                m = re.match(r"al ([0-9A-F]+) \.(\S+)", line)
                if m:
                    syms[m.group(2)] = int(m.group(1), 16)
        self.done = syms["done"]
        self.params = syms["p_id"]
        with open(self.path, "rb") as f:
            self.image = f.read()

    def patched(self, scenario, mode=0, dev=8, n1="", n2="", addr=LOAD_AT, size=0):
        img = bytearray(self.image)
        off = 2 + self.params - 0x0801
        blk = bytearray(57)
        blk[0] = SCENARIOS[scenario]
        blk[1] = mode
        blk[2] = dev
        for base, name in ((3, n1), (28, n2)):
            raw = petscii_name(name)
            assert len(raw) <= 24
            blk[base] = len(raw)
            blk[base + 1:base + 1 + len(raw)] = raw
        blk[53:55] = addr.to_bytes(2, "little")
        blk[55:57] = size.to_bytes(2, "little")
        img[off:off + len(blk)] = blk
        return bytes(img)


# ----------------------------------------------------------------------------------------
# One VICE session

class Vice:
    def __init__(self, kernal, extra_args, timeout):
        self.x64sc = find_tool("x64sc")
        self.c1541 = find_tool("c1541")
        self.kernal = kernal
        self.extra = extra_args
        self.timeout = timeout

    def run(self, d64, prg, tmp, stop, dumps, skip_first_stop=False, cycles=6000000000):
        """Start the program, stop at `stop` (an address) and save `dumps` ((name, from, to)).
        prg is the file to autostart, or None to boot only. skip_first_stop ignores the first
        time the address is reached (the READY prompt of the boot). Returns {name: bytes}."""
        # The monitor cannot chain two `save` commands in one `command` (it reads a quoted
        # file name up to the last quote on the line), so every dump gets its own breakpoint
        # at the same address; the last one quits.
        cmds = []
        for i, (name, lo, hi) in enumerate(dumps):
            last = i == len(dumps) - 1
            cmds.append("break %x" % stop)
            if skip_first_stop:
                cmds.append("ignore %d 1" % (i + 1))
            tail = "; quit" if last else ""
            cmds.append('command %d "bank ram; save \\"%s\\" 0 %x %x%s"'
                        % (i + 1, name, lo, hi, tail))
        mon = os.path.join(tmp, "mon.txt")
        with open(mon, "w") as f:
            f.write("\n".join(cmds) + "\n")
        cmd = [self.x64sc, "-default", "-sounddev", "dummy", "-warp", "-kernal", self.kernal,
               "-moncommands", mon, "-limitcycles", str(cycles)]
        if "-console" not in self.extra and not os.environ.get("DISPLAY"):
            cmd.append("-console")
        if d64:
            cmd += ["-8", d64, "-drive8truedrive"]
        if prg:
            cmd += ["-autostart", prg, "-autostartprgmode", "1"]
        cmd += self.extra
        try:
            p = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT,
                               timeout=self.timeout, cwd=tmp)
        except subprocess.TimeoutExpired:
            raise SuiteError("x64sc timed out after %ds" % self.timeout)
        out = {}
        for name, _, _ in dumps:
            path = os.path.join(tmp, name)
            if not os.path.exists(path):
                tail = p.stdout.decode("latin1")[-400:]
                raise SuiteError("no dump %s; x64sc rc=%d: %s" % (name, p.returncode, tail))
            with open(path, "rb") as f:
                out[name] = f.read()[2:]
        return out

    def disk_read(self, d64, cbmname):
        """Contents of a file on the disk image, or None."""
        with tempfile.TemporaryDirectory() as t:
            host = os.path.join(t, "f")
            subprocess.run([self.c1541, d64, "-read", cbmname, host], stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE)
            if not os.path.exists(host):
                return None
            with open(host, "rb") as f:
                return f.read()

    def make_disk(self, path, files):
        """files: list of (host path, cbm name with optional ,type)."""
        cmd = [self.c1541, "-format", "stock,00", "d64", path]
        for host, name in files:
            cmd += ["-write", host, name]
        subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)


# ----------------------------------------------------------------------------------------
# Decoding

def log_records(high):
    base = LOGBASE - HIGH_FROM
    count = high[base]
    recs = []
    for i in range(count):
        t, a, x, y, p, st = high[base + 1 + i * 6:base + 7 + i * 6]
        recs.append({"tag": "%02X" % t, "A": a, "X": x, "Y": y, "carry": p & 1, "ST": st})
    return recs


def text_lines(high):
    raw = high[TEXTBASE - HIGH_FROM:TEXTBASE - HIGH_FROM + 0x200]
    raw = raw.split(b"\0")[0]
    return [bytes(c & 0x7F for c in line).decode("ascii", "replace")
            for line in raw.split(b"\r") if line]


def sha(data):
    return hashlib.sha256(data).hexdigest()[:16] if data is not None else None


def seg(data, lo, a, b):
    return data[a - lo:b - lo]


SCREEN_CODES = ("@ABCDEFGHIJKLMNOPQRSTUVWXYZ[\xa3]\u2191\u2190 !\"#$%&'()*+,-./0123456789:;<=>?")


def screen_text(low):
    rows = []
    for r in range(25):
        line = seg(low, LOW_FROM, 0x0400 + r * 40, 0x0400 + r * 40 + 40)
        rows.append("".join(SCREEN_CODES[c & 0x7F] if (c & 0x7F) < 64 else "#" for c in line)
                    .rstrip())
    # VICE 3.7 autostart types "RUN:", later versions "RUN"
    rows = ["RUN" if row == "RUN:" else row for row in rows]
    while rows and not rows[-1]:
        rows.pop()
    return rows


# ----------------------------------------------------------------------------------------
# Cases

class Case:
    def __init__(self, name, scenario, **kw):
        self.name = name
        self.scenario = scenario
        self.kw = kw
        self.size = kw.get("size", 0)


def all_cases(quick):
    cases = [Case("cold_boot", "cold"), Case("warm_start", "warm"),
             Case("basic_run", "basic"),
             Case("directory", "dir"), Case("open_close", "openclose"),
             Case("command_channel", "cmd"), Case("device_not_present", "nodev"),
             Case("file_not_found", "nofile"), Case("multi_files", "multi")]
    for pattern in fixtures.PATTERNS:
        for size in fixtures.SIZES:
            if quick and size >= 8192 and pattern not in ("ALL", "RND"):
                continue
            if quick and size >= 8192 and size > 8192:
                continue
            n = fixtures.name(pattern, size)
            for mode, label in ((MODE_ABS, "load_save_verify"), (MODE_RELOC, "load_reloc"),
                                (MODE_SEQ, "seq_io")):
                # the sequential copy needs size + 2 bytes of RAM below the BASIC ROM at $A000
                if mode == MODE_SEQ and size + 2 > 0xA000 - LOAD_AT:
                    continue
                cases.append(Case("%s/%s" % (label, n), "fileops", mode=mode, pattern=pattern,
                                  size=size))
    return cases


SEQ_FILES = {"SEQA": b"abcdefgh", "SEQB": b"ABCDEFGH", "SEQC": b"01234567"}


def prepare_disk(vice, tmp, case):
    """Disk image with the files this case needs."""
    d64 = os.path.join(tmp, "t.d64")
    files = []

    def host(name, data):
        p = os.path.join(tmp, "h_" + re.sub(r"\W", "_", name))
        with open(p, "wb") as f:
            f.write(data)
        return p

    if case.scenario == "fileops":
        n = fixtures.name(case.kw["pattern"], case.size)
        files.append((host(n, fixtures.prg(case.kw["pattern"], case.size)), n))
    elif case.scenario in ("openclose", "cmd", "nofile", "multi", "dir"):
        for name, data in SEQ_FILES.items():
            files.append((host(name, data), name + ",s"))
        if case.scenario == "dir":
            files.append((host("PRG1", fixtures.prg("ALL", 300)), "PRG1"))
    elif case.scenario == "basic":
        files.append((os.path.join(tmp, "basic.prg"), "BASIC"))
    vice.make_disk(d64, files)
    return d64


def run_case(prog, vice, case, kernal_image):
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        obs = {}
        problems = []
        s = case.scenario
        if s == "cold":
            low = vice.run(None, None, tmp, 0xA480,
                           [("low", LOW_FROM, LOW_TO)])["low"]
            vec = seg(low, LOW_FROM, 0x0314, 0x0334)
            rom_vec = kernal_image[0x1D30:0x1D30 + 32]
            obs["screen"] = screen_text(low)
            obs["zeropage"] = {k: seg(low, LOW_FROM, a, a + n).hex() for k, (a, n) in {
                "txttab": (0x2B, 2), "memtop": (0x37, 2), "memsiz": (0x283, 2)}.items()}
            obs["vectors_match_rom_table"] = vec == rom_vec
            if vec != rom_vec:
                problems.append("vectors $0314-$0333 differ from the ROM table at $FD30")
            return obs, problems
        if s == "basic":
            txt = os.path.join(tmp, "basic.txt")
            with open(txt, "w") as f:
                f.write(BASIC_PROGRAM)
            subprocess.run([find_tool("petcat"), "-w2", "-o", os.path.join(tmp, "basic.prg"),
                            "--", txt], check=True, stdout=subprocess.PIPE)
            d64 = prepare_disk(vice, tmp, case)
            dumps = vice.run(d64, os.path.join(tmp, "basic.prg"), tmp, 0xA480,
                             [("low", LOW_FROM, LOW_TO), ("high", 0xC000, 0xC00F)],
                             skip_first_stop=True)
            obs["results"] = dumps["high"][:4].hex()
            obs["screen"] = screen_text(dumps["low"])
            out = vice.disk_read(d64, "BASICOUT,s")
            obs["file"] = None if out is None else out.hex()
            if dumps["high"][0] != 55:
                problems.append("BASIC loop result is %d, expected 55" % dumps["high"][0])
            return obs, problems

        kw = dict(case.kw)
        pattern = kw.pop("pattern", None)
        mode = kw.get("mode", 0)
        size = case.size
        patch = {}
        if s == "fileops":
            n = fixtures.name(pattern, size)
            if mode == MODE_SEQ:
                patch = dict(n1=n + ",P,R", n2="OUT,S,W", addr=LOAD_AT, size=size + 2)
            elif mode == MODE_RELOC:
                patch = dict(n1=n, addr=RELOC_AT, size=size)
            else:
                patch = dict(n1=n, n2="COPY", addr=LOAD_AT, size=size)
        image = prog.patched(s, mode=mode, **patch)
        prg = os.path.join(tmp, "stock.prg")
        with open(prg, "wb") as f:
            f.write(image)
        d64 = prepare_disk(vice, tmp, case)
        # A file that holds only its load address makes the stock LOAD wait for data that never
        # comes (docs/STOCK_QUIRKS.md); give those cases a cycle budget instead of the full run.
        empty_load = s == "fileops" and size == 0 and mode != MODE_SEQ
        try:
            dumps = vice.run(d64, prg, tmp, prog.done,
                             [("low", LOW_FROM, LOW_TO), ("high", HIGH_FROM, HIGH_TO),
                              ("data", DATA_FROM, DATA_TO)],
                             cycles=400000000 if empty_load else 6000000000)
        except SuiteError as e:
            if not (empty_load and str(e).startswith("no dump")):
                raise
            obs["hangs"] = True
            return obs, problems
        low, high, data = dumps["low"], dumps["high"], dumps["data"]
        obs["log"] = log_records(high)
        if s == "nodev":
            # ST bits 0 and 1 (serial time-outs) depend on the cycle phase of the bus when
            # nobody answers; only the other bits are stable (docs/STOCK_QUIRKS.md).
            for rec in obs["log"]:
                rec["ST"] &= 0xFC
        if s == "fileops":
            want = fixtures.payload(pattern, size)
            at = RELOC_AT if mode == MODE_RELOC else LOAD_AT
            if mode == MODE_SEQ:
                got = data[:size + 2]
                obs["read_ok"] = got == fixtures.prg(pattern, size)
                if not obs["read_ok"]:
                    problems.append("sequential read returned other bytes than the file holds")
                out = vice.disk_read(d64, "OUT,s")
                obs["written_ok"] = out == fixtures.prg(pattern, size)
                if not obs["written_ok"]:
                    problems.append("sequential write produced a different file")
                after = data[size + 2:size + 3]
            else:
                got = seg(data, DATA_FROM, at, at + size)
                # the scenario flips the first byte to provoke a VERIFY error
                if mode == MODE_ABS and size:
                    want = bytes([want[0] ^ 0xFF]) + want[1:]
                obs["loaded_ok"] = got == want
                if got != want:
                    problems.append("LOAD put other data in memory than the file holds")
                after = seg(data, DATA_FROM, at + size, at + size + 1)
                before = seg(data, DATA_FROM, at - 1, at) if at > DATA_FROM else bytes([POISON])
                obs["guard_before_intact"] = before == bytes([POISON])
                if before != bytes([POISON]):
                    problems.append("LOAD wrote before its start address")
                if mode == MODE_ABS:
                    cp = vice.disk_read(d64, "COPY,p")
                    obs["saved_ok"] = cp == fixtures.prg(pattern, size)
                    if not obs["saved_ok"]:
                        problems.append("SAVE wrote a different file (%s)"
                                        % (None if cp is None else "%d bytes" % len(cp)))
            obs["guard_after_intact"] = after == bytes([POISON]) if after else True
            if after and after != bytes([POISON]):
                problems.append("data written past the end of the file")
        elif s == "dir":
            end = (obs["log"][0]["Y"] << 8 | obs["log"][0]["X"]) if obs["log"] else DATA_FROM
            obs["listing"] = seg(data, DATA_FROM, DATA_FROM, max(DATA_FROM, min(end, DATA_TO))).hex()
        elif s == "multi":
            out = vice.disk_read(d64, "MULTW,s")
            want = b"".join(bytes([SEQ_FILES[k][i]]) for i in range(8)
                            for k in ("SEQA", "SEQB"))
            obs["interleaved_ok"] = out == want
            obs["multw"] = None if out is None else out.hex()
            if out != want:
                problems.append("interleaved copy of two files differs")
        elif s == "warm":
            obs["marker"] = high[0xC7F0 - HIGH_FROM]
            obs["hook_reached"] = high[0xC7F1 - HIGH_FROM]
            obs["vectors"] = seg(low, LOW_FROM, 0x0314, 0x0334).hex()
            obs["cursor_colour"] = low[0x0286]
        if s == "openclose":
            obs["directory_bytes"] = high[TEXTBASE - HIGH_FROM:TEXTBASE - HIGH_FROM + 32].hex()
        else:
            obs["text"] = text_lines(high)
        return obs, problems


# ----------------------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--kernal", default=os.path.join(ROOT, "kernal.bin"),
                    help="KERNAL image under test (default kernal.bin)")
    ap.add_argument("--stock", help="stock 901227-03 image (default: the one VICE installs)")
    ap.add_argument("--update-baseline", action="store_true",
                    help="write the results as the baseline; needs the stock ROM")
    ap.add_argument("--only", help="regex: run the cases whose name matches")
    ap.add_argument("--quick", action="store_true",
                    help="skip payloads of 8192 bytes and more (not for CI)")
    ap.add_argument("--jobs", type=int, default=min(4, os.cpu_count() or 1))
    ap.add_argument("--timeout", type=int, default=900, help="seconds per VICE run")
    ap.add_argument("--vice-args", default="", help="extra x64sc arguments")
    ap.add_argument("--list", action="store_true", help="list the cases and exit")
    args = ap.parse_args()

    cases = all_cases(args.quick)
    if args.only:
        cases = [c for c in cases if re.search(args.only, c.name)]
    if args.list:
        print("\n".join(c.name for c in cases))
        return 0
    try:
        with open(args.kernal, "rb") as f:
            kernal = f.read()
        if len(kernal) != 8192:
            raise SuiteError("%s is %d bytes, a KERNAL is 8192" % (args.kernal, len(kernal)))
        if args.update_baseline:
            stock = args.stock or find_stock()
            with open(stock, "rb") as f:
                if crc32(f.read()) != STOCK_CRC32:
                    raise SuiteError("%s is not 901227-03" % stock)
            args.kernal = stock
            with open(stock, "rb") as f:
                kernal = f.read()
        prog = Program()
        vice = Vice(os.path.abspath(args.kernal), args.vice_args.split(), args.timeout)
    except (SuiteError, subprocess.CalledProcessError) as e:
        print("stock suite: %s" % e, file=sys.stderr)
        return 2

    results = {}
    failed = []

    def work(case):
        try:
            return case, run_case(prog, vice, case, kernal), None
        except Exception as e:  # noqa: BLE001
            return case, None, e

    with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
        for case, res, err in pool.map(work, cases):
            if err is not None:
                failed.append((case.name, "harness: %s" % err))
                print("ERROR %s: %s" % (case.name, err))
                continue
            obs, problems = res
            results[case.name] = obs
            if problems:
                failed.append((case.name, "; ".join(problems)))
                print("FAIL  %s: %s" % (case.name, "; ".join(problems)))
            else:
                print("ok    %s" % case.name, flush=True)

    if args.update_baseline:
        if failed:
            print("not writing the baseline: %d case(s) failed" % len(failed), file=sys.stderr)
            return 1
        data = {"_meta": {"kernal": "901227-03", "emulator": "VICE x64sc, 1541 true drive"},
                "cases": results}
        if args.only and os.path.exists(BASELINE):
            with open(BASELINE) as f:
                old = json.load(f)
            old["cases"].update(results)
            data = old
        with open(BASELINE, "w") as f:
            json.dump(data, f, indent=1, sort_keys=True)
            f.write("\n")
        print("baseline written: %d cases" % len(results))
        return 0

    with open(BASELINE) as f:
        expected = json.load(f)["cases"]
    for name, obs in results.items():
        if name not in expected:
            failed.append((name, "no baseline"))
            print("FAIL  %s: no baseline" % name)
        elif obs != expected[name]:
            keys = [k for k in set(obs) | set(expected[name]) if obs.get(k) != expected[name].get(k)]
            failed.append((name, "differs from baseline in %s" % ", ".join(sorted(keys))))
            print("FAIL  %s: differs from baseline in %s" % (name, ", ".join(sorted(keys))))
            for k in sorted(keys):
                print("      %s: got %s, expected %s" % (k, json.dumps(obs.get(k))[:300],
                                                         json.dumps(expected[name].get(k))[:300]))
    print("\n%d cases, %d failed" % (len(cases), len(failed)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
