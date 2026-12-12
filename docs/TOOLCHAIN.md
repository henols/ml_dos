# Toolchain

The development environment is the devcontainer in `.devcontainer/` (Ubuntu 24.04, tools from apt).
It is not version-pinned: versions are recorded, not enforced.

| Tool | Provided by | Used for |
|---|---|---|
| git, gh | `git`, `gh` | source control, GitHub CLI |
| ca65, ld65 | `cc65` | build the Commodore ROM |
| acme | `acme` | build the DolffyDOS reference |
| make | `make` | build driver |
| python3, venv | `python3`, `python3-venv`, `python3-pip` | `checksum.py`, helper scripts |
| crc32 | `libarchive-zip-perl` | ROM checks |
| x64sc, c1541 | `vice` | emulation, disk images |
| Xvfb | `xvfb` | headless display for VICE |
| xxd, hexdump | `xxd`, `bsdextrautils` | hex inspection |
| nc | `netcat-openbsd` | monitor debugging |

Optional (not in the image): `tools/install-optional.sh` installs sigrok-cli, PulseView, picocom, minicom.

## Recorded versions

`make tools-check` checks every required tool, prints its version and writes `build/tool-versions.txt`.
It exits non-zero if a tool is missing. The CI workflow uploads that file as an artifact, so each build records the versions it used.

Versions observed while developing (Debian, not the container; refresh from the container with `make tools-check`):

| Tool | Version |
|---|---|
| ca65, ld65 | 2.18 (Debian 2.19-1) |
| acme | 0.97 "Zem" (the version the DolffyDOS README names as tested) |
| make | GNU Make 4.3 |
| crc32 | libarchive-zip-perl 1.68-1 |

## Make targets

| Target | What it does |
|---|---|
| `make` | Assemble the original Commodore ROM (`basic.bin`, `kernal.bin`, 8,192 bytes each). STOCK `kernal.bin` has CRC32 `dbe3e7c7` |
| `make tools-check` | Check and record tool versions |
| `make dolffydos` | Assemble the plain DolffyDOS reference ROM out of tree into `build/dolffydos/`; `DOLFFY_VARIANTS=all` builds all five variants |
| `make dolffydos-baseline` | Reference baseline of the DolffyDOS Plain ROM: hashes, regression tests, throughput; see `docs/BASELINE.md` |
| `make vice-smoke` | Build, start headless x64sc, read memory over the remote monitor (`127.0.0.1:6510`), create a D64 with c1541 |
| `make baseline` | Build the stock ROMs into `build/baseline/`, verify them against 901226-01 / 901227-03 (size, CRC32, SHA-256, checksum bytes), write listings, map, symbols, memory map, and boot them in headless VICE. See `baseline/README.md` |
| `make venv` | Create `.venv` from `tools/requirements.txt` |
| `make layout-check` | Static ROM layout checks (size, checksum bytes, jump table, vectors, `rom.cfg` overlaps); `LAYOUT_ARGS=--stock` also compares with `baseline/` |
| `make harness-test` | Unit tests of the harness, `tools/check-layout.py`, `tools/ci-report.py` and `tools/ci-guard.sh` |
| `make ci-gate` | Summarize step results into `build/ci/report.{md,json}`; exit 1 if the gate fails (`STEPS`, `JIFFY_DIR`, `CI_ARGS=--require-jiffy`) |
| `make ci-guard` | Copy only text reports into `build/ci-artifacts/` and refuse any ROM image |

See `docs/CI.md` for the CI pipeline.
