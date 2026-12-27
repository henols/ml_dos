# JiffyDOS timing synchronization (KERNAL-019)

Scope: the host-side cycle budgets of the fast receive (`JT_RX`) and fast send (`JS_TX`) cores, how
they are enforced, and what they do not cover. Calibration constants are in
`kernal/jiffy/jiffy_cal.inc` (ported from `jd_cal.inc` @66fa51d in KERNAL-016 and unchanged here).

## Model

* All budgets are 6510 cycles. A cycle is 1.0152 us on PAL and 0.9777 us on NTSC, so the same
  code is 2.3 percent slower in time on PAL. The calibration is NTSC-like; whether a real drive
  tolerates PAL is still open (JIFFYDOS.md D-7, VT-09).
* A memory access happens on the last cycle of its instruction, so the distance between two access
  instructions equals the cycle count from the start of the first to the start of the second.
* The windows are straight-line code with no branch, jsr or indexed access: no page-cross penalty.

## Budgets (`tools/jiffy-timing.txt`, checked by `make jiffy-timing`)

Receive, from the edge write (`sta D2PRA`, DATA released) `JT_MK_T0`:

| Point | Cycles from edge | Step |
|-------|------------------|------|
| read0 `eor D2PRA` | +16 | 16 |
| read1 | +26 | 10 |
| read2 | +36 | 10 |
| read3 | +48 | 12 |
| terminal `bit D2PRA` | +59 | 11 |
| ACK `sta D2PRA` (DATA asserted) | +63 | 4 |

This confirms the code offsets of JIFFYDOS.md 5.3. The comment "+4/+14/+25/+36" in the upstream
`jd_cal.inc` is not the offset of the code (D-5). `jiffy_cal.inc` now says so.

Send, from the sync edge `JS_MK_T0`: slot1 +11, slot2 +23, slot3 +35, slot4 +47, then re-park
+14 cycles after slot4 (non-EOI) or EOI marker +13 and re-park +18 after that (last byte).
Source comments list +11/+24/+35/+48; the analyzer and VICE agree on +11/+23/+35/+47.

Placement rules (same file): the raster-guard spin loops `JT_RG` and `JS_RG` stay in one page, and the
slot tables `JS_T3` and `JS_T4` stay in one page (no indexed-access page crossing).

## Enforcement

| Tool | What it proves |
|------|----------------|
| `tools/jiffy_timing.py` / `make jiffy-timing` | Static cycle count between the zero-byte marker labels (`JT_MK_*`, `JS_MK_*`) equals the budget. Fails on a taken branch that crosses a page, any indexed access or jsr/jmp in a timed window, a missing marker, or a loop or table straddling a page. |
| `test/test_jiffy_vice.py` | The static count equals the count measured in VICE (CIA1 timer) on PAL and NTSC, screen blanked. Needs only x64sc. |
| `test/test_jiffy_compare.py`, `make jiffy-port` | The ported bytes still match the upstream build, except the allowed differences in `tools/jiffy-diffs.txt`. |

## Screen, sprites, interrupts, NMI

* **Screen blanking policy:** the screen stays on (`JT_BLANK = 0`). The cores avoid VIC badlines with the raster guard
  (`JT_RG`, `JS_RG`: spin while the raster phase is 7). The blanking scaffold exists only for bring-up:
  assembling with `JT_BLANK = 1` is refused unless `-D JIFFY_DEBUG_BLANK` is given.
* **Badlines:** avoided by the guard. A burst never overlaps a badline.
* **Active sprites:** not disabled. Sprite DMA steals cycles and the code does not compensate. VICE with eight
  sprites placed to start DMA at the window shows +38 cycles in the receive window and +19 in the send window
  (PAL and NTSC). That breaks the budget, so transfers with active sprites are a known limitation; the
  caller must disable sprites for a reliable fast transfer.
* **IRQ latency:** IRQs are masked (`sei`) from the entry of ACPTR/CIOUT/LOAD to the end of the transfer, so
  latency does not disturb a burst. Contract (stock `serial4.0.s`): ACPTR, CIOUT and the LOAD body return with IRQs
  enabled. `JR_MORE` now always does `cli` (it used to do it only on EOI) and `JS_TX` does `cli` before its `rts`
  (SAVE used to leave IRQs masked). Enforced by `test/test_jiffy_contract.py`.
* **NMI:** not masked, as in stock. An NMI (RESTORE, RS232) inside a burst can corrupt that byte; accepted risk.
* **VIC bank and CIA2 bits:** `JD_BANKSET`/`JS_BANKSET` capture bits 0-1 of `$DD00` and merge them into every
  value written; unrelated bits are not changed. VIC registers are only read (`$D011`, `$D012`) and never written.

## Open

Real drive acceptance on PAL and NTSC hardware (VT-02, VT-03, VT-09) needs the proprietary JiffyDOS
drive ROM and is not part of CI.
