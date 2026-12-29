# Stock memory map

Recorded from the unmodified build (`rom.cfg`, `build/baseline/rom.map`). `make baseline` regenerates
the segment table in `build/baseline/memory-map.txt` and fails if a segment does not start where
`rom.cfg` says.

## ROM windows

| Range | Content | File |
|---|---|---|
| `$A000-$BFFF` | BASIC V2 (901226-01), 8,192 bytes | `basic.bin` |
| `$E000-$FFFF` | KERNAL (901227-03), 8,192 bytes | `kernal.bin` |

Checksum byte: BASIC `$A0` sum, adjusted at offset `$1F52` (old algorithm, file byte `$EC`);
KERNAL `$E0` sum, adjusted at offset `$04AC` (new algorithm, file byte `$81`).

## RAM areas used by the ROMs

| Range | Segment | Use |
|---|---|---|
| `$0000-$008F` | ZPBASIC | BASIC zero page |
| `$0090-$00FF` | ZPKERNAL | KERNAL zero page |
| `$00FF-$0100` | STRTMP | BASIC string temp (overlaps the end of ZPKERNAL) |
| `$0100` | STACK | stack area (first byte used) |
| `$0200-$02A6` | KVAR | KERNAL variables |
| `$0300-$0312` | BVECTORS | BASIC vectors |
| `$0314-$0333` | KVECTORS | KERNAL vectors |

## KERNAL ROM segments

| Range | Segment |
|---|---|
| `$E000-$E4B6` | HIBASIC (BASIC part in the KERNAL ROM) |
| `$E4B7-$E4FF` | KPATCH |
| `$E500-$ED08` | EDITOR |
| `$ED09-$EEBA` | SERIAL |
| `$EEBB-$F0BC` | RS232 |
| `$F0BD-$F13D` | MESSAGES |
| `$F13E-$F69A` | CHANNEL |
| `$F69B-$F6EC` | TIME |
| `$F6ED-$F72B` | ERROR |
| `$F72C-$FCE1` | TAPE |
| `$FCE2-$FE42` | INIT |
| `$FE43-$FF42` | RS232NMI |
| `$FF43-$FF7F` | IRQFILE |
| `$FF80-$FFF9` | JMPTBL (jump table from `$FF81`) |
| `$FFFA-$FFFF` | VECTORS (NMI `$FE43`, RESET `$FCE2`, IRQ `$FF48`) |

Unused bytes in each area are filled with `$AA`.

## Conventions of this map

Status: this file is the ownership map for KERNAL-013. Rows under *Stock inventory* are derived from
`basic/declare.s`, `kernal/declare.s`, `rom.cfg` and the assembled `rom.txt`; `tools/check-memory-map.py`
(`make memmap-check`) verifies each row. Rows under *Additions for this ROM* are **proposed**: no
`kernal/jiffy/` code exists yet, and the addresses come from `docs/JIFFY_EXTRACTION.md` §2.2/§4.

Table rules (checked): the first cell is `$ADDR` or `$START-$END`; **Size** equals the range length; every
name in **Symbol** is a label in `rom.txt` at the start address; two rows never overlap. Several names in one
cell separated by `/` are aliases of one location (same address, different subsystem).

Lifetime terms:

| Term | Meaning |
|---|---|
| permanent | Holds state for the whole session (set at reset or by OPEN, read at any time). |
| init | Written at reset/RESTOR, not changed afterwards in normal use. |
| statement | Valid inside one BASIC statement or expression evaluation. |
| operation | Valid inside one KERNAL call or channel operation (OPEN, LOAD, SAVE, CHRIN...). |
| irq / nmi | Valid inside one interrupt handler call. |
| until CLOSE | Valid from OPEN of a file or channel until its CLOSE (or CLALL). |

Owner "alias" in the Notes column means the location is deliberately shared between subsystems; all users
are listed in **Symbol**.

## Stock inventory

### Zero page, BASIC (`$00-$8F`, segment ZPBASIC)

