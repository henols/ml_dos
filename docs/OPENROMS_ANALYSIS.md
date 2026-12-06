# Open ROMs (MEGA65) JiffyDOS vs DolffyDOS: analysis (KERNAL-010)

Status: analysis only. No ROM, `basic/` or `kernal/*.s` change.

Pinned sources (both match the `references/` pins and were read at these commits):

- Open ROMs `ad178db` (`MEGA65/open-roms`), paths below relative to `src/kernal/` unless stated.
- DolffyDOS `66fa51d` (`wallneradam/dolffydos`), paths are line numbers in `kernal/kernal.asm`.

All timing figures are static (6502 cycle counts, PAL 985,248 Hz). No VICE run or
hardware was available, so every value is **unverified** until measured.

## 1. Provenance and licence

| | Open ROMs | DolffyDOS |
|---|---|---|
| Method | Protocol inferred from VICE IEC logs, public docs and sd2iec; stated not to be derived from a JiffyDOS disassembly (`doc/Protocol-JiffyDOS.md`) | Relabelled DolphinDOS 2 disassembly plus a clean-room JiffyDOS C64 side (README) |
| Licence | `LICENSE`: LGPL-3.0-or-later (Gardner-Stephen 2019, Standzikowski 2019-2021) for the package unless a file or directory says otherwise; some BASIC files are MIT (Microsoft). `COPYING` is GPLv3 text and `COPYING.LESSER` is LGPLv3 text | MIT |
| This project | MIT | MIT (code already derived, see `NOTICE`) |

`NOTICE` previously listed Open ROMs as GPL-3.0. That was wrong and is corrected in
this change.

**Recommendation:** take ideas, protocol facts and timing observations only. Do not
copy Open ROMs code or tables into the ROM. LGPL-3.0-or-later code in an MIT ROM
would impose relinking and licence-notice obligations that the project owner has
not agreed to. Re-derive any needed routine from the protocol document and from
DolffyDOS (MIT). If code reuse is ever wanted, the owner must decide the licence
first. Per-file licence headers were not found in `iec_fast/*.s`, so the blanket
`LICENSE` notice applies.

## 2. Side-by-side comparison

