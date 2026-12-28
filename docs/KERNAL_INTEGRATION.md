# KERNAL integration points (stock IEC)

Analysis of the original 901227-03 KERNAL code that talks to the serial (IEC) bus. It is the reference
for the jiffy and extension work: it lists where code can be hooked, what each routine expects and
returns, and which RAM and hardware state it touches. Nothing here changes the ROM.

Sources: `kernal/serial4.0.s`, `load.s`, `save.s`, `channelio.s`, `openchannel.s`, `open.s`,
`close.s`, `clall.s`, `errorhandler.s`, `init.s`, `declare.s`, `vectors.s`, `irqfile.s`,
`rs232nmi.s`, `rs232inout.s`, `rom.cfg`. Addresses come from the linker label file (`rom.txt`,
written by `make`). Cite routines by label: line numbers move, labels do not. Several labels in the
source have no colon (`isr01`, `acptr`, `eoiacp`), so search with `^label` rather than `label:`.

Stock behaviours seen from the user side are in [STOCK_QUIRKS.md](STOCK_QUIRKS.md); memory layout is in
[MEMORY_MAP.md](MEMORY_MAP.md).

## 1. Hardware and RAM used by the bus code

### CIA 2 port A (`d2pra`, `$DD00`)

The bus lines are driven through inverted outputs: **setting** an output bit **pulls the line low**.

| Bit | Mask | Direction | Line |
|---|---|---|---|
| 3 | `$08` | out | ATN (set = asserted) |
| 4 | `$10` | out | CLK (set = low) |
| 5 | `$20` | out | DATA (set = low) |
| 6 | `$40` | in | CLK |
| 7 | `$80` | in | DATA |

Line helpers (all read-modify-write `d2pra`, preserve A only through the store, clobber A):

| Label | Addr | Effect |
|---|---|---|
| `clkhi` / `clklo` | `$EE85` / `$EE8E` | release / pull CLK |
| `datahi` / `datalo` | `$EE97` / `$EEA0` | release / pull DATA |
| `scatn` | `$EDBE` | release ATN (`d2pra` AND `#$F7`) |
| `debpia` | `$EEA9` | read `d2pra` until two reads match; `ASL A`: **C = DATA in, N = CLK in** |
| `w1ms` | `$EEB3` | about 1 ms software delay, preserves X |
| `dladlh` | `$EE06` | about 60 us delay (clobbers A), then `clkhi` and `datahi` |

`debpia` is the only input primitive. After it, `BCS` tests DATA and `BMI` tests CLK.

### Zero page and RAM (from `declare.s`, checked against `rom.txt`)

| Name | Addr | Use on the IEC path |
|---|---|---|
| `status` | `$90` | ST. Bits: `$01` write timeout, `$02` read timeout, `$10` verify error, `$40` EOI, `$80` device not present |
| `verck` | `$93` (KERNAL; BASIC has its own `verck` at `$0A`) | LOAD (0) / VERIFY (not 0) |
| `c3p0` | `$94` | bit 7 set = one character is buffered in `bsour` |
| `bsour` | `$95` | output buffer, also the shift register while sending a byte |
| `r2d2` | `$A3` | bit 7 set = send the next byte with EOI |
| `bsour1` | `$A4` | shift register while receiving a byte |
| `count` | `$A5` (KERNAL; BASIC has its own `count` at `$0B`) | bit counter, and the EOI/timeout pass counter in `acptr` |
| `sal`/`sah` | `$AC`/`$AD` | SAVE current address |
| `eal`/`eah` | `$AE`/`$AF` | SAVE end address, LOAD store address |
| `fnlen` | `$B7` | file name length |
| `la`, `sa`, `fa` | `$B8`, `$B9`, `$BA` | logical file, secondary address, device |
| `fnadr` | `$BB/$BC` | file name pointer |
| `stal`/`stah` | `$C1`/`$C2` | SAVE start address |
| `memuss` | `$C3/$C4` | LOAD alternate (SA = 0) start address |
| `dfltn`/`dflto` | `$99`/`$9A` | default input / output device (0 = keyboard, 3 = screen, 4-31 = bus) |
| `msgflg` | `$9D` | bit 7: print control messages ("SEARCHING", "LOADING"); bit 6: print "I/O ERROR #" |
| `ldtnd` | `$98` | number of open files |
| `lat`/`fat`/`sat` | `$0259`-`$0262` / `$0263`-`$026C` / `$026D`-`$0276` | open file tables (10 entries each) |
| `timout` | `$0285` | written by `settmo`; **not read by any 901227-03 bus routine** |

