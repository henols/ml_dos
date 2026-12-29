# 04 Unused error messages

## Affected code

MESSAGES segment $F0BD-$F13D (129 bytes, `messages.s`). Result of `make removal-eval`:

| Label | Bytes | Text | Used by | Status |
|-------|------:|------|---------|--------|
| `ms1` | 12 | I/O ERROR | errorhandler, load, save, tape | shared |
| `ms5` | 11 | SEARCHING | load | shared |
| `ms6` | 4 | FOR | load | shared |
| `ms7` | 19 | PRESS PLAY ON TAPE | tapecontrol | tape only |
| `ms8` | 27 | PRESS RECORD & PLAY ON TAPE | tapecontrol | tape only |
| `ms10` | 8 | LOADING | load | shared |
| `ms11` | 8 | SAVING | save | shared |
| `ms21` | 10 | VERIFYING | load | shared |
| `ms17` | 7 | FOUND | tapefile | tape only |
| `ms18` | 4 | OK | tapecontrol | tape only |

## Finding

No message is unreferenced: **0 bytes** are removable on their own. The 57 bytes of tape-only
messages go away with [01-datasette.md](01-datasette.md) and are counted there. KERNAL error texts
(`error1`-`error9`) are numbers printed after `ms1`; they have no strings. The two commented-out
messages `ms34`, `ms36` in `messages.s` are not assembled.

Nearby unused space is padding, not messages: $E4B7-$E4D2 (28 bytes of $AA), $EC78-$EC7F (8),
$ECB9-$ECC9 (17): 53 bytes, fragmented. Using it would put new code in stock locations and
needs an approved change; it is a place to hold small stubs, not a saving.

## Shared dependencies

Messages are addressed by `ms*` offsets from `ms1` in `ldy #ms5-ms1`. Moving or deleting a
message changes the offsets of the others. BASIC prints its own errors from `basic/`.

## Compatibility impact

None while no message is removed. Visible message text stays as in STOCK.

## Entry points that remain

All 48. `spmsg`/`msg` are internal.

## Implementation sketch

None proposed. If 01 is approved, drop the four tape-only entries behind `.ifndef NOTAPE`; the
remaining offsets are recomputed by the assembler.

## Alternatives

Shorten `ms1`: rejected, that changes visible output.

## Risk

None for the proposal (no action). Visible text changes would break compatibility tests.

Status: PROPOSED — awaiting explicit approval
