# 05 Duplicate routines

## Affected code

Identical byte runs of 12 bytes or more, found by `tools/rom_budget.py --analyze` and filtered by
`make removal-eval` to those outside the Datasette and RS232 regions and outside message text (the
run at $F0DE/$F0F9 is the repeated `ON TAPE` text of `ms7`/`ms8`, tape-only data):

| Run | Bytes | Net saving |
|-----|------:|-----------:|
| $F20E and $F250 | 13 | 6 |
| $ED62 and $EE56 | 13 | 6 |
| $E8EA and $E981 | 13 | 6 |
| $F4AB and $F5ED | 12 | 5 |
| $E1F0 and $E23F | 12 | 5 |
| **Total** | 63 | **28** |

Net = run length - 7: the second copy becomes a 3-byte `JSR`, the first copy needs an `RTS` (1) and
a `JSR` (3) at its own place. If a run already ends in `RTS` the saving is run length - 3 (48
bytes in total). ROM_BUDGET's early estimate of about 60 bytes, which counted six runs including
message text, was too high.

## Shared dependencies

A run is a byte sequence, not a routine: it may contain relative branches or position-dependent
operands that happen to match, or end in the middle of a routine. Each needs reading in
the source (`editor.*.s`, `channelio.s`, `messages.s`, `basic/`). $E1F0/$E23F and $E8EA/$E981 lie
in BASIC and the screen editor.

## Compatibility impact

Changes the cycle count of the routines (JSR+RTS adds 12 cycles) and the stack depth by two
bytes. Timing-sensitive code (serial `ud60`, raster IRQ) must not be touched. Stock quirks listed
in `docs/STOCK_QUIRKS.md` that depend on exact timing rule a run out.

## Behaviour after removal

Identical output. This is a code-motion only change.

## Entry points that remain

All 48, as no run starts at a jump table target.

## Implementation sketch

Config-guarded, `.ifdef DEDUP`, in `kernal/extensions/`. Because original `basic/` and `kernal/*.s`
files must not be edited outside guards, this means placing the guards in those files. That is
the largest process cost of the candidate.

## Alternatives

Skip it: 28 bytes (48 at best) is less than 2% of the Jiffy budget and touches BASIC.

## Risk

High per byte saved: the stock code is changed in 12 places for 28 bytes, and STOCK would no longer
be identical to 901227-03.

Status: PROPOSED — awaiting explicit approval
