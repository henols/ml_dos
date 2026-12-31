# Installation guide

How to get a ROM image and put it into a C64. No hardware result is claimed here: nothing in this
repository has been run on a real C64 (see [HARDWARE_TESTING.md](HARDWARE_TESTING.md)).

## Requirements

- A C64 with a socketed KERNAL ROM, or a ROM-replacement board, and the ability to program an
  8 KB (8,192 byte) ROM or flash chip. The KERNAL is 901227-03 compatible and exactly 8,192 bytes.
- A built image (see [BUILDING.md](BUILDING.md)). Release images are not distributed from this repository:
  CI never uploads ROM images ([CI.md](CI.md)), so you build your own.
- Optional: a Meatloaf device on the IEC bus, or any IEC drive.

## Choose a configuration

Each configuration is a separate image. Pick one; they are not combined by a flag at run time.

| Goal | Command | Image |
|---|---|---|
| Original behaviour, nothing new | `make` | `kernal.bin` (identical to 901227-03) |
| JiffyDOS-compatible fast IEC | `make jiffy-send-config` | `build/jiffy-send/kernal.bin` |
| Fast IEC plus DOS wedge (`@` commands) | `make wedge-config` | `build/wedge/kernal.bin` |
| Wedge plus default device for LOAD/SAVE | `make defdev-config` | `build/defdev/kernal.bin` |
| Wedge, default device and `@!` utility launcher | `make util-config` | `build/util/kernal.bin` |
| Wedge plus F-key shortcuts | `make keys-config` | `build/keys/kernal.bin` |
| Wedge plus Meatloaf commands (`@MOUNT`, ...) | `make meatloaf-config` | `build/meatloaf/kernal.bin` |

The BASIC image (`basic.bin`, 8,192 bytes) is unchanged in all of them. Details:
[BUILD_CONFIGS.md](BUILD_CONFIGS.md), [ROM_COMPATIBILITY.md](ROM_COMPATIBILITY.md).
Features that are in one configuration only (for example the keys image has no `@!` launcher) are listed in
[KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).

## Install

1. Build the image and confirm its size: `wc -c build/wedge/kernal.bin` prints 8192.
2. Program it into your ROM chip or board using the programmer's own instructions. The C64 KERNAL occupies
   `$E000-$FFFF`.
3. Power the C64 off, fit the chip or board, and power on. The BASIC banner is unchanged.
4. Keep the original KERNAL chip. Reverting is a chip swap.

## Verify

- On the C64: type `PRINT FRE(0)` (stock behaviour) and `LOAD"$",8`. With a wedge image also `@` (drive status)
  and `@$` (directory).
- Without hardware, emulate the image: `make vice-smoke` checks that VICE starts headless; the test suites
  (`make stock-test`, `make iec-test`) run the images in VICE. See [BUILDING.md](BUILDING.md).
- Compare the stock image: `make baseline` checks the stock ROMs against `baseline/stock.sha256`.

If something fails, see [TROUBLESHOOTING.md](TROUBLESHOOTING.md).
