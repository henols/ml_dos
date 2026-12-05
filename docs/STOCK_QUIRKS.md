# Stock KERNAL quirks (901227-03)

Behaviour of the unmodified Commodore KERNAL that the stock regression suite
(`test/stock_suite.py`, `make stock-test`) pins down. They are documented, not fixed: a
replacement KERNAL in the STOCK configuration must reproduce every one of them. The exact
values are in `test/stock/expected.json`, recorded from the original ROM on a 1541 true drive
in VICE x64sc.

| Area | Observed behaviour |
| --- | --- |
| LOAD, end address | X/Y return start + file size (one past the last byte). ST is `$40` (EOF) after a good LOAD, so a good LOAD does not return ST = 0. |
| LOAD of a file that holds only its load address | The call does not return. The suite records `hangs` for these cases (size 0, LOAD and relocated LOAD) with a 400,000,000 cycle budget. |
| SAVE, end address | The end address passed in X/Y is exclusive: SAVE of `n` bytes needs end = start + n. A of the return carries no error (`$C7` left from the call). |
| VERIFY | A mismatch leaves ST = `$50` (EOF plus verify error bit `$10`); a match leaves ST = `$40`. |
| File not found | LOAD and VERIFY return carry set, A = 4 and ST = `$42`. The drive error channel says `62, FILE NOT FOUND,00,00` (note the space before FILE). |
| Device not present | LOAD, VERIFY, SAVE and OPEN return carry set, A = 5 and ST bit 7 (`$80`). ST bits 0 and 1 (time-out) depend on the cycle phase of the bus, so the suite masks them (`ST & $FC`). |
| Drive status text | `00, OK,00,00`, `01, FILES SCRATCHED,00,00`, `31,SYNTAX ERROR,00,00`, `73,CBM DOS V2.6 1541,00,00`: DOS puts a space after the comma only for some messages. |
| Drive command `UI-X` | Sending `UI-X` made the test program hang in the drive status read. The suite sends `UI` (reply 73, DOS version) instead; the cause was not investigated. |
| File names | PETSCII. ASCII upper case letters are lower case letters in PETSCII, so names in the test programs use shifted PETSCII codes, like names written by `c1541`. |
| Several open files | Interleaved reads of two sequential files and a write to a third work, byte for byte. OPEN for the 10th and 11th logical file number on the screen device is recorded as observed (tag `$A0` in `multi_files`). |
| Cold boot | After the BASIC banner, vectors `$0314-$0333` equal the ROM table at `$FD30`; BASIC memory pointers are recorded in the baseline. |

Do not "correct" an entry here in the ROM: change the expected value only after reviewing it
against the original ROM and say why in the commit message.
