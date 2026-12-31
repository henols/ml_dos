# Documentation index

Start here. Documents are grouped by reader. All of them describe the repository as it is; statements
about real hardware say so explicitly (see [HARDWARE_TESTING.md](HARDWARE_TESTING.md)).

## Users

- [INSTALL.md](INSTALL.md): choose a configuration and put the ROM in a C64
- [USER_COMMANDS.md](USER_COMMANDS.md): DOS wedge, function keys, file browser, utilities
- [MEATLOAF_COMMANDS.md](MEATLOAF_COMMANDS.md): Meatloaf commands, as typed from the C64
- [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md): what does not work, and what is unverified
- [TROUBLESHOOTING.md](TROUBLESHOOTING.md): symptoms, causes, fixes
- [ROM_COMPATIBILITY.md](ROM_COMPATIBILITY.md): configurations, software and drives
- [KEYBOARD_SHORTCUTS.md](KEYBOARD_SHORTCUTS.md), [DOS_WEDGE.md](DOS_WEDGE.md), [DEFAULT_DEVICE.md](DEFAULT_DEVICE.md),
  [FILE_BROWSER.md](FILE_BROWSER.md), [UTILITIES.md](UTILITIES.md): feature reference

## Builders and developers

- [BUILDING.md](BUILDING.md): build, configurations, checks
- [DEVELOPMENT.md](DEVELOPMENT.md): rules and workflow for changes
- [CONVENTIONS.md](CONVENTIONS.md), [TOOLCHAIN.md](TOOLCHAIN.md), [BUILD_CONFIGS.md](BUILD_CONFIGS.md), [CI.md](CI.md)
- [IMPLEMENTATION.md](IMPLEMENTATION.md): implementation specification
- [KERNAL_API.md](KERNAL_API.md), [KERNAL_INTEGRATION.md](KERNAL_INTEGRATION.md), [MEMORY_MAP.md](MEMORY_MAP.md), [ROM_BUDGET.md](ROM_BUDGET.md), [ROM_OPTIMIZATION.md](ROM_OPTIMIZATION.md)
- [UPSTREAM.md](UPSTREAM.md), [UPSTREAM_README.md](UPSTREAM_README.md): upstream c64rom revision and original README
- [LOAD.md](LOAD.md), [ERROR_RECOVERY.md](ERROR_RECOVERY.md), [STOCK_QUIRKS.md](STOCK_QUIRKS.md), [BASELINE.md](BASELINE.md)

## Protocols and verification

- [IEC_PROTOCOL.md](IEC_PROTOCOL.md): IEC protocol specification (standard, JiffyDOS, Meatloaf)
- [IEC_SEND.md](IEC_SEND.md), [IEC_STATE.md](IEC_STATE.md), [JIFFYDOS.md](JIFFYDOS.md), [JIFFY_EXTRACTION.md](JIFFY_EXTRACTION.md),
  [JIFFY_TIMING.md](JIFFY_TIMING.md), [PROTOCOL_TRACE.md](PROTOCOL_TRACE.md)
- [MEATLOAF.md](MEATLOAF.md), [MEATLOAF_PROTOCOL.md](MEATLOAF_PROTOCOL.md): Meatloaf command abstraction and device-side protocol
- [HARDWARE_TESTING.md](HARDWARE_TESTING.md), [HARDWARE_COMPAT.md](HARDWARE_COMPAT.md), [MEATLOAF_TEST_PLAN.md](MEATLOAF_TEST_PLAN.md), [COMPAT_MATRIX.md](COMPAT_MATRIX.md)

## Provenance and analysis

- [PROVENANCE.md](PROVENANCE.md): register of every third-party source and licence
- [JIFFY_PROVENANCE.md](JIFFY_PROVENANCE.md), [OPENROMS_ANALYSIS.md](OPENROMS_ANALYSIS.md)
- `removals/`: proposals to remove stock code (each awaits explicit approval)

## Also

[RELEASE.md](RELEASE.md), [RELEASE_LICENSING.md](RELEASE_LICENSING.md)
