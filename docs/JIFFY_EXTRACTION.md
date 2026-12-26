# JiffyDOS extraction analysis (KERNAL-009)

Analysis of the JiffyDOS-compatible fast IEC code in `wallneradam/dolffydos`, as input for porting it into
this ca65 KERNAL (KERNAL-010 onward). Nothing here changes the ROM: the stock build stays binary-identical to
901227-03 and no source outside this document and `tools/check-jiffy-manifest.sh` was touched.

Statements are one of: **read from source** (default), **derived** (opcode cycle counts or arithmetic done
for this document), or **upstream-stated** (a comment in the upstream source, not re-measured). Cycle counts
are 6510 cycles; PAL is 985,248 Hz.

The manifest in section 2 is machine-checked: `tools/check-jiffy-manifest.sh` rebuilds the pinned upstream
plain ROM with a label dump and fails if any JiffyDOS symbol is missing here or listed at another address.

## 1. Source, pin and licence

| Item | Value |
|---|---|
| Upstream | `https://github.com/wallneradam/dolffydos`, submodule `references/dolffydos`, pin `66fa51d` |
| Files analysed | `kernal/kernal.asm` (4,984 lines, ACME syntax), `kernal/jd_cal.inc` (39 lines) |
| Build analysed | plain: `acme -DULTIMATE_BUILD=0 -o rom/dolffy.rom kernal.asm`, 8,192 bytes, `JD_ENABLE=1` (`kernal.asm` line 37) |
| Out of scope | `CLOCK_ENABLE`, `HYPER_BUILD`, `QUICKRUN_BUILD` blocks (all off in the plain build) |
| Base ROM | DolphinDOS 2 disassembly (`donnchawp/DolphinDOS2`, Unlicense) relabelled to `$E000`; with `JD_ENABLE=0` the ROM is byte-identical to it |
| Upstream licence | MIT (Adam Wallner), already listed in `NOTICE` |
| Provenance of the protocol | upstream says the JiffyDOS part is a clean-room reimplementation from public protocol notes; the drive-side JiffyDOS ROM is proprietary and is not involved |

The addresses in this document are addresses in the **DolffyDOS plain ROM**. At the six splice sites DolphinDOS has the same addresses and neighbouring bytes as stock 901227-03; the stock bytes there were compared one by one (section 3).

## 2. Extraction manifest

Every symbol the plain build defines with a JiffyDOS prefix. "Size" is the extent to the next label or the
end of the block (derived). Code totals 512 bytes including the 32 table bytes (upstream's own map says
502 in `docs/free-rom-space-map.md`; the label extents here are authoritative for this document).

Disposition: **extract** = needed for the port; **replace** = needed but its Dolphin exit must be rewritten;
**option** = separable feature; **const** = calibration constant or scratch address, no code.

### 2.1 Routines

