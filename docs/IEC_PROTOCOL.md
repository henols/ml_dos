# IEC protocol overview

Summary with pointers. Authoritative detail: [JIFFYDOS.md](JIFFYDOS.md), [MEATLOAF_PROTOCOL.md](MEATLOAF_PROTOCOL.md),
[IEC_STATE.md](IEC_STATE.md), [IEC_SEND.md](IEC_SEND.md), [ERROR_RECOVERY.md](ERROR_RECOVERY.md).

## Standard protocol

Implemented in `kernal/serial4.0.s`. The computer asserts ATN and sends TALK (`$40`+device) or LISTEN (`$20`+device)
via `isour`, LSB first, one bit per CLK pulse. The device acknowledges by asserting DATA; no response within about 1 ms
gives ST `$03`. A secondary address follows. Data bytes use `ciout` (one-byte buffer, last byte flushed with EOI by
`unlsn`) and `acptr`. `untlk` sends `$5F`, `unlsn` sends `$3F`, then the bus is released.
EOI: the talker holds CLK released for more than about 200 us; the listener answers with a DATA pulse of at least 60 us.
ST bits: `$01` write timeout, `$02` read timeout, `$10` verify error, `$40` EOI, `$80` device not present.

## JiffyDOS

Detection: during the command byte under ATN the computer delays between bit 7 and 8; a JiffyDOS device asserts DATA
in that gap (`kernal/jiffy/jiffy_detect.s`, [JIFFYDOS.md](JIFFYDOS.md) section 3). The result is valid until the next
TALK/LISTEN. Detected devices use fast receive (`jiffy_recv.s`) and fast send (`jiffy_send.s`) for data bytes;
command bytes under ATN stay standard. A stock drive never answers the probe and all transfers stay standard.
Timeouts in the fast paths end in `JE_RECOVER` (ST 1 write, ST 2 read; [ERROR_RECOVERY.md](ERROR_RECOVERY.md)).
Open gap: a drive that stops mid fast LOAD can hang ([JIFFYDOS.md](JIFFYDOS.md) section 8). Cycle offsets are derived
from DolffyDOS and have not been measured on hardware.

## Meatloaf

The firmware ([MEATLOAF_PROTOCOL.md](MEATLOAF_PROTOCOL.md), pinned to `1afd1c35`) detects JiffyDOS with the same
200 us CLK stretch and answers with an 80 us DATA pulse. Byte mode follows TALK with secondary `0x60`; block mode
needs `0x61`, which this KERNAL does not send. Network reads can take far longer than host timeouts and show up as
READ TIMEOUT or FILE NOT FOUND. DOS commands travel on channel 15 ([MEATLOAF.md](MEATLOAF.md),
[MEATLOAF_COMMANDS.md](MEATLOAF_COMMANDS.md)).
