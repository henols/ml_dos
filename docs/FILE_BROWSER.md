# File browser (KERNAL-041)

A stand-alone PRG (`build/fbrowser/fb.prg`, source `utilities/fbrowser/fb.s`) that browses any IEC
device: directory listing, parent navigation, device switching, image mounting and PRG load/run.
It changes **0 bytes** of KERNAL ROM and calls only the public jump table ($FF80-$FFFF), so it runs on
STOCK, JIFFY and any other ml_dos configuration. Meatloaf is the focus device, but the browser sends only
standard channel 0 / channel 15 traffic (see `MEATLOAF_PROTOCOL.md`).

Build: `make fbrowser`. Test: `make fbrowser-test` (VICE, true 1541). Start: `LOAD"FB",8,1` then `RUN`
(the PRG loads at $0801 with `SYS 2061`).

## Keys

| Key | Action |
| --- | --- |
| CRSR up/down, F1/F7, HOME | move, page, top |
| RETURN | open: DIR/image = enter, PRG = load and run |
| `<-` / DEL | parent directory (`CD:..`) |
| `D` + number | device 4..30 |
| `/` + pattern | filter (`$:pattern`) |
| `R` | refresh |
| RUN/STOP | quit to BASIC |

## Behaviour

- Listing is read as a normal `$` file on channel 0 and always read to the end (UNTALK/CLRCHN/CLOSE on exit).
- Entries are packed in $4000-$9FFF (up to 1000 files). Beyond that the list is truncated with a notice
  and the rest is skipped; use the filter to reach hidden names.
- Directories and images (.D64 .D71 .D81 .D80 .D82 .T64 .TAP .DNP .G64 .X64) are entered with `CD:<name>`
  on channel 15. Devices that reject `CD:` (plain 1541) report `MOUNT NOT SUPPORTED BY DEVICE`.
- PRG: the 2-byte load address is read first. If it is $0801 the program is loaded by a trampoline in the
  cassette buffer ($033C) and started with `RUN`; any other address is loaded and a `SYS <addr>` hint is
  shown. SEQ/USR/REL/CBM files give `CANNOT RUN <TYPE> FILE`.
- The 1541 closes all channels when channel 15 is closed, so the file channel is read before the error
  channel is closed.

## Assumptions / not verified

- Meatloaf parent navigation (`CD:..`, fallback `CD:_`) and mount syntax (`CD:<image>`) exist in the pinned firmware
  (see [MEATLOAF.md](MEATLOAF.md)); behaviour of `CD:..` outside VDrive mode and on hardware stays unverified.
  Cover with the hardware cases below.
- Machine-code PRGs are not auto-started (SYS hint only); an open product decision.
- JiffyDOS drives lose a byte on non-LOAD receives (COMPAT_MATRIX.md); listing on such drives is an
  expected failure.

## Tests

`test/test_fbrowser_vice.py`: listing, empty disk, 100-file paging, cursor scroll, filter, device switch
(not present / out of range), BASIC PRG run, non-BASIC SYS hint, SEQ feedback, image on plain 1541,
RUN/STOP quit.

Hardware (Meatloaf, SKIPPED in CI): T-BROWSE-1 list D64 image and host directory; T-BROWSE-2 `CD` into a
subdirectory and back; T-BROWSE-3 mount a .D64 from a directory; T-BROWSE-4 load and run a PRG from HTTP;
T-BROWSE-5 large directory (>1000 entries) truncation and filter.

## ROM budget

0 bytes. `make rom-budget` and the STOCK checksum are unaffected.
