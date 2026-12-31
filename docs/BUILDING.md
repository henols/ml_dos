# Building

How to build the ROM images and run the checks. Install steps for the result: [INSTALL.md](INSTALL.md).

## Prerequisites

Use the devcontainer in `.devcontainer/` (see [TOOLCHAIN.md](TOOLCHAIN.md)), or install cc65 (`ca65`, `ld65`), make,
Python 3 and `crc32`. The VICE based tests also need `x64sc`, `c1541` and `petcat` with the C64 and 1541 ROMs
that ship with VICE. Clone with submodules: `git clone --recursive https://github.com/henols/ml_dos.git`.

Run `make tools-check` to check the tools and record their versions in `build/tool-versions.txt`.

## Configurations

`make` builds the STOCK configuration: `kernal.bin` and `basic.bin`. The ROM must be exactly 8,192 bytes
(`wc -c kernal.bin`). Named configurations write to `build/<name>/`:

| Command | Output | Purpose |
|---|---|---|
| `make CONFIG=X config` | `build/X/` | One of STOCK, JIFFY, MEATLOAF, DEBUG ([BUILD_CONFIGS.md](BUILD_CONFIGS.md)) |
| `make configs` | `build/<CONFIG>/` | All four |
| `make jiffy-config` | `build/jiffy/` | JIFFY without tape |
| `make jiffy-send-config` | `build/jiffy-send/` | Fast send (KERNAL-021) |
| `make wedge-config` | `build/wedge/` | DOS wedge ([DOS_WEDGE.md](DOS_WEDGE.md)) |
| `make defdev-config` | `build/defdev/` | Default device ([DEFAULT_DEVICE.md](DEFAULT_DEVICE.md)) |
| `make util-config` | `build/util/` | Utility launcher ([UTILITIES.md](UTILITIES.md)) |
| `make keys-config` | `build/keys/` | Function keys ([KEYBOARD_SHORTCUTS.md](KEYBOARD_SHORTCUTS.md)) |
| `make meatloaf-config` | `build/meatloaf/` | Meatloaf wedge commands ([MEATLOAF_COMMANDS.md](MEATLOAF_COMMANDS.md)) |
| `make fbrowser` | `fb.prg` | File browser ([FILE_BROWSER.md](FILE_BROWSER.md)) |

Every ROM segment has 0 free bytes in the default layout; see [ROM_BUDGET.md](ROM_BUDGET.md) (`make rom-budget`).

## Checks

| Command | Checks |
|---|---|
| `make baseline` | Stock ROMs against 901226-01 / 901227-03 |
| `make config-test` | Configuration builds, sizes, determinism |
| `make layout-check` | ROM layout |
| `make memmap-check` | Memory map |
| `make stock-test` | Stock regression in VICE ([STOCK_QUIRKS.md](STOCK_QUIRKS.md)) |
| `make api-test` | KERNAL jump table and vectors ([KERNAL_API.md](KERNAL_API.md)) |
| `make iec-test` | IEC LOAD/SAVE in VICE |
| `make compat-test` | Compatibility matrix ([COMPAT_MATRIX.md](COMPAT_MATRIX.md)) |
| `make wedge-test`, `make keys-test`, `make defdev-test`, `make util-test`, `make fbrowser-test` | Extensions |
| `make docs-check` | These documents: links, sections, make targets |
| `make ci-gate` | The CI gate ([CI.md](CI.md)) |
| `make ci-guard` | The only source of CI artifacts; never ROM images |

JiffyDOS tests need an optional drive ROM and are reported SKIPPED, never PASS, when it is missing
([CI.md](CI.md)). The JiffyDOS ROM is proprietary and is never committed or uploaded.
