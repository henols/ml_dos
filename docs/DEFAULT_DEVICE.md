# Default device for LOAD / SAVE / VERIFY (KERNAL-037)

Opt-in configuration `make defdev-config` (`-D WEDGE -D DEFDEV`, output `build/defdev/`). It builds on the
DOS wedge ([DOS_WEDGE.md](DOS_WEDGE.md)): the default device is the wedge's `@<n>` setting.

## Behaviour

| Situation | Result |
|---|---|
| default unset (`$0313` = 0, reset state, or `@0`) | stock behaviour: `LOAD"X"` uses device 1 |
| `@8` (or `POKE 787,8`), then `LOAD"X"` / `SAVE"X"` / `VERIFY"X"` | device 8 |
| explicit device, `LOAD"X",9`, `SAVE"X",4`, `LOAD"X",8` | the explicit number, always |
| printers and other IEC devices (OPEN, CMD, PRINT#) | untouched: only LOAD and SAVE are hooked |

Set with `@<n>` (4..30) or `POKE 787,n`; `@0` clears it.

## Design

BASIC (unchanged ROM bytes) calls SETLFS with device 1 when a program gives no `,device`, then jumps through the
LOAD/SAVE vectors `iload` ($0330) / `isave` ($0332). The DEFDEV config points those vectors (vectss words at offsets
28 and 30, `init.s`) at `defdev_load` / `defdev_save` in `kernal/extensions/defdev.s`. They replace `fa` by the default
when `fa` = 1 and `$0313` is not 0, preserving A (the LOAD/VERIFY flag), and continue in the stock `nload` / `nsave`.
No jump-table entry changes; JiffyDOS fast paths see only an ordinary device number.

Code lives in the `DEFDEV` segment (`$FB6C-$FB8D`, the free tail of JIFFYROM, 26 bytes of 34). `wedge_setdev` accepts `@0`
only when `DEFDEV` is defined. STOCK, JIFFY, MEATLOAF and the wedge config are unchanged.

## Limits

- A typed `,1` is indistinguishable from no device and uses the default (tape is absent in this build).
- The rewritten device stays in `fa` ($BA) after the call.
- Applies to BASIC and any program that calls SETLFS with device 1 before LOAD/SAVE.
- The wedge treats default 0 as device 8; LOAD/SAVE treat 0 as "not set" (stock behaviour).

Tests: `make defdev-test` (`test/test_defdev_vice.py`).
