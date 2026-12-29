# 03 Tape buffer management

## Affected code

RAM: `tbuffr` $033C-$03FB (192 bytes of RAM, not ROM bytes) and zero page `tape1` $B2-$B3.
ROM: every `lda/sta (tape1),y` and the buffer setup in `init.s`.

From `make removal-eval`: 9 pointer uses lie inside TAPE (already counted in
[01](01-datasette.md)); 8 lie outside it ($F1A9, $F1F3, $F1FA, $F3CE, $F56E, $F573, $F57F,
$F588; `open.s`, `load.s`, `channelio.s`), 2 bytes each = 16 bytes; the setup `ldx/ldy/stx/sty` at
$FD5F is 8 bytes. Gross 42, net 24 ROM bytes beyond the Datasette candidate.

## Shared dependencies

`tape1` is read by `open.s` (file header buffer), `load.s` (tape header parse) and
`channelio.s` (`jtg10`, `bo20`). The IEC path does not use it. $033C-$03FB is also used by BASIC
(`code*.s`) and by programs as scratch memory, so the RAM must not be reused by KERNAL code.

## Compatibility impact

Releasing the area gives programs nothing new: they already use it. Losing `tape1` removes the
documented pointer to it ($B2/$B3), which some programs read. This is why RAM is not counted as
ROM savings.

## Behaviour after removal

Unchanged, given [01](01-datasette.md) is approved first: device 1 is refused before any
`tape1` code runs.

## Entry points that remain

All 48.

## Implementation sketch

Only after 01: guard the 8 outside uses and the `init.s` setup with `.ifndef NOTAPE`; keep the
`tape1` label defined in `declare.s` so `MEMORY_MAP.md` does not change (`make memmap-check`).

## Alternatives

Leave as is: 24 bytes do not justify touching `open.s` and `load.s`.

## Risk

Low for ROM, medium for compatibility because of programs that read `$B2/$B3`.

Status: PROPOSED — awaiting explicit approval
