# ROM space budget (KERNAL-014)

The STOCK ROM (901227-03) has no free bytes. Every `rom.cfg` region is filled to the last byte, so
new functionality (the 512-byte JiffyDOS budget in `JIFFY_EXTRACTION.md` §9) needs bytes that an
**approved, separate change** frees from existing code. This document and the tooling around it
measure the situation; they change no ROM byte. `kernal.bin` stays identical to `baseline/stock.sha256`
(`make baseline`).

## 1. Occupancy

Generate with `make rom-budget` (writes `build/rom-budget.txt`) or `python3 tools/rom_budget.py`.
The tool reads `rom.cfg`, the ld65 map (`rom.map`, now written by `make`), the label file and `kernal.bin`.

| Segment | Range | Size | Free |
|---|---|---|---|
| HIBASIC | `$E000-$E4B6` | 1207 | 0 |
| KPATCH | `$E4B7-$E4FF` | 73 | 0 |
| EDITOR | `$E500-$ED08` | 2057 | 0 |
| SERIAL | `$ED09-$EEBA` | 434 | 0 |
| RS232 | `$EEBB-$F0BC` | 514 | 0 |
| MESSAGES | `$F0BD-$F13D` | 129 | 0 |
| CHANNEL | `$F13E-$F69A` | 1373 | 0 |
| TIME | `$F69B-$F6EC` | 82 | 0 |
| ERROR | `$F6ED-$F72B` | 63 | 0 |
| TAPE | `$F72C-$FCE1` | 1462 | 0 |
| INIT | `$FCE2-$FE42` | 353 | 0 |
| RS232NMI | `$FE43-$FF42` | 256 | 0 |
| IRQFILE | `$FF43-$FF7F` | 61 | 0 |
| JMPTBL | `$FF80-$FFF9` | 122 | 0 |
| VECTORS | `$FFFA-$FFFF` | 6 | 0 |
| **Total** | `$E000-$FFFF` | **8192** | **0** |

IRQFILE and JMPTBL are one 189-byte "IRQ/vectors" block (`$FF43-$FFFF`) in the issue's table.

## 2. Build-time protection

- Each `rom.cfg` memory area has a fixed size, so ld65 already fails if a segment overflows its area.
- Two new zero-size areas, `JIFFYROM` and `EXTROM`, with segments `JIFFY` and `EXTENSION`
  (`optional = yes`), are the linker segments for new code. In STOCK they are empty and add no bytes
  (verified: the linked image is byte-identical). Putting even one byte into either segment fails the
  link with "Segment 'JIFFY' overflows memory area 'JIFFYROM'". That is the overflow assertion; to
  grow them, an approved change must shrink a stock region and enlarge the area in the same commit.
- `tools/rom_budget.py --check` (run by `make rom-budget`) fails when: a segment overflows its area, areas
  leave a gap or overlap in `$E000-$FFFF`, `kernal.bin` is not 8192 bytes, or an entry point changes.
- Entry points: `baseline/entry-points.txt` holds the jump table `$FF80-$FFFF` and the default
  indirect vector table (`vectss`). `--check` compares them with the build. A deliberate change
  updates the file with `--update-entry-points`, in a reviewed commit.
- `make budget-test` runs `test/test_rom_budget.py` (stock passes; code in `JIFFY` fails the link; a changed
  entry point or wrong size fails the check).

## 3. JiffyDOS routine sizes

`tools/jiffy-sizes.sh` builds the pinned DolffyDOS ROM (commit `66fa51d`, needs acme) and prints the
distance from each `JD_/JT_/JS_/JR_/DC_` label to the next label. This is an upper bound: tables and
fall-through code count toward the label before them (for example `DC_FILE` and `JS_RP` include
non-Jiffy code), and the labelled total is 2352 bytes. The exact figure for the extracted code is the
512 bytes in `JIFFY_EXTRACTION.md` §9 (480 bytes of code plus the 32-byte table). Use 512 as the budget.

## 4. Unused regions and duplicates (candidates only)

`python3 tools/rom_budget.py --analyze` prints these. Nothing was changed.

- Unused: `$E4B7-$E4D2` (28 bytes of `$AA`, patch area left over from the stock layout), `$EC78-$EC7F`
  (8 bytes `$FF`) and `$ECB9-$ECC9` (17 bytes `$00`). These are padding inside the stock image. They are
  fragmented and total 53 bytes, so they cannot hold the 512-byte budget alone. Moving code into them
  changes stock bytes and needs an approved change.
- Duplicate byte runs of 12-13 bytes at `$F20E/$F250`, `$F0DE/$F0F9`, `$ED62/$EE56`, `$E8EA/$E981`,
  `$F4AB/$F5ED`, `$E1F0/$E23F`. A shared routine would save about 10 bytes each (run length minus a
  `JSR`/`RTS`), about 60 bytes in all, and still changes stock code.
- The unreferenced-label list is heuristic: jump-table targets, vector targets and table entries look
  unreferenced. Treat it as a starting point for review only.

## 5. Tape and RS232 removal: evaluation only

The issue lists 2,232 bytes (TAPE 1462 + RS232 514 + RS232NMI 256) as a potential saving. **That is not a
confirmed budget and this change removes nothing.** Before any removal, a separate approved change must
resolve the shared dependencies:

- Tape: `channelio.s` (`jtg10`, `jtp10`, `casout`), `open.s`, `load.s`, `save.s` use the tape buffer
  pointer `tape1` (`$B2`, set in `init.s`); the IRQ and tape handlers share the `cinv` vector and the cassette buffer; `rs232nmi.s` jumps
  through `nminv` and notes that NMI use could disturb cassettes. Enumerate the exact callers before any removal.
- RS232: `channelio.s` device 2 branches (`gn232`, `bo50`), `open.s` (`opn232`, `ridbe` at `$029B`), `close.s`
  (`cln232`), `openchannel.s` (device 2 checks), `init.s` (RS232 status clear) and the RAM variables
  `$0293-$029D`, `$02A1`.
- RS232NMI (`$FE43`, label `nmi`) is the NMI entry point that the hardware vector at `$FFFA` points at; that
  vector must stay valid. Cassette and RS232 would also change BASIC's behavior for `OPEN 1`/`OPEN 2` and STOCK
  compatibility.
- Bytes freed are not contiguous with a Jiffy region; moving segments changes the stock layout and
  every address in `JIFFY_EXTRACTION.md`.

Recommendation: do not count these 2,232 bytes until such a change is approved and shown to be correct.

## 6. Assumptions

KERNAL-013 (a dependency of this card) left no output in the repository; this work does not depend on it.
