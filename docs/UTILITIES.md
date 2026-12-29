# External utility launcher (KERNAL-040)

Utilities (browser, settings, diagnostics, network, disk manager, help) are PRG files on the Meatloaf device,
not ROM code. The ROM only holds a launcher of 159 bytes (`UTIL_A`/`UTIL_B`, `docs/ROM_BUDGET.md`).
Build and test: `make util-config`, `make util-test`. The launcher is in no other configuration; STOCK is unchanged.

## Use

`@!<name>` at the direct-mode prompt (a wedge command, `docs/DOS_WEDGE.md`) loads `/SYSTEM/<NAME>.PRG` from the
wedge default device (`@<n>`, `$0313`, 0 = 8) and runs it.

Layout on the device: `/system/browser.prg`, `settings.prg`, `diagnostics.prg`, `network.prg`, `diskmanager.prg`,
`help.prg`. The ROM has no list of them: any file in `/system/` whose name is 1 to 8 characters of `A-Z 0-9 - _`
can be started. Other names give `?SYNTAX ERROR` before any bus traffic.

## Contract for a utility

- The file is loaded to `$C000`. The load address in the PRG header is ignored, the header must be `$00 $C0`
  (so the same file also works with `LOAD"..",8,1`).
- Maximum 4095 bytes (`$C000-$CFFF`). A file that ends at `$D000` or above is refused with `?OUT OF MEMORY` and
  is not run. Limitation: the KERNAL LOAD has already written the file by then, so a longer file overwrites
  `$D000` and up (I/O and RAM). Keep utilities within 4 KB.
- Entry is `$C000` by `JSR`. The utility may use `$C000-$CFFF`, zero page `$FB-$FE`, the cassette buffer
  (`$033C-$03FB`, it holds the file name only until the load ends) and the KERNAL jump table.
- It must keep `$0313`, the BASIC pointers and the stack depth, and return with `RTS`. Then BASIC prints `READY.`.
  `JMP $A474` is also allowed.
- BASIC program and variables are not touched by the launcher (LOAD at an explicit address does not change
  TXTTAB/VARTAB). A utility that needs BASIC RAM must say so and may overwrite the program (a warning is its job).
- Destructive operations (scratch, format, validate, write sectors) are never done by the launcher. A utility that
  does one must show what it will do and ask for an explicit `Y` first. Disk manager and any other writer must
  follow this rule.

## Errors

| Condition | Result |
|---|---|
| name empty, over 8 characters or with other characters | `?SYNTAX ERROR`, no bus traffic |
| no device answers | `?DEVICE NOT PRESENT` |
| device answers, file not found (also no SD card, Meatloaf failure) | `?FILE NOT FOUND` |
| file ends at `$D000` or above | `?OUT OF MEMORY`, nothing runs |

The load is a normal KERNAL LOAD, so it ends with the bus error, the end of the file or the Meatloaf timeout
(10 s); RUN/STOP also stops it. No condition leaves the prompt hanging. Without Meatloaf, with a plain disk drive,
`/SYSTEM/<NAME>.PRG` is simply a file name of at most 16 characters (names of up to 4 characters).

## Update procedure

Replace the file on the device. No ROM change and no rebuild. `test_utility_updated_without_rom_rebuild` shows it.

## Tests and assumptions

`test/test_util_vice.py` writes test utilities (`LDA #v / STA $02A7 / RTS`) as `/system/test.prg` and checks run and
return, replacement, header ignored, missing file, no drive, invalid names, oversize, BASIC program untouched and the
default device. The names are written with lower case ASCII, which c1541 stores as the unshifted PETSCII the
launcher sends. Real Meatloaf (path and case handling, SD card missing) is in `docs/MEATLOAF_TEST_PLAN.md` section 5
and is not verified here; it is reported SKIPPED, never PASS.
