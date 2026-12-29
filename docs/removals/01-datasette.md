# 01 Datasette support

## Affected code

TAPE segment $F72C-$FCE1, 1462 bytes (`tapefile.s`, `tapecontrol.s`, `read.s`, `write.s`).
Outside it: `fpatch` (12 bytes, KPATCH), `bsit` (8 bytes, INIT) and the messages used only by tape
code: `ms7` (19), `ms8` (27), `ms17` (7), `ms18` (4). That is 77 bytes outside TAPE.

## Already implemented

The NOTAPE configuration (`make jiffy-config`, `kernal/extensions/notape.s`, issue #24) removes the
TAPE segment in the JiffyDOS build. It keeps 58 bytes of stubs, so 1404 bytes are free, of which
607 are contiguous ($F92F-$FB8D). The STOCK ROM is not changed. This document therefore asks for
nothing new in the Jiffy build; it records what a STOCK-side removal would add: the 77 remnant
bytes and a stub-free layout.

## Shared dependencies (must stay, or be stubbed)

From `make removal-eval`: `rd300`, `cmpste`, `incsal` (used by IEC SAVE, 26 bytes), `zzz` (OPEN, LOAD,
SAVE, CLOSE reach it for device 1), the `fah`, `tapeh`, `faf`, `jtp20`, `cste1`, `cste2`, `rblk`,
`trd`, `wblk`, `twrt` call targets, `tstop` (BASIC `code9.s`, `code15.s`), `read`, `wrtn`, `wrtz`
(cassette irq table in `init.s`), `write`. All are kept as stubs or verbatim copies in NOTAPE.
BASIC calls `tstop` at $F8D0; a removal must keep the address valid.

## Compatibility impact

Programs using device 1 (cassette) stop working. Programs that call `$F8D0`-area routines directly
or place code in the tape buffer are covered in [03-tape-buffer.md](03-tape-buffer.md). Public jump
table entries do not point into TAPE (`make removal-eval`: none).

## Behaviour after removal

`zzz` returns carry clear, so OPEN, LOAD, SAVE and VERIFY on device 1 end in
`?ILLEGAL DEVICE NUMBER` through existing stock code. Verified by `test/test_notape.py`.

## Entry points that remain

All 48 (jump table, `vectss`, hardware vectors). Unchanged by NOTAPE.

## Implementation sketch

Keep `notape.s` as is. For the STOCK-side extras: guard `fpatch`, the `bsit` table and the four
messages with `.ifndef NOTAPE` in the config-guard style of `kernal.s`. Rebalance with
`tools/notape-balance.py`.

## Alternatives

Keep the tape code in STOCK and remove it only in Jiffy builds (current state).

## Risk

Low in the Jiffy build (shipped). Medium for any STOCK change: it breaks binary identity with
901227-03 by design, so it can only be a separate named configuration.

Status: PROPOSED — awaiting explicit approval
