# Fast IEC send (KERNAL-021)

The DolffyDOS send path (`kernal/jiffy/jiffy_send.s`, ported in KERNAL-016) is wired into the
stock serial byte engine `isour`. Built only with `-D JIFFY_SEND` (with `NOTAPE`):
`make jiffy-send-config` -> `build/jiffy-send/`. STOCK is unchanged and still matches
`baseline/stock.sha256`.

## Flow
`isour` is `sei` + `jmp JS_ENTRY` (same 4 bytes as the stock `sei` + `jsr datahi`; the stock
continuation is `isour_go`, `$ED44`).  `JS_ENTRY` (`kernal/jiffy/jiffy_sendgate.s`):

| Condition | Path |
|-----------|------|
| `JFLAG` ($9E) bit 7 clear (device not JiffyDOS) | `JS_GATE` -> `JS_STOCK` -> `JS_SLOW` -> stock `isour_go` |
| ATN asserted (command byte: LISTEN, TALK, secondary, UNLISTEN) | same, standard IEC |
| armed and ATN released (data byte) | wait for DATA released, then `JS_TX`: four bit pairs, VIC bank bits kept |

All data bytes pass through `isour`: `CIOUT` buffers one byte (`c3p0`) and sends the previous one;
`LISTEN` secondary / `UNLSN` / `CLSEI` send the pending last byte with EOI (`R2D2` bit 7), so the
final byte and UNLISTEN flush use the same path. The EOI marker is added by `JS_TX` for that byte.

## Timeout
Upstream `JS_WAIT` spins forever. `JS_ENTRY` first waits up to ~1 s for the drive to release DATA;
on expiry it ends in `JE_RECOVER` (ST = 1 write timeout, lines released, IRQs enabled, pending
byte dropped, fast mode cleared; see `docs/ERROR_RECOVERY.md`). Timing from sync
edge to slot 4 is untouched (`tools/jiffy_compare.py` still matches upstream).

## Gating
Uses `JFLAG` bit 7, set by drive detection (KERNAL-018/019, not yet in this repo). The switch to
`iec_state_fast` (KERNAL-017) is deferred until that module is wired in. IRQs stay masked after a
fast byte until the stock `cli` on the next stock path/`clsei`, as upstream.

## Tests
`make jiffy-send-test`: `test/test_jiffy_send.py` (all 256 values x 4 VIC banks, splice, layout,
fallbacks) and `test/test_jiffy_send_vice.py` (stock drive stays standard; JiffyDOS drive tests
need `JIFFY_DRIVE_ROM` and are SKIPPED, never PASS, without it).

## Layout with detect and receive

`make jiffy-send-config` links the send code together with KERNAL-018 detection and KERNAL-020 receive
(`-D JIFFY_DETECT -D JIFFY_ACPTR -D JIFFY_SEND`). The send segments (`JIFFY_ENTRY`, `JIFFY_PREP`,
`JIFFY_JSBANK`, `JIFFY_GATE`, `JIFFY_TAB`) float after `JIFFY_DETECT`; `JIFFY_TX` is pinned at `$FB00` so
the cycle-critical burst stays inside one page. `JS_SLOW` shares `JIFFY_STUB` with the receive and detect stubs.

## SAVE (KERNAL-023)

SAVE uses the accelerated `ciout` from the fast-send build unchanged: `kernal/save.s` is not
modified, so the entry point, start/exclusive-end handling, PRG header, open/close, final-byte
EOI and RUN/STOP behaviour are those of the stock `nsave`. The header and payload go through
`ciout` -> `isour` -> fast send when armed; ATN command bytes use the stock path.

### Known limit: source range overlapping the scratch page

The armed fast path keeps its working variables in `$0334-$033E` (`kernal/jiffy/jiffy_vars.inc`).
A SAVE whose source range covers those 11 bytes therefore writes the live scratch values for them
(for example `JS_S2` at `$0335`), not the caller's data. Every other byte, including `$033F` and up,
is exact, and the standard (unarmed) path is exact everywhere. This is by design (the same page is
free in the stock KERNAL and used by JiffyDOS itself) and is pinned by
`test_save_over_scratch_page_*`.

### Separate SAVE loop: evaluated, not added

Measurement (`python3 test/measure_jiffy_save.py`, CIA1 time-of-day in VICE, 6144
bytes from `$0801`, PAL, includes a few 0.1 s for typing and open/close):

| Drive / KERNAL | Time | Cycles per byte |
|---|---|---|
| standard 1541 / STOCK | 17.8 s | 2854 |
| standard 1541 / fast-send (unarmed) | 18.6 s | 2983 |
| JiffyDOS drive / STOCK | 14.3 s | 2293 |
| JiffyDOS drive / fast-send (armed) | 8.7 s | 1395 |

The armed SAVE is limited by the drive writing blocks, not by the C64 loop. The `nsave` loop
(`cmpste`, `lda (sal),y`, `jsr ciout`, `jsr stop`, `incsal`) costs roughly 90-100 cycles per byte
outside `ciout`, counted from `save.s`/`cmpste`/`nstop`/`incsal`. Even a loop with zero overhead
would save under 7 % of 1395 cycles/byte, below the 15 % threshold set in the plan, so no separate
loop is added and the ROM budget stays free. On a standard 1541 the unarmed fast-send build is about 4.5 % slower than STOCK (2983 vs 2854 cycles/byte), measured end to end; the gain exists only with a JiffyDOS drive.

### Tests

`make jiffy-save-test` checks (against VICE with a true 1541, and a JiffyDOS drive when
`JIFFY_DRIVE_ROM` is set, otherwise SKIPPED): PRG header, byte-exact payload, lengths
0/1/2/255/256/257/512, exclusive end, a SAVE ending at `$FFFF` (ROM tail), the final byte flushed
(CIOUT buffer flag clear and ST = 0 after each SAVE), differential equality with the STOCK KERNAL,
and RUN/STOP interrupting a long SAVE on both the STOCK and the fast-send KERNAL, followed by
running IRQs, a clear CIOUT buffer and a working next SAVE. After a STOP, BASIC aborts the rest of
the line, so the test detects the return from the `?BREAK ERROR` / `READY.` screen, not from a POKE.

In about one run in five the interrupted-SAVE scenario does not take the break, also on the STOCK KERNAL
with a true 1541 (the SAVE keeps running with the STOP request held). It is not specific to the fast
path, so the test repeats such a run up to three times; a defect in the fast path would fail every attempt.
