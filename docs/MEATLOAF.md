# Meatloaf command abstraction (KERNAL-038)

Maps each action the KERNAL side wants (wedge, file browser, utilities) to the command Meatloaf really
implements, and says which actions Meatloaf has no command for. Documentation only: it adds no code and
no wire protocol. Every command is sent through the standard KERNAL channel APIs.

**Pinned revision:** `references/meatloaf` @ `1afd1c35ac1b04948da6dad4a775ffa20e8a608c` (GPL-3.0).
Verified by reading that revision's source (static analysis; nothing here was run on hardware, see
[MEATLOAF_TEST_PLAN.md](MEATLOAF_TEST_PLAN.md)).

Citation form: `meatloaf:<path>:<line>` is `references/meatloaf/lib/<path>` and is valid only for the pin.
`D` means `device/iec/drive/dos/` and `I` means `device/iec/`. Code is described, not copied (GPL-3.0).

## 1. How commands are sent

Meatloaf has no separate command protocol. A "command" is an ordinary CBM DOS command string sent on
the IEC command channel (secondary address 15). The KERNAL-side sequence is the existing one:

| Step | KERNAL API | Notes |
|---|---|---|
| open | `SETLFS` (file 15, device, SA 15), `SETNAM` (the command text), `OPEN` | The name of the OPEN is the command. |
| send more text | `CHKOUT 15`, `CHROUT`, `CLRCHN` | Same as `PRINT#15,"..."`. |
| read result | `CHKIN 15`, `CHRIN` | Status line `NN,MESSAGE,TT,SS`. |
| directory | `SETNAM "$"`, `LOAD`, or channel 0 | Not a command channel action. |

The wedge (`@<cmd>`, [DOS_WEDGE.md](DOS_WEDGE.md)) and the file browser ([FILE_BROWSER.md](FILE_BROWSER.md))
use exactly this. There is no probe for "does this drive support command X". The only signal is the
status line after the command (section 4). With `make meatloaf-config` the wedge also accepts the aliases `@MOUNT`, `@UMOUNT`, `@INFO`, `@TIME` ([MEATLOAF_COMMANDS.md](MEATLOAF_COMMANDS.md)).

Dispatch order in the firmware: `cmdMeatloafPrefix` first, then CBM DOS (`cmdCbm`), then SD2IEC
(`cmdSd2iec`), then `cmdMeatloafExtended` (`meatloaf:D/cbm_dos.cpp:70`, `:92`, `:95`). A command that no
stage handles answers `31 INVALID COMMAND` (`meatloaf:D/meatloaf_dos.cpp:291`).

## 2. Command map

Status values: **Supported** (command exists at the pin), **Unsupported** (Meatloaf has no IEC command
for it), **Unverified** (exists but behaviour not settled by reading the source).