| Address | Size | Symbol | Owner | Lifetime | Notes |
|---|---|---|---|---|---|
| `$0000-$0002` | 3 | `blank0` | CPU | permanent | `$00` 6510 data-direction register, `$01` 6510 port (banking, tape motor/sense), `$02` unused. Application banking must preserve bit patterns the ROM expects |
| `$0003-$0004` | 2 | `adray1` | BASIC | statement | Vector for float to integer conversion |
| `$0005-$0006` | 2 | `adray2` | BASIC | statement | Vector for integer to float conversion |
| `$0007` | 1 | `charac`/`integr` | BASIC | statement | Search character; alias of integer temp |
| `$0008` | 1 | `endchr` | BASIC | statement | Scan terminator |
| `$0009` | 1 | `trmpos` | BASIC | permanent | Cursor column for TAB/SPC/POS |
| `$000A` | 1 | `verck` | BASIC | operation | LOAD/VERIFY flag set by BASIC, passed to KERNAL |
| `$000B` | 1 | `count` | BASIC | statement | Input buffer index; BASIC name, KERNAL `count` is `$A5` |
| `$000C` | 1 | `dimflg` | BASIC | statement | DIM flag |
| `$000D` | 1 | `valtyp` | BASIC | statement | Type flag: `$FF` string, `$00` numeric |
| `$000E` | 1 | `intflg` | BASIC | statement | Integer flag |
| `$000F` | 1 | `dores`/`garbfl` | BASIC | statement | DATA scan / garbage-collect flag, quote flag |
| `$0010` | 1 | `subflg` | BASIC | statement | Subscript/FNX flag |
| `$0011` | 1 | `inpflg` | BASIC | statement | INPUT/GET/READ flag |
| `$0012` | 1 | `domask`/`tansgn` | BASIC | statement | Comparison mask / TAN sign |
| `$0013` | 1 | `channl` | BASIC | permanent | Current I/O channel (`CMD`) |
| `$0014-$0015` | 2 | `linnum`/`poker` | BASIC | statement | Line number / POKE address |
| `$0016` | 1 | `temppt` | BASIC | statement | Temporary string descriptor stack pointer |
| `$0017-$0018` | 2 | `lastpt` | BASIC | statement | Last temporary string pointer |
| `$0019-$0021` | 9 | `tempst` | BASIC | statement | Temporary string descriptor stack |
| `$0022-$0023` | 2 | `index`/`index1` | BASIC | statement | General indirect pointer |
| `$0024-$0025` | 2 | `index2` | BASIC | statement | General indirect pointer |
| `$0026` | 1 | `resho` | BASIC | statement | Multiplication result, high |
| `$0027` | 1 | `resmoh` | BASIC | statement | Multiplication result |
| `$0028` | 1 | `resmo`/`addend` | BASIC | statement | Multiplication result |
| `$0029` | 1 | `reslo` | BASIC | statement | Multiplication result, low |
| `$002A` | 1 | | BASIC | statement | Unnamed spare byte of the result field |
| `$002B-$002C` | 2 | `txttab` | BASIC | permanent | Start of BASIC text (`$0801`) |
| `$002D-$002E` | 2 | `vartab` | BASIC | permanent | Start of variables |
| `$002F-$0030` | 2 | `arytab` | BASIC | permanent | Start of arrays |
| `$0031-$0032` | 2 | `strend` | BASIC | permanent | End of arrays |
| `$0033-$0034` | 2 | `fretop` | BASIC | permanent | Bottom of string storage |
| `$0035-$0036` | 2 | `frespc` | BASIC | statement | Temporary string pointer |
| `$0037-$0038` | 2 | `memsiz` | BASIC | permanent | Top of BASIC memory (KERNAL `memsiz` is `$0283`) |
| `$0039-$003A` | 2 | `curlin` | BASIC | permanent | Current line number (`$FF` in high byte = direct mode) |
| `$003B-$003C` | 2 | `oldlin` | BASIC | permanent | Line number at STOP/CONT |
| `$003D-$003E` | 2 | `oldtxt` | BASIC | permanent | Text pointer at STOP/CONT |
| `$003F-$0040` | 2 | `datlin` | BASIC | statement | Current DATA line |
| `$0041-$0042` | 2 | `datptr` | BASIC | statement | Current DATA pointer |
| `$0043-$0044` | 2 | `inpptr` | BASIC | statement | INPUT source pointer |
| `$0045-$0046` | 2 | `varnam` | BASIC | statement | Current variable name |
| `$0047-$0048` | 2 | `fdecpt`/`varpnt` | BASIC | statement | Variable pointer / number formatting pointer |
| `$0049-$004A` | 2 | `forpnt`/`lstpnt`/`andmsk` | BASIC | statement | FOR/NEXT, LET pointers, AND/OR masks |
| `$004B-$004C` | 2 | `opptr`/`vartxt` | BASIC | statement | Operator table pointer |
| `$004D` | 1 | `opmask` | BASIC | statement | Comparison mask |
| `$004E-$004F` | 2 | `defpnt`/`grbpnt`/`tempf3` | BASIC | statement | FN pointer, garbage-collect pointer |
| `$0050-$0051` | 2 | `dscpnt` | BASIC | statement | Descriptor pointer |
| `$0052` | 1 | | BASIC | statement | Unnamed spare |
| `$0053` | 1 | `four6` | BASIC | statement | Garbage collect step size |
| `$0054` | 1 | `jmper` | BASIC | permanent | `JMP` opcode of the function dispatch |
| `$0055` | 1 | `size` | BASIC | statement | Descriptor size |
| `$0056` | 1 | `oldov` | BASIC | statement | Overflow temp |
| `$0057` | 1 | `tempf1` | BASIC | statement | Temporary FAC |
| `$0058-$0059` | 2 | `arypnt`/`highds` | BASIC | statement | Array/move pointer |
| `$005A-$005B` | 2 | `hightr` | BASIC | statement | Move pointer |
| `$005C` | 1 | `tempf2` | BASIC | statement | Temporary FAC |
| `$005D-$005E` | 2 | `deccnt`/`lowds` | BASIC | statement | Decimal counter, move pointer |
| `$005F` | 1 | `dptflg`/`grbtop`/`lowtr` | BASIC | statement | Decimal point flag, move pointer |
| `$0060` | 1 | `expsgn` | BASIC | statement | Exponent sign |
| `$0061` | 1 | `fac`/`facexp`/`dsctmp` | BASIC | statement | FAC exponent (also string descriptor) |
| `$0062` | 1 | `facho` | BASIC | statement | FAC mantissa |
| `$0063` | 1 | `facmoh` | BASIC | statement | FAC mantissa |
| `$0064` | 1 | `facmo`/`indice` | BASIC | statement | FAC mantissa |
| `$0065` | 1 | `faclo` | BASIC | statement | FAC mantissa |
| `$0066` | 1 | `facsgn` | BASIC | statement | FAC sign |
| `$0067` | 1 | `sgnflg`/`degree` | BASIC | statement | Series counter |
| `$0068` | 1 | `bits` | BASIC | statement | Overflow bits |
| `$0069` | 1 | `argexp` | BASIC | statement | ARG exponent |
| `$006A` | 1 | `argho` | BASIC | statement | ARG mantissa |
| `$006B` | 1 | `argmoh` | BASIC | statement | ARG mantissa |
| `$006C` | 1 | `argmo` | BASIC | statement | ARG mantissa |
| `$006D` | 1 | `arglo` | BASIC | statement | ARG mantissa |
| `$006E` | 1 | `argsgn` | BASIC | statement | ARG sign |
| `$006F` | 1 | `arisgn`/`strngi` | BASIC | statement | Sign comparison result |
| `$0070` | 1 | `facov` | BASIC | statement | FAC rounding byte |
| `$0071-$0072` | 2 | `fbufpt`/`bufptr`/`strng2`/`polypt`/`curtol` | BASIC | statement | Pointer into the number or input buffer |
| `$0073-$0078` | 6 | `chrget` | BASIC | permanent | CHRGET routine copied into RAM at reset; self-modifying |
| `$0079` | 1 | `chrgot` | BASIC | permanent | CHRGOT entry point inside the copied routine |
| `$007A-$007F` | 6 | `txtptr` | BASIC | permanent | Text pointer, in the copied CHRGET (operand at `$7A/$7B`) |
| `$0080-$0089` | 10 | `qnum` | BASIC | permanent | Numeric scratch (10 bytes), also reused by the CHRGET number test|
| `$008A` | 1 | `chrrts` | BASIC | permanent | RTS of CHRGET |
| `$008B-$008F` | 5 | `rndx` | BASIC | permanent | RND seed |

