# Troubleshooting

Symptoms first. Commands need the tools in [TOOLCHAIN.md](TOOLCHAIN.md).

## Symptoms

### Build

| Symptom | Cause and fix |
|---|---|
| `make tools-check` reports a missing tool | install it (devcontainer has all); the check exits non-zero by design |
| `references/` is empty | clone with `--recursive` or `git submodule update --init --recursive` |
| `make baseline` fails | an original source or the linker config was changed; STOCK must equal `baseline/stock.sha256` ([BASELINE.md](BASELINE.md)) |
| Size or layout check fails | image is not 8,192 bytes or a segment overflowed; `make rom-budget`, `make layout-check` ([ROM_BUDGET.md](ROM_BUDGET.md)) |
| `ca65: unresolved` in a config build | `make` (STOCK) must run first; config targets depend on its `rom.txt` |
| VICE tests cannot find ROMs | VICE needs the C64 and 1541 ROM files; see the CI setup in [CI.md](CI.md) |
| A JiffyDOS test says SKIPPED | expected without `JIFFY_DRIVE_ROM`; it is never a pass |

### On the C64

| Symptom | Cause and fix |
|---|---|
| Black or garbled screen after install | chip in backwards, wrong image size, or an image not built for your board; reinstall the original chip to confirm the machine |
| `@` prints `?SYNTAX ERROR` | the image has no wedge; use `make wedge-config` or later |
| `?DEVICE NOT PRESENT` | no drive at that number; `@<n>` sets the wedge device, check power and cables |
| `LOAD"X"` still uses device 1 | default device needs `make defdev-config` or `util-config`, and `@8` first |
| `@$` shows a broken listing with a JiffyDOS drive | known defect ([KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md)); status and commands still work |
| LOAD from JiffyDOS drive corrupted with sprites on | known defect; disable sprites before loading |
| F-keys do nothing | image is not `make keys-config`, or the key is unmapped (F7/F8) |
| `@!NAME` gives `?SYNTAX ERROR` | name must be 1 to 8 of `A-Z 0-9 - _`; image must be `make util-config` |
| `@!NAME` gives `?OUT OF MEMORY` | utility is above 4,095 bytes |
| `31 INVALID COMMAND` from Meatloaf | not handled by the firmware at that version ([MEATLOAF_COMMANDS.md](MEATLOAF_COMMANDS.md)) |
| Transfer hangs | fast paths time out after about 1 s (ST 1 or 2); on a stock-style hang press RUN/STOP, reset. Report it with the steps ([HARDWARE_TESTING.md](HARDWARE_TESTING.md)) |
| `MOUNT NOT SUPPORTED BY DEVICE` in the browser | the drive rejects `CD:` (plain 1541); use a Meatloaf device |

## Getting a trace

`make iec-trace` and the helpers in `tools/` (see [PROTOCOL_TRACE.md](PROTOCOL_TRACE.md)) record bus activity in VICE.
For hardware, capture ATN, CLK and DATA with a logic analyzer as [HARDWARE_TESTING.md](HARDWARE_TESTING.md) describes.
