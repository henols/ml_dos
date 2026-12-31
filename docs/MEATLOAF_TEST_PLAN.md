# Meatloaf hardware integration test plan (KERNAL-011)

Verifies the findings in [MEATLOAF_PROTOCOL.md](MEATLOAF_PROTOCOL.md) on real hardware. No Meatloaf firmware
change is part of the initial target; a failing case is a finding to record, not a reason to patch Meatloaf.

## 1. Matrix

| Axis | Values |
|---|---|
| Meatloaf firmware | `1afd1c35ac1b04948da6dad4a775ffa20e8a608c`, build `env:lolin-d32-pro`; repeat on any other board variant available (`references/meatloaf/boards/`) |
| ROM | STOCK (901227-03 binary identical), DolffyDOS-based jiffy build (`make`) |
| Jiffy on Meatloaf | enabled (default), disabled with `EJ-` |
| C64 | PAL and NTSC if available; screen on and off (VIC badlines) |
| Media | disk image, directory, HTTP file (fast and deliberately slow server) |

## 2. Cases

| ID | Case | Expected | Maps to |
|---|---|---|---|
| T-DET-1 | Jiffy ROM, Jiffy enabled, `LOAD"$",8` | detected, jiffy path used | detection |
| T-DET-2 | Jiffy ROM, `EJ-` sent first | stock speed, no error | detection fallback |
| T-DET-3 | STOCK ROM | works at stock speed | no regression |
| T-DET-4 | Probe window sweep: vary `JD_WINDOW` (`dolffydos kernal.asm:3892`) down until detection fails | margin documented | timing margin |
| T-DIR | Directory load | correct listing | LOAD |
| T-LOAD-S | Small file (1, 253, 254, 255, 256, 257 bytes) | exact size, correct last byte, ST `$40` at end | EOI |
| T-LOAD-L | 40 KB program, compare checksum with stock path | identical | LOAD |
| T-LOAD-B | Secondary `0x61` TALK from a test program | block mode works or is recorded as unsupported by KERNAL | block mode |
| T-SAVE-S | Save 1, 254, 255, 256 byte files, read back | identical bytes | SAVE/EOI |
| T-SAVE-L | Save 40 KB, verify | `VERIFY` ok | SAVE |
| T-ERR | Load missing file, read error channel | `62,FILE NOT FOUND` | errors |
| T-ATN | Press RESTORE/abort or send ATN mid-transfer | bus returns to idle, no hang | ATN abort |
| T-STALL | HTTP file with server delay 1 s, 5 s, 12 s | recorded outcome (host timeout, status text, or success) | stalls |
| T-HOT | Power-cycle Meatloaf with C64 on, then load | recovers | reset |
| T-DIR-WEDGE | `@$`, `@$:A*`, RUN/STOP during `@$` | listing, filter honored, cancel returns bus to idle, BASIC program intact | wedge directory; hardware only, CI reports SKIPPED |
| T-MULTI | Second device on bus (real 1541 as 9) | no interference | bus sharing |

## 3. Logging

For each run record: date, firmware SHA, board, ROM image and SHA-256, C64 model, case ID, result
(pass/fail/notes). Capture ATN/CLK/DATA with a logic analyzer for T-DET-1, T-LOAD-S and T-SAVE-S, and the Meatloaf
debug console line (`IECBusHandler.cpp:2117`: stage, timeouts, flags) after any failure.

## 4. Acceptance mapping

- Computer/peripheral expectations: T-DET-*, T-LOAD-*, T-SAVE-*.
- Interoperability differences: T-DET-4, T-LOAD-B, T-MULTI.
- Network stalls: T-STALL.
- Stop condition: any failure that needs a Meatloaf change is reported against the pinned SHA before work continues.

## 5. External utility launcher (KERNAL-040)

Hardware cases, CI reports SKIPPED, never PASS. The VICE tests (`make util-test`) use a 1541 and the file names
`/SYSTEM/<NAME>.PRG`, which a 1541 accepts as a plain 16-character name.

| ID | Action | Expected | Notes |
|---|---|---|---|
| T-UTIL-1 | `@!BROWSER` with `/system/browser.prg` on the SD card | utility runs, returns to `READY.` | path and case handling of Meatloaf for `/system/x.prg` (PETSCII upper case sent) |
| T-UTIL-2 | `@!NOPE` | `?FILE NOT FOUND ERROR` within the Meatloaf timeout (10 s), prompt returns | |
| T-UTIL-3 | SD card missing | `?FILE NOT FOUND ERROR` or `?DEVICE NOT PRESENT`, prompt returns, no hang | |
| T-UTIL-4 | Replace `/system/browser.prg` on the card, run again | new behaviour, no ROM change | |
| T-UTIL-5 | 8 character name, upper and lower case | found; record whether Meatloaf matches case-insensitively | |

## 6. Wedge aliases (KERNAL-039)

Hardware cases with `build/meatloaf/kernal.bin`; CI reports SKIPPED, never PASS. `make meatloaf-test` proves in VICE
with a 1541 only what is sent, not what Meatloaf does with it.

| ID | Action | Expected | Notes |
|---|---|---|---|
| T-ML-1 | `@MOUNT X.D64`, then `@$` | image entered, directory of the image | same as `@CD:X.D64` |
| T-ML-2 | `@UMOUNT` | back in the parent directory | `CD:..`; fallback `CD:_` if `..` fails outside a virtual drive |
| T-ML-3 | `@INFO` | status 73 with the firmware version | |
| T-ML-4 | `@TIME` | status line with the date/time (`T-RA`) | record the format |
| T-ML-5 | `@IP`, `@FAST`, `@FB` | `NOT SUPPORTED`, no bus traffic | |
| T-ML-6 | `@MOUNTX`, `@CD:..` | reach Meatloaf unchanged | |