### Zero page, KERNAL (`$90-$FF`, segment ZPKERNAL)

Tape, RS232 and IEC code reuse the same cells in different phases. A location listed with several names
is an **alias**: only one of the subsystems may be active at a time.

| Address | Size | Symbol | Owner | Lifetime | Notes |
|---|---|---|---|---|---|
| `$0090` | 1 | `status` | KERNAL I/O | permanent | `ST` status byte |
| `$0091` | 1 | `stkey` | KERNAL | irq | STOP key flag, set by keyboard scan |
| `$0092` | 1 | `svxt` | KERNAL tape | operation | Temporary (tape timing constant) |
| `$0093` | 1 | `verck` | KERNAL I/O | operation | LOAD (0) or VERIFY flag; separate from BASIC `$0A` |
| `$0094` | 1 | `c3p0` | KERNAL IEC | operation | Deferred-character flag for serial output |
| `$0095` | 1 | `bsour` | KERNAL IEC | operation | Deferred character |
| `$0096` | 1 | `syno` | KERNAL tape | operation | Cassette sync number |
| `$0097` | 1 | `xsav` | KERNAL editor | operation | Temporary in CHRIN |
| `$0098` | 1 | `ldtnd` | KERNAL I/O | permanent | Number of open files |
| `$0099` | 1 | `dfltn` | KERNAL I/O | permanent | Default input device |
| `$009A` | 1 | `dflto` | KERNAL I/O | permanent | Default output device |
| `$009B` | 1 | `prty` | KERNAL tape | operation | Tape parity |
| `$009C` | 1 | `dpsw` | KERNAL tape | operation | Tape dipole switch |
| `$009D` | 1 | `msgflg` | KERNAL I/O | permanent | Message flag (`$80` direct, `$40` error only) |
| `$009E` | 1 | `t1`/`ptr1` | KERNAL tape, RS232 | operation | Tape pass 1 error index and temp; byte handed to `casout`/RS232 output. **Stock-owned**: not free for other subsystems, see *Additions* |
| `$009F` | 1 | `t2`/`ptr2`/`tmpc` | KERNAL tape | operation | Tape pass 2 index, temp |
| `$00A0-$00A2` | 3 | `time` | KERNAL | irq | Jiffy clock (TI), incremented by the IRQ |
| `$00A3` | 1 | `r2d2`/`pcntr` | KERNAL IEC, tape | operation | IEC EOI flag (bit 7) / tape counter. `r2d2` is read by the jiffy send |
| `$00A4` | 1 | `bsour1`/`firt` | KERNAL IEC, tape | operation | IEC temp / tape temp |
| `$00A5` | 1 | `count`/`cntdn` | KERNAL IEC, tape | operation | IEC bit counter / tape sync countdown |
| `$00A6` | 1 | `bufpt` | KERNAL tape | operation | Tape buffer index |
| `$00A7` | 1 | `inbit`/`shcnl` | KERNAL RS232, tape | nmi | RS232 received bit / tape short count |
| `$00A8` | 1 | `bitci`/`rer` | KERNAL RS232, tape | nmi | RS232 receive bit count / tape read error |
| `$00A9` | 1 | `rinone`/`rez` | KERNAL RS232, tape | nmi | RS232 start-bit flag / tape zero flag |
| `$00AA` | 1 | `ridata`/`rdflg` | KERNAL RS232, tape | nmi | RS232 receive byte / tape read mode |
| `$00AB` | 1 | `riprty`/`shcnh` | KERNAL RS232, tape | nmi | RS232 receive parity / tape short count high |
| `$00AC-$00AD` | 2 | `sal` | KERNAL I/O | operation | Start address (SAVE/LOAD, tape) |
| `$00AE-$00AF` | 2 | `eal` | KERNAL I/O | operation | End address, LOAD store pointer |
| `$00B0` | 1 | `cmp0` | KERNAL tape | operation | Tape timing constant |
| `$00B1` | 1 | `temp` | KERNAL tape | operation | Temporary |
| `$00B2-$00B3` | 2 | `tape1` | KERNAL tape | operation | Tape buffer pointer (`$033C`) |
| `$00B4` | 1 | `bitts`/`snsw1` | KERNAL RS232, tape | nmi | RS232 transmit bit count / tape sense |
| `$00B5` | 1 | `nxtbit`/`diff` | KERNAL RS232, tape | nmi | RS232 next bit to send / tape temp |
| `$00B6` | 1 | `rodata`/`prp` | KERNAL RS232, tape | nmi | RS232 transmit byte / tape temp |
| `$00B7` | 1 | `fnlen` | KERNAL I/O | operation | File name length |
| `$00B8` | 1 | `la` | KERNAL I/O | operation | Current logical file |
| `$00B9` | 1 | `sa` | KERNAL I/O | operation | Current secondary address |
| `$00BA` | 1 | `fa` | KERNAL I/O | operation | Current device number |
| `$00BB-$00BC` | 2 | `fnadr` | KERNAL I/O | operation | File name pointer |
| `$00BD` | 1 | `roprty`/`ochar` | KERNAL RS232, tape | nmi | RS232 transmit parity / tape output char |
| `$00BE` | 1 | `fsblk` | KERNAL tape | operation | Tape blocks remaining |
| `$00BF` | 1 | `mych` | KERNAL tape | operation | Tape input byte |
| `$00C0` | 1 | `cas1` | KERNAL tape | permanent | Cassette motor interlock |
| `$00C1-$00C2` | 2 | `stal`/`tmp0` | KERNAL I/O | operation | Save start, temporary |
| `$00C3-$00C4` | 2 | `memuss`/`tmp2` | KERNAL I/O | operation | LOAD address when SA is 0/1, temporary |
| `$00C5` | 1 | `lstx` | KERNAL editor | irq | Last key matrix index |
| `$00C6` | 1 | `ndx` | KERNAL editor | permanent | Keyboard queue length |
| `$00C7` | 1 | `rvs` | KERNAL editor | permanent | Reverse flag |
| `$00C8` | 1 | `indx` | KERNAL editor | permanent | End of logical line |
| `$00C9` | 1 | `lsxp` | KERNAL editor | permanent | Input start row |
| `$00CA` | 1 | `lstp` | KERNAL editor | permanent | Input start column |
| `$00CB` | 1 | `sfdx` | KERNAL editor | irq | Current key code |
| `$00CC` | 1 | `blnsw` | KERNAL editor | permanent | Cursor blink enable |
| `$00CD` | 1 | `blnct` | KERNAL editor | irq | Blink countdown |
| `$00CE` | 1 | `gdbln` | KERNAL editor | permanent | Character under cursor |
| `$00CF` | 1 | `blnon` | KERNAL editor | permanent | Cursor currently shown |
| `$00D0` | 1 | `crsw` | KERNAL editor | permanent | Input from keyboard or screen |
| `$00D1-$00D2` | 2 | `pnt` | KERNAL editor | permanent | Current screen line address |
| `$00D3` | 1 | `pntr` | KERNAL editor | permanent | Cursor column |
| `$00D4` | 1 | `qtsw` | KERNAL editor | permanent | Quote mode |
| `$00D5` | 1 | `lnmx` | KERNAL editor | permanent | Maximum column of the line |
| `$00D6` | 1 | `tblx` | KERNAL editor | permanent | Cursor row |
| `$00D7` | 1 | `data` | KERNAL editor | operation | Last printed character (screen code) |
| `$00D8` | 1 | `insrt` | KERNAL editor | permanent | Insert count |
| `$00D9-$00F2` | 26 | `ldtb1` | KERNAL editor | permanent | Screen line link table (25 lines + sentinel) |
| `$00F3-$00F4` | 2 | `user` | KERNAL editor | permanent | Colour RAM line pointer |
| `$00F5-$00F6` | 2 | `keytab` | KERNAL editor | irq | Keyboard decode table pointer |
| `$00F7-$00F8` | 2 | `ribuf` | KERNAL RS232 | until CLOSE | Receive buffer pointer (0 = not open) |
| `$00F9-$00FA` | 2 | `robuf` | KERNAL RS232 | until CLOSE | Transmit buffer pointer (0 = not open) |
| `$00FB-$00FE` | 4 | `frekzp` | free | permanent | **Free** zero page left by the KERNAL; application-free |
| `$00FF` | 1 | `baszpt`/`lofbuf` | BASIC | statement | BASIC number-to-string buffer start; also first byte of `$0100` buffer (`fbuffr`) |