| Area | Open ROMs | DolffyDOS | Note |
|---|---|---|---|
| Detection point | `jiffydos_detect` (`iec_fast/jiffydos_detect.s:22`), called from `iec/iec_tx_byte.s:126` before the last bit of **every** ATN command byte | `JD_LOOPCHK` (3893) probes only before the last bit (`$A5==1`) of ATN **TALK** (`$40`) and **LISTEN** (`$20`) | Dolffy skips secondaries, UNTALK, UNLISTEN |
| Probe window | `ldy #$25`, 11 cycles per iteration = 407 cycles, about 413 us | `JD_WINDOW=$30` (3892), 13 cycles per iteration = 624 cycles, about 633 us; "placeholder - calibrate in M1" | Open ROMs polls `$DD00` bit 7; same signal in both |
| Detection result | `IECPROTO` (`$FF` redetect, 0 EOI marker, `IEC_JIFFY`, `IEC_NORMAL`); TALK/UNLSN/UNTLK reset it to `$FF` (`iec/talk.s:52`, `unlsn.s:39`, `untlk.s:39`) | Flag in `$9E` bit 7, re-evaluated at each TALK or LISTEN (3935) | Open ROMs needs a RAM state byte with 4 states; Dolffy uses one bit |
| Release wait after hit | `iec_wait_for_data_release` (unbounded) | `JD_HR` wait bounded by `JD_WINDOW` (3924) | Dolffy bounded |
| Receive sync | Wait CLK release (`iec_wait_for_clk_release`, `bit CIA2_PRA / bvc`, unbounded), then 4 pair reads using `lsr`/`eor C3PO` (`iec_fast/jiffydos_rx_byte.s`) | `JT_RX` (4306): `bvc` wait on CLK-in, optional `JT_STAB` confirm reads, edge by DATA release, 4 reads with `eor $dd00`, inline decode seed `$07`, no table | Both unbounded on CLK wait |
| Transmit timing | High nibble raw, low nibble through 16-byte `jiffydos_bittable` (`iec_fast/jiffydos_bittable.s`); 2 bits per step (`jiffydos_tx_byte.s`) | `JS_TX` (2980) with `JS_T3`/`JS_T4` 16-byte tables (4073); `JS_GATE` (4056) falls back to stock send in command phase | Equivalent design; both table based on TX |
| EOI timing | TX: delay the CLK pull by `iec_wait20us` (`jiffydos_tx_byte.s:101`). RX: CLK set after the last pair means EOI, DATA released means error | TX: handled in `JS_TX`. RX: terminal sample `bit $dd00`, V set and N clear is EOI, sets ST bit 6 (4296) | Not cycle-compared; unverified |
| Badline sync | `jiffydos_wait_line` (`iec_fast/jiffydos_wait_line.s:14`): skip if raster < `$2E`, else spin while `(raster-YSCROLL)&7 >= 6` (2 lines before badline); skipped on MEGA65 | `JT_RG` (4329): spin while phase `== 7` (1 line) | Dolffy window is tighter. Whether 1 line is enough for the full read is unverified |
| Sprite DMA | `jiffydos_prepare` (`iec_fast/jiffydos_prepare.s:24`) saves `VIC_SPENA` and clears it; restored at the end of each byte | No sprite handling in the transfer paths. `$D015` is written only by the clock LED (831-834, 2507) | Gap: an enabled sprite steals cycles during the burst |
| Screen blanking | `IEC_JIFFYDOS_BLANK` option blanks the screen for LOAD (on Ultimate 64, disables badlines instead) | Only a `JT_BLANK` debug scaffold; raster guard is the default | |
| PAL/NTSC | Cycle counted for NTSC-safe 400 us, no separate paths | `JT_STAB` filters an NTSC CLK false-high; tunable `JT_R0..R3` delays | Neither has a runtime PAL/NTSC switch |
| VIC bank / `$DD00` | Preserves only the low 3 bits (`C3PO`, `iec_fast/jiffydos_preserve_bits.s`) | `JD_BANKSET`/`JS_BANKSET` (4158, 4173) capture bits 0-1 once per transfer (GEOS safe), final `eor JC` cancels the offset | Dolffy preserves more |
| LOAD | `iec_fast/jiffydos_load.s` (6.2 KB), `sta (EAL),y`, excluded under `MEMORY_MODEL_60K`, no RUN/STOP check, optimised variant behind `CONFIG_IEC_JD_TEST` is unfinished (`+panic`) | `JT_BL` (2234) whole-body LOAD | Open ROMs rates JiffyDOS as PARTIAL in `STATUS.md` |
| SAVE | No fast path | `JS_TX` fast send (SAVE implemented) | |
| Timeouts / errors | None found: waits spin forever | Probe and release waits bounded; `JT_RX` CLK wait (4307) and `JS_TX` DATA-in wait `JS_WAIT` (2985) are unbounded | Confirmed: `JS_TX` has no timeout |
| Code size | About 430 bytes of KERNAL ROM (`CONFIG.md`), 15.6 KB of source in `iec_fast/jiffydos_*.s` | About 502 bytes in six holes, 674 bytes free | |
| RAM | `IECPROTO` plus saved sprite and `C3PO` state | `$9E` bit 7, `$9B` capture byte, `JRX`, `JT_TERM` and bank values | Both small; not counted exactly |
| Tests | No JiffyDOS-specific tests in `testsuite/` (traces and a test disk only) | `test/` harness and probe programs | |

## 3. Feature candidate register

Priority: P1 adopt first, P2 later, P3 reject. ROM and RAM costs are estimates,
unverified until implemented. Licence column: Open ROMs is LGPL-3.0-or-later, so
the P1/P2 entries are reimplementations of the idea only.

