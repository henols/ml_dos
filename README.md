# Meatloaf KERNAL

A drop-in Commodore 64 KERNAL replacement for the Meatloaf peripheral, based on
[mist64/c64rom](https://github.com/mist64/c64rom) with JiffyDOS-compatible fast IEC
derived from [wallneradam/dolffydos](https://github.com/wallneradam/dolffydos).

## Constraints

- The ROM must stay exactly **8,192 bytes**.
- The STOCK configuration must stay **binary-identical to 901227-03**.
- Original Commodore sources (`basic/`, `kernal/*.s`) are not edited outside agreed config guards.

## Layout

| Path | Purpose |
|---|---|
| `basic/` | Original BASIC sources (unchanged upstream) |
| `kernal/` | Original KERNAL sources (unchanged upstream) |
| `kernal/jiffy/` | JiffyDOS-compatible fast IEC code |
| `kernal/extensions/` | Optional Meatloaf extensions |
| `references/` | Pinned read-only reference repositories (submodules) |
| `test/`, `utilities/`, `tools/` | Tests, helper utilities, build tools. External utility launcher: `docs/UTILITIES.md` |
| `docs/` | Specification, upstream record, conventions |
| `.devcontainer/` | Dev environment |
| `.github/workflows/` | CI (`build.yml`); uses only the C64 and 1541 ROMs |
| `rom.cfg`, `Makefile` | Linker config and build (from upstream) |

## Build

Use the devcontainer in `.devcontainer/` (see [docs/TOOLCHAIN.md](docs/TOOLCHAIN.md)), or install cc65, make,
Python 3 and `crc32`. Run `make`; it produces `basic.bin` and `kernal.bin`.

    make tools-check   # check and record tool versions
    make dolffydos     # assemble the DolffyDOS reference (plain; DOLFFY_VARIANTS=all for all five)
    make dolffydos-baseline  # DolffyDOS reference results, see docs/BASELINE.md
    make vice-smoke    # start VICE headless and control it
    make baseline      # verify the stock ROMs against 901226-01 / 901227-03

## Test

`make iec-test` runs an IEC LOAD/SAVE test in headless VICE (needs `x64sc`, `c1541`, `petcat`
and the C64 and 1541 ROMs that ship with VICE). On a 1541 (standard IEC only) it LOADs and SAVEs
a 16 KB file with `kernal.bin` and with the stock KERNAL, checks the saved file byte for byte and
prints the transfer times.

- `make iec-test KERNAL=<file>` tests another KERNAL image.

### Stock regression suite

`make stock-test` runs small machine-language programs (`test/stock/stock.s`) in headless VICE
on a 1541 true drive. They cover cold boot, warm start, BASIC execution, LOAD (own and
relocated address), SAVE, VERIFY, the directory, OPEN/CLOSE, sequential reads and writes, the
command channel, device not present, file not found and several open files. File cases run for
seven patterns (`$00`, `$FF`, `$55`, `$AA`, all 256 values, incrementing, fixed-seed pseudorandom)
at sizes 0, 1, 2, 255, 256, 257, 511, 512, 513, 4096, 8192 and 32768 bytes (`test/fixtures.py`).

The results (registers, carry, ST, memory, disk data, drive messages) must equal
`test/stock/expected.json`, which was recorded from the unmodified 901227-03 ROM
(`python3 test/stock_suite.py --update-baseline`). Original quirks are kept, see
[docs/STOCK_QUIRKS.md](docs/STOCK_QUIRKS.md).

- `make stock-test KERNAL=<file>` tests another image; `STOCK_ARGS=--quick` skips the large files.
- `python3 test/stock_suite.py --only <regex> --list --jobs N` selects and lists cases.

## Clone

    git clone --recursive https://github.com/henols/ml_dos.git

## Documents

- [docs/README.md](docs/README.md): documentation index (install, build, commands, troubleshooting, protocols)
- [docs/IMPLEMENTATION.md](docs/IMPLEMENTATION.md): implementation specification
- [docs/TOOLCHAIN.md](docs/TOOLCHAIN.md): tools and versions
- [docs/RELEASE.md](docs/RELEASE.md): release validation, bundle, licensing ([RELEASE_LICENSING.md](docs/RELEASE_LICENSING.md)), hardware checklist ([HARDWARE_COMPAT.md](docs/HARDWARE_COMPAT.md))
- [docs/MEMORY_MAP.md](docs/MEMORY_MAP.md): memory map of the stock ROMs
- [baseline/README.md](baseline/README.md): stock ROM baseline
- [docs/CONVENTIONS.md](docs/CONVENTIONS.md): development conventions
- [docs/UPSTREAM.md](docs/UPSTREAM.md): upstream revision and update procedure
- [docs/UPSTREAM_README.md](docs/UPSTREAM_README.md): original c64rom README
- [AGENTS.md](AGENTS.md): rules for coding agents
- [NOTICE](NOTICE): attribution and licenses