`bsour1`, `r2d2` and `count` share addresses with cassette and RS-232 variables, so the bus code and the tape code must not run at the same time.

CIA 1 timer B (`d1t2h`, `d1crb`, `d1icr`) is used as a one-shot time-out in `isour` and `acptr`; see section 3.

## 2. Call graph

```mermaid
flowchart TD
  subgraph Jump table / vectors
    OPEN["OPEN $FFC0 -> (iopen)"] --> nopen
    CLOSE["CLOSE $FFC3 -> (iclose)"] --> nclose
    CHKIN["CHKIN $FFC6 -> (ichkin)"] --> nchkin
    CKOUT["CKOUT $FFC9 -> (ickout)"] --> nckout
    CLRCH["CLRCH $FFCC -> (iclrch)"] --> nclrch
    BASIN["BASIN $FFCF -> (ibasin)"] --> nbasin
    BSOUT["BSOUT $FFD2 -> (ibsout)"] --> nbsout
    CLALL["CLALL $FFE7 -> (iclall)"] --> nclall
    LOAD["LOAD $FFD5"] --> loadsp --> LJ["jmp (iload)"] --> nload
    SAVE["SAVE $FFD8"] --> savesp --> SJ["jmp (isave)"] --> nsave
    STOP["STOP $FFE1 -> (istop)"] --> nstop
  end
  nopen --> openi
  openi --> listn & secnd & ciout & cunlsn
  cunlsn --> unlsn
  nclose --> clsei
  clsei --> listn & secnd & cunlsn
  nchkin --> talk & tksa & tkatn
  nckout --> listn & secnd & scatn
  nbasin --> acptr
  nbsout --> ciout
  nclrch --> unlsn & untlk
  nclall --> nclrch
  nload --> openi & talk & tksa & acptr & untlk & clsei
  nsave --> openi & listn & secnd & ciout & unlsn & clsei
  nstop --> clrch["clrch (JMP (iclrch))"]
  listn --> rsp232 --> list1
  talk --> list1
  list1 --> isour
  list1 --> list2 --> list5 --> isoura --> isour
  secnd --> isoura
  tksa --> isoura
  tksa --> tkatn
  ciout --> isour
  unlsn --> list1
  untlk --> dlabye
  unlsn --> dlabye
  isour --> debpia & clkhi & clklo & datahi & datalo
  acptr --> debpia & clkhi & datahi & datalo & dladlh
  isour -.error.-> nodev & frmerr --> csberr --> udst
  acptr -.timeout.-> csberr
```

Errors from `openi`, `nopen` and the file routines go to the `errorN` entries in `errorhandler.s`
(section 5).

### Jump table entries that reach the bus

Fixed entries (`vectors.s`, segment `JMPTBL` at `$FF80`): `SECOND $FF93`, `TKSA $FF96`, `ACPTR $FFA5`,
`CIOUT $FFA8`, `UNTLK $FFAB`, `UNLSN $FFAE`, `LISTEN $FFB1`, `TALK $FFB4`, `READST $FFB7`, `SETLFS $FFBA`,
`SETNAM $FFBD`, `SETTMO $FFA2`, `LOAD $FFD5`, `SAVE $FFD8`. These jump straight to the code and are not
redirectable. Entries that go through a RAM vector (`OPEN`, `CLOSE`, `CHKIN`, `CKOUT`, `CLRCH`,
`BASIN`, `BSOUT`, `STOP`, `GETIN`, `CLALL`) can be redirected; `LOAD` and `SAVE` jump through `iload` and
`isave`.

### Vector table in RAM (`KVECTORS`, `$0314-$0333`)

Initialised by `restor` from `vectss` (`$FD30`) and replaced by `vector` (`init.s`).

