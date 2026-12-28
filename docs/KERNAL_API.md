# Public KERNAL API (KERNAL-025)

The jump table at `$FF81-$FFF3`, the hardware vectors at `$FFFA-$FFFF` and the default RAM
vectors at `$0314-$0333` are the public contract of the KERNAL. Every shipped configuration
(STOCK, JIFFY, JIFFY_SEND) keeps them identical to the original 901227-03 ROM.

## Tests

`make api-test` runs both checks and is a mandatory CI step.

- `test/test_kernal_api.py` (static, no emulator): per image, the jump table, hardware
  vectors, `vectss` defaults (`$FD30`), signature bytes (`$FF80`, `$FFF6-$FFF9`), ROM size, and
  that the table below matches the ROM.
- `test/api_suite.py` (dynamic, VICE x64sc, true 1541): `test/api/api.s` calls the public
  entries, hooks every RAM vector, and records A, X, Y, P, stack-pointer change and `$90`
  per call, plus IRQ, NMI and BRK entry. Results are compared with `test/api/expected.json`,
  recorded from the stock ROM (`--update-baseline`, stock CRC32 only).

## Entry points

| Address | Name | Table entry | RAM vector |
| --- | --- | --- | --- |
| `$FF81` | CINT | `JMP $FF5B` | - |
| `$FF84` | IOINIT | `JMP $FDA3` | - |
| `$FF87` | RAMTAS | `JMP $FD50` | - |
| `$FF8A` | RESTOR | `JMP $FD15` | - |
| `$FF8D` | VECTOR | `JMP $FD1A` | - |
| `$FF90` | SETMSG | `JMP $FE18` | - |
| `$FF93` | SECOND | `JMP $EDB9` | - |
| `$FF96` | TKSA | `JMP $EDC7` | - |
| `$FF99` | MEMTOP | `JMP $FE25` | - |
| `$FF9C` | MEMBOT | `JMP $FE34` | - |
| `$FF9F` | SCNKEY | `JMP $EA87` | - |
| `$FFA2` | SETTMO | `JMP $FE21` | - |
| `$FFA5` | ACPTR | `JMP $EE13` | - |
| `$FFA8` | CIOUT | `JMP $EDDD` | - |
| `$FFAB` | UNTLK | `JMP $EDEF` | - |
| `$FFAE` | UNLSN | `JMP $EDFE` | - |
| `$FFB1` | LISTEN | `JMP $ED0C` | - |
| `$FFB4` | TALK | `JMP $ED09` | - |
| `$FFB7` | READST | `JMP $FE07` | - |
| `$FFBA` | SETLFS | `JMP $FE00` | - |
| `$FFBD` | SETNAM | `JMP $FDF9` | - |
| `$FFC0` | OPEN | `JMP ($031A)` | `$031A` |
| `$FFC3` | CLOSE | `JMP ($031C)` | `$031C` |
| `$FFC6` | CHKIN | `JMP ($031E)` | `$031E` |
| `$FFC9` | CHKOUT | `JMP ($0320)` | `$0320` |
| `$FFCC` | CLRCHN | `JMP ($0322)` | `$0322` |
| `$FFCF` | CHRIN | `JMP ($0324)` | `$0324` |
| `$FFD2` | CHROUT | `JMP ($0326)` | `$0326` |
| `$FFD5` | LOAD | `JMP $F49E` | `$0330` (inside the routine) |
| `$FFD8` | SAVE | `JMP $F5DD` | `$0332` (inside the routine) |
| `$FFDB` | SETTIM | `JMP $F6E4` | - |
| `$FFDE` | RDTIM | `JMP $F6DD` | - |
| `$FFE1` | STOP | `JMP ($0328)` | `$0328` |
| `$FFE4` | GETIN | `JMP ($032A)` | `$032A` |
| `$FFE7` | CLALL | `JMP ($032C)` | `$032C` |
| `$FFEA` | UDTIM | `JMP $F69B` | - |
| `$FFED` | SCREEN | `JMP $E505` | - |
| `$FFF0` | PLOT | `JMP $E50A` | - |
| `$FFF3` | IOBASE | `JMP $E500` | - |

## Deviations

None. No configuration differs from stock in `$FF80-$FFFF`, and all configurations match the
stock register, flag, stack and status record for every call in the suite.

Known test limitations:

- Record `B0` (IRQ hook entry count while waiting) depends on the raster position when the
  program starts. `api_suite.py` skips it (`UNSTABLE`).
- `--allow TAG[,TAG]` (`make api-test API_ALLOW=...`) skips further records. Any use must be
  listed here with the reason; currently none.
- Not covered: MEATLOAF and DEBUG configurations (not built for the API suite), and
  hardware-specific timing of the serial bus.
