# Compatibility matrix (KERNAL-026)

`make compat-test` runs the matrix and writes `build/compat/report.md` / `report.json`. The report
lists the KERNAL image hash, the stock 901227-03 hash, the emulator version, the `c1541` binary and
the drive firmware in use (the JiffyDOS ROM hash is deliberately left out so the report can be a
CI artifact). Use `COMPAT_ARGS="--only Protocol"` to select tests and `--require-jiffy` to make a
SKIPPED JiffyDOS cell a failure (release validation). Full run: about 25 minutes.

KERNAL under test: `build/jiffy-send/kernal.bin` (every JiffyDOS path armed). Cells: drive
(stock 1541 / JiffyDOS 1541 via `JIFFY_DRIVE_ROM`) x video (PAL / NTSC). JiffyDOS cells without the
ROM are **SKIPPED**, never PASS.

| Module | Covers |
|---|---|
| `test/test_compat_data.py` | all 256 byte values, fills 00/FF/55/AA/0F/F0/33/CC, walking and alternating bits, seeded random payloads, page-boundary sizes, load addresses ($0334, $0801, $20FF/$2100, ending at $A000, $C000/$C0FF), relocated LOAD, 20 repeated LOADs, SAVE round trips, sequential-file boundaries (253-257, 508-510 bytes) with ST/EOI on the final byte |
| `test/test_compat_system.py` | missing device, file not found, recovery afterwards, device switching 8/9, two channels interleaved, RUN/STOP during LOAD, VIC-II/sprite/colour state, IRQ/NMI vectors and jiffy clock, PAL/NTSC flag |
| `test/test_compat_jiffy.py` | counting checkpoints on `JT_RX` / `JS_TX` prove the fast protocol carried every payload byte (JiffyDOS drive) and was not used at all (stock drive, standard fallback); protocol selection per device |

## Findings

* **Known defect (expected failure):** with a JiffyDOS drive the jiffy-send KERNAL returns wrong
  data for GET#/CHRIN reads of a sequential file (a byte is lost; the same KERNAL reads the file
  correctly from a stock drive). `JiffyDriveData.test_sequential_boundaries_and_eoi` is marked
  `expectedFailure`; remove the marker when fixed.
* **Known defects with a JiffyDOS drive (expected failures, system matrix):**
  `LOAD` of a missing file ends with `?VERIFY ERROR` instead of `FILE NOT FOUND`;
  two interleaved sequential channels lose a byte (same defect as above); `LOAD` with sprites
  enabled corrupts the payload (sprite DMA breaks the cycle-exact fast receive; the KERNAL does
  not disable sprites during the transfer). Screen/colour state without sprites is preserved
  (`test_screen_and_colour_state_preserved` passes). The matrix reports these as EXPECTED FAIL;
  a fix turns them into FAIL until the marker in `KNOWN_JIFFY_DEFECTS` is removed.
* JiffyDOS `LOAD` cannot target `$0334`: `JT_TERM` (KERNAL-020 scratch byte) lives there. That
  cell is skipped for the JiffyDOS drive.
* Stock KERNAL quirks recorded, not bugs: LOAD of a zero-byte PRG never returns to READY; LOAD
  ending above `$A000` reports `?OUT OF MEMORY` after the data has been stored.

## Harness robustness

`run_command` only accepts `READY.` that follows the echoed command, so a stale prompt cannot end a
LOAD early. A test is re-run (up to twice) when the VICE process itself dies (monitor closed, broken
pipe), which happens on heavily loaded hosts; assertion failures are never retried.

`load_at` lets the machine run half a second after `READY.` before it reads the end pointer
(`$AE/$AF`). Sampled immediately, the pointer was stale in about 1 of 100 loads with the jiffy-send KERNAL (not seen in 40 loads of the stock KERNAL),
while the loaded data was always intact and the pointer was correct a moment later.
