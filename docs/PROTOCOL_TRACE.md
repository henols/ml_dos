# IEC protocol tracing (KERNAL-027)

Optional tooling that records the C64 side of the serial bus in VICE and decides, from the trace, whether
the JiffyDOS negotiation and fast transfers happened correctly. It is off by default, not part of the
ROM, and not part of the mandatory CI job. Everything here is Python 3 with no extra dependencies.

| File | Purpose |
|---|---|
| `tools/iec_trace.py` | `capture` (runs x64sc) and `parse` (monitor log to events) |
| `tools/iec_decode.py` | `decode` (events to groups and findings) and `compare` (two traces) |
| `test/test_iec_trace.py` | Tests on synthetic traces; no VICE and no proprietary ROM needed |
| `make iec-trace` | Capture and decode `build/jiffy/kernal.bin` into `build/trace/` |

## 1. VICE capabilities (x64sc 3.10)

* `trace store dd00` / `trace load dd00` in a `-moncommands` file log every host access of the serial
  port. Each hit prints the instruction (`.C:ee93 STA $DD00 - A:57 ... <cycle>`). The trace is run with
  `-console` so the log goes to stdout.
* A store line carries the written value in the register shown after `A:`/`X:`/`Y:`. A load line does
  not show the value read, so a checkpoint command (`command 2 "m dd00 dd00"`) dumps the byte read
  (`>C:dd00 97`). The parser joins the two.
* Drive side: `device 8:` then `trace store 1800` records the 1541 VIA writes (`.8:ebdc ...`). A
  dump command on the drive load point re-triggers forever, so the drive is recorded by a separate
  store-only run. The drive trace needs more than about 3M cycles before the first hit appears.
  Drive reads of `$1800` are therefore not captured.
* Host and drive runs are separate emulations of the same deterministic start; their cycle stamps agree
  closely but cross-CPU order is approximate. The decoder classifies the host side only. Drive events
  are kept in the file as context.
* Not used: the binary monitor (the existing `test/harness/vice.py`) has no per-access logging.

## 2. Event format

JSON lines, one event per line, keys sorted: `{"cyc": 2170519, "side": "host", "op": "w",
"addr": 56576, "val": 15, "pc": 61066}`. `cyc` is the 6510 cycle at the start of the instruction,
`side` is `host` or `drive`, `op` is `r` or `w`, `addr` is `$DD00` (host) or `$1800` (drive).

## 3. Capture

```
python3 tools/iec_trace.py capture --kernal build/jiffy/kernal.bin --drive --disk t.d64 \
    --keys 'load"t",8\n' -o trace.jsonl
make iec-trace TRACE_ARGS='--drive --disk t.d64 --keys "load\"t\",8\n"'
```

`--drive-rom <file>` selects a JiffyDOS drive ROM (not distributed; never commit it or a trace made
with it). Without x64sc or the KERNAL image the tool prints `SKIPPED` and exits 2. It never reports a
pass without a capture.

## 4. Classification

`iec_decode.py decode` uses event order and edge structure only. Elapsed time is never an input, so
a slow or a fast machine gives the same classification (tested by scaling the stamps 0.5x to 10x).

| Group | Rule |
|---|---|
| `atn_byte` | 9 host CLK release edges under ATN (ready + 8 bits); `val` is the byte |
| `negotiation` | Between the 7th and 8th data bit, a poll loop of 5 or more consecutive port reads is the probe (stock `isour` reads at most 3 in a row). DATA-in low then high again = `jiffy`; always high = `stock`; no loop = `no_probe` (host without probe) |
| `fast_rx` | Outside ATN: write (edge), exactly 5 reads, write (park). Reads 0-3 give the byte (5.4 of `JIFFYDOS.md`); read 4 is the terminal sample: CLK L / DATA H = `more`, CLK H / DATA L = `eoi` |
| `fast_tx` | Outside ATN, after a read: a run of 6 (no EOI) or 7 (EOI marker) writes. Writes 1-4 are the slots (6.3 of `JIFFYDOS.md`) |
| `std_tx` | Outside ATN: 9 host CLK release edges |

Findings (exit code 1): `fast_without_negotiation`, `negotiated_but_standard`, `probe_on_other_command`
(poll loop in a command that is not TALK/LISTEN class), `bad_terminal` (CLK and DATA equal in the
terminal sample), `bad_eoi_marker` (marker leaves CLK or DATA asserted), `send_not_parked` (DATA not
asserted at the end), `bank_changed` (VIC bank bits change inside a fast transfer).

Limits: the probe is recognised by the poll loop in the host code, so a drive that answers late
(after the window) looks like `stock`. Bit values of fast bytes are verified by decoding and comparing
with the expected data (the `compare` command or the caller), not by the decoder alone. UNTALK/UNLISTEN
fall in the probed class (VT-04) and are reported like TALK/LISTEN.

## 5. Timing tolerances

`decode` also writes `timing_out_of_tolerance`: for each fast group the offsets from the sync edge
write against the nominal budgets of `docs/JIFFY_TIMING.md`:

* receive reads 16, 26, 36, 48, terminal 59, ACK write 63;
* send slots 11, 23, 35, 47, then re-park 61 (no EOI) or EOI marker 60 and re-park 78.

The tolerance is +-4 cycles (`DEFAULT_TOL`, `--tol N`): one load or store instruction of jitter. The
stamp is the instruction start, so a constant bias cancels in offsets from the edge. This report is
informational. The hard cycle budgets stay in `tools/jiffy_timing.py` and `test/test_jiffy_vice.py`
(KERNAL-019). Active sprites add up to +38 (receive) and +19 (send) cycles and are expected to
exceed the tolerance. A group out of tolerance is still classified as a fast transfer.

## 6. Comparison

```
python3 tools/iec_decode.py compare ours.jsonl reference.jsonl [--tol 4] [--no-timing]
```

Arguments may be traces or `decode` output. The structural projection (kinds, bytes, EOI, negotiation
result, finding kinds) must match exactly; timing offsets must agree within `--tol`. Exit 0 = match,
1 = differences (JSON list on stdout), 2 = SKIPPED (input missing). To compare with DolffyDOS, capture
both builds (`make dolffydos` builds the reference KERNAL) with the same disk and keys. Real fast
transfers need a JiffyDOS drive ROM (`--drive-rom`); without it the capture only shows `no_probe`
or `stock` negotiation and the comparison is reported SKIPPED by the caller, never PASS.

## 7. Repeatability

Decoding is deterministic (sorted keys, no clocks or paths in the output). The same trace always
gives byte-identical JSON, and VICE with `-warp` and fixed inputs gives the same trace.