| RAM | Name | Stock target | RAM | Name | Stock target |
|---|---|---|---|---|---|
| `$0314` | `cinv` | `key` | `$0324` | `ibasin` | `nbasin` |
| `$0316` | `cbinv` | `timb` | `$0326` | `ibsout` | `nbsout` |
| `$0318` | `nminv` | `nnmi` | `$0328` | `istop` | `nstop` |
| `$031A` | `iopen` | `nopen` | `$032A` | `igetin` | `ngetin` |
| `$031C` | `iclose` | `nclose` | `$032C` | `iclall` | `nclall` |
| `$031E` | `ichkin` | `nchkin` | `$032E` | `usrcmd` | `timb` |
| `$0320` | `ickout` | `nckout` | `$0330` | `iload` | `nload` |
| `$0322` | `iclrch` | `nclrch` | `$0332` | `isave` | `nsave` |

## 3. Low-level bus routines (`serial4.0.s`, segment `SERIAL`, `$ED09-$EEBA`)

Convention in this table: **C=0 on return means no KERNAL error**. A bus error is reported only in ST
(`status`). Interrupts are disabled with `SEI` inside the routines and re-enabled with `CLI`, so an
interrupt-disabled caller **will get interrupts enabled** on return (except where noted).

| Routine (addr) | In | Out | Registers | Behaviour and side effects |
|---|---|---|---|---|
| `talk` (`$ED09`) | A = device | ATN left asserted | A clobbered, X/Y kept | `ORA #$40`; the `.byt $2c` (BIT abs) swallows `ORA #$20` of `listn`, so execution continues at `JSR rsp232`, then `list1`. Same RS-232 protection as `listn`. |
| `listn` (`$ED0C`) | A = device | ATN left asserted | A clobbered | `ORA #$20`; `rsp232`; falls into `list1`. |
| `list1` (`$ED11`) | A = command byte | ATN asserted | A clobbered | Pushes A. If `c3p0` bit 7 is set: sets `r2d2` bit 7, sends the buffered byte with EOI through `isour`, then `LSR c3p0` and `LSR r2d2` to clear both. Pulls A into `bsour`, `SEI`, `datahi`; if A = `$3F` (unlisten) also `clkhi`. Asserts ATN (`list5`), then falls into `isoura`. |
| `isoura` (`$ED36`) | `bsour` | ST updated | A clobbered | `SEI`, `clklo`, `datahi`, `w1ms` (1 ms so devices see ATN first), falls into `isour`. |
| `isour` (`$ED40`) | `bsour`, `r2d2` bit 7 = EOI | C=0 on return, ST | A clobbered | `SEI`. Checks DATA is held low by a listener, else error `nodev` (ST `$80`). `clkhi`. With EOI set, waits for DATA to go high and low again (EOI acknowledge, unbounded). Waits for DATA high (unbounded), `clklo`. Sends 8 bits LSB first with 4 NOPs between clock edges. After the last bit it starts CIA1 timer B for about 1 ms and waits for DATA low; on timer expiry: `frmerr` (ST `$03`). On success: `CLI`, `RTS`. |
| `nodev`/`frmerr`/`csberr` (`$EDAD`/`$EDB0`/`$EDB2`) | - | ST OR `$80`, `$03` or `A` | A clobbered | Shared tail: `udst` (OR into ST), `CLI`, `CLC`, then branch to `dlabye`, which releases ATN, waits, releases CLK and DATA. Control returns to the **caller of `isour`**, with C=0 and an error only in ST. |
| `secnd` (`$EDB9`) | A = SA with `$60`/`$F0` bits | ATN released | A clobbered | `bsour` = A, `isoura`, then falls into `scatn`. |
| `scatn` (`$EDBE`) | - | ATN released | A clobbered | `d2pra` AND `#$F7`. |
| `tksa` (`$EDC7`) | A = SA | CLK high, DATA low | A clobbered | `bsour` = A, `isoura`, then `tkatn`. |
| `tkatn` (`$EDCC`) | - | turnaround done | A clobbered | `SEI`, `datalo`, `scatn`, `clkhi`, wait until the talker pulls CLK low (**unbounded** loop `tkatn1`), `CLI`. Used by `tksa` and by `nchkin` for the no-secondary-address case. |
| `ciout` (`$EDDD`) | A = byte | C=0 | A kept | If `c3p0` bit 7 is clear: set it and buffer A in `bsour`. Otherwise `isour` sends the **previous** byte (A saved and restored) and A becomes the new buffered byte. The last byte stays in the buffer until `listn`/`unlsn` (`list1`) flushes it with EOI. |
| `untlk` (`$EDEF`) | - | lines released | A clobbered | `SEI`, `clklo`, assert ATN, A = `$5F`; the `.byt $2c` skips `unlsn`'s `LDA #$3F`, so it continues at `JSR list1`, then `dlabye`. See note below. |
| `unlsn` (`$EDFE`) | - | lines released | A clobbered (`$3F`), X kept | A = `$3F`, `list1`, then `dlabye`. |
| `dlabye` (`$EE03`) | - | all lines released | A clobbered, X kept | `scatn`, 60 us delay (`dladlh` saves X in A and restores it), `clkhi`, `jmp datahi`. |
| `acptr` (`$EE13`) | - | A = byte, C=0, ST | X and Y kept | `SEI`. `count` = 0, `clkhi`, wait for CLK high (**unbounded** `acp00a`). Sets CIA1 timer B (`d1t2h` = 1, 256 us), `datahi`. In the wait loop: timer expiry first time means EOI: `datalo`, `clkhi`, ST OR `$40`, `count`++, loop to `eoiacp`. A second expiry stores ST `$02` (read timeout) via `csberr` and returns without data (A = 2). Otherwise shifts in 8 bits into `bsour1` (with debounce), then `datalo`; if ST bit 6 is set also `dladlh`. `CLI`. |

