# User command reference

Commands available from the C64 keyboard. Which of them exist depends on the ROM configuration
([INSTALL.md](INSTALL.md)). In the STOCK image none of them exist.

## DOS wedge

Config: `make wedge-config` (also in the defdev, util and keys images). Direct mode only: the line must start with `@`.
Full detail: [DOS_WEDGE.md](DOS_WEDGE.md).

| Input | Action |
|---|---|
| `@` | print the drive status |
| `@$` | directory, without touching the BASIC program in memory |
| `@$:AL*` | directory filtered by the drive |
| `@<n>` | set the wedge default device, 4..30 (`@0` means device 8) |
| `@<cmd>` | send `<cmd>` on the command channel, print the status unless it is OK |
| `@HELP` | list commands |
| `@!<name>` | run `/SYSTEM/<NAME>.PRG` (util image only) |

An absent device gives `?DEVICE NOT PRESENT`. RUN/STOP ends a directory listing. The Meatloaf commands you can send
after `@` are in [MEATLOAF_COMMANDS.md](MEATLOAF_COMMANDS.md).

## Default device

Config: `make defdev-config` (also util image). After `@8`, `LOAD"X"`, `SAVE"X"` and `VERIFY"X"` use device 8 instead
of 1. An explicit device number always wins. `@0` clears it. See [DEFAULT_DEVICE.md](DEFAULT_DEVICE.md).

## Function keys

Config: `make keys-config`. At the BASIC prompt F1..F8 type a text and the editor handles it as if typed.

| Key | Types |
|---|---|
| F1 | `@$` |
| F2 (SHIFT+F1) | `@` |
| F3 | `LOAD"*",8` |
| F4 | `@I` |
| F5 | `RUN` |
| F6 | `LIST` |
| F7, F8 | unmapped |

The map is fixed at build time (`kernal/extensions/keymap/keymap.inc`). See [KEYBOARD_SHORTCUTS.md](KEYBOARD_SHORTCUTS.md).

## File browser

A PRG, not ROM code, so it runs on every configuration. Build with `make fbrowser`, put `fb.prg` on a drive, then
`LOAD"FB",8,1` and `RUN`. Keys: cursor up/down, F1/F7 page, HOME top, RETURN open or run, `<-` or DEL parent
directory, `D`+number device (4..30), `/`+pattern filter, `R` refresh, RUN/STOP quit. See [FILE_BROWSER.md](FILE_BROWSER.md).

## Utilities

Config: `make util-config`. `@!BROWSER` loads `/SYSTEM/BROWSER.PRG` from the default device to `$C000` and runs it;
it returns to `READY.` with `RTS`. A utility is at most 4,095 bytes. Names are 1 to 8 characters of `A-Z 0-9 - _`.
Contract and device layout: [UTILITIES.md](UTILITIES.md).

## Standard BASIC and KERNAL

All standard commands (`LOAD`, `SAVE`, `VERIFY`, `OPEN`, `CLOSE`, `PRINT#`, ...) work as on the stock ROM; the public
jump table and vectors are unchanged ([KERNAL_API.md](KERNAL_API.md)). With a JiffyDOS-compatible drive the fast
paths are used automatically ([IEC_PROTOCOL.md](IEC_PROTOCOL.md)).
