# JiffyDOS protocol specification (C64 host side)

Issue KERNAL-012. This is the normative protocol reference for the JiffyDOS-compatible fast serial
support that this project adds to the 901227-03 KERNAL. It describes what the **C64 (controller)**
does and what it expects from the **drive (device)**. It is documentation only: no ROM, source or
baseline file changes with this document.

Related documents: `JIFFY_EXTRACTION.md` (KERNAL-009, DolffyDOS routine inventory),
`OPENROMS_ANALYSIS.md` (KERNAL-010), `MEATLOAF_PROTOCOL.md` (KERNAL-011, device side),
`KERNAL_INTEGRATION.md` (stock bus routines), `MEMORY_MAP.md`.

## 0. How to read this document

### 0.1 Source tags

Every normative statement carries a tag. A statement without a tag is a definition.

| Tag | Meaning |
|---|---|
| `[SRC]` | Read directly from executable source (an instruction sequence, a constant, a table). The source and line is named. |
| `[DER]` | Derived by this document from `[SRC]` (for example by counting cycles). The derivation is shown or reproducible. |
| `[UP]` | Stated by an upstream document or comment, not checked against code or hardware here. |
| `[MEAS]` | Measured on an emulator or real hardware. **No statement in this revision carries this tag**: no measurement was made for KERNAL-012. Where upstream says "measured" the statement is tagged `[UP]`. |
| `[ASM]` | Assumption made by this document to give an unambiguous rule. It is listed in section 11 with a verification task. |

### 0.2 Sources and pins

| Short name | Source | Pin | Licence | Use here |
|---|---|---|---|---|
| **DD** | `references/dolffydos/kernal/kernal.asm`, `jd_cal.inc` | `66fa51d` | MIT | Primary executable source. Line numbers below are for this pin. |
| **CBM** | `references/cbmbus_doc/7 JiffyDOS.md` (also `4 Standard Serial.md`) | `cb021f3` | see `NOTICE` | Bus-level protocol write-up, step labels S/R/E/B. |
| **OR** | `references/open-roms/doc/Protocol-JiffyDOS.md`, `src/kernal/iec_fast/` | `ad178db` | GPL/LGPL (see 11.2) | Independent description. **Facts only; no text or code copied.** |
| **ML** | Meatloaf `protocol/jiffydos.cpp` (via `MEATLOAF_PROTOCOL.md`) | `1afd1c3` | GPL-3.0 | Device-side timing. Facts only. |
| **STK** | `kernal/serial4.0.s` and `KERNAL_INTEGRATION.md` | this repo | public domain / CBM | Standard serial baseline. |

No formal JiffyDOS specification was ever released `[UP, CBM]`. All sources other than the original
JiffyDOS ROM and drive firmware are reconstructions. DD is the only source here that contains
executable host code, so on conflict **DD wins for host behaviour** and the conflict is recorded in
section 11.

### 0.3 Units

One C64 CPU cycle is 1.0152 us on PAL (985,248 Hz) and 0.9777 us on NTSC (1,022,727 Hz) `[DER]`.
Host-side offsets in this document are given in **cycles**, counted from the instruction
cycle that writes `$DD00`. A write takes effect on the last cycle of the `STA` (cycle 4 of 4 for
absolute addressing), and a read samples on the last cycle of the `LDA`/`EOR`/`BIT`. Where a
microsecond value is given it is cycles x 1 us, rounded, and is exact to about 2.3 percent
`[DER]`. Whether the real drive tolerates the PAL/NTSC difference is not established (VT-09).

## 1. Terminology and polarity

The sources mix three conventions. This document uses only the following, and always says which.

| Term | Meaning |
|---|---|
| **released** | The line is not driven by this node. The bus pull-up makes the line high (about +5 V). |
| **asserted** (= **pulled**) | The node drives the line to ground (low, about 0 V). |
| **bus level** | The physical voltage: `H` (released, high) or `L` (asserted, low). |
| **register-out value** | The bit written to `$DD00` bits 3-5. Output is inverted by the bus drivers: **1 = asserted (L)**, **0 = released (H)** `[SRC: DD JD_BANKSET, JEDGE/JPARK values; STK clklo/clkhi]`. |
| **register-in value** | The bit read from `$DD00` bits 6-7. Input is **not** inverted: **1 = bus level H (released)**, **0 = bus level L** `[SRC: DD JT_RX decode, JT_GATE; STK debpia]`. |
| **ATN, CLK, DATA** | The three IEC lines. ATN is always driven by the controller only. |

`$DD00` (CIA 2 port A) bit map as used by JiffyDOS `[SRC: jd_cal.inc comments, JD_BANKSET]`:

| Bit | Name | Direction | Value meaning |
|---|---|---|---|
| 0-1 | VIC bank select | out | Not part of the bus. **Must be preserved** by every write (all DD values are pre-merged with `JV`). |
| 2 | RS232 TXD | out | Left at 1. |
| 3 | ATN out | out | 1 = ATN asserted. |
| 4 | CLK out | out | 1 = CLK asserted (L). |
| 5 | DATA out | out | 1 = DATA asserted (L). |
| 6 | CLK in | in | 1 = bus H. |
| 7 | DATA in | in | 1 = bus H. |

`$DD02` (DDRA) is set to `$3F` (bits 0-5 outputs, 6-7 inputs) before a fast transfer `[SRC: DD JD_BANKSET L4158]`.