### Stack page and tape error table (`$0100-$01FF`)

| Address | Size | Symbol | Owner | Lifetime | Notes |
|---|---|---|---|---|---|
| `$0100-$013E` | 63 | `bad`/`fbuffr` | KERNAL tape, BASIC | operation | Tape read error list (up to 61 entries, `ptr1`/`ptr2`) and BASIC float-to-string buffer (`$00FF-$010A`). Both temporary and never active together. `rom.cfg` STACK segment declares only the first byte |
| `$013F-$01FF` | 193 | | CPU stack | irq | Hardware stack, grows down from `$01FF`. Reset sets SP to `$FF`. About 62 bytes are reserved for the tape error list at the bottom; deep recursion (GOSUB/FOR) can reach it. BASIC reserves `$0100-$013F` implicitly (stack check at `$013E`) |

### KERNAL and BASIC variables (`$0200-$02FF`, segment KVAR)

| Address | Size | Symbol | Owner | Lifetime | Notes |
|---|---|---|---|---|---|
| `$0200-$0258` | 89 | `buf` | BASIC, editor | operation | BASIC input line buffer (89 characters); also used by the machine-language scratch of the editor |
| `$0259-$0262` | 10 | `lat` | KERNAL I/O | until CLOSE | Logical file numbers of open files |
| `$0263-$026C` | 10 | `fat` | KERNAL I/O | until CLOSE | Device numbers of open files |
| `$026D-$0276` | 10 | `sat` | KERNAL I/O | until CLOSE | Secondary addresses of open files |
| `$0277-$0280` | 10 | `keyd` | KERNAL editor | irq | Keyboard queue |
| `$0281-$0282` | 2 | `memstr` | KERNAL | init | Start of memory (`$0800`) |
| `$0283-$0284` | 2 | `memsiz` | KERNAL | permanent | Top of memory; lowered by RS232 OPEN (256 bytes per buffer) |
| `$0285` | 1 | `timout` | KERNAL IEC | operation | IEC time-out flag, used by the bus routines |
| `$0286` | 1 | `color` | KERNAL editor | permanent | Current character colour |
| `$0287` | 1 | `gdcol` | KERNAL editor | permanent | Colour under cursor |
| `$0288` | 1 | `hibase` | KERNAL editor | permanent | Screen memory page (`$04`) |
| `$0289` | 1 | `xmax` | KERNAL editor | permanent | Keyboard queue maximum size |
| `$028A` | 1 | `rptflg` | KERNAL editor | permanent | Key repeat flag |
| `$028B` | 1 | `kount` | KERNAL editor | irq | Repeat speed counter |
| `$028C` | 1 | `delay` | KERNAL editor | irq | Repeat delay counter |
| `$028D` | 1 | `shflag` | KERNAL editor | irq | SHIFT/CTRL/C= flags |
| `$028E` | 1 | `lstshf` | KERNAL editor | irq | Previous SHIFT pattern |
| `$028F-$0290` | 2 | `keylog` | KERNAL editor | permanent | Keyboard decode table vector |
| `$0291` | 1 | `mode` | KERNAL editor | permanent | Case-switch lock |
| `$0292` | 1 | `autodn` | KERNAL editor | permanent | Auto scroll flag |
| `$0293` | 1 | `m51ctr` | KERNAL RS232 | until CLOSE | 6551-style control register |
| `$0294` | 1 | `m51cdr` | KERNAL RS232 | until CLOSE | 6551-style command register |
| `$0295-$0296` | 2 | `m51ajb` | KERNAL RS232 | until CLOSE | Non-standard bit time |
| `$0297` | 1 | `rsstat` | KERNAL RS232 | until CLOSE | RS232 status |
| `$0298` | 1 | `bitnum` | KERNAL RS232 | until CLOSE | Bits per character |
| `$0299-$029A` | 2 | `baudof` | KERNAL RS232 | until CLOSE | Full bit time |
| `$029B` | 1 | `ridbe` | KERNAL RS232 | until CLOSE | Receive buffer end index |
| `$029C` | 1 | `ridbs` | KERNAL RS232 | until CLOSE | Receive buffer start index |
| `$029D` | 1 | `rodbs` | KERNAL RS232 | until CLOSE | Transmit buffer start index |
| `$029E` | 1 | `rodbe` | KERNAL RS232 | until CLOSE | Transmit buffer end index |
| `$029F-$02A0` | 2 | `irqtmp` | KERNAL tape | operation | Saved IRQ vector while the tape or RS232 owns the interrupt |
| `$02A1` | 1 | `enabl` | KERNAL RS232 | until CLOSE | RS232 enabled interrupts |
| `$02A2` | 1 | `caston` | KERNAL tape | operation | TOD sense during cassette |
| `$02A3` | 1 | `kika26` | KERNAL tape | operation | Temp for cassette read |
| `$02A4` | 1 | `stupid` | KERNAL tape | operation | Cassette IRQ indicator |
| `$02A5` | 1 | `lintmp` | KERNAL editor | operation | Line index temp |
| `$02A6` | 1 | `palnts` | KERNAL | init | PAL (1) / NTSC (0) flag, set at reset |
| `$02A7-$02FF` | 89 | | none | | **Application-free**: not touched by BASIC or KERNAL in the stock ROM |

