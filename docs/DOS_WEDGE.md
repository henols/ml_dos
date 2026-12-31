# DOS wedge (KERNAL-034)

Opt-in build: `make wedge-config` (`-D WEDGE`, output `build/wedge/`). STOCK and every other
config contain no wedge code. BASIC ROM sources are untouched.

## Survey
- CHRGET-patch wedges (DOS 5.1): patch zero-page CHRGET; BASIC cold start rewrites it.
- BASIC-ROM-patch wedges (JiffyDOS): edit BASIC; not allowed here.
- This wedge: hooks the KERNAL CHRIN vector (`ibasin`, $0324) installed by `restor`. The
  `references/` submodules (Open ROMs, DolffyDOS) were empty, so this rests on documented behaviour.

## Commands (direct mode only, line starts with `@`)
| Input | Action |
|---|---|
| `@` | print drive status |
| `@$` | directory (channel 0, program memory untouched, no LOAD) |
| `@$:AL*` | directory with a drive-side filter (everything after `$` is passed as the channel-0 name) |
| `@<n>` | set default device, 4..30 (stored in $0313; 0 = 8; with `-D DEFDEV` `@0` clears it, see [DEFAULT_DEVICE.md](DEFAULT_DEVICE.md)); else `?ILLEGAL DEVICE NUMBER` |
| `@<cmd>` | send DOS command on channel 15, print status unless OK |
| `@HELP` | list commands |
| `@MOUNT <x>`, `@UMOUNT`, `@INFO`, `@TIME`, `@IP`, `@FAST`, `@FB` | Meatloaf aliases (`make meatloaf-config` only, KERNAL-039, see MEATLOAF_COMMANDS.md) |
| `@!<name>` | run the external utility `/SYSTEM/<NAME>.PRG` (`make util-config` only, KERNAL-040, see UTILITIES.md) |

Direct mode is detected by the caller's return address of `inlin` (`nmain`+2, $A485); INPUT/GET
pass through unchanged. `tools/wedge-check.py` verifies the hard-coded stock addresses.
Absent device: `?DEVICE NOT PRESENT`.

## Known limitation
`@$` reads the listing as a record stream and stops on a bus error or on RUN/STOP; every exit untalks and closes channel 0, so BASIC program, variables and open files are unchanged. Empty, large (100+ files) and filtered listings are covered by `make wedge-test`.

`@$` against a JiffyDOS drive fails because of the pre-existing defect in docs/COMPAT_MATRIX.md (the jiffy KERNAL loses a byte on non-LOAD receives from a JiffyDOS drive). The test reports it as EXPECTED FAIL and turns into a FAIL once that defect is fixed.
Status, commands and device selection work on both drive types.

## Memory/ROM
Uses $0200-$0250 (input buffer), $0313. Code is in WEDGE_A/B/C/E segments of `rom-jiffy.cfg`
in free NOTAPE space; `rom_budget.py --vector-override 16=wedge_basin` allows the one vectss change.

Function key shortcuts that type wedge commands (`@$`, `@`, ...) are in `docs/KEYBOARD_SHORTCUTS.md` (`make keys-config`).

The Meatloaf commands that can be typed after `@` are listed in [MEATLOAF.md](MEATLOAF.md).