| Symbol | Address | Size | Disposition | Purpose | Depends on | Used by |
|---|---|---|---|---|---|---|
| `JD_LOOPCHK` | `$F9E2` | 78 | replace | Replaces the stock bit-loop tail (`dec count` / `bne isr01`); before the last command bit of TALK, UNTALK, LISTEN or UNLISTEN with ATN asserted it runs the detection probe | `$A5` bit counter, `$9B`, `$9E`, `$DD00`, `JD_WINDOW` | splice `$ED8E` |
| `JD_DOPROBE` | `$F9FF` | | extract | Saves X, clears `$9E` bit 7, starts the probe window | `JD_WINDOW` | `JD_LOOPCHK` |
| `JD_PW` | `$FA09` | | extract | Probe poll: loop until DATA-in reads low or the window runs out | `$DD00` bit 7 | `JD_DOPROBE` |
| `JD_HIT` | `$FA16` | | extract | A drive answered: sets `$9E` bit 7 | `$9E` | `JD_PW` |
| `JD_HR` | `$FA1E` | | extract | Waits for the drive to release DATA before the last bit is clocked | `JD_WINDOW`, `$DD00` | `JD_HIT` |
| `JD_PEXIT` | `$FA28` | | extract | Restores X, falls into `JD_CONT` | | `JD_PW`, `JD_HR` |
| `JD_CONT` | `$FA2A` | | replace | `jmp $ED66`: back to the stock bit loop (`isr01`) | stock `isr01` | `JD_LOOPCHK`, `JD_PEXIT` |
| `JD_TOACK` | `$FA2D` | | replace | `jmp $ED92`: into the stock post-byte ACK wait | stock `isour` tail | `JD_LOOPCHK` |
| `JD_CAP` | `$FA30` | 7 | replace | `lda $95 / sta $9B / jmp $EE8E`: remembers the byte being sent (command byte) and performs the stock CLK assert | `$95`, `$9B`, stock `clklo` | splice `$ED5F` |
| `JD_BANKSET` | `$FB2E` | 35 | extract | Receive setup, once per transfer: sets DDRA `$DD02=$3F`, captures VIC bank, computes `JV/JC/JEDGE/JPARK`, asserts DATA (park) | `$DD00`, `$DD02` | `JT_GATE`, `JR_ONE` |
| `JS_BANKSET` | `$FB51` | 16 | extract | Send setup, once per byte: computes `JSEDGE/JSPARK` from the VIC bank | `$DD00` | `JS_TX` |
| `JDISP` | `$FBA6` | 7 | replace | ACPTR fork: `$9E` bit 7 set goes to `JR_ONE`, else Dolphin `jmp $F841` | `$9E` | splice `$EE18` |
| `JR_ONE` | `$FBAD` | 30 | extract | Single-byte fast receive for ACPTR (load address bytes, VERIFY, any other jiffy talker read): setup, `JT_RX`, EOI to ST bit 6, restores X | `JD_BANKSET`, `JT_RX`, `JT_TERM`, `JRX`, `$90` | `JDISP` |
| `JR_MORE` | `$FBC6` | | extract | Not-EOI exit: restores X, `clc`, `rts` (IRQs stay masked) | `JRX` | `JR_ONE` |
| `JT_RX` | `$FBCB` | 80 | extract | The cycle-critical receive core: one byte per sync edge, 4 reads, terminal sample, ACK. Returns A = byte, `JT_TERM` = terminal flags | `JEDGE`, `JPARK`, `JC`, `$DD00`, `$D011`, `$D012`, `JT_*` tunables | `JT_GATE`, `JR_ONE` |
| `JT_WC` | `$FBCB` | | extract | Alias of the `JT_RX` entry; spin until CLK-in high (plus confirm read) | `$DD00` | `JT_RX` |
| `JT_RG` | `$FBD6` | | extract | Raster guard loop (see 6.3) | `$D011`, `$D012` | `JT_RX` |
| `JT_GATE` | `$F005` | 45 | replace | Fast LOAD body loop: for a jiffy, non-VERIFY LOAD it receives every byte with `JT_RX` and stores through `($AE),Y`; otherwise the Dolphin/stock body | `$9E`, `$93`, `$AE/$AF`, `$90`, `JD_BANKSET`, `JT_RX`, `JT_TERM`, `$F4F3`, `$F528` | splice `$EECA` |
| `JT_BL` | `$F013` | | extract | Per-byte loop head | | `JT_GATE` |
| `JT_NC` | `$F01E` | | extract | Store-pointer carry done; decide EOI/continue with `bit JT_TERM` | `JT_TERM` | `JT_GATE` |
| `JT_GSTK` | `$F02F` | | replace | `jmp $F4F3`: stock LOAD body | stock `ld40` | `JT_GATE` |
| `JS_PREP` | `$F032` | 50 | extract | Precomputes the four send slot values from `$95` into `JS_S1..JS_S4` so no shifts happen in the timed window | `$95`, `JS_T3`, `JS_T4`, `JSEDGE` | `JS_TX` |
| `DIRCHK` | `$F064` | 17 | option | `LOAD"$"` always relocates to BASIC start; every other load honours SA | `$BB`, X | splice `$F4E5` |
| `DC_RELOC` | `$F06F` | | option | `jmp $F4E8` (stock relocate: load `$C3/$C4` into `$AE/$AF`) | stock `ld25`..`ld30` | `DIRCHK` |
| `DC_FILE` | `$F072` | | option | `jmp $F4F0` (stock `ld30`) | stock `ld30` | `DIRCHK` |
| `JS_TX` | `$F42B` | 92 | extract | The cycle-critical send core: one byte per sync edge in four 2-bit slots, optional EOI marker, re-park | `JS_BANKSET`, `JS_PREP`, `JSPARK`, `JSEDGE`, `JS_S1..S4`, `$A3`, `$D011`, `$D012`, `JS_*` pads | `JS_GATE` |
| `JS_WAIT` | `$F437` | | extract | Flow control: spin while DATA-in is low (drive busy) | `$DD00` | `JS_TX` |
| `JS_RG` | `$F43F` | | extract | Raster guard loop | `$D011`, `$D012` | `JS_TX` |
| `JS_RP` | `$F480` | | extract | Re-park: CLK asserted, DATA released | `JSPARK` | `JS_TX` |
| `JS_GATE` | `$FAC0` | 23 | replace | Byte-send fork: jiffy-armed, ATN released: fast send preserving Y; else Dolphin send engine | `$9E`, `$DD00`, `JS_TX` | splice `$ED41` |
| `JS_STOCK` | `$FAD4` | | replace | `jmp $F96F`: Dolphin send engine with parallel probe | Dolphin only | `JS_GATE` |
| `JS_T3` | `$FAD7` | 16 | extract | Table indexed by the low nibble of the byte: slot 3 bits | | `JS_PREP` |
| `JS_T4` | `$FAE7` | 16 | extract | Table indexed by the low nibble: slot 4 bits | | `JS_PREP` |