### RAM vectors (`$0300-$0333`)

| Address | Size | Symbol | Owner | Lifetime | Notes |
|---|---|---|---|---|---|
| `$0300-$0301` | 2 | `ierror` | BASIC | init | Error message vector (default `$E38B`) |
| `$0302-$0303` | 2 | `imain` | BASIC | init | Direct-mode main loop (`$A483`) |
| `$0304-$0305` | 2 | `icrnch` | BASIC | init | Tokenise (`$A57C`) |
| `$0306-$0307` | 2 | `iqplop` | BASIC | init | LIST (`$A71A`) |
| `$0308-$0309` | 2 | `igone` | BASIC | init | Execute statement (`$A7E4`) |
| `$030A-$030B` | 2 | `ieval` | BASIC | init | Evaluate token (`$AE86`) |
| `$030C` | 1 | `sareg` | BASIC | operation | A register for SYS |
| `$030D` | 1 | `sxreg` | BASIC | operation | X register for SYS |
| `$030E` | 1 | `syreg` | BASIC | operation | Y register for SYS |
| `$030F` | 1 | `spreg` | BASIC | operation | Status register for SYS |
| `$0310-$0312` | 3 | `usrpok` | BASIC | permanent | `JMP` for USR(), address set by the application |
| `$0313` | 1 | | none | | Unused |
| `$0314-$0315` | 2 | `cinv` | KERNAL | init | IRQ vector (`$EA31`) |
| `$0316-$0317` | 2 | `cbinv` | KERNAL | init | BRK vector (`$FE66`) |
| `$0318-$0319` | 2 | `nminv` | KERNAL | init | NMI vector (`$FE47`) |
| `$031A-$031B` | 2 | `iopen` | KERNAL | init | OPEN (`$F34A`) |
| `$031C-$031D` | 2 | `iclose` | KERNAL | init | CLOSE (`$F291`) |
| `$031E-$031F` | 2 | `ichkin` | KERNAL | init | CHKIN (`$F20E`) |
| `$0320-$0321` | 2 | `ickout` | KERNAL | init | CHKOUT (`$F250`) |
| `$0322-$0323` | 2 | `iclrch` | KERNAL | init | CLRCHN (`$F333`) |
| `$0324-$0325` | 2 | `ibasin` | KERNAL | init | CHRIN (`$F157`) |
| `$0326-$0327` | 2 | `ibsout` | KERNAL | init | CHROUT (`$F1CA`) |
| `$0328-$0329` | 2 | `istop` | KERNAL | init | STOP (`$F6ED`) |
| `$032A-$032B` | 2 | `igetin` | KERNAL | init | GETIN (`$F13E`) |
| `$032C-$032D` | 2 | `iclall` | KERNAL | init | CLALL (`$F32F`) |
| `$032E-$032F` | 2 | `usrcmd` | KERNAL | init | User command vector (`$FE66`) |
| `$0330-$0331` | 2 | `iload` | KERNAL | init | LOAD (`$F4A5`). Hook point for a fast LOAD |
| `$0332-$0333` | 2 | `isave` | KERNAL | init | SAVE (`$F5ED`). Hook point for a fast SAVE |

