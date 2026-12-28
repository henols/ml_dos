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
- PASS (9/9): absolute (`,8,1`), relocated (`,8`), directory, page-crossing, empty, short-header, missing,
  VERIFY match, VERIFY mismatch (ST=$50).
- Empty file: EOI on the header makes `JT_LOD` drop the fast mode (clear JFLAG bit 7) and run the stock body;
  end pointer and ST match stock (ST=$40).
- Missing file: the fast receive decodes an idle bus as `$FF`. `JT_HDR2` (replaces the second header
  `jsr acptr`) treats a load address of `$FFFF` from a JiffyDOS device as "no file": ST=$42, FILE NOT FOUND.
  A real file with load address `$FFFF` is not loadable on this path. The end pointer after the error is
  not compared (undefined for stock too).
- Short header (one byte): EOI on the first header byte ends the load at once. The stock KERNAL here
  loads from timeout garbage, so only "returns to READY, no hang" is required, not stock's ST/memory.
- Header bytes go over the fast protocol (the drive expects it); reading them with stock ACPTR breaks every case.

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