### 2.2 Scratch RAM (page 3, `$0334-$033E`)

| Symbol | Address | Role |
|---|---|---|
| `JT_TERM` | `$0334` | Processor flags after read 3 (`php/pla`): V = CLK-in, N = DATA-in. Terminal/EOI decision |
| `JS_S2` | `$0335` | Precomputed slot 2 value |
| `JV` | `$0336` | VIC bank bits (`$DD00` & 3) |
| `JC` | `$0337` | `$03 ^ JV`: correction XORed into the received byte |
| `JPARK` | `$0338` | `$E4 \| JV`: receive park/ACK value (DATA asserted) |
| `JEDGE` | `$0339` | `$C4 \| JV`: receive sync edge (DATA released) |
| `JRX` | `$033A` | Saves the caller's X in `JR_ONE` (aliases `JSEDGE`) |
| `JSEDGE` | `$033A` | `$04 \| JV`: send sync edge and EOI base (both lines released) |
| `JSPARK` | `$033B` | `$14 \| JV`: send park (CLK asserted) |
| `JS_S1` | `$033C` | Precomputed slot 1 value |
| `JS_S3` | `$033D` | Precomputed slot 3 value |
| `JS_S4` | `$033E` | Precomputed slot 4 value |

### 2.3 Constants and tunables (no code)

| Symbol | Address | Meaning |
|---|---|---|
| `JD_ENABLE` | `$0001` | Build switch: 0 gives the pristine DolphinDOS ROM, 1 adds everything above |
| `JD_WINDOW` | `$0030` | Detection window: 48 poll iterations, 13 cycles each, about 633 microseconds (derived; source calls it a placeholder to calibrate) |
| `JT_USESTAB` | `$0001` | Receive: use the false-high confirm read |
| `JT_STAB` | `$0001` | Receive: number of confirm reads (1 = one `bit $DD00`) |
| `JT_R0` | `$0005` | NOP pad edge to read 0 |
| `JT_R1` | `$0001` | NOP pad read 0 to read 1 |
| `JT_R2` | `$0000` | NOP pad read 1 to read 2 |
| `JT_R3` | `$0001` | NOP pad read 2 to read 3 |
| `JT_TG` | `$0000` | NOP pad before the ACK write |
| `JT_BLANK` | `$0000` | Debug: 1 blanks the screen instead of using the raster guard |
| `JS_P2` | `$0002` | NOPs between slot 1 and slot 2 |
| `JS_P3` | `$0002` | NOPs between slot 2 and slot 3 |
| `JS_P4` | `$0002` | NOPs between slot 3 and slot 4 |
| `JS_PE` | `$0005` | NOPs after the EOI marker |

### 2.4 Shared dependencies (not JiffyDOS symbols)