| KERNAL-facing action | Meatloaf command (channel 15) | KERNAL API | Status | Source | Notes |
|---|---|---|---|---|---|
| Enter directory / mount image (D64 D71 D81 T64 TAP DNP and others) | `CD:<name>` or `CD:<path>` or `CD:<url>` | OPEN/CHKOUT/CHROUT on 15 | Supported | `meatloaf:D/meatloaf_dos.cpp:65`, `meatloaf:I/drive.cpp:2828` | Image files are entered like directories. A relative name that is not found is retried as a host path (`drive.cpp:2828-2840`). Whether the image type is accepted depends on firmware build; see section 4. |
| Parent directory / leave image | `CD:..` | same | Supported | `meatloaf:I/drive.cpp:2226` | Source treats `CD:..`, `CD..`, `CD:_`, `CD_`, `CD:^`, `CD^` as leaving a virtual drive; `CD:..` and `CD:_` return after one level. The generic non-virtual-drive path resolves in `MFile::cd`, which was not audited here: **Unverified** outside VDrive. Keep the `CD:_` fallback. |
| Root of image | `/` with empty name, `CD//` | same | Supported | `meatloaf:D/cbm_dos.cpp:985` | `//` is the image root. A single leading `/` inside an image means "descend from here". |
| Select 1581 sub-partition | `/<name>` | same | Supported | `meatloaf:D/cbm_dos.cpp:972-1005` | Answers `02 PARTITION SELECTED`. |
| Current path (read back) | `PWD` | OPEN 15, then CHKIN 15 | Supported | `meatloaf:D/sd2iec_dos.cpp:94`, `:310` | Path returned as the status line text. |
| Unmount / eject an image | no dedicated command | n/a | Unsupported | `meatloaf:I/drive.cpp:2226` | Leaving is `CD:..` or `CD:_` (above). There is no `UMOUNT`-style command. |
| Create a disk image | `N:<name.ext>[,<diskname>]` when VDrive is active | OPEN/CHKOUT/CHROUT on 15 | Supported | `meatloaf:D/cbm_dos.cpp:442-500` | Needs an extension to pick the image type, else `31 INVALID COMMAND`. Without VDrive, `N:` formats the current image instead. |
| Create CMD container / hard-disk image | `N0:<name>.dhd`/`.d1m`/`.d2m`/`.d4m`/`.hdd` or `MD:<name>.hdd` | same | Supported | `meatloaf:D/cbm_dos.cpp:444-460`, `meatloaf:D/sd2iec_dos.cpp:195` | Optional; not used by the KERNAL today. |
| Make / remove directory | `MD:<path>` / `RD:<path>` | same | Supported | `meatloaf:D/sd2iec_dos.cpp:86-110`, `:195`, `:278` | In an image `MD:` makes a fresh image. |
| Scratch / rename / copy / validate / initialise | `S:`, `R:`, `C:`, `V`, `I` | same | Supported | `meatloaf:D/cbm_dos.cpp:109-210` | Standard CBM DOS. |
| Position in file | `F-P <chan> <offset>` | same | Supported | `meatloaf:D/meatloaf_dos.cpp:87`, `:138` | 32-bit absolute offset. Meatloaf extension; not CBM DOS. |
| Network authentication | `auth:<user>,<password>` | same | Supported | `meatloaf:D/meatloaf_dos.cpp:247` | Applies to the current (network) directory. Sent in clear over the IEC bus; document that for users. |
| Network device access (HTTP, ML:, and so on) | `CD:<scheme>://...` then normal `LOAD` and `$` | `LOAD`, `OPEN`, channel 0 | Supported | `meatloaf:I/drive.cpp:2226-2227`, `meatloaf:D/meatloaf_dos.cpp:65` | A URL in `CD:` is the access path. No other network command exists. See stall behaviour in [MEATLOAF_PROTOCOL.md](MEATLOAF_PROTOCOL.md). |
| Create symbolic link | `link:<name>=<target>` | same | Supported | `meatloaf:D/meatloaf_dos.cpp:231` | Only on media that support links (`.hdd`). |
| Partition admin | `partition:create,...`, `partition:delete,...`, `partition:default,...` | same | Supported (CMD images only) | `meatloaf:D/meatloaf_dos.cpp:222` | Answers `31` on other media. |
| Switch fast loader | `EJ+` `EJ-` (JiffyDOS), `EE`, `EA`, `EF`, `ED` | same | Supported | `meatloaf:D/meatloaf_dos.cpp:69`, `:114` | `EJ-` silently disables JiffyDOS detection (see MEATLOAF_PROTOCOL.md). A family not built into the firmware falls through. |
| Sleep / wake a device | `sleep[:<n>]` / `wake[:<n>]` (n 0 to 30) | same | Supported | `meatloaf:D/meatloaf_dos.cpp:266` | Value above 30: `31 INVALID COMMAND`. |
| Hard reset / reboot | `U<$CA>` (`U` followed by `$CA`), `U<$CA>+` reboots | same | Supported | `meatloaf:D/meatloaf_dos.cpp:90` | Destructive; the KERNAL does not send it. |
| Device info / firmware version | `UI` (also `U9`, `U;`) answers the DOS version in the status line, code 73 | OPEN 15, then CHKIN 15 | Supported | `meatloaf:D/cbm_dos.cpp:625-640`, `meatloaf:I/drive.cpp:2547-2550` | Status text is the product id plus firmware version string. The same status is also what a fresh drive shows after reset (`drive.cpp:1239`, `:2580`), so reading channel 15 with no command returns it. |
| sd2iec-class detection | `X?` answers `09,<version>` | same | Supported | `meatloaf:D/sd2iec_dos.cpp:152` | Used by C64 OS to recognise the drive family. Not required by this KERNAL. |
| Read real-time clock | `T-RA`, `T-RI`, `T-RD`, `T-RB`; `T-RZ` for timezone | same | Supported | `meatloaf:D/sd2iec_dos.cpp:120-126`, `:334` | SD2IEC-style T-R commands; answer in the status channel. Format letters follow SD2IEC. |
| Set real-time clock / timezone | `T-WA<text>`, `T-WI<ISO text>`, `T-WZ...` | same | Supported | `meatloaf:D/sd2iec_dos.cpp:122-128`, `:367`, `:422` | ISO text such as `2030-01-02T03:04:05`. |
| Tape image counter / index | `T-C <ms\|MMM:SS>`, `T-I` | same | Supported (tape builds) | `meatloaf:D/meatloaf_dos.cpp:96-108` | Only when the firmware is not built with `DISABLE_TAPE`. |
| Network configuration (Wi-Fi SSID, password, IP) | none | n/a | Unsupported | `meatloaf:I/drive.cpp` (Wi-Fi appears only as a connection check, `:3185`) | `cmdMeatloafExtended` handles `partition`, `link`, `auth`, `sleep`, `wake` only; anything else is `31`. Wi-Fi is set up on the device, not from the C64. |
| Mount create from a C64 (NAT, URL shortcuts) | none | n/a | Unsupported | `meatloaf:D/meatloaf_dos.cpp:291` | No such command; `31 INVALID COMMAND`. |
| Meatloaf-specific device info (free heap, IP, MAC) | none | n/a | Unsupported | `meatloaf:D/meatloaf_dos.cpp:208-291` | Not exposed on the command channel. The `fuji` device (`meatloaf:I/fuji.cpp`) serves a different bus protocol and is not used by this KERNAL. |

