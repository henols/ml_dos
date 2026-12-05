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
| `test/`, `utilities/`, `tools/` | Tests, helper utilities, build tools |
| `docs/` | Specification, upstream record, conventions |
| `.devcontainer/` | Dev environment |
| `docs/ci/` | CI workflow awaiting install into `.github/workflows/` (see its README) |
| `rom.cfg`, `Makefile` | Linker config and build (from upstream) |

## Build

Use the devcontainer in `.devcontainer/` (see [docs/TOOLCHAIN.md](docs/TOOLCHAIN.md)), or install cc65, make,
Python 3 and `crc32`. Run `make`; it produces `basic.bin` and `kernal.bin`.

    make tools-check   # check and record tool versions
    make dolffydos     # assemble the DolffyDOS reference
    make vice-smoke    # start VICE headless and control it

## Clone

    git clone --recursive https://github.com/henols/ml_dos.git

## Documents

- [docs/IMPLEMENTATION.md](docs/IMPLEMENTATION.md): implementation specification
- [docs/TOOLCHAIN.md](docs/TOOLCHAIN.md): tools and versions
- [docs/CONVENTIONS.md](docs/CONVENTIONS.md): development conventions
- [docs/UPSTREAM.md](docs/UPSTREAM.md): upstream revision and update procedure
- [docs/UPSTREAM_README.md](docs/UPSTREAM_README.md): original c64rom README
- [AGENTS.md](AGENTS.md): rules for coding agents
- [NOTICE](NOTICE): attribution and licenses