| Item | Role |
|---|---|
| ZP `$90` | STATUS (ST). EOI sets bit 6 |
| ZP `$93` | VERCK; non-zero (VERIFY) makes `JT_GATE` take the stock body |
| ZP `$95` | BSOUR: byte being sent, source of `JS_PREP` |
| ZP `$9B` | PRTY (tape parity); used by `JD_CAP` to remember the command byte |
| ZP `$9E` | T1 (tape pass-1 temp); bit 7 is the jiffy-armed flag |
| ZP `$A3` | R2D2: EOI flag for the byte being sent (bit 7); read by `JS_TX` |
| ZP `$A5` | COUNT: bit counter 8..0 in the stock send loop |
| ZP `$AE/$AF` | EAL/EAH: load store pointer |
| ZP `$BB/$BC` | FNADR: filename pointer, read by `DIRCHK` |
| ZP `$C3/$C4` | MEMUSS: user load address, read by the relocate path |
| CIA2 `$DD00` | Serial port: bits 3 ATN out, 4 CLK out, 5 DATA out, 6 CLK in, 7 DATA in, 0-1 VIC bank |
| CIA2 `$DD02` | DDRA, set to `$3F` by `JD_BANKSET` |
| VIC `$D011/$D012` | Raster guard reads |

No JiffyDOS code touches `$DD01/$DD03` (user port, DolphinDOS parallel cable), `$DC0C/$DC07`, or any ROM
data table other than `JS_T3/JS_T4`.

## 3. Splice sites and DolphinDOS dependencies

### 3.1 Splice sites