Because the direction of each line is inverted between output and input, the same electrical event
has two different register values. To avoid mistakes this document gives **bus levels** (`H`/`L`) as the
primary notation for protocol events and gives register values in the tables of sections 5 and 6.

Which bit value corresponds to which bus level in the fast byte is defined in 5.4 and 6.3. CBM
describes bits as "inverted" for device-to-host and "not inverted" for host-to-device; that is a
statement in its own notation (see 11.1, D-1) and the equivalent in this document's notation is
given in 5.4 and 6.3.

## 2. Standard serial baseline

JiffyDOS leaves the standard attention sequence unchanged except for one added delay (section 3).
Standard behaviour `[SRC: STK, KERNAL_INTEGRATION.md]`:

1. `listn` (`$ED0C`) / `talk` (`$ED09`) store the device address ORed with `$20` / `$40` in `bsour`, flush any buffered byte
   (with EOI if `c3p0` bit 7), then assert ATN (`isoura` `$ED36`: `clklo`, `datahi`, 1 ms delay `w1ms`).
2. `isour` (`$ED40`) sends the byte LSB first. Per bit: CLK asserted, bit on DATA, CLK released, hold, CLK asserted.
   The bit counter is `$A5` (8 down to 0). After the last bit it waits up to about 1 ms for DATA asserted (device acknowledge); expiry sets ST `$03`.
3. A secondary address follows (`secnd` `$EDB9`, or `tksa` `$EDC7` for talk). `tksa` runs `tkatn` (`$EDCC`): release ATN, controller releases CLK and the
   talker takes the bus (turnaround).
4. `acptr` (`$EE13`) receives bytes; `ciout` (`$EDDD`) sends bytes (one-byte buffer; the last byte is flushed with EOI by `unlsn`).
5. `untlk` (`$EDEF`) / `unlsn` (`$EDFE`) send `$5F` / `$3F` under ATN, then `dlabye` (`$EE03`) releases everything.

Standard EOI is signalled by the talker holding CLK released for more than about 200 us after the listener
released DATA; the listener acknowledges by asserting DATA for at least 60 us, then releasing it
`[SRC: STK acptr; CBM 4 Standard Serial]`.

ST bits `[SRC: KERNAL_INTEGRATION.md]`: `$01` write timeout, `$02` read timeout, `$10` verify error, `$40` EOI, `$80` device not present.

Scratch bytes used by the stock routines that JiffyDOS depends on: `$A3` r2d2 (bit 7 = EOI pending on send), `$A4` bsour1, `$A5` count,
`$94` c3p0, `$95` bsour (byte to send), `$9B` (free in stock; DD uses it to hold the command byte), `$9E` (free in stock; DD uses bit 7 as the
"JiffyDOS drive" flag).

## 3. Capability detection

### 3.1 Principle

A JiffyDOS drive announces itself during the TALK/LISTEN command byte under ATN. The controller stretches the
time between the 7th and 8th bit of that byte; a JiffyDOS drive uses the extra time to assert DATA. A stock drive
ignores the extra delay `[UP: CBM 55-85; OR]`. Detection is repeated for every TALK/LISTEN; the result is valid
only for that session until the next TALK/LISTEN (`[SRC: DD JD_DOPROBE clears the flag first]`).

### 3.2 Host sequence (DD)