All 16 KERNAL vectors are reloaded from the ROM table by RESTOR (`$FD15`) and at reset. Applications may
patch them; any extension that patches a vector must chain to the previous value.

### Page 3 buffers, screen and BASIC area (no ROM labels except `tbuffr`)

| Range | Owner | Lifetime | Notes |
|---|---|---|---|
| `$0334-$033B` (8 bytes) | none in stock | | **Free in stock**, application-free. DolffyDOS uses it as jiffy scratch; this ROM must not assume it, see *Additions* |
| `$033C-$03FB` (192 bytes, `tbuffr`, `bufsz`) | KERNAL tape | operation | Cassette buffer. Used only while a tape file is open or LOAD/SAVE from tape runs. Application-free otherwise |
| `$03FC-$03FF` (4 bytes) | none | | Application-free |
| `$0400-$07E7` | VIC screen | permanent | Text screen (`vicscn`, `hibase`) |
| `$07E8-$07F7` | none | | Free (screen overflow, application-free) |
| `$07F8-$07FF` | VIC | permanent | Sprite pointers, written by applications only |
| `$0800` | KERNAL | init | Always zero; BASIC text begins at `$0801` (`memstr` = `$0800`) |
| `$0801-(memsiz-1)` | BASIC | permanent | BASIC text, variables, arrays, strings. `memsiz` is `$A000` after reset |
| RS232 buffers: 2 x 256 bytes below the former `memsiz` | KERNAL RS232 | until CLOSE | Allocated by OPEN of device 2 (`ribuf`/`robuf`, `memsiz` lowered by 512 bytes). A second OPEN keeps the existing buffers. Released by CLOSE/CLALL |
| `$A000-$BFFF` | BASIC ROM (RAM underneath) | permanent | RAM under ROM is application-free but only reachable by banking |
| `$C000-$CFFF` | external utility (KERNAL-040) | until the next utility or reset | Free for applications. The launcher `@!<name>` (`make util-config` only) loads a utility here and calls `$C000`. See `docs/UTILITIES.md`. The launcher builds the file name in the cassette buffer at `$033C` |
| `$D800-$DBFF` | VIC colour RAM | permanent | Colour nybbles (`viccol`) |