All six are inside `!if JD_ENABLE`. The "stock" column is what 901227-03 (this repository's `kernal.bin`)
holds there, read from `kernal.bin`; the "Dolphin" column is what the original DolphinDOS ROM had.

| Site | DolffyDOS now | Dolphin original | Stock 901227-03 | Port action |
|---|---|---|---|---|
| `$ED41` (`isour`, after `sei` at `$ED40`) | `jmp JS_GATE` | `jmp $F96F` | `jsr datahi` (`20 97 EE`) | New fork must run `jsr datahi` and continue at `$ED44` when not fast |
| `$ED5F` (send loop, CLK assert) | `jsr JD_CAP` | `jsr $EE8E` | `jsr clklo` (`20 8E EE`) | Same shape; `JD_CAP` ends in `jmp clklo` ($EE8E) |
| `$ED8E` (end of bit loop) | `jmp JD_LOOPCHK` + `nop` | `dec $A5 / bne $ED66` | `dec count / bne isr01` (`C6 A5 D0 D4`) | Identical 4 bytes: direct replacement; `JD_CONT` = `isr01` ($ED66), `JD_TOACK` = `$ED92` (stock `lda #$04 / sta d1t2h`, post-byte ACK wait) |
| `$EE18` (`acptr`, after `sei / lda #0 / sta count`) | `jmp JDISP` | `jmp $F841` | `jsr clkhi` (`20 85 EE`) | Fallback must do `jsr clkhi` and continue at `$EE1B` (`acp00a`, stock `jsr debpia`) |
| `$EECA` (LOAD body entry) | `jmp JT_GATE` | `jmp $F4F3` | not present (`$EEBB-$F0BC` is RS232 code) | No such entry in stock: hook through `iload` (`$0330`) or a config guard in `load.s` at `ld40` |
| `$F4E5` (LOAD relocate decision) | `jmp DIRCHK` | `txa / bne $F4F0` | `txa / bne ld30` (`8A D0 08`) | Only if the `LOAD"$"` relocate option is wanted; same 3-byte slot |

### 3.2 Hardcoded ROM addresses in JiffyDOS code

Every absolute ROM address used as an operand in the routines of section 2. Classification:

| Address | Where | What it is | Class |
|---|---|---|---|
| `$F841` | `JDISP` | Dolphin ACPTR parallel/serial fork (also does the CLK release) | **Dolphin only**: replace by `jsr clkhi / jmp acp00a` |
| `$F96F` | `JS_STOCK` | Dolphin byte-send engine with parallel-cable probe | **Dolphin only**: replace by `jsr datahi / jmp $ED44` |
| `$F4F3` | `JT_GSTK` | Start of LOAD body: `lda #$FD / and status` | identical bytes in stock = `ld40` |
| `$F528` | `JT_GATE` | LOAD done path: `jsr untlk / jsr clsei` | identical bytes in stock (`ld64+4`) |
| `$F4E8` | `DC_RELOC` | `lda $C3 / sta $AE ...` relocate | identical bytes in stock (`ld25` tail) |
| `$F4F0` | `DC_FILE` | `jsr loding` | identical in stock = `ld30` |
| `$EE8E` | `JD_CAP` | CLK assert | stock `clklo` |
| `$ED66` | `JD_CONT` | Bit loop head | stock `isr01` |
| `$ED92` | `JD_TOACK` | Post-byte ACK | stock `isour` tail |

Result: two Dolphin-only dependencies (`$F841`, `$F96F`), both replaced by stock routines; every other fixed
address maps to a stock label. There are no unidentified Dolphin dependencies. Stock numbers come from
`rom.txt` and `kernal.bin`. In the port none of these should stay absolute: use labels (`ld40`, `isr01`,
`clklo`, ...).

## 4. Zero page, RAM and hardware use

Ownership and lifetime of every location: [MEMORY_MAP.md](MEMORY_MAP.md).

| Resource | Use by JiffyDOS code | Stock use in this ROM | Conflict? |
|---|---|---|---|
| `$9E` | Jiffy-armed flag, bit 7 | `t1`: tape error pass 1 and the byte passed to `casout`/RS232 output | Only when IEC and tape or RS232 interleave. The flag is re-evaluated at each TALK, LISTEN, UNTALK and UNLISTEN, so stale bits are harmless for IEC. A port must not read it elsewhere |
| `$9B` | Last command byte | `prty`: tape parity | Tape only |
| `$A3`, `$A5`, `$95`, `$93`, `$90`, `$AE/$AF`, `$BB`, `$C3/$C4` | Read or written exactly as stock does | stock serial and LOAD | No |
| `$0334-$033B` | Receive/send state | free (stock leaves `$0334-$033B` unused) | No |
| `$033C-$033E` | `JS_S1`, `JS_S3`, `JS_S4` | tape buffer (`$033C-$03FB`) | Tape only; cassette I/O would overwrite them but nothing runs during a serial transfer |
| `$DD00` | Written 5 to 8 times per byte, always with bits 0-1 kept | stock `d2pra` | Bank preservation is deliberate (upstream notes BASIC bank 0 hid the bug, GEOS does not) |
| `$DD02` | Set to `$3F` | already `$3F` after stock init | No |
| `$D011/$D012` | Read only (raster guard) | | No |
| Stack | `JD_DOPROBE` pushes X; `JT_RX` pushes A once | | A few bytes |
| Interrupts | `sei` kept from entry of `isour`/`acptr`; `cli` only on EOI (receive) or by the next stock command byte (send) | | See 8.3 |

## 5. Timing-critical branches and sequences

### 5.1 Receive (`JT_RX`)

Cycle offsets are from the sync-edge write to `$DD00`; the read happens in the last cycle of each `eor $DD00`.

| Step | Instruction | Read at (derived) | Upstream-stated |
|---|---|---|---|
| sync edge | `lda JEDGE / sta $DD00` | 0 | |
| read 0 | `lda #$07`, `JT_R0` NOPs (5), `eor $DD00` | +16 | +4 |
| read 1 | `lsr lsr`, `JT_R1` NOP (1), `eor $DD00` | read 0 + 10 | +14 |
| read 2 | `lsr lsr`, `eor #$07`, `JT_R2` (0), `eor $DD00` | read 1 + 10 | +25 |
| read 3 | `lsr lsr`, `eor #$07`, `JT_R3` (1), `eor $DD00` | read 2 + 12 | +36 |
| terminal | `pha`, `JT_TG` (0), `lda JPARK`, `bit $DD00` | read 3 + 11 | |
| ACK | `sta $DD00` | terminal + 4 | |

The absolute offset of read 0 does not match between the two columns (derived +16, comment +4); the reason is not stated upstream and the reference point of the comment is unknown. Only the spacing is comparable: derived 10, 10, 12 cycles against upstream-stated 10, 11, 11. They differ by one cycle at reads 2 and 3, so the pads need a re-measure before the port freezes them.

Instruction-level constraints in `JT_RX` (all derived):

- `lda JEDGE`, `lda JPARK` are absolute loads (4 cycles) not immediates, because the VIC bank bits are in the value.
- Reads 0-3 are `eor abs`: the accumulator accumulates the byte, so no read may be delayed by an interrupt.
- `JT_TERM` is the flags after `bit $DD00` taken between read 3 and the ACK; `php/pla` move it to RAM.
- The final `eor JC` is not timing-critical but cancels the constant bank term injected by the seed `$07` and `eor #$07` steps.

### 5.2 Send (`JS_TX`)

| Step | Write at (derived) | Upstream-stated |
|---|---|---|
| sync edge `sta $DD00` (release CLK) | 0 | 0 |
| slot 1 (`JS_S1`) | +11 | +11 |
| slot 2 (`JS_S2`) | +23 | +24 |
| slot 3 (`JS_S3`) | +35 | +35 |
| slot 4 (`JS_S4`) | +47 | +48 |
| EOI marker (only if `$A3` bit 7) | +60 | +60 |
| re-park | after the marker, `JS_PE` NOPs later | |

Slot bit map: slot 1 CLK = bit 4, DATA = bit 5; slot 2 CLK = bit 6, DATA = bit 7; slot 3 CLK = bit 3, DATA = bit 1; slot 4 CLK = bit 2, DATA = bit 0 (bits are `$DD00` bit numbers; each write is `(value & $30) | JSEDGE`). `JS_PREP` (about 77 cycles with its `jsr`) and `JS_BANKSET` (about 30) run before the park, so about 107 cycles of setup are paid for every byte sent.

### 5.3 Raster guard

Both cores spin until `(raster low byte - $D011) & 7 != 7` (`sec / lda $D012 / sbc $D011 / and #7 / cmp #7 / bcs`) so the timed window does not start on the line before a badline. It does not guard against sprite DMA or against a raster IRQ firing: IRQs are masked by `sei`, but enabled sprites steal cycles and break the pads. `JT_BLANK=1` is a debug substitute that blanks the screen.

### 5.4 Detection

`JD_LOOPCHK` adds about 13 cycles per command-byte bit-loop pass in the common not-last-bit case (`dec`, `beq`, `lda`, `cmp`, `bne`, `jmp`) and runs the probe only when `$A5` is 1. `JD_WINDOW=$30` is 48 passes of a 13-cycle loop: 624 cycles, 633 microseconds at PAL. The probe is placed after the seventh bit edge: DATA out is released and CLK out is held, which is the state in which a JiffyDOS drive pulls DATA low (upstream-stated; stock drives stay passive until after bit 8).

### 5.5 Interrupt windows

`sei` at `isour`/`acptr` entry (stock) stays on through the whole fast transfer. LOAD keeps IRQs off for the entire file (no jiffy clock, no STOP key polling, `STKEY` never updates); the only `cli` is on EOI. This is why `JT_GATE` is a separate tight loop and not the stock `ld40` loop calling ACPTR per byte.

## 6. Protocol and state transitions

### 6.1 Detection and the `$9E` flag

| Event | `$9E` bit 7 |
|---|---|
| Reset / power-up | not initialised by any JiffyDOS code (set only by the probe) |
| Last bit of a command byte with `(cmd & $60) == $40` (TALK `$40-$5E`, UNTALK `$5F`) or `== $20` (LISTEN `$20-$3E`, UNLISTEN `$3F`) and ATN asserted | cleared, then set if DATA-in goes low within `JD_WINDOW` |
| Secondary addresses `$60-$7F`, OPEN/CLOSE `$E0-$FF` | unchanged (no probe) |
| Probe timeout | stays clear (stock drive) |

Because UNTALK and UNLISTEN also match the mask, the flag is re-evaluated on them too; what the drive does with DATA then is not examined in the upstream source (open item 10.5).

Consumers: `JDISP` (every ACPTR), `JT_GATE` (LOAD body), `JS_GATE` (every CIOUT byte sent with ATN released).

### 6.2 LOAD sequence (jiffy drive)

1. `talk` (the probe sets the flag), then `tksa` with the stock slow send (secondary address bytes are never probed or sent fast).
2. Two ACPTR calls for the load address: `JDISP` sees the flag, `JR_ONE` runs `JD_BANKSET`, `JT_RX` and returns the byte; X is saved in `JRX` and restored because stock `nload` keeps the secondary-address flag in X until the relocate decision at `$F4E5`.
3. Body: `JT_GATE` (not VERIFY): `sei`, `JD_BANKSET` once, then per byte `JT_RX`, store, `inc $AE/$AF`, test `JT_TERM`.
4. EOI: set ST bit 6, `cli`, jump to the stock tail (`untlk`, `clsei`).

### 6.3 SAVE and command-channel sequence

1. `listen` (probe), `second`, then bytes through `ciout` and `isour`.
2. `JS_GATE` at `isour` entry: flag set and ATN released: `JS_TX` for that byte, Y preserved, returns carry clear. ATN asserted: stock send engine (command bytes are never fast).
3. The EOI byte is sent by `unlsn` through `list1` with `$A3` bit 7 set (stock `sec / ror r2d2`), which `JS_TX` honours.

Everything sent to a jiffy-armed LISTEN device with ATN released uses the fast path: file names after OPEN, command channel strings and SAVE data alike.

## 7. EOI handling

| Direction | Mechanism | ST |
|---|---|---|
| Receive | After read 3 the flags captured in `JT_TERM` give V = CLK-in, N = DATA-in. V set and N clear (CLK high, DATA low) means this was the last byte; any other combination means more | `$90 \|= $40` only. Timeout bits (ST bits 0 and 1) are never set on the fast path |
| Send | `$A3` bit 7 set: an extra `sta $DD00` of `JSEDGE` (both lines released) about 13 cycles after slot 4, `JS_PE` NOPs, then re-park | n/a |

On EOI in `JR_ONE` the byte in A survives (`pha`/`pla` around the ST update), IRQs come back (`cli`). `JT_GATE` jumps to the stock finish and restores IRQs there.

## 8. Fast byte I/O versus optimized LOAD versus SAVE

| Mode | Where | Per-byte overhead | Used for |
|---|---|---|---|
| Fast byte receive | `JDISP` to `JR_ONE` to `JT_RX` | `jsr JD_BANKSET` (35 bytes, redone every byte), X save/restore, ST handling | load address bytes, VERIFY, any ACPTR from a jiffy talker; this is the generic ACPTR replacement |
| Optimized LOAD loop | `JT_GATE` | `JD_BANKSET` once; per byte `jsr JT_RX`, `sta (zp),y`, 16-bit increment, `bit JT_TERM` | LOAD (not VERIFY) data body |
| Fast byte send | `JS_GATE` to `JS_TX` | `JS_BANKSET` + `JS_PREP` per byte (about 107 cycles) | every CIOUT with ATN released, including SAVE |
| Optimized SAVE loop | none | | |
| Block / burst LOAD mode | none | | |

Conclusions:

- **Block LOAD mode: not implemented.** There is no length-prefixed or multi-byte transfer. The drive side is driven one sync edge per byte in both fast modes; `JT_RX` is the only receive primitive.
- **Separate optimized SAVE loop: not needed for correctness, and upstream has none.** SAVE works through the generic fast send. A dedicated loop (one `JS_BANKSET`, slot tables computed as the previous byte is sent) would remove the roughly 107 setup cycles per byte but is a performance option, not a protocol requirement. Recommendation: do not build it in the first port (KERNAL-010..); revisit after measuring.
- **Generic byte I/O versus optimized LOAD are cleanly separable**: `JR_ONE` + `JT_RX` + `JD_BANKSET` + `JS_*` give the byte-level protocol; `JT_GATE` is an add-on that needs `JT_RX`, `JD_BANKSET`, the `$9E` flag and a hook in the LOAD body.

## 9. Mapping to this ROM (proposed hooks, not implemented)

| Upstream splice | Stock label here | Proposed hook |
|---|---|---|
| `$ED41` `JS_GATE` | `isour` ($ED40/$ED41) | config guard in `serial4.0.s` after `sei`: `jsr jgate_send` or inline; non-fast path keeps `jsr datahi` |
| `$ED5F` `JD_CAP` | `isr01` loop prologue `jsr clklo` at `$ED5F` | guarded `jsr jd_cap` replacing `jsr clklo` |
| `$ED8E` `JD_LOOPCHK` | `dec count / bne isr01` at `$ED8E` | guarded `jmp jd_loopchk` + `nop` |
| `$EE18` `JDISP` | `acptr` ($EE13), `jsr clkhi` at `$EE18` | guarded `jsr jdisp`; fallback `jsr clkhi` and continue at `acp00a` |
| `$EECA` `JT_GATE` | none (`nload`, `ld40` at `$F4F3`) | via `iload` ($0330) handler or a guard in `load.s` before `ld40` |
| `$F4E5` `DIRCHK` | `nload` relocate `txa / bne ld30` | optional, separate flag |

Any hook outside `kernal/jiffy/` or `kernal/extensions/` must sit behind a config guard so the STOCK build stays binary-identical (AGENTS.md rule 3 and 4). `docs/KERNAL_INTEGRATION.md` lists the same hook candidates from the stock side.

## 10. Hazards and open items for the port

1. **Syntax:** ACME (`!if`, `!fill`, `!source`, `*`) to ca65; the `!fill n,$EA` pads become `.res`/`nop` macros and must stay cycle-exact.
2. **Timing:** all pads are calibrated for the Dolphin/NTSC-like timing in `jd_cal.inc`; the `JT_STAB` comment is NTSC-specific. PAL and NTSC need separate verification. Receive spacing mismatch in 5.1 must be re-measured.
3. **No timeouts anywhere on the fast paths:** `JT_WC`, `JS_WAIT`, `JD_HR` (bounded) and the raster guards. A missing file or a drive that disappears after detection hangs the machine at `JT_WC` with IRQs masked; stock `acptr` gives ST timeout instead. A port needs a timeout design (note that the stock `ld90` file-not-found test relies on ST bit 1 after the first ACPTR).
4. **Flag scope:** `$9E` bit 7 describes the last TALK/LISTEN target only. Mixed-device sequences (talk to a jiffy drive, then ACPTR from another device without a new TALK) are not possible in the stock flow, but a port should clear the flag in `untlk`/`unlsn` rather than rely on re-probing.
5. **UNTALK/UNLISTEN probe:** the mask matches `$5F` and `$3F`; behaviour of a jiffy drive to the probe condition on those bytes is not documented in the source. Verify against the drive-side behaviour before copying the probe rule.
6. **VERIFY with a jiffy drive:** `JT_GATE` takes the stock loop, which calls ACPTR per byte; each goes through `JR_ONE` with IRQs masked, so STOP and the jiffy clock freeze for the duration.
7. **`JD_BANKSET` per byte in `JR_ONE`** and **`JS_BANKSET`/`JS_PREP` per byte in `JS_TX`:** cheap to hoist, separate from the protocol.
8. **`DIRCHK` changes stock behaviour for all devices** (`LOAD"$",8,1` always relocates); keep it a separate option or leave it out of the first port.
9. **Space:** upstream uses holes freed by removing the machine-language monitor, F-key and hardcopy code (6 blocks). This ROM has no such holes (`docs/KERNAL_INTEGRATION.md` §7); placement is a KERNAL-010+ decision. The 512 bytes here are the budget.
10. **Scratch RAM:** `$033C-$033E` is the cassette buffer; `$0334-$033B` is free. Keep `JRX/JSEDGE` aliasing only if no receive/send overlap is possible (it is not, in stock flow).
11. **Sprites and badlines:** only badlines are avoided; enabled sprites will break the cadence.
12. **Licence:** reuse of the MIT upstream is covered by `NOTICE`. Do not copy from the GPL references (open-roms, meatloaf, sd2iec, IECDevice) without review.

## 11. Verification log

Reproduce with `tools/check-jiffy-manifest.sh` (needs `acme`, git, network once for the submodule).

| Check | Result |
|---|---|
| `git -C references/dolffydos rev-parse --short HEAD` | `66fa51d` |
| Plain ROM size | 8,192 bytes |
| Stock bytes at the six splice sites (section 3.1) compared with `kernal.bin` | every splice site matched the stock bytes shown |
| `tools/check-jiffy-manifest.sh` | exits 0: `jiffy manifest OK: 59 symbols match 66fa51d plain build` |
| Mutated copy of this file (one address changed) | exit 1, `MISSING/MISMATCH: JS_TX expected at $F42B` |
| `make` and `sha256sum -c baseline/stock.sha256` | `basic.bin: OK`, `kernal.bin: OK` |
| `make jiffy-config jiffy-port` after KERNAL-020 | 8,192 bytes; port equals upstream except the allowed `JDISP` jmp, `JR_ONE` `jsr JR_WAIT` operands (`tools/jiffy-diffs.txt`) |
| `python3 test/test_jiffy_recv.py` (host model) | 256 values x 4 VIC banks, EOI, timeout, flag release pass |
| `make recv-test` | stock 1541 PASS; JiffyDOS drive case SKIPPED without `JIFFY_DRIVE_ROM` |

KERNAL-020 added two things not in upstream: `JR_WAIT` (bounded first-edge wait, about 0.7 s, ending in stock `csberr` with
STATUS bit 1) and `JD_RELEASE` (clears JFLAG bit 7 at UNLSN/UNTLK before `scatn`). The §5.1 read-offset discrepancy is still
open; it needs a real drive.
