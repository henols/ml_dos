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

## 5. NOTAPE configuration (issue #24) and RS232 removal

### NOTAPE: TAPE segment removed in the JiffyDOS configuration only

`make jiffy-config` builds with `ca65 -D NOTAPE` and `rom-jiffy.cfg` into `build/jiffy/`. The STOCK build
(`make`, `rom.cfg`, no `NOTAPE`) is unchanged and stays binary-identical to 901227-03.

**The NOTAPE ROM is byte-identical to STOCK everywhere except `$F72C-$FCE1`**, including the checksum byte at
`$E4AC` and the jump table, vectors and INIT segment. No source outside the TAPE files is guarded or edited.
Code that calls into the tape area keeps working at the STOCK addresses:

| Item | Bytes |
|---|---|
| TAPE segment, STOCK (`$F72C-$FCE1`) | 1462 |
| `rd300`, `cmpste`/`incsal`/`incr` at their STOCK addresses (verbatim copies, used by IEC SAVE) | 26 |
| `zzz` (`clc; rts`) and ten `sec; rts` stubs for the other cassette entry points, three `jmp prend` stubs for the cassette irq table, one checksum balance byte | 32 |
| Free (`$AA`), of which `$F92F-$FB8D` is the contiguous `JIFFYROM` region | 1404 (607) |

`kernal/extensions/notape.s` holds the stubs. The balance byte `TS_SUM` (`$F72E`) keeps the ROM checksum at
the STOCK value (`tools/notape-balance.py`). The ROM stays 8,192 bytes. No JiffyDOS code is added; `JIFFYROM`
(607 bytes) exceeds the 512-byte JiffyDOS budget (section 3).

Behavior in NOTAPE: `zzz` reports a deallocated tape buffer, so OPEN, LOAD, SAVE and VERIFY on device 1 end in
`?ILLEGAL DEVICE NUMBER` through the error path STOCK already has. The other stubs return an error (carry set)
and cannot be reached afterwards. IEC and RS232 (device 2) are unchanged.
Checks: `make notape-test` (byte-identity and layout tests, plus a VICE behavior test that is skipped if VICE is missing).

### RS232 removal: evaluation only

The issue lists RS232 514 + RS232NMI 256 bytes as a potential saving. **Not confirmed and not done here.**

- RS232: `channelio.s` device 2 branches (`gn232`, `bo50`), `open.s` (`opn232`, `ridbe` at `$029B`), `close.s`
  (`cln232`), `openchannel.s`, `init.s` and the RAM variables `$0293-$029D`, `$02A1`.
- RS232NMI (`$FE43`, label `nmi`) is the target of the hardware NMI vector at `$FFFA`; it must stay valid.

Do not count these bytes until a separate change is approved.

The evaluation (KERNAL-032) is in [removals/](removals/README.md): `make removal-eval` measures the
reclaimable bytes per candidate (RS232 net 738 bytes, since `nmi`, `timb` and `prend` must stay), and
one decision document per proposed removal awaits explicit approval.

### Fast receive linked (KERNAL-020)

In the NOTAPE JIFFY config the receive code uses part of the JIFFYROM area: `JIFFY_JDBANK` $F92F (35 bytes),
`JIFFY_RECV` $F952 (117 bytes plus the bounded wait and `JD_RELEASE`) and `JIFFY_STUB` $F9C7 (52 bytes), about
200 bytes of the 607. They sit at fixed addresses so the timed `JT_RX` window stays in one page. The rest
(about 400 bytes) remains for send, load and detect. STOCK bytes are unchanged; the only edits to stock
addresses in the JIFFY build are the 3-byte `jmp JDISP` at $EE18 and the 3-byte `jmp JD_RELEASE` in `dlabye` at $EE03
(`make jiffy-config` only; `test/test_notape.py` exempts exactly these).

## 6. Assumptions

KERNAL-013 (a dependency of this card) left no output in the repository; this work does not depend on it.

## JIFFY_SEND (KERNAL-021)
The send code lives in the NOTAPE `JIFFYROM` region ($F92F-$FB8D, 607 bytes) with segments placed
at fixed addresses in `rom-jiffy.cfg`; `make jiffy-send-config` runs the budget check on it.

## KERNAL-037 default device

The DEFDEV configuration (`make defdev-config`) adds the `DEFDEV` segment at `$FB6C` in the free tail of JIFFYROM
(26 of 34 bytes) plus 2 bytes in the wedge's `wedge_setdev`. The vectss words for `iload`/`isave` change, checked with
`--vector-override 28=defdev_load 30=defdev_save`. STOCK is unchanged.

## KERNAL-040 external utility launcher

The UTIL configuration (`make util-config`, `-D UTILS` on top of WEDGE and DEFDEV) adds two optional segments in
gaps of the NOTAPE tape area: `UTIL_A` at `$F72F` (59 of 59 bytes) and `UTIL_B` at `$F76C` (100 of 100 bytes).
Total 159 bytes of 160 budgeted, no new vectss change (the launcher hooks `wedge_jcmd`, 0 extra bytes in WEDGE_A).
No bytes of the JIFFYROM region are used. STOCK is unchanged. The sizes are in `build/util/rom.map`.

## KERNAL-036 keyboard shortcuts

The KEYS configuration (`make keys-config`) adds `KEYS_A` at `$F72F` (the mapping table, 59 bytes free, 35 used by
the default map) and `KEYS_B` at `$F76C` (the code, 100 bytes free, 77 used), both in free runs of the NOTAPE tape
area. `wedge_basin` gets 2 bytes smaller (its `ldx`/`jsr nbasin` become one `jsr wedge_keys`). No vector changes.
STOCK, wedge and defdev ROMs are byte-identical to before.

`KEYS_A`/`KEYS_B` (KERNAL-036) and `UTIL_A`/`UTIL_B` (KERNAL-040) share the same free runs at `$F72F` and
`$F76C`, so `-D KEYS` and `-D UTILS` cannot be combined in one build; each has its own opt-in config.

## KERNAL-039 Meatloaf wedge commands

The MLEXT configuration (`make meatloaf-config`, `-D MLEXT` on top of WEDGE and DEFDEV) needs 227 bytes, more than
the two fixed runs of UTILS/KEYS, so it uses six optional segments in free runs of the NOTAPE tape area: `ML_T`
(the alias table) `$F72F` 56 bytes, `ML_A` `$F76C` 66, `ML_B` `$F7AE` 30, `ML_E` `$F7D2` 19, `ML_C` `$F7EC` 27,
`ML_D` `$F819` 29. No JIFFYROM bytes, no vector change (it hooks `wedge_jcmd`, one `jmp` in place). STOCK and the
other configurations are unchanged. MLEXT shares `$F72F`/`$F76C` with KEYS and UTILS, so it cannot be combined
with them. Sizes are in `build/meatloaf/rom.map`.