Note on `untlk`: `list1` sends `$5F` (untalk) the same way as any command byte. A is not `$3F`, so
`list1` skips its `clkhi`. Any buffered output byte is flushed with EOI first, as for `unlsn`.

### EOI

- **Send:** `list1` sets `r2d2` bit 7 for the buffered last byte; `isour` then waits for DATA to rise and fall (the receiver's EOI acknowledge) before sending bit 0. There is no time-out on those waits.
- **Receive:** `acptr` treats a 256 us wait for CLK as EOI. It pulls DATA low (`datalo`), then `clkhi`, sets ST `$40` via `udst`, and re-enters `eoiacp`. `dladlh` is called only after the byte is received, and only when ST bit 6 is set. `LOAD`, `BASIN` and `GETIN` read ST bit 6 to detect the last byte.

### Timing and IRQ/NMI interactions

- Both `isour` and `acptr` run with interrupts disabled (`SEI`). Timing-critical sections are the bit loops; interrupts are enabled again only at the exit (`CLI`), including the error exits. Callers that need interrupts disabled across a bus call lose that on return.
- `isour` and `acptr` read `d1icr` to clear the timer-B flag. Reading the ICR clears **all** pending CIA1 flags, so a CIA1 interrupt (for example the timer A tick) pending while `SEI` is set can be cleared unseen. Stock side effect to keep in mind for jiffy code.
- `talk` and `listn` both call `rsp232` first. If `enabl` (`$02A1`) is non-zero it waits until `enabl` bits 0-1 clear, writes `$10` to `d2icr` (disables the RS-232 NMI enable) and clears `enabl`. The NMI handler `nnmi` (`rs232nmi.s`) writes `d2icr` and uses CIA2; the serial lines share CIA2 port A, so RS-232 and IEC cannot be active together.
- `nmi` (`$FE43`) is `SEI` then `JMP (nminv)`; the default target is `nnmi`; `rsp232` turns off the RS-232 NMI sources before ATN is asserted. Other NMI sources are not masked by the bus code.
- The IRQ vector `$FFFE` points to `puls` (`$FF48`) in `irqfile.s`: saves A, X, Y, then `JMP (cbinv)` for BRK or `JMP (cinv)` for IRQ. Bus routines do not touch `cinv`.
- `settmo` (`$FE21`) only stores A to `timout` (`$0285`). The stock bus code uses CIA timer waits, not `timout`.

## 4. Channel and file routines

### Secondary address bytes

| Where | Value | Meaning |
|---|---|---|
| `nopen` | `sa` OR `$60` | stored in `sa` and in `sat` |
| `openi` | `sa` OR `$F0` | OPEN command sent after LISTEN |
| `nload` | `sa` = `$60` | data channel for reading |
| `nsave` | `sa` = `$61` | data channel for writing |
| `clsei` | (`sa` AND `$EF`) OR `$E0` | CLOSE command |
| device byte | `$20` + device, `$40` + device | LISTEN, TALK; `$3F` UNLISTEN, `$5F` UNTALK |

If `sa` bit 7 is set (SETLFS with SA = $FF), the code sends no secondary address (`openi`, `clsei`, `nchkin`, `nckout`).

### Routine summary

| Routine (addr) | In | Out | Bus sequence and side effects |
|---|---|---|---|
| `openi` (`$F3D5`, in `open.s`) | `la`, `fa`, `sa`, `fnlen`, `fnadr` | C=0 | Returns at once (C=0 via `op175`) if `sa` bit 7 is set or `fnlen` = 0. Else clears ST, `listn`, `secnd` (`sa` OR `$F0`). If ST bit 7 is set: pops **two return addresses** (the caller's and its caller's) and jumps to `error5` (device not present): this returns straight to the user program. Sends the name with `ciout`, then `cunlsn` (`unlsn`, `CLC`, `RTS`). |
| `nopen` (`$F34A`) | `la`, `fa`, `sa` | C=0 or error | Errors: `error6` LA = 0, `error2` already open, `error1` 10 files. Records the file in the tables, then for device >= 4 `openi`. |
| `nclose` (`$F291`) | A = logical file | C=0 | Not found: C=0, no bus traffic. Device >= 4: `clsei`. Always removes the table entry (`jxrmv`). |
| `clsei` (`$F642`) | `fa`, `sa` | C=0 | If `sa` bit 7 is clear: `listn`, `secnd` (close command), `cunlsn`. Else no bus traffic. Used by `nload`, `nsave`, `break` and `nclose`. |
| `nchkin` (`$F20E`) | X = logical file | C=0, `dfltn` = device | Device >= 4: `talk`, then `tksa` (or `tkatn` when `sa` bit 7 set). Then ST bit 7 set: `error5`. |
| `nckout` (`$F250`) | X = logical file | C=0, `dflto` = device | Device >= 4: `listn`, then `secnd` (or `scatn` when `sa` bit 7 set). Then ST bit 7 set: `error5`. |
| `nclrch` (`$F333`) | - | `dflto` = 3, `dfltn` = 0 | If `dflto` >= 4: `unlsn`. If `dfltn` >= 4: `untlk`. Called by `nstop` on STOP and by the error handler. |
| `nclall` (`$F32F`) | - | as `nclrch` | `ldtnd` = 0, falls into `nclrch`. Bus files are **not** closed on the drive. |
| `nbasin` (`$F157`) | `dfltn` >= 4 | A, C | If ST is not zero, returns A = `$0D`, C=0 (no bus read). Otherwise `JMP acptr`. Note the ST test is on all bits, so a read timeout (bit 1) also ends input. |
| `ngetin` (`$F13E`) | `dfltn` >= 4 | A, C | Falls into `nbasin` (same path). |
| `nbsout` (`$F1CA`) | A, `dflto` >= 4 | A kept, C=0 | `JMP ciout`. No error check: the status is in ST. |
| `nload` (`$F4A5`) | A = 0 load, else verify; X/Y = address if `sa` = 0; `fa`, `fnlen`, `sa` | X/Y = end + 1, C, A | See section 4.1. |
| `nsave` (`$F5ED`) | A = pointer to start in zero page, X/Y = end + 1 (via `savesp`) | C, A | See section 4.2. |
| `setlfs`/`setnam`/`readss` (`$FE00`/`$FDF9`/`$FE07`; `READST` jump-table entry `$FFB7`) | | | Store/read `la, fa, sa` / `fnlen, fnadr` / ST. `readss` clears RS-232 status on read when `fa` = 2. |
| `udst` (`$FE1C`) | A | ST | `ORA status`, `STA status`. Used for error bits. |

### 4.1 LOAD (`nload`, `load.s`)

1. `verck` = A; ST = 0. `fa` = 0 or 3 -> `error9` (bad device). `fa` < 3 -> tape path (not covered).
2. `fnlen` = 0 -> `error8` (missing file name). Saves old `sa` in X, `luking` prints "SEARCHING" when `msgflg` bit 7 is set, `sa` = `$60`, `openi`.
3. `talk`, `tksa` (using `sa` = `$60`).
4. `acptr` -> `eal`. If ST bit 1 after the first byte (file not found; bit 1 shifts out into C via two LSRs, i.e. ST bit 1 or `$02` timeout) -> `error4` (`ld90`). `acptr` -> `eah`.
5. If the saved `sa` was 0, `eal/eah` = `memuss`. `loding` prints LOADING/VERIFYING.
6. Loop (`ld40`): clear ST bit 1; `stop` (STOP key -> `break`: `clsei`, A = 0, C=1); `acptr`; if timeout (ST bit 1) repeat; verify compares with `(eal),y` (mismatch sets ST `$10`; the stored value is not written); else store. Increment `eal/eah`. Loop until ST bit 6 (EOI).
7. `untlk`, `clsei`, then X/Y = `eal/eah` and C=0 (`ld180`).

Error exits: `error4` returns C=1, A=4. `error5` from `openi`: C=1, A=5, back to the user program (double pop). STOP: C=1, A=0.

The loop uses the whole chain `stop` -> `nstop` -> `clrch` when the STOP key is down, so an abort sends UNLISTEN/UNTALK first, then `clsei`.

### 4.2 SAVE (`nsave`, `save.s`)

`savesp` copies the end address to `eal/eah` and the start (from zero page, pointer in A) to `stal/stah`; `save` jumps through `isave`. Checks: `fa` 0 or 3 -> `error9`; `fnlen` = 0 -> `error8`. `sa` = `$61`, `openi`, `saving` (prints "SAVING"), `listn`, `secnd`, then `ciout` for the two address bytes (`sal`, `sah`), then the data loop: `cmpste` (start vs end; end is exclusive), `ciout`, `stop`, `incsal`. On STOP: `break` (`clsei`, A=0, C=1). At the end: `unlsn`, then `clsei`. Success: C=0.

The last data byte stays buffered in `bsour` and is flushed with EOI by `unlsn` -> `list1`.

With `-D JIFFY_SEND` (KERNAL-021/023) these `ciout` calls reach the fast-send fork unchanged, so SAVE needs no hook of its own; see the SAVE section of [IEC_SEND.md](IEC_SEND.md). The only visible difference is that the fast path's scratch bytes `$0334-$033E` are not the caller's data if the source range covers them. A STOP in the loop still ends in `break` (`clsei`, A = 0, C = 1), which re-enables IRQs, and BASIC aborts the rest of the line with `?BREAK ERROR`.

## 5. Error handling

`errorhandler.s` (`$F6ED`): `error1`-`error9` set A = 1..9 and join one tail. The tail pushes A, calls `clrch` (`UNLISTEN`/`UNTALK` through `nclrch`), prints "I/O ERROR #n" if `msgflg` bit 6 is set, pulls A and returns with **C=1** (`erexit`).

| Code | Entry | Cause on the bus path |
|---|---|---|
| 1 | `error1` | too many files (`nopen`) |
| 2 | `error2` | file already open |
| 3 | `error3` | file not open (`nchkin`, `nckout`) |
| 4 | `error4` | file not found (`nload`) |
| 5 | `error5` | device not present: ST bit 7 after `listn`/`talk` in `openi`, `nchkin`, `nckout` |
| 6 | `error6` | not input file |
| 7 | `error7` | not output file |
| 8 | `error8` | missing file name (`nload`, `nsave`) |
| 9 | `error9` | bad device number |

Bus-level errors (ST only, no C=1): `$80` device not present (`nodev`), `$03` framing error / write timeout (`frmerr`), `$02` read timeout (`acptr`), `$40` EOI (not an error).

## 6. Standard IEC fallback paths

A jiffy extension has to keep these working for non-jiffy devices:

| Path | Where | What stays stock |
|---|---|---|
| Device detection | `nodev` in `isour` | ST bit 7 after the first byte after ATN: no DATA response means no device. |
| Command bytes | `list1`, `isoura`, `tksa` | ATN-framed bytes must keep the standard timing (about 1 ms ATN setup, 8-bit loop). |
| Byte send | `isour` | Standard handshake, including EOI wait. |
| Byte receive | `acptr` | 256 us EOI time-out. |
| End of transfer | `unlsn`, `untlk` | `$3F`, `$5F`, then `dlabye`. |
| LOAD / SAVE | `nload`, `nsave` | `acptr`/`ciout` loops reachable through `iload`/`isave`. |
| Channel set-up | `nchkin`, `nckout` | `talk`/`tksa`, `listn`/`secnd`. |

## 7. Candidate hook points for extensions

Ordered from least to most invasive. None is implemented here.

1. `iload` (`$0330`) / `isave` (`$0332`): replace LOAD / SAVE completely. A handler can detect a jiffy-capable device and otherwise `JMP nload`/`nsave` (stock). The stock routines are at `$F4A5` and `$F5ED`.
2. `iopen`, `iclose`, `ichkin`, `ickout`, `iclrch`, `ibasin`, `ibsout`: per-channel hooks. The stock targets are the `nXXXX` labels in section 2.
3. `acptr` and `ciout` are reached through fixed jump-table entries and are also called directly inside the KERNAL (`nload`, `nbasin`, `nbsout`, `nsave`, `openi`). A change there needs a config guard in `serial4.0.s` (see AGENTS.md rule on original sources).
4. ROM space: segments in `rom.cfg` are padded with `$AA`; the ROM must stay 8,192 bytes. Free space is measured in [ROM_BUDGET.md](ROM_BUDGET.md): there is none.

## 8. Verification

Claims were checked against the source and the link map generated by `make`:

- Label addresses in this document match `rom.txt`. That file lists both BASIC and KERNAL labels, so names such as `count` and `verck` appear twice (`$0B`/`$0A` from `basic/declare.s`, `$A5`/`$93` from `kernal/declare.s`). The KERNAL values are the ones used here; the bus code in `serial4.0.s` and `load.s` is assembled against `kernal/declare.s`.
- Zero-page layout matches `declare.s`; `status`, `c3p0`, `bsour`, `r2d2`, `bsour1`, `count`, `sal`, `eal`, `fnlen`, `la`, `sa`, `fa`, `fnadr`, `stal`, `memuss` and `timout` addresses match `rom.txt`.
- The stock quirks (LOAD returns ST `$40`, VERIFY mismatch ST `$50`, device not present A=5) follow from sections 4.1, 4.2 and 5, and agree with [STOCK_QUIRKS.md](STOCK_QUIRKS.md).
- `git diff` for this change touches only `docs/`; `make` output is unchanged.

## See also

Peripheral side of the bus: [MEATLOAF_PROTOCOL.md](MEATLOAF_PROTOCOL.md), [MEATLOAF_TEST_PLAN.md](MEATLOAF_TEST_PLAN.md).

## JiffyDOS detection splices (KERNAL-018)

Built only with `-D JIFFY_DETECT` (`make jiffy-config`); STOCK is byte-identical (sha256 baseline).

| Stock site (`kernal/serial4.0.s`) | Stock code | JIFFY_DETECT code |
|---|---|---|
| `noeoi`, $ED5F | `jsr clklo` | `jsr JD_CAP` (stash BSOUR in PRTY $9B, then `jmp clklo`) |
| `isr01` loop end, $ED8E | `dec count / bne isr01` | `jmp JD_LOOPCHK / nop` (decrement, probe before last bit of TALK/LISTEN under ATN) |
| `dlabye`, $EE03 | `jsr scatn` | `jsr JD_RELEASE` (clear JFLAG bit 7, `jmp scatn`) |

Contract: command bytes stay standard IEC; the probe polls DATA IN for `JD_WINDOW` iterations (bounded, also when
DATA is stuck low); X/Y are preserved (LOAD keeps the SA/reloc flag in X); the capability flag (JFLAG $9E bit 7) is
re-evaluated at every TALK/LISTEN and cleared on UNTALK/UNLISTEN/bus errors, never cached per device.
Tests: `test/test_jiffy_detect.py` (host, real ROM image), `test/test_jiffy_detect_vice.py` (VICE; JiffyDOS-drive
case SKIPPED without `JIFFY_DRIVE_ROM`). Not covered: real JiffyDOS drive and Meatloaf hardware (T-DET-1, T-DET-4);
`JD_WINDOW=$30` is still the uncalibrated upstream value.
