# Known limitations

Collected from the feature documents. Each item names its source. Unverified means "not run on hardware".

## Space

- The ROM is exactly 8,192 bytes and STOCK has no free bytes ([ROM_BUDGET.md](ROM_BUDGET.md)). New code exists only
  in configurations that drop the cassette code (`NOTAPE`), so those images have **no cassette support**.
- The configurations are separate images; wedge, default device, utilities and keys are not all in one image
  (util = wedge + default device + launcher; keys = wedge + F-keys). See [BUILD_CONFIGS.md](BUILD_CONFIGS.md).
- The `JIFFY`, `MEATLOAF` and `DEBUG` configurations are currently byte-identical to STOCK (no feature code behind
  those flags yet).

## Fast IEC (JiffyDOS-compatible)

Known defects with a JiffyDOS drive, reported as EXPECTED FAIL by `make compat-test` ([COMPAT_MATRIX.md](COMPAT_MATRIX.md)):

- GET#/CHRIN reads of a sequential file lose a byte; two interleaved sequential channels likewise. `@$` is affected
  for the same reason ([DOS_WEDGE.md](DOS_WEDGE.md)).
- `LOAD` of a missing file ends with `?VERIFY ERROR` instead of `FILE NOT FOUND`.
- `LOAD` with sprites enabled corrupts the data (sprite DMA breaks the cycle-exact receive).
- A JiffyDOS `LOAD` cannot target `$0334`.
- The fast LOAD body (`JT_GATE`) is not linked; LOAD uses the fast ACPTR. Its error bound is an open item
  ([ERROR_RECOVERY.md](ERROR_RECOVERY.md)).
- No automatic retry after a failed fast transfer.
- Timings are derived from source, not measured on hardware ([JIFFYDOS.md](JIFFYDOS.md)).

## Stock behaviour kept on purpose

A LOAD of a zero-byte PRG never returns; a LOAD ending above `$A000` reports `?OUT OF MEMORY` after storing the data
([STOCK_QUIRKS.md](STOCK_QUIRKS.md)).

## Wedge, keys, utilities

- Wedge commands work in direct mode only. A very long `@` line is limited by the 80-character input buffer.
- F-key texts are at most 10 bytes including RETURN, uppercase ASCII, fixed at build time ([KEYBOARD_SHORTCUTS.md](KEYBOARD_SHORTCUTS.md)).
- Utilities are at most 4,095 bytes; a longer file overwrites `$D000` and up before it is refused ([UTILITIES.md](UTILITIES.md)).
- The file browser lists at most 1,000 entries; use the filter beyond that. A plain 1541 refuses `CD:`
  (`MOUNT NOT SUPPORTED BY DEVICE`) ([FILE_BROWSER.md](FILE_BROWSER.md)).

## Meatloaf

- Network authentication is sent in clear over the IEC bus.
- There is no unmount command, and no probe for command support.
- Behaviour with slow network sources is documented from source and unverified ([MEATLOAF_PROTOCOL.md](MEATLOAF_PROTOCOL.md)).

## Verification status

- Everything is verified in VICE (x64sc, true 1541) or by static analysis only. Hardware cases, including all of
  [MEATLOAF_TEST_PLAN.md](MEATLOAF_TEST_PLAN.md), are SKIPPED, not PASS ([HARDWARE_TESTING.md](HARDWARE_TESTING.md)).
- JiffyDOS tests need a licensed JiffyDOS drive ROM that is not in the repository; without it they are SKIPPED.
- [IMPLEMENTATION.md](IMPLEMENTATION.md) still holds only a placeholder, and the 18 agent rules in `AGENTS.md` were never supplied.
