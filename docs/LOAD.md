# Accelerated LOAD (KERNAL-022)

JIFFY/NOTAPE build only (`make jiffy-config`, `-D JIFFY_LOAD`). STOCK is unchanged and stays
binary-identical to 901227-03.

## Integration
- `load.s` `ld30`: `jsr loding` becomes `jmp JT_LOD` (same 3 bytes, `$F4F0`).
- `JT_LOD` (`JIFFY_LOAD`/JIFFYROM, `jiffy_load.s`) does `jsr loding`, then `jmp JT_GATE`.
- `JT_GATE` runs the fast loop when `JFLAG` bit 7 is set and the operation is LOAD. Otherwise it jumps to `ld40`, the stock loop.
  VERIFY always uses the stock loop (compare path unchanged).
- File opening, load-address bytes (read by ACPTR/JDISP), relocation, secondary address, and
  directory handling all run in stock code before `ld30`; the fast loop starts after the header.

## Verification status
- Stock-drive fallback: `test/regress.py --kernal build/jiffy/kernal.bin` PASS (LOAD/SAVE byte-exact).
- `test_notape.py`: JIFFY ROM differs from STOCK only in TAPE area, JIFFYROM and the ACPTR/LOAD splices.
- Fast-path tests (relocated, absolute, directory, page-crossing, empty/malformed, throughput) need a
  JiffyDOS drive ROM (`JIFFY_DRIVE_ROM`), unavailable here: reported SKIPPED, not PASS.
- JiffyDOS block LOAD: not evaluated in code; DolffyDOS has no block mode (VT-08).