## Hardware registers

### VIC-II (`$D000-$D02E`, `vicreg`)

Reset writes all 47 registers from the `tvic` table (`initv`). The KERNAL then writes:

| Register | Writer | Purpose |
|---|---|---|
| `$D011` ($D000+17) | `tapecontrol`, `write` | Screen blank during tape motor (bit 4) |
| `$D012`/`$D019` | IRQ handler | Raster compare check for IRQ source |
| `$D016` ($D000+22) | `init` | Refresh setup at reset |
| `$D018` ($D000+24) | editor (`switch`, upper/lower case) | Character set pointer |
| `$D020`/`$D021` | `initv`/screen clear | Border and background colour |
| `$D015`, `$D000-$D010` | none | Sprites are owned by the application |
| Jiffy code | reads `$D011`/`$D012` only | Raster guard against badline stalls; writes nothing |

### SID (`$D400`, `sidreg`)

Only `$D418` (volume) is written at reset (`init`). All other SID registers belong to the application.

### CIA 1 (`$DC00`, `cia1`) and CIA 2 (`$DD00`, `cia2`)

| Register | Owner | Purpose |
|---|---|---|
| CIA1 `$DC00`/`$DC01` | keyboard scan | Keyboard matrix; joystick ports are read by applications |
| CIA1 timer A `$DC04-$DC05`, `$DC0E`, `$DC0D` | IRQ | 1/60 s jiffy IRQ (`$4295` PAL / `$4025` NTSC) |
| CIA1 timer B `$DC06-$DC07`, `$DC0F` | tape | Tape read/write timing |
| CIA2 `$DD00` | IEC, VIC bank | Bits 3-5 ATN/CLK/DATA out, 6-7 CLK/DATA in; bits 0-1 select VIC bank (must be preserved by any IEC routine, per `docs/JIFFY_EXTRACTION.md`); bit 2 RS232 TXD |
| CIA2 `$DD01` | RS232 | RS232 data lines |
| CIA2 `$DD02` | init | Set to `$3F` at reset |
| CIA2 timers `$DD04-$DD07`, `$DD0D`, `$DD0E`, `$DD0F` | RS232 NMI | Bit timing; NMI vector `$0318` |
| CIA2 `$DD0D` | RS232, RESTORE key | NMI enable mask. The RESTORE key reaches the NMI line directly |

## Additions for this ROM (proposed)

No jiffy or Meatloaf code exists in `kernal/jiffy/` yet. The stock configuration adds no variable. These are
the allocations a JiffyDOS-compatible configuration needs (`docs/JIFFY_EXTRACTION.md` §2.2, §4).
Names here are the DolffyDOS names, not assembled symbols, and are therefore not checked.

| Address | Size | Proposed name | Owner | Lifetime | Concurrency |
|---|---|---|---|---|---|
| `$0334` | 1 | `JT_TERM` | jiffy receive | operation | Holds flags after read 3 for the terminal/EOI decision. Written and read inside one `acptr` with IRQs disabled. Shared with `JRX/JSEDGE` state only because receive and send never overlap |
| `$0335-$033B` | 7 | jiffy receive/send state | jiffy IEC | operation | Same window as `$0334`. Free for applications between IEC byte transfers |
| `$03FC-$03FF` | 4 | `ist_dev`, `ist_flags`, `ist_pend`, `ist_spare` | jiffy IEC state (KERNAL-017) | addressing until UNTALK/UNLISTEN, error, CLALL or reset | Protocol state block, see `docs/IEC_STATE.md`. Application-free in STOCK. Not in the tape buffer and not in the byte-transfer scratch window, so it survives between bytes of one transfer |
| `$033C-$033E` | 3 | `JS_S1`, `JS_S3`, `JS_S4` | jiffy send | operation | **Overlaps the tape buffer.** Allowed only while no tape channel is open; nothing runs during a serial transfer, but a cassette operation interleaved with an IEC one would corrupt them. Proposal: move them into `$0335-$033B` so tape is not involved |
| flag byte (proposal: `$033B`) | 1 | `JD_ARMED` (replaces `$9E` bit 7) | jiffy IEC | until next TALK/LISTEN/UNTALK/UNLISTEN | Set by the detection probe, cleared by the next command byte and by UNTALK/UNLISTEN |
| stack | 1-2 | | `JD_DOPROBE` pushes X; `JT_RX` pushes A | operation | One byte each, both released before return |

