# Stock memory map

Recorded from the unmodified build (`rom.cfg`, `build/baseline/rom.map`). `make baseline` regenerates
the segment table in `build/baseline/memory-map.txt` and fails if a segment does not start where
`rom.cfg` says.

## ROM windows

| Range | Content | File |
|---|---|---|
| `$A000-$BFFF` | BASIC V2 (901226-01), 8,192 bytes | `basic.bin` |
| `$E000-$FFFF` | KERNAL (901227-03), 8,192 bytes | `kernal.bin` |

Checksum byte: BASIC `$A0` sum, adjusted at offset `$1F52` (old algorithm, file byte `$EC`);
KERNAL `$E0` sum, adjusted at offset `$04AC` (new algorithm, file byte `$81`).

## RAM areas used by the ROMs

| Range | Segment | Use |
|---|---|---|
| `$0000-$008F` | ZPBASIC | BASIC zero page |
| `$0090-$00FF` | ZPKERNAL | KERNAL zero page |
| `$00FF-$0100` | STRTMP | BASIC string temp (overlaps the end of ZPKERNAL) |
| `$0100` | STACK | stack area (first byte used) |
| `$0200-$02A6` | KVAR | KERNAL variables |
| `$0300-$0312` | BVECTORS | BASIC vectors |
| `$0314-$0333` | KVECTORS | KERNAL vectors |

## KERNAL ROM segments

| Range | Segment |
|---|---|
| `$E000-$E4B6` | HIBASIC (BASIC part in the KERNAL ROM) |
| `$E4B7-$E4FF` | KPATCH |
| `$E500-$ED08` | EDITOR |
| `$ED09-$EEBA` | SERIAL |
| `$EEBB-$F0BC` | RS232 |
| `$F0BD-$F13D` | MESSAGES |
| `$F13E-$F69A` | CHANNEL |
| `$F69B-$F6EC` | TIME |
| `$F6ED-$F72B` | ERROR |
| `$F72C-$FCE1` | TAPE |
| `$FCE2-$FE42` | INIT |
| `$FE43-$FF42` | RS232NMI |
| `$FF43-$FF7F` | IRQFILE |
| `$FF80-$FFF9` | JMPTBL (jump table from `$FF81`) |
| `$FFFA-$FFFF` | VECTORS (NMI `$FE43`, RESET `$FCE2`, IRQ `$FF48`) |

Unused bytes in each area are filled with `$AA`.
