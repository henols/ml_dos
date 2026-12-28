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
on expiry it jumps to stock `frmerr` (ST = 3, lines released, IRQs enabled). Timing from sync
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
`ciout` → `isour` → fast send when armed; ATN command bytes use the stock path.

A separate optimized SAVE loop was evaluated and not added: the per-byte cost is dominated by the
bit transfer in `JS_TX`, not by the `nsave` loop, and the ROM budget is better kept free.

`make jiffy-save-test` checks (against VICE with a true 1541, and a JiffyDOS drive when
`JIFFY_DRIVE_ROM` is set, otherwise SKIPPED): PRG header, byte-exact payload, lengths
0/1/2/255/256/257/512, exclusive end, differential equality with the STOCK KERNAL, and RUN/STOP
interrupting a long SAVE followed by running IRQs, a clear CIOUT buffer and a working next SAVE.