| # | Feature | Source | Current stock behaviour | Proposed improvement | ROM | RAM | Compatibility | Licence | Priority |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Disable sprites around each transfer | `iec_fast/jiffydos_prepare.s:24`, `jiffydos_rx_byte.s:110` | No sprite handling; sprites steal cycles during bursts | Save `$D015`, clear, restore after the burst | about 15 bytes | 0-1 | Sprite flicker for the burst length. Needs a check that the clock LED sprite is not disturbed | Idea only | P1 |
| 2 | Detect on every command byte | `iec/iec_tx_byte.s:117-128` | TALK/LISTEN only | Also probe secondaries and UNTALK/UNLISTEN, or confirm with a device test that TALK/LISTEN is enough | 10-20 bytes | 0 | Open ROMs does it for 1541 JiffyDOS compatibility. Must be validated against the Meatloaf peripheral | Idea only | P1 (verify first) |
| 3 | Bounded waits (timeout and error recovery) | Open ROMs has none | `JT_RX` and the CLK waits can hang on a dead bus | Add a bounded counter to `JT_RX` entry and `JS_TX` waits, exit with ST timeout | 20-40 bytes | 0 | Must not shorten the timing-critical window | Own design | P1 |
| 4 | Protocol document as test oracle | `doc/Protocol-JiffyDOS.md` | Not applicable | Use as an independent check for tests and for tuning `JD_WINDOW` and `JT_R0..R3` | 0 | 0 | None | Reading only; do not copy text | P1 |
| 5 | Calibrate probe window | `jiffydos_detect.s:24` (413 us) | 633 us placeholder | Measure on VICE and hardware, reduce window if safe | 0 | 0 | A shorter window reduces the added delay for stock drives | Idea only | P2 |
| 6 | Wider raster guard (2 lines) | `jiffydos_wait_line.s` | 1 line guard | Only if measurements show failures near badlines | 0-6 bytes | 0 | Costs more wait time per byte | Idea only | P2 |
| 7 | Screen blank during LOAD | `CONFIG.md` `IEC_JIFFYDOS_BLANK` | Raster guard only | Optional build flag | 20-30 bytes | 0 | Visible change | Idea only | P3 |
| 8 | Ultimate 64 and MEGA65 hooks | `U64_TURBOCTL`, `m65_speed_*` | None | None | n/a | n/a | Hardware specific | n/a | P3 |
| 9 | Optimised LOAD loop (`CONFIG_IEC_JD_TEST`) | `iec_fast/jiffydos_load.s` | `JT_BL` | None | n/a | n/a | Unfinished upstream | n/a | P3 |
| 10 | DolphinDOS, ELoad and burst support | `iec_fast/dolphindos_*.s`, `STATUS.md` | n/a | Out of scope for fast IEC | n/a | n/a | n/a | n/a | P3 |

## 4. Replacing DolffyDOS routines

No candidate replaces a DolffyDOS routine. Candidates 1-3 add code around the
existing `JT_RX`/`JS_TX` paths. A replacement would need a cycle-count
justification. The default is to keep the DolffyDOS routine because it (a) preserves
more `$DD00` bits (GEOS safe), (b) uses a tighter raster guard, (c) implements SAVE,
and (d) needs no extra RAM state. The first implementation stays focused on fast IEC.

## 5. Open items

- Measure the probe window, raster guard and EOI timing on VICE and hardware (all
  timing here is unverified).
- Test whether TALK/LISTEN-only detection is enough with the Meatloaf peripheral
  (candidate 2).
- Candidate 3 scope: `JS_TX` (2980-3030) spins on DATA-in in `JS_WAIT` (2985) until
  the drive releases it, so a dead or stuck drive hangs SAVE. `JT_RX` has the same
  property on its CLK wait. Both need a bounded counter that keeps the timing-critical
  burst (after the sync edge) untouched.
- Project owner to confirm the "ideas only" licence policy for Open ROMs.