## 3. KERNAL-side rules

1. Send every command through the existing channel-15 sequence in section 1. Do not add a second
   transport. No custom wire protocol is introduced.
2. Use only syntax from the Supported rows. Do not send a command from an Unsupported row.
3. After every command read channel 15 and treat code `00` (or `02` for sub-partition select) as success.
4. Add new commands to this table before using them in code.

## 4. Unsupported capabilities

- A drive that does not implement a command (a plain 1541, or a Meatloaf build without a feature)
  answers a status line with code 30, 31 or 62. The file browser shows this as
  `MOUNT NOT SUPPORTED BY DEVICE` ([FILE_BROWSER.md](FILE_BROWSER.md)). A caller must treat any non-zero
  status other than `73` (version) and `02` as "not supported" and keep working.
- Meatloaf answers unknown commands with `31 INVALID COMMAND`. This is the only runtime capability signal.
- The Unsupported rows (unmount, network configuration, Meatloaf device info) have no firmware command.
  The KERNAL must not offer UI for them. If a user needs them they are done on the device.
- No firmware change is required for the supported rows, matching the conclusion of
  [MEATLOAF_PROTOCOL.md](MEATLOAF_PROTOCOL.md).

## 5. Checks against current KERNAL-side docs

- [FILE_BROWSER.md](FILE_BROWSER.md): uses `CD:<name>`, `CD:..` and fallback `CD:_`. Both parent forms exist in
  the firmware (`drive.cpp:2226`). The mount syntax `CD:<image>` matches `meatloaf_dos.cpp:65`.
- [DOS_WEDGE.md](DOS_WEDGE.md): `@<cmd>` sends the text on channel 15 as-is, so every Supported row can be
  typed. reading channel 15 with no command returns the status line (the version string on a fresh drive, row "Device info").

## 6. Not verified

- Behaviour of `CD:..` outside VDrive mode (`MFile::cd` was not read).
- Which image extensions a given firmware build accepts for `CD:`.
- Real status text and timing on hardware: see [MEATLOAF_TEST_PLAN.md](MEATLOAF_TEST_PLAN.md).
