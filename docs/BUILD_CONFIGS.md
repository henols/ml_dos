# Build configurations (KERNAL-015)

| Config | Flag | Purpose |
|--------|------|---------|
| STOCK | none | Binary-identical to 901227-03 (`baseline/stock.sha256`) |
| JIFFY | `CONFIG_JIFFY=1` | JiffyDOS-compatible fast serial (code in `kernal/jiffy/`) |
| MEATLOAF | `CONFIG_MEATLOAF=1` | Meatloaf extensions (code in `kernal/extensions/`) |
| DEBUG | `CONFIG_DEBUG=1` | Debug aids |

Flags default to 0 in `kernal/config.inc`; the driver passes `ca65 -D CONFIG_X=1`.
Feature code is guarded with `.if CONFIG_X` and lives in the zero-size `JIFFY` / `EXTENSION`
segments of `rom.cfg`.

## Usage

    make CONFIG=JIFFY config   # one config -> build/JIFFY/
    make configs               # all configs
    make config-test           # unit tests

Each `build/<CONFIG>/` holds `kernal.bin`, `basic.bin`, `rom.map`, `rom.txt`,
`features.txt` (per-feature ROM consumption) and `config.txt`. The legacy `make` still builds
STOCK in the repository root. Configs never write outside their own directory.

## Checks (fail the build)

- both images exactly 8,192 bytes, layout and ROM budget checks pass;
- STOCK matches `baseline/stock.sha256`;
- labels prefixed `jiffy_`/`jd_`, `meatloaf_`/`ml_`, `dbg_`/`debug_` must not appear in a
  config that does not enable that feature;
- builds are deterministic (tested by building twice and comparing).

## Current state

No feature code exists yet and stock has no free ROM bytes, so JIFFY/MEATLOAF/DEBUG images
are currently byte-identical to STOCK. Feature code arrives in later items.

## JIFFY_SEND (KERNAL-021)
`make jiffy-send-config` builds NOTAPE + `-D JIFFY_SEND` into `build/jiffy-send/` (8192 bytes,
fast IEC send spliced into `isour`). See `IEC_SEND.md`.

## DEFDEV (KERNAL-037)

`make defdev-config` builds the wedge configuration with `-D DEFDEV` into `build/defdev/`: a default device for
LOAD/SAVE/VERIFY without a device number. Label prefix `defdev_`; see `docs/DEFAULT_DEVICE.md`.

## KEYS (KERNAL-036)

`make keys-config` builds the wedge configuration with `-D KEYS` into `build/keys/`: F1..F8 type a configured text
at the BASIC prompt. The mapping is `kernal/extensions/keymap/keymap.inc`; `make keys-config KEYMAP_DIR=<dir>` uses
the `keymap.inc` of another directory. See `docs/KEYBOARD_SHORTCUTS.md`.

## MLEXT (KERNAL-039)

`make meatloaf-config` builds the wedge and DEFDEV configuration with `-D MLEXT` into `build/meatloaf/`: the wedge
learns `@MOUNT`, `@UMOUNT`, `@INFO`, `@TIME` (and the not-supported words `@IP`, `@FAST`, `@FB`). Code is
`kernal/extensions/meatloaf.s` (label prefix `ml_`). Requires WEDGE; cannot be combined with `UTILS` or `KEYS`
(they share the free runs at `$F72F`/`$F76C`; `kernal.s` stops with an error). The feature flag `CONFIG_MEATLOAF` is
a different thing. See `docs/MEATLOAF_COMMANDS.md`.