### NOTAPE configuration (issue #24)

In the NOTAPE (JiffyDOS) build the TAPE segment is removed and every other KERNAL byte is unchanged
(`docs/ROM_BUDGET.md` §5). Device 1 fails with `?ILLEGAL DEVICE NUMBER`, so no cassette file is ever open and the
cassette buffer `$033C-$03FB` is never written by the ROM there. It is application-free, which resolves the
`$033C-$033E` overlap above for that configuration. `init.s` still sets the `tape1` pointer (`$B2-$B3`) and the
`$9E` byte is still used by RS232 output. No RAM variable is added; STOCK ownership is unchanged.

### The `$9E` decision

DolffyDOS keeps the "jiffy-armed" flag in bit 7 of `$9E`. In this ROM `$9E` is `t1`/`ptr1`, the tape pass-1
index, and the byte handed to `casout` and RS232 output. A flag stored there can be corrupted by tape or
RS232 activity between the probe and the next transfer, and it hides a dependency on an unrelated subsystem.
Revision: **the stock-compatible implementation does not use `$9E`.** The flag moves to a documented byte in
`$0334-$033B`. The `$9E` row above stays stock-owned. (Alternative kept as fallback: keep `$9E` bit 7 only with
the clear-on-UNTALK/UNLISTEN rule from `docs/JIFFY_EXTRACTION.md` §4, §10.)

### Concurrency matrix

| Shared location | IEC (stock) | IEC (jiffy) | Tape | RS232 | IRQ/editor | BASIC |
|---|---|---|---|---|---|---|
| `$9E` | no | **forbidden** (moved) | owner | owner | no | no |
| `$A3-$A5`, `$94-$95` | owner | owner | alias (tape) | no | no | no |
| `$0334-$033B` | no | owner during a byte | no | no | no | no |
| `$033C-$033E` | no | **forbidden** (moved) | owner | no | no | no |
| `$033C-$03FB` | no | no | owner | no | no | no |
| `$0100-$013E` | no | no | error list | no | no | float buffer |
| `$DD00` bits 0-1 | preserve | preserve | no | no | no | no |
| CIA2 timers, `$0318` | no | no | no | owner | RESTORE | no |

"No" means the subsystem does not touch the location in this configuration. The IEC code runs with IRQs
disabled for the duration of a byte. RS232 NMIs can still fire; the jiffy receive must not run while an RS232
channel is open (see `docs/JIFFY_EXTRACTION.md` §10).

### Application-visible RAM

The ROM reserves nothing outside the rows above. Application-visible status:

| Range | Status |
|---|---|
| `$00FB-$00FE` | application-free |
| `$02A7-$02FF`, `$0313`, `$03FC-$03FF`, `$07E8-$07F7` | application-free |
| `$0334-$033B` | application-free in STOCK. In a jiffy configuration reserved **only while an IEC byte transfer runs**; contents are not preserved across any LOAD, SAVE, OPEN, CLOSE or CHRIN/CHROUT on an IEC device |
| `$033C-$03FB` | application-free except while a tape file is open |
| `$0800-$9FFF` | application RAM managed by BASIC (`txttab`..`memsiz`); lowered by 512 bytes at the top while an RS232 channel is open |
| `$C000-$CFFF` | application-free |

### Revisions to existing ownership

| Change | Configuration |
|---|---|
| none | STOCK (binary-identical to 901227-03) |
| `$9E` bit 7 flag moved to `$0334-$033B`; `$033C-$033E` scratch moved out of the tape buffer | jiffy (proposed) |

Rule for contributors: every new variable needs a row here with address, size, owner and lifetime before it
is merged (`docs/CONVENTIONS.md`).

KERNAL-020 (fast receive) adds no RAM: it uses the existing `JT_TERM`, `JV`, `JC`, `JPARK`, `JEDGE`, `JRX` scratch at
`$0334-$033A` and `JFLAG` (`$9E` bit 7) as listed above. `JD_RELEASE` clears `JFLAG` bit 7 at UNLSN/UNTLK.

KERNAL-034/037 (wedge, default device): `$0313` is the default device number, written by the wedge's `@<n>` and, in the
DEFDEV configuration, read by `defdev_load`/`defdev_save` (`docs/DEFAULT_DEVICE.md`). STOCK leaves it unused.

## KERNAL-036 keyboard shortcuts (KEYS)

No new RAM. `kernal/extensions/keys.s` reads `ndx` ($C6), `keyd` ($0277-$0280) and `xmax` ($0289), and writes `keyd`/`ndx`
when it expands a function key; it uses the wedge's `wedge_tmp`/`wedge_tmp2` ($FC/$FD).
