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

## Deviations from the stock loop (inherited from DolffyDOS, not changed here)
- **STOP key:** the stock loop checks STOP per byte (ld40). The fast loop holds IRQs masked for the whole
  transfer and does not poll STOP, so STOP cannot interrupt a jiffy LOAD. It cannot be added cheaply: the
  STOP flag ($91) is only updated by the IRQ keyboard scan, which is masked, so polling it would read a
  stale value. Fixing it means opening an IRQ window between bytes, which breaks the timed receive window
  (the drive keeps clocking). Not attempted without a drive to measure against.
- **Timeout (bounded, KERNAL-022):** before each byte `JL_WAIT` waits up to about 0.7 s for the drive's
  ready edge (same bound as `JR_WAIT`, outside the timed window, so `JT_RX` is unchanged). On timeout it
  re-enables IRQs and jumps to the stock body `ld40` at the current load pointer. The stock loop then polls
  STOP and handles the timeout bit and retries, so a stalled drive no longer hangs the machine and STOP
  works again. Only a stall that begins inside a byte's timed window (after the ready edge) is not covered.
  Host-tested (`test_jiffy_load.py`, stalled-drive case); the real-drive timing is not verified.
- ST: EOI sets bit 6 only, as the stock LOAD does.

## Verification status
- Host model (`test/test_jiffy_load.py`, in `make harness-test`): JT_LOD calls `loding` then the gate;
  not-jiffy and VERIFY fall back to `ld40` untouched; jiffy LOAD stores every byte in order with none lost,
  across page boundaries (starts `$0801`, `$C000`, `$07FF`, `$1FF0`, `$20FF`), EA ends one past the last
  byte, STATUS is exactly `$40`, IRQs re-enabled, exit to `ld_done`. JT_RX is replaced by a scripted
  byte feed, so this checks the loop, not the bit timing (`test_jiffy_recv.py` covers the decode).
- Stock-drive fallback: `test/regress.py --kernal build/jiffy/kernal.bin` PASS (LOAD/SAVE byte-exact).
- `test_notape.py`: JIFFY ROM differs from STOCK only in TAPE area, JIFFYROM and the ACPTR/LOAD splices.

## Drive-level results (JiffyDOS 1541 drive ROM, VICE x64sc, `test/test_load_drive.py`)
Run against the JIFFY build with the JiffyDOS drive ROM, compared with the stock KERNAL on the same drive.
- PASS: absolute (`,8,1`), relocated (`,8`), directory, page-crossing, VERIFY match.
- FAIL (open defects, not hidden):
  - empty and short-header files: end pointer / STATUS differ from stock;
  - missing file: the fast receive decodes an idle bus as data, so LOAD never reports FILE NOT FOUND
    (stock: ST=$42). Pre-existing KERNAL-020 behaviour is also different from stock here.
  - VERIFY mismatch is not flagged: VERIFY through the fast receive path needs fixing.
  Attempt to read the header over the stock protocol broke every case (drive expects a fast header), so it was reverted.

## Throughput (iec_test, 16 KB file, 400M cycles)
| KERNAL | drive ROM | LOAD | SAVE |
|---|---|---|---|
| stock | stock 1541 | 34.1 s | 39.8 s |
| JIFFY | stock 1541 | 34.1 s | 40.1 s |
| JIFFY | JiffyDOS | 8.3 s | 26.9 s |
| stock | JiffyDOS | 27.7 s | 27.1 s |

LOAD is about 4.1x faster than stock with both JIFFY KERNAL and JiffyDOS drive.

## Not verified
- JiffyDOS block LOAD: not evaluated in code; DolffyDOS has no block mode (VT-08).
