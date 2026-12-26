# JiffyDOS port: provenance and verification (KERNAL-016)

The routines selected in [JIFFY_EXTRACTION.md](JIFFY_EXTRACTION.md) section 2 are ported from ACME to ca65 in `kernal/jiffy/`.

| Item | Value |
|---|---|
| Source | https://github.com/wallneradam/dolffydos, `kernal/kernal.asm` and `kernal/jd_cal.inc` (`references/dolffydos`) |
| Revision | `66fa51d7f4fefc812c14625bd1e87ce5e8ae46ad`, plain build (`ULTIMATE_BUILD=0`) |
| Licence | MIT, Adam Wallner (`test/LICENSE.dolffydos`); the JiffyDOS part of DolffyDOS is a clean-room reimplementation |
| Status | assembled and compared only. Not linked into `kernal.bin` (the ROM has 0 free bytes) and not spliced into the stock sources. |

## Files and routines

| File | Routines | Upstream lines | Segment, upstream address |
|---|---|---|---|
| `jiffy_cal.inc` | calibration constants | `jd_cal.inc`, `JD_WINDOW` at L3891 | n/a |
| `jiffy_vars.inc` | scratch RAM, zero page, I/O names | `jd_cal.inc` | n/a |
| `jiffy_detect.s` | `JD_LOOPCHK`, `JD_DOPROBE`, `JD_PW`, `JD_HIT`, `JD_HR`, `JD_PEXIT`, `JD_CONT`, `JD_TOACK`, `JD_CAP` | 3891-3946 | `JIFFY_DETECT` `$F9E2` |
| `jiffy_recv.s` | `JD_BANKSET` | 4158-4172 | `JIFFY_JDBANK` `$FB2E` |
| | `JDISP`, `JR_ONE`, `JR_MORE`, `JT_RX` (`JT_WC`, `JT_RG`) | 4285-4365 | `JIFFY_RECV` `$FBA6` |
| `jiffy_load.s` | `JT_GATE` (`JT_BL`, `JT_NC`, `JT_GSTK`) | 2215-2250 | `JIFFY_LOAD` `$F005` |
| `jiffy_send.s` | `JS_PREP` | 2251-2271 | `JIFFY_PREP` `$F032` |
| | `JS_TX` (`JS_WAIT`, `JS_RG`, `JS_RP`) | 2980-3018 | `JIFFY_TX` `$F42B` |
| | `JS_GATE`, `JS_STOCK` | 4056-4073 | `JIFFY_GATE` `$FAC0` |
| | `JS_T3`, `JS_T4` | 4075-4077 | `JIFFY_TAB` `$FAD7` |
| | `JS_BANKSET` | 4173-4180 | `JIFFY_JSBANK` `$FB51` |

Not ported (out of scope): the splices into the stock sources, `DIRCHK`/`DC_*`, `CLOCK_*`, `HYPER_*`, QuickRun, Ultimate, DolphinDOS parallel and helper code.

## Deviations (`PORT:` comments in the sources)

| Where | Upstream | Port | Why |
|---|---|---|---|
| `JDISP` non-jiffy exit | `jmp $F841` (DolphinDOS ACPTR fork) | `jmp JD_ACPSTOCK`: `jsr clkhi` / `jmp acp00a` | `$F841` is DolphinDOS code; the splice at `$EE18` replaced `jsr clkhi` |
| `JS_STOCK` | `jmp $F96F` (DolphinDOS send engine) | `jmp JS_SLOW`: `jsr datahi` / `jmp isour_go` | same reason; the splice at `$ED41` replaced `jsr datahi` |
| `JT_GATE` exits, `JD_CONT`, `JD_TOACK`, `JD_CAP` | raw `$F528`, `$F4F3`, `$ED66`, `$ED92`, `$EE8E` | symbols `ld_done`, `ld40`, `isr01`, `isour_ack`, `clklo` | same addresses in the stock ROM; `tools/gen-stock-syms.py` checks them against `rom.txt` and `kernal.bin` |
| Zero page and I/O operands | raw numbers | names (`STATUS`, `JFLAG`, `D2PRA`, ...) | same values, same encodings |
| `!fill n,$ea` | ACME | `.repeat n / nop / .endrepeat` | same bytes |
| `JD_ENABLE`, `CLOCK_ENABLE`, `HYPER_BUILD` guards | ACME `!if` | dropped | the port is the `JD_ENABLE=1`, plain variant |

The `$9E` flag is read and written only through `JFLAG` in `jiffy_vars.inc`. The `$9E` relocation decision in [MEMORY_MAP.md](MEMORY_MAP.md) changes that one line.

## Verification: `make jiffy-port`

`tools/jiffy_compare.py` builds the pinned upstream ROM with ACME, assembles the port with ca65, links each segment at its upstream address and compares the bytes.
Byte equality gives equal instruction selection and equal cycle counts, including `JT_RX`, `JS_TX`, `JS_PREP`, `JD_BANKSET`, `JS_BANKSET` and `JD_LOOPCHK`.
The only differences are listed in `tools/jiffy-diffs.txt`: the two `jmp` operands above. An absolute `jmp` takes 3 cycles whatever its target, so timing is unchanged.
`test/test_jiffy_compare.py` (part of `make harness-test`) checks the match, checks that a changed NOP pad (`JT_R0 = 4`) is caught, and checks that the stock sources are unchanged. It is SKIPPED if acme or the submodule is missing.

## Timing notes carried over

- The `JT_RX` read offsets are the upstream calibration. JIFFY_EXTRACTION.md section 5.1 derives `+16/+26/+36/+48` where the upstream comments say `+4/+14/+25/+36`; the port keeps the upstream instructions and comments unchanged, so the open difference is not resolved here. It needs a measurement against a real drive.
- Linking at other addresses changes only absolute operands, not cycle counts. Page crossings do not occur in `JT_RX` (`$FBA6`+) or `JS_TX`'s burst; re-check `make jiffy-port` timing notes if a routine is moved.
