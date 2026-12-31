# Meatloaf command reference

How to talk to a Meatloaf device from the C64. The KERNAL has no Meatloaf-specific command syntax: commands are
ordinary CBM DOS command-channel strings (channel 15) sent to the Meatloaf device. With a wedge image type them after `@`;
otherwise use `OPEN 15,8,15,"<cmd>"`. The authoritative map, with source lines, is [MEATLOAF.md](MEATLOAF.md);
device-side behaviour is in [MEATLOAF_PROTOCOL.md](MEATLOAF_PROTOCOL.md). Status of every row is **Supported at the pinned
firmware (`1afd1c35`) by reading source**; none was run on hardware ([HARDWARE_TESTING.md](HARDWARE_TESTING.md)).

## Command lookup

| Goal | Command (wedge form) | Notes |
|---|---|---|
| Enter a directory or mount an image (D64, D71, D81, T64, TAP, DNP, ...) | `@CD:<name>` | image files are entered like directories |
| Enter a network location | `@CD:<scheme>://...` | then `LOAD` and `@$` as usual |
| Leave an image / go up | `@CD:..` (fallback `@CD:_`) | `CD:..` is verified only inside a virtual drive |
| Go to the image root | `@CD//` | |
| Select a 1581 partition | `@/<name>` | answers `02 PARTITION SELECTED` |
| Read the current path | `OPEN 15,8,15,"PWD"` then read the status | path is returned as status text |
| Create a disk image | `@N:<name.ext>[,<diskname>]` | extension picks the type, else `31 INVALID COMMAND` |
| Make / remove directory | `@MD:<path>` / `@RD:<path>` | |
| Scratch, rename, copy, validate, initialise | `@S:`, `@R:`, `@C:`, `@V`, `@I` | standard CBM DOS |
| Seek in a file | `@F-P <chan> <offset>` | Meatloaf extension |
| Network login | `@auth:<user>,<password>` | sent in clear over the IEC bus |
| Turn off JiffyDOS detection | `@EJ-` (on again: `@EJ+`) | |
| Sleep / wake | `@sleep[:<n>]` / `@wake[:<n>]` | n 0 to 30 |
| Firmware version | `@UI` | status 73 |
| Drive family probe | `@X?` | answers `09,<version>` |

An unrecognised command answers `31 INVALID COMMAND`. There is no way to ask whether a command is supported: the
status line after the command is the only signal. There is **no** unmount command in the firmware (use `CD:..`).

Destructive or admin commands (`U<$CA>` reboot, `partition:...`, `link:...`) exist but are not sent by this KERNAL;
use them only knowingly. See MEATLOAF.md section 2 for the complete list.

## Wedge aliases (`make meatloaf-config`, KERNAL-039)

A wedge image built with `-D MLEXT` rewrites a few words into the commands above. All other `@` input is
unchanged. A word matches only whole: it must end at the end of the line, a space or `:`, so `@MOUNTX` goes to the
drive as typed. Letters may be shifted or not. Like all wedge commands they work only with a wedge image and only
show the drive status unless it is `00, OK`. Everything here is verified by reading source and in VICE against a
1541 (what is sent); none of it was run on a Meatloaf ([HARDWARE_TESTING.md](HARDWARE_TESTING.md)).

| Typed | Sent | Result |
|---|---|---|
| `@MOUNT <x>` or `@MOUNT:<x>` | `CD:<x>` | mount an image or enter a path/URL |
| `@UMOUNT` | `CD:..` | leave the image (no firmware unmount exists) |
| `@INFO` | `UI` | firmware version, status 73 |
| `@TIME` | `T-RA` | reads the clock, shown as the status line |
| `@IP`, `@FAST`, `@FB` | nothing | prints `NOT SUPPORTED`: the firmware has no such command |

`@FAST` is not mapped to `EJ-`/`EJ+`: those switch JiffyDOS detection, not a fast mode. The reply of `@INFO` and
`@TIME` from a JiffyDOS drive is limited by the defect in [COMPAT_MATRIX.md](COMPAT_MATRIX.md). Another IEC device
answers these words with its own error (e.g. `31,SYNTAX ERROR`), so generic peripherals stay usable. Tests:
`make meatloaf-test`.

## Typical sessions

Mount an image and load from it (wedge image, Meatloaf as device 8):

    @8
    @CD:GAMES.D64
    @$
    LOAD"NAME",8

Load over the network, then return:

    @CD:HTTP://HOST/PATH
    @$
    @CD:..

A slow server can stall a transfer; stall behaviour is described in [MEATLOAF_PROTOCOL.md](MEATLOAF_PROTOCOL.md).
Open real-device checks are listed in [MEATLOAF_TEST_PLAN.md](MEATLOAF_TEST_PLAN.md).