The hook points are `JD_CAP` (spliced at `$ED5F`, start of each bit's CLK assertion in `isour`; stores `$95` to `$9B`) and
`JD_LOOPCHK` (spliced at `$ED8E`, replaces the bit counter `dec $A5` / loop test) `[SRC: DD L3893-L3962, JIFFY_EXTRACTION splice table]`.

1. Every bit loop iteration `JD_LOOPCHK` decrements `$A5`. `$A5` = 0 jumps to the standard post-byte acknowledge.
2. If `$A5` = 1 (about to clock the **last**, 8th, bit), and `$DD00` bit 3 is 1 (ATN asserted, so this is a command byte, not data), and
   `$9B & $60` is `$40` (TALK/UNTALK) or `$20` (LISTEN/UNLISTEN), the probe runs. Secondary addresses (`$60-$7F`, `$E0-$FF`) are not probed `[SRC]`.
3. At probe entry the bus state is: CLK asserted by the host, DATA released by the host (the 7th bit edge left it so) `[SRC: DD comment L3881-L3890]`.
4. `X` is saved on the stack (it carries the LOAD relocate flag, see 7.2). `$9E` bit 7 is cleared (fresh evaluation).
5. **Probe loop `JD_PW`**: poll `$DD00` bit 7 (DATA in) up to `JD_WINDOW` = `$30` = 48 iterations. Each iteration is `lda abs` (4) + `and #` (2) +
   `beq` (2, not taken) + `dex` (2) + `bne` (3, taken) = **13 cycles**; the window is 48 x 13 - 1 = **623 cycles** (about 633 us PAL) `[DER]`.
   DATA in = 0 (bus L) means the drive answered.
6. **Hit** (`JD_HIT`): set `$9E` bit 7. Then `JD_HR` waits up to another 48 iterations for DATA in = 1 (drive released DATA).
   The last bit is clocked only afterwards; clocking it while DATA is still held would make the loop-top `bcc` read the held DATA as EOI `[SRC: comment L3881-L3890]`.
7. **Miss**: the loop expires with `$9E` bit 7 clear. Stock drive behaviour is unchanged.
8. `X` is restored and control returns to the standard loop top at `$ED66`, which clocks the 8th bit as in stock.

The JD_WINDOW value is a placeholder `[SRC: DD comment "calibrate in M1"]`. The other sources give different values (11.1, D-4).

### 3.3 Device side

CBM: a JiffyDOS device sees the delay (about 400 us versus about 60 us standard) between bit 7 and bit 8 with CLK asserted, pulls
DATA for about 100 us, releases it `[UP: CBM 55-85]`. OR: controller releases DATA, delays; device must pull DATA within about 400 us `[UP]`.
Device-side microsecond values are `[UP]` and are not used by the host code except through the window above.

### 3.4 Which commands are probed

| Source | TALK/LISTEN | UNTALK/UNLISTEN | Secondary |
|---|---|---|---|
| DD | yes (`$20`/`$40` class) | yes (same mask class: `$3F`, `$5F` have `$60&` = `$20`, `$40`) | no |
| OR | every command byte `[UP]` | yes | yes |
| CBM | TALK/LISTEN `[UP]` | not stated | not stated |

Whether a stock-compatible or JiffyDOS drive tolerates the probe on UNTALK/UNLISTEN is not documented upstream (VT-04).

## 4. Attention sequence and turnarounds with JiffyDOS

Everything in section 2 is unchanged. The JiffyDOS-specific rules are:

1. The probe runs inside the command byte of TALK and LISTEN (and UNTALK/UNLISTEN, 3.4). It does not run for data bytes (ATN released).
2. The result (`$9E` bit 7) selects the transfer engine for the **following** bytes only:
   - after TALK + secondary: `acptr` is forked at `JDISP` (`$EE18`) to the fast receiver when the flag is set;
   - after LISTEN + secondary: `ciout` data bytes are sent with `JS_GATE` when the flag is set and ATN is released.
3. Under ATN (command bytes) **everything remains standard speed**, including after a positive detection `[SRC: JS_GATE tests ATN out, JD_LOOPCHK only probes]`.
4. TALK turnaround (`tkatn`) is standard `[UP: OR "turnover is standard"]`; the first fast byte is requested by the C64 via the fast receive handshake (section 5).
5. A stock drive after a missed probe never sees a protocol difference. The only visible effect is the extra delay of at most about 633 us in the command byte.
6. The flag is never reset after the sequence completes; it stays valid until the next TALK/LISTEN probe clears it. `UNTALK`/`UNLISTEN` are themselves probed, so the flag after them reflects that
   probe `[DER: JD_DOPROBE clears then sets]`.

State machine (host view):

| State | Event | Next state | Source |
|---|---|---|---|
| IDLE (flag clear or stale) | TALK/LISTEN command byte, bit 7 clocked | PROBING | `JD_LOOPCHK` |
| PROBING | DATA in goes 0 within window | JIFFY (flag set), after waiting for DATA release | `JD_HIT`, `JD_HR` |
| PROBING | window expires | STOCK (flag clear) | `JD_PW` |
| JIFFY | `ACPTR` call | FAST_RX per byte | `JDISP` |
| JIFFY | `CIOUT` call, ATN released | FAST_TX per byte | `JS_GATE` |
| JIFFY | next TALK/LISTEN | PROBING | `JD_DOPROBE` |
| STOCK | any | stock engines | `JDISP` falls through to `$F841` |

## 5. Fast receive (device to controller), one byte

Host entry points: `JDISP` forks `ACPTR`; `JR_ONE` (single byte, used for the load address) and `JT_GATE`/`JT_BL` (LOAD body) both call `JT_RX`
`[SRC: DD JT_RX L4306, JR_ONE L4289, JT_GATE L2223]`. This section follows the code and maps it onto CBM's step labels R1-R8.

### 5.1 Preconditions (set up by `JD_BANKSET`, once per transfer)

`JD_BANKSET` `[SRC: DD L4158]`: `DDRA` = `$3F`; `JV` = `$DD00 & 3` (current VIC bank); `JC` = `JV EOR 3`; `JEDGE` = `$C4 | JV`; `JPARK` = `$E4 | JV` = `JEDGE | $20`; then `$DD00` := `JPARK`.

| Value | Register-out | CLK | DATA | ATN | Use |
|---|---|---|---|---|---|
| `JPARK` = `$E4|JV` | bit4=0, bit5=1 | released (H) | **asserted (L)** | released | park / acknowledge (R8) |
| `JEDGE` = `$C4|JV` | bit4=0, bit5=0 | released (H) | **released (H)** | released | sync edge / Go (R2) |

(The top bits 6-7 of an output value are written to input pins and have no effect.) Scratch: `JT_TERM` `$0334`, `JV` `$0336`, `JC` `$0337`, `JPARK` `$0338`, `JEDGE` `$0339`, `JRX` `$033A` (aliases `JSEDGE`).

### 5.2 Sequence

| Step | Actor | Event | Bus level | DD code | CBM label |
|---|---|---|---|---|---|
| 1 | device | Releases CLK: byte ready | CLK H | `JT_WC` spins on `bit $DD00` / `bvc` (bit 6 = CLK in = 1), plus **one confirm read** (`JT_STAB`=1) to reject a false-high transient on NTSC | R1 |
| 2 | host | Raster guard (screen on): spin while `($D012 - $D011) & 7 == 7`, i.e. only issue the edge when the next line is not a badline | - | `JT_RG` | - |
| 3 | host | **Sync edge** `T0`: write `JEDGE` (DATA H) | DATA H | `lda JEDGE` / `sta $DD00` | R2 (Go) |
| 4 | device | Edge-locks to T0 and presents four bit pairs on CLK/DATA | CLK/DATA | - | R3-R6 |
| 5 | host | Four reads of `$DD00` at fixed cycle offsets | - | `eor $DD00` x4 | R3-R6 |
| 6 | host | Terminal sample (after read 3) | CLK, DATA | `bit $DD00` then `php/pla/sta JT_TERM` | R7 |
| 7 | host | Acknowledge: write `JPARK` (DATA L) | DATA L | `sta $DD00` | R8 |

### 5.3 Host cycle offsets from T0 (`[DER]` by counting DD instructions with the pinned `jd_cal.inc` values)

T0 is the cycle in which `sta $DD00` writes `JEDGE`. Offsets are in cycles after T0.

| Event | Instructions in between | Offset | Notes |
|---|---|---|---|
| read 0 | `lda #7` (2) + 5 NOPs (`JT_R0`=5, 10) + `eor abs` (4) | **+16** | samples bits 6-7 |
| read 1 | `lsr`(2) `lsr`(2) + 1 NOP (`JT_R1`=1, 2) + `eor abs`(4) | **+26** | |
| read 2 | `lsr`(2) `lsr`(2) `eor #`(2) + `JT_R2`=0 + `eor abs`(4) | **+36** | |
| read 3 | `lsr` `lsr` `eor #` (6) + 1 NOP (`JT_R3`=1, 2) + `eor abs`(4) | **+48** | |
| terminal sample | `pha`(3) + `lda JPARK`(4) + `bit abs`(4) | **+59** | `bit $DD00` loads P |
| ACK write | `sta $DD00` (4) | **+63** | DATA L; drive re-parks |

Read-to-read spacing is 10, 10, 12 cycles (reads at 16, 26, 36, 48 from T0).
The `jd_cal.inc` comment states a different target of "+4/+14/+25/+36" `[SRC: comment]`. It is not reproduced by the code under any reading that
uses T0 as defined here; the +12 offset may be a different reference point (the drive's observation of the edge) or the comment may be stale
(11.1, D-5, VT-02). This document treats the **code** offsets above as the host timing and the comment as an upstream claim.

### 5.4 Bit mapping and decode

Each read gives two bits. With **register-in** values (1 = bus H):

| Read | CLK in (bit 6) | DATA in (bit 7) |
|---|---|---|
| 0 | byte bit 0 | byte bit 1 |
| 1 | byte bit 2 | byte bit 3 |
| 2 | byte bit 4 | byte bit 5 |
| 3 | byte bit 6 | byte bit 7 |

So **bus H = bit value 1**, pairs are taken LSB-first `[DER: simulation, 5.5]`. Equivalent statement: in terms of a "CLK=1" meaning "line asserted"
(the CBM convention, where 1 is the inverted bus level), the device sends the **complement** of each bit. This is how CBM's "all bits inverted" and the
non-inverted register read in DD are the same thing (hypothesis, D-1, VT-01).

Decode `[SRC: DD L4306-L4350]`: accumulator `A` seeded with `$07`. After each of reads 0-3, `A = A EOR $DD00`. After reads 0, 1, 2: `lsr; lsr`, and after
reads 1 and 2 `eor #$07`. After read 3, `A` holds the byte except bits 0-1, which are offset by the VIC bank bits present in each read. `JT_RX` returns `A EOR JC`
(`JC` = `$03 EOR JV`). The seed and `eor #$07` cancel the constant low bits (bit 2 = 1, bits 0-1 = `JV`) of every `$DD00` read.

### 5.5 Worked example (reproducible check)

For every byte value 0-255 and every VIC bank 0-3, the decode above was simulated with the constant read bits `$04 | JV` and bits 6-7 taken from the pairs of 5.4; the
result equals the sent byte in all 1024 cases `[DER]`. Script (Python 3):

```python
def rx(byte, jv):
    low, A = 0x04 | jv, 7
    for k in range(4):
        d, c = (byte >> (2*k+1)) & 1, (byte >> (2*k)) & 1
        A ^= (d << 7) | (c << 6) | low
        if k < 3:
            A >>= 2
            if k >= 1:
                A ^= 7
    return A ^ (3 ^ jv)
assert all(rx(b, j) == b for b in range(256) for j in range(4))
```

Example byte `$A5` = `%10100101` (register-in values, 1 = bus H): read 0 CLK=1 DATA=0, read 1 CLK=1 DATA=0, read 2 CLK=0 DATA=1, read 3 CLK=0 DATA=1.
Example byte `$5A` = `%01011010` is the complement: read 0 CLK=0 DATA=1, read 1 CLK=0 DATA=1, read 2 CLK=1 DATA=0, read 3 CLK=1 DATA=0.

### 5.6 End of byte, EOI and "more"

The terminal state is read by `bit $DD00` right after read 3 and saved in `JT_TERM`: V = CLK in, N = DATA in `[SRC]`.

| Terminal CLK in | Terminal DATA in | Meaning | CBM |
|---|---|---|---|
| 0 (L) | 1 (H) | **More data** | R7 (device pulls CLK = no EOI, releases DATA) |
| 1 (H) | 0 (L) | **EOI**: this was the last byte | R7a (device releases CLK, DATA pulled) |
| other | | Not defined by DD: treated as "more" by `JT_GATE` (`bvc` taken when CLK L, `bmi` taken when DATA H) | CBM: DATA released with CLK released = error |

On EOI: `JR_ONE` and `JT_GATE` set ST bit 6 (`$90 |= $40`) and `cli`. Timeout bits `$01`/`$02` are never set on the fast path `[SRC]`; the error state
(CBM R7a "DATA released = error") is not detected: DD's decode makes it look like "more" (VT-06).

### 5.7 Acknowledgement

The host acknowledges every byte by asserting DATA (`JPARK`). This is both R8 ("busy") and the re-park that lets the device prepare the next byte. If the host
does not ack, the device waits (timeout behaviour of devices is not specified here).

### 5.8 Host requirements

- IRQs are masked for the whole fast transfer (`sei` in `JT_GATE`; stock `acptr` already masks). `JR_ONE` unmasks only on EOI.
- CBM requires no DMA or IRQ disturbance during the roughly 63 us byte burst `[UP]`. DD avoids badlines with the raster guard (step 2) but does **not** disable sprites. Enabled sprites steal cycles
  and break the cadence (JIFFY_EXTRACTION section 10) (VT-05).
- Between sync edge and terminal sample the host executes no subroutine and no branch (code is contiguous) `[SRC]`.

## 6. Fast send (controller to device), one byte

Host entry: `CIOUT` is intercepted at `JS_GATE` (`$FAC0`), which calls `JS_TX` (`$F42B`) `[SRC: DD JS_GATE L4056, JS_TX L2980]`. The byte is in `$95`.

### 6.1 Gate

`JS_GATE` runs the fast path only if `$9E` bit 7 is set and `$DD00` bit 3 is 0 (ATN released); otherwise jumps to the stock engine (`$F96F`). It saves and restores Y and returns with carry clear `[SRC]`.

### 6.2 Sequence

| Step | Actor | Event | Bus level | DD code | CBM label |
|---|---|---|---|---|---|
| 1 | host | Bank/slot setup (off the critical path): `JS_BANKSET` and `JS_PREP` precompute `JSEDGE`, `JSPARK`, `JS_S1..S4` | - | `jsr JS_BANKSET`, `jsr JS_PREP` | - |
| 2 | host | Park: write `JSPARK` (CLK L, DATA H) | CLK L, DATA H | `lda JSPARK / sta $DD00` | state before S1 |
| 3 | device | Releases DATA when ready; host polls `$DD00` bit 7 while it is 0 (drive holds it L while busy, for example writing a sector) | DATA H | `JS_WAIT` | S1 |
| 4 | host | Raster guard (screen on) as for receive | - | `JS_RG` | - |
| 5 | host | **Sync edge** `T0`: write `JSEDGE` (CLK H, DATA H) | CLK H | `lda JSEDGE / sta $DD00` | S2 (Go) |
| 6 | host | Four slot writes | CLK/DATA | `sta $DD00` x4 | S3-S6 |
| 7 | host | EOI marker (last byte only) | CLK H, DATA H | `JS_PE` NOPs | S7a |
| 8 | host | Re-park: write `JSPARK` | CLK L, DATA H | `JS_RP` | S7 |
| 9 | device | Acknowledges by pulling DATA | DATA L | not checked by host | S8 |

`JSEDGE` = `$04 | JV` (both lines released). `JSPARK` = `$14 | JV` (CLK asserted) `[SRC: JS_BANKSET]`.

### 6.3 Slot values and cycle offsets

Slot values are register-out values: `value = (bit << 4 or << 5) | JSEDGE`. A set output bit asserts the line, so **register-out 1 = bus L** and the byte bit 1 is sent as bus L on the
paired line. Bit assignment `[SRC: JS_PREP, JS_T3, JS_T4]`:

| Slot | CLK out (bit 4) | DATA out (bit 5) | Source of value |
|---|---|---|---|
| 1 | byte bit 4 | byte bit 5 | `$95 & $30` |
| 2 | byte bit 6 | byte bit 7 | `($95 >> 2) & $30` (bits 6/7 shifted into bits 4/5) |
| 3 | byte bit 3 | byte bit 1 | `JS_T3[$95 & $0F] & $30` |
| 4 | byte bit 2 | byte bit 0 | `JS_T4[$95 & $0F] & $30` |

Order of transmission: **4-5, 6-7, 3-1, 2-0** (matches CBM and OR `[UP]`). Tables: `JS_T3` = `07 07 27 27 07 07 27 27 17 17 37 37 17 17 37 37`, `JS_T4` = `07 27 07 27 17 37 17 37 07 27 07 27 17 37 17 37`
`[SRC: DD L4074-L4077]` (only bits 4-5 are used, the rest is overridden by the OR with `JSEDGE`).

Cycle offsets from T0 (the cycle of the `JSEDGE` write) `[DER]`:

| Event | Instruction sequence since previous event | Offset |
|---|---|---|
| slot 1 | `bit $A3` (3) + `lda abs` (4) + `sta` (4) | **+11** |
| slot 2 | 2 NOPs (`JS_P2`, 4) + `lda abs` (4) + `sta` (4) | **+23** |
| slot 3 | 2 NOPs (`JS_P3`, 4) + `lda abs` + `sta` (8) | **+35** |
| slot 4 | 2 NOPs (`JS_P4`, 4) + `lda abs` + `sta` (8) | **+47** |
| EOI marker (last byte only) | `bit $A3` (3) + `bpl` (2, not taken) + `lda JSEDGE` (4) + `sta` (4) | **+60** |
| re-park | after slot 4: `bit $A3` (3) + `bpl` taken (3) + `lda JSPARK` (4) + `sta` (4); with EOI: `JS_PE`=5 NOPs (10) + `lda` (4) + `sta` (4) after the marker | **+61** without EOI, **+78** with EOI |

The source comments give slots at "+11/+24/+35/+48" and the EOI marker at "~+60" `[SRC: comments, UP]`. The counted offsets agree except for one cycle at slots 2 and 4; the EOI marker matches (VT-03, D-3).
The device slot centres in ML (14, 27, 38, 51 us) are consistent with the code slots given a constant 3 us device latency; this is also `[UP]` only.

### 6.4 EOI and end of a send

`JS_TX` is entered for **each** byte; the stock `CIOUT` buffering means the byte in `$95` is the previous byte, and the final byte is sent by `UNLSN`/`LISTEN` flush with `$A3` bit 7 (EOI flag) set. `JS_TX` tests `bit $A3` after slot 4:

- bit 7 clear: re-park directly (non-EOI, S7).
- bit 7 set: release both lines (`JSEDGE`) for `JS_PE` more cycles, then re-park. The drive reads "both released" as EOI and finalises the file name/file `[UP: JS comment "measured"; CBM S7a]`. Both released with no later re-park is a timeout in CBM's table.

### 6.5 Acknowledge and flow control

There is no per-byte acknowledge check on the host. The only flow control is `JS_WAIT` before the next byte: it spins while DATA in is L. Whether the drive's S8 pull
(0-19 us after S7) can be missed by the first `JS_WAIT` read, letting the next byte start too early, is not established (VT-07). `JS_WAIT` has no timeout.

## 7. LOAD (and optimised multi-byte transfers)

### 7.1 What DolffyDOS does

DD has **one** optimised mode: the per-byte fast receive of section 5, run in a loop. There is no block mode, no escape mode, and no optimised SAVE loop
`[SRC: JT_GATE L2223; JIFFY_EXTRACTION section 6]`. SAVE uses `JS_TX` once per byte through the normal `CIOUT` path.

### 7.2 LOAD flow `[SRC: nload L-hooks, JT_GATE, DIRCHK]`

1. Stock `LOAD`: `listn`/`second` open the file, then `talk` (probed) and `tksa`.
2. `DIRCHK` (`$F4E5`): if the file name starts with `$` always relocate to BASIC start; else honour the secondary address in X (relocate flag preserved across the probe: `JD_DOPROBE` saves and restores X).
3. Two `ACPTR` calls read the 2-byte load address. They go through `JDISP`/`JR_ONE`, so they are fast when the flag is set.
4. `JT_GATE` (`$F005`, from the stock `nload` body at `$F4F3`):
   - flag clear (`$9E` bit 7 = 0): `jmp $F4F3` stock LOAD body;
   - `$93` != 0 (VERIFY): stock body (compare path);
   - otherwise `sei`, `JD_BANKSET` once, then loop: `JT_RX`; store via `($AE),Y`; increment `$AE/$AF`; test `JT_TERM`: more = repeat, EOI = set ST bit 6, `cli`, jump to `$F528` (stock wrap-up with `untlk`, `clsei`).
5. IRQs stay masked for the whole LOAD (no jiffy clock update, no STOP key poll).

### 7.3 Other sources' optimised modes (informational)

| Mode | Source | Description | Used by this project? |
|---|---|---|---|
| Byte mode | CBM, ML (secondary `$60`), DD | Per-byte sync edge, sections 5 | Yes (baseline) |
| Escape/LOAD mode (E1-E3, B1-B6) | CBM | Block-wise: after a block the device stalls; host releases DATA (E1); device sets DATA = more/!EOI and holds 75 us (E2); host waits up to 1100 us for CLK released and holds 100 us (E3); then per-byte B1-B6 without the R7/R8 handshake. EOI is signalled **after** the last byte, not with it | No |
| Block mode (secondary `$61`) | ML | Device sends a block, 60 us settle, 175 us inter-block wait `[UP]` | No |

Timing of CBM LOAD steps (us; "-> +N" = hold N) `[UP]`: E1 0-inf, E2 0-inf -> +75, E3 0-1100 -> +100, B1 32 -> after B6, B2 4-inf -> +12, B3 14 -> +3, B4 10 -> +1, B5 11 -> +1, B6 10 -> +2.
The CBM LOAD escape mode requires IRQs off while the host waits for the device (device pulls DATA for only 75 us) `[UP]`.

The relationship between byte-mode and CBM's LOAD mode is not documented upstream (VT-08).

## 8. Fallback behaviour

| Condition | Result | Source |
|---|---|---|
| Probe window expires (stock or other drive) | Flag clear, all transfers stock | `JD_PW` |
| Secondary address / data byte (ATN released) | No probe; flag unchanged | `JD_LOOPCHK` |
| VERIFY with JiffyDOS drive | Stock body for the bulk. The two load-address bytes still go through `JDISP` fast; the per-byte fast path is not used and IRQs are masked per byte by `ACPTR` | `JT_GATE` `$93` test |
| SAVE data bytes with flag set and ATN released | Fast (`JS_TX`) | `JS_GATE` |
| SAVE command bytes (ATN asserted) | Stock | `JS_GATE` |
| Non-device-8 or no-device | Probe misses, stock behaviour, ST `$80` as in stock | stock |
| Flag set but drive stops responding mid-LOAD | **Hang**, no timeout | VT-06 |
| Stock config (`JD_ENABLE=0`) | Binary identical to 901227-03 | `tools/check-jiffy-manifest.sh`, `baseline/stock.sha256` |

## 9. Timeouts and error conditions

| Place | Timeout | Behaviour |
|---|---|---|
| Probe `JD_PW`, `JD_HR` | 48 x 13 cycles each (about 633 us each) | Expiry = stock drive |
| `JT_WC` (device-ready wait) | **none** | Spins with IRQs masked |
| `JS_WAIT` (device-busy wait) | **none** | Spins with IRQs masked |
| `JT_RG`, `JS_RG` raster guard | none, bounded by raster progress | Loops at most 1 line |
| Standard `isour`/`acptr` | stock: about 1 ms acknowledge, 256 us EOI timer | Unchanged outside the fast path |

The CBM error cases are: send S7a with DATA released after CLK release = error, both released = timeout (indistinguishable from absent device); receive R7a with DATA
released = error `[UP: CBM Errors; the step references are swapped in the source, D-2]`. DD does not distinguish them.

Recommendation for the implementation phase (not part of this specification): bounded waits in `JT_WC` and `JS_WAIT` (see `OPENROMS_ANALYSIS.md` P1-3).

## 10. Timing summary: derived vs upstream-stated vs measured

| Quantity | Value | Basis |
|---|---|---|
| Probe window | 623 cycles per phase, about 633 us PAL | `[DER]` from DD code (placeholder value `[SRC]`) |
| Probe window, other sources | 400-413 us (OR, CBM); drive-side threshold 218 us for 1541 (CBM footnote 1) | `[UP]` |
| Host receive read offsets | +16, +26, +36, +48 cycles after T0 | `[DER]` |
| Host receive ACK write | +63 cycles after T0 | `[DER]` |
| Host send slot offsets | +11, +23, +35, +47 cycles after T0; EOI marker +60, re-park +61 (no EOI) / +78 (EOI) | `[DER]` |
| Per-byte send overhead (bank set + prepare) | about 107 cycles before the edge | `[UP: JIFFY_EXTRACTION]` |
| Device send slot centres (ML) | 14, 27, 38, 51 us; EOI at 64 us | `[UP]` |
| Controller undisturbed window | send 63 us, receive 55 us | `[UP: CBM]` |
| Device reaction window | within 13 us, exact to 7 us | `[UP: CBM]` |
| LOAD speed | up to about 12.5 KB/s | `[UP: CBM]` |
| All of the above measured on hardware or emulator | none | no `[MEAS]` in this revision |

CBM timing tables `[UP]` (us; "-> +N" = hold N): Send S1 0-inf, S2 4-inf, S3 13 -> +7, S4 13 -> +7, S5 11 -> +7, S6 13 -> +7, S7 13 -> +7, S8 0-19. Receive R1 0-inf, R2 31-inf,
R3 14 -> +3, R4 10 -> +2, R5 10 -> +2, R6 11 -> +1, R7 10 -> +2, R8 0-3.

## 11. Known uncertainties, discrepancies and verification tasks

### 11.1 Discrepancy table

| ID | Discrepancy | Sources | Task |
|---|---|---|---|
| D-1 | **Polarity.** CBM's tables mark device-ready as `DATA=0` while the text says released, and call device-to-host bits "inverted". DD decodes register-in levels (1 = bus H) directly, with no complement. CBM's "1 = asserted" convention would explain both; not proven. Also CBM lists R3 as `CLK=#0` in the table and `CLK=NOT #0` in the text. | CBM, DD | VT-01 |
| D-2 | CBM's Errors section refers to the wrong step labels (Send quotes R7a, Receive quotes S7a). | CBM | VT-10 |
| D-3 | Host slot offsets 11/23/35/47 (code) versus 11/24/35/48 (comments) versus device slot centres 14/27/38/51 us and EOI marker at +60 (code and comment) versus 64 us (ML). | DD, ML | VT-03 |
| D-4 | Probe window: 633 us (DD placeholder) versus 413 us (OR) versus 400 us (CBM) versus 218 us drive-side threshold (CBM). | DD, OR, CBM | VT-04 |
| D-5 (code offsets confirmed by `tools/jiffy_timing.py` and VICE, KERNAL-019: see JIFFY_TIMING.md) | Receive read targets +4/+14/+25/+36 (`jd_cal.inc` comment) versus code +16/+26/+36/+48. Reference point unknown. | DD | VT-02 |
| D-6 | Licence of the Open ROMs reference: `references/README.md` says GPL-3.0; `OPENROMS_ANALYSIS.md` says LGPL-3.0-or-later. Either way, code and text from it must not be copied. | repo docs | VT-11 |
| D-7 | PAL versus NTSC: DD calibration is for NTSC-like timing (`JT_STAB` comment, `jd_cal.inc`). The 2.3 percent cycle-time difference is not verified to be tolerated. | DD | VT-09 |

### 11.2 Further uncertainties (no discrepancy, no data)

1. UNTALK/UNLISTEN probing: how drives behave (VT-04).
2. Sprites and DMA: only badlines are avoided (VT-05).
3. No timeout on any fast wait; error and timeout encodings (CBM R7a/S7a) are not decoded (VT-06).
4. S8 acknowledge race at the start of the next `JS_WAIT` (VT-07).
5. Relationship of byte mode to CBM's LOAD escape mode and ML's `$60`/`$61` secondary modes (VT-08).
6. The "first-use" probe flag is per TALK/LISTEN, but nothing resets `$9E` bit 7 on `CLALL`/reset paths other than the next probe and the cold start (VT-12).

### 11.3 Verification tasks

Each task needs an emulator trace (VICE `x64sc` with a JiffyDOS-capable device model is **not** assumed to exist in this repo) or hardware logic-analyser capture. Results go into this document and change
the tag from `[DER]`/`[UP]` to `[MEAS]`.

| ID | Task | Method | Resolves |
|---|---|---|---|
| VT-01 | Capture one fast receive of a known byte with a logic analyser (CLK, DATA, ATN) and confirm bus level versus bit value (5.4) | Hardware capture | D-1 |
| VT-02 | Measure T0 to the four sample instants with `vice_c64_trace` (cycle counts of the `eor $DD00` reads) and the drive-side edge-to-bit timing | VICE trace + capture | D-5 |
| VT-03 | Measure send slot and EOI-marker offsets (cycle trace of `$DD00` writes in `JS_TX`) and compare with the device sampling instants | VICE trace + capture | D-3 |
| VT-04 | Determine the minimum probe window that a real 1541/JiffyDOS drive needs, and whether a stock drive ever answers; test UNTALK/UNLISTEN probes | Hardware | D-4 |
| VT-05 | Run fast receive and send with sprites enabled at several positions and measure the failure rate | VICE + hardware | uncertainty 2 |
| VT-06 | Define and test what the host should do on a stalled or erroring device (add bounded waits); decode R7a/S7a | Design + test | uncertainty 3 |
| VT-07 | Check whether the drive's S8 pull can be missed by the first `JS_WAIT` read | Capture | uncertainty 4 |
| VT-08 | Determine whether devices accept byte-mode `ACPTR` on a channel opened for block or LOAD mode | Capture against Meatloaf/real drive | uncertainty 5 |
| VT-09 | Repeat VT-02/VT-03 under PAL and NTSC | VICE both models + hardware | D-7 |
| VT-10 | Re-derive the step references of CBM's Errors section from the table | Document review | D-2 |
| VT-11 | Project owner: confirm licence of Open ROMs and the "facts only" policy | Decision | D-6 |
| VT-12 | Trace `$9E` across LOAD, SAVE, CLALL, reset | VICE trace | uncertainty 6 |

## 12. Traceability

| Section | Primary evidence |
|---|---|
| 1 polarity | DD `JD_BANKSET` L4158, `JT_RX` L4306; `jd_cal.inc`; STK `debpia`, `clklo` |
| 2 baseline | `kernal/serial4.0.s`, `KERNAL_INTEGRATION.md` section 3 |
| 3 detection | DD `JD_LOOPCHK` L3893, `JD_DOPROBE` L3908, `JD_HR` L3929, `JD_CAP` L3942 |
| 4 state machine | DD `JDISP` L4285, `JS_GATE` L4056 |
| 5 receive | DD `JT_RX` L4306-L4350, `JR_ONE` L4289, `JT_GATE` L2223; CBM "Receive" R1-R8 |
| 6 send | DD `JS_TX` L2980, `JS_GATE` L4056, `JS_PREP` L2251, `JS_T3/T4` L4074; CBM "Send" S1-S8 |
| 7 LOAD | DD `JT_GATE`, `DIRCHK` L2278; CBM "LOAD" E/B steps; ML `jiffydos.cpp` |
| 9 timeouts | DD (absence of timeouts); STK `acptr`, `isour` |
| Timing | DD instruction cycle counts (6510 documented cycle counts); CBM timing tables |

Manifest check for all DD symbols named here: `tools/check-jiffy-manifest.sh` (verifies the pinned build and `JIFFY_EXTRACTION.md` addresses).

The statements marked `[DER]` in this document can be reproduced by summing the 6510 cycle counts of the quoted instruction sequences, and by the script in 5.5.

## Fast receive wiring (KERNAL-020)

In the NOTAPE JIFFY config (`make jiffy-config`) `jiffy_recv.s` is linked at `$F92F`-`$F9xx`
(fixed addresses keep the timed `JT_RX` window inside one page). ACPTR's first `jsr clkhi`
at `$EE18` becomes `jmp JDISP`: JFLAG bit 7 set uses the fast path, clear rejoins stock at `acp00a`.
`JR_WAIT` bounds the wait for the first CLK edge (~0.7 s) and ends in stock `csberr` (STATUS bit 1,
X restored, stack unwound). `JD_RELEASE` replaces `jsr scatn` in `dlabye` and clears JFLAG bit 7 at
UNTLK/UNLSN. STOCK is unchanged. Host test: `test/test_jiffy_recv.py`; cycle timing still needs a real
JiffyDOS drive (JT_RX offset discrepancy in JIFFY_EXTRACTION.md §5.1 remains open).
