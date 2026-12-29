# Keyboard shortcuts (KERNAL-036)

`make keys-config` builds the wedge configuration with `-D KEYS` into `build/keys/` (8192 bytes, STOCK unchanged).

## Behaviour

At the BASIC direct-mode prompt, F1..F8 type a configured text into the keyboard queue; the editor (and the DOS
wedge for `@` lines) then handle it as if typed. Default map: F1 `@$` (directory), F2 `@` (drive status),
F3 `LOAD"*",8`, F4 `@I`, F5 `RUN`, F6 `LIST`, F7/F8 unmapped. F2/F4/F6/F8 are SHIFT+F1/F3/F5/F7.

The hook is `wedge_keys`, called from the wedge's CHRIN hook (`ibasin`), so there is no vector change and no new RAM.
Only direct-mode CHRIN is affected. GET/GETIN, INPUT, machine-code programs that read the keyboard, and joysticks
(CIA1) see the stock behaviour; GET still receives `$85..$8C`. An unmapped key is left untouched.

## Limits

- Each expansion is at most 10 bytes including RETURN (keyboard queue `keyd`/`xmax`); longer entries fail assembly.
- Keys pressed in the same instant as the function key are discarded.
- Text is uppercase ASCII (PETSCII `$20-$5F`).
- Mapping is fixed at build time: edit `kernal/extensions/keymap/keymap.inc` or use `make keys-config KEYMAP_DIR=<dir>`.
- The table (59 bytes) and code (100 bytes) live in free NOTAPE tape-area runs (`KEYS_A` `$F72F`, `KEYS_B` `$F76C`).
- DOS-command shortcuts need the wedge (KERNAL-034); the keys build requires `-D WEDGE`.

## Investigation notes

The Open ROMs and DolffyDOS references are not checked out (empty submodules), so a comparison with their function-key
handling is not verified here. The stock editor ignores `$85..$8C`; this design leaves `editor.*.s` untouched.

Tests: `make keys-test` (`test/test_keys_vice.py`).
