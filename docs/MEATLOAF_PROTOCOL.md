# Meatloaf IEC / JiffyDOS protocol analysis (KERNAL-011)

Read-only analysis of the Meatloaf firmware as the peripheral for this KERNAL. Nothing here changes the
ROM, `kernal/`, `basic/` or the Meatloaf firmware.

**Pinned revision:** `references/meatloaf` @ `1afd1c35ac1b04948da6dad4a775ffa20e8a608c` (GPL-3.0).
`references/dolffydos` @ `66fa51d7f4fefc812c14625bd1e87ce5e8ae46ad` (MIT) is the computer-side reference.

Citation form: `path:line` is relative to `references/meatloaf/lib/bus/iec/` unless it starts with
`dolffydos:` (`references/dolffydos/kernal/kernal.asm`) or `meatloaf:` (`references/meatloaf/lib/...`).
Line numbers are valid only for the pinned revision. Code is described, not copied (GPL-3.0; the JiffyDOS
code in Meatloaf is David Hansel's, `protocol/jiffydos.cpp` header).

## 1. Source map

| Area | Location |
|---|---|
| Bus state machine (ATN handling, listen/talk, task loop) | `IECBusHandler.cpp` (`handleATNSequence` ~L940-1460, `task()` L1737-2050) |
| Pin helpers and timeouts | `IECBusHandler.cpp:85` (`waitTimeout`), `:174` (`waitPinDATA`), `:216` (`waitPinCLK`) |
| Per-device logic (file channels, EOI, status) | `IECFileDevice.cpp` (`canRead` L291, `read` L373/L399, `canWrite` L427, `write` L464/L480) |
| Device capability gate | `IECDevice.cpp:74` (`isFastLoaderEnabled`) |
| JiffyDOS byte/block transfer | `protocol/jiffydos.cpp` (`receiveJiffyByte` L86, `transmitJiffyByte` L192, `transmitJiffyBlock` L316) |
| Other fast-loader protocols | `protocol/*.cpp`, selected in `IECConfig.h:79-117` |
| Fast-loader requests and timers | `IECBusHandler.cpp:822` (`fastLoadRequest`), `:1462` (`handleFastLoadProtocols`) |
| Flag bits | `IECBusHandlerInternal.h:302-303` (`S_JIFFY_DETECTED`, `S_JIFFY_BLOCK`) |
| Meatloaf DOS command channel | `meatloaf:device/iec/drive/dos/meatloaf_dos.cpp:63` (`cmdMeatloafPrefix`), `:114` (`cmdFastLoaderSwitch`) |
| Network (HTTP) | `meatloaf:meatloaf/network/http.cpp` |

## 2. IEC state machine (peripheral side)

`IECBusHandler::task()` is polled; ATN may also enter through an interrupt (`atnRequest`). It is a
cooperative loop, not a hard real-time ISR, except inside the blocking byte routines below.

1. **RESET** falling edge: drop current device, clear flags, release CLK/DATA (`:1751`).
2. **ATN falling** (`:1788`): `atnRequest()` runs, DATA pulled low ("I am here"). The handler then waits
   100 us and for CLK to go high, and only accepts CLK high after CLK was seen low once
   (`:1803-1805`, `atnHostReady` `:1731`, `IEC_ATN_CLK_LOW_TIMEOUT` 5000 us at `:1729`, a VIC-20 interrupt-latency guard).
3. **`handleATNSequence`** receives primary/secondary bytes under ATN (`:1290-1330`): LISTEN `0x20+dev`,
   TALK `0x40+dev`, UNLISTEN `0x3F`, UNTALK `0x5F`, secondary `0x60` (data), `0xE0` (close),
   `0xF0` (open). Multiple primary bytes in one ATN sequence are accepted (`:1290-1294`).
   Role reversal on TALK: waits for host CLK high (`:1395-1410`).
4. **Receive** (device listening): `canWrite()` first, then the byte is received by IEC, JiffyDOS or other
   protocol depending on `m_flFlags` (`:1860-1925`).
5. **Transmit** (device talking): JiffyDOS block, JiffyDOS byte, or standard `transmitIECByte`, again by
   flags (`:1930-2030`). Standard transfers wait 200 us between bytes (`:2020-2022`).
6. `P_DONE` ends a transaction on error, EOI-last-byte or ATN abort.

State names shown by the debug console (`IECBusHandler.cpp:2085-2100`): idle, wait ready-to-receive,
EOI wait ack/release, sending bits, wait byte ack, in `canRead()`, and the three JiffyDOS stages.

## 3. JiffyDOS detection and handshake

Detection happens on the **first byte of an ATN sequence** (`bytenum==1`) at its 8th bit (`i==7`)
(`IECBusHandler.cpp:981`):

- The host holds CLK low for more than 200 us after bit 7 instead of releasing it normally
  (`waitPinCLK(HIGH, 200)` times out).
- The device is looked up from bits already received (`:983`). If it exists and
  `isFastLoaderEnabled(IEC_FP_JIFFY)` (`IECDevice.cpp:74`), the handler sets `S_JIFFY_DETECTED`
  (`:992`), pulls DATA low for 80 us (`:993-995`) and releases it.
- An addressed device with JiffyDOS disabled stays silent, so the host sees a stock drive.
- Flags are cleared on each new ATN sequence (`:791`, `:1252`).
- It applies to any addressed primary byte (LISTEN or TALK), so fast SAVE and fast LOAD both detect.
- JiffyDOS is enabled by default in `IECFileDevice` startup (`IECFileDevice.cpp:137`) and can be switched
  with the DOS command `E` + loader letter + `+`/`-`, `J` for JiffyDOS (`meatloaf:...meatloaf_dos.cpp:114-120`).

`S_JIFFY_BLOCK` is set only if TALK is followed by secondary **`0x61`**, which is rewritten to `0x60`
(`:1394-1399`). A plain `0x60` therefore gets byte-by-byte JiffyDOS; `0x61` gets block mode.

## 4. Byte-transfer modes

### 4.1 JiffyDOS, device receives (host SAVE / command channel)

`receiveJiffyByte` (`protocol/jiffydos.cpp:86-190`): interrupts disabled; DATA released ("ready"); block
until CLK high or ATN low (ATN low aborts). Then it samples CLK/DATA at fixed offsets from CLK high:

| Offset | Samples |
|---|---|
| 14 us | bits 4 (CLK) and 5 (DATA) |
| 27 us | bits 6 and 7 |
| 38 us | bits 3 and 1 |
| 51 us | bits 2 and 0 |
| 64 us | EOI: CLK still high means EOI |
| then | DATA low = acknowledge; hold to 83 us |

Lines are active low, so a low line is a set bit. If `canWrite()` reported an error the byte is dropped
and the transfer fails (`protocol/jiffydos.cpp:178-186`), which releases DATA and sets `P_DONE` (`IECBusHandler.cpp:1874-1881`).

### 4.2 JiffyDOS, device sends, byte mode

`transmitJiffyByte` (`protocol/jiffydos.cpp:192-314`): waits for DATA high (receiver ready) or ATN low,
then drives bit pairs on CLK/DATA at 0, 16.5, 27.5, 39 and 50 us (bit pairs 0/1, 2/3, 4/5, 6/7). Status at
~61 us:

| CLK | DATA | Meaning |
|---|---|---|
| low | high | at least one more byte |
| high | low | EOI, this was the last byte |
| high | high | error / no data (`numData==0`) |

The receiver ends the byte with DATA low (waited with `waitPinDATA(LOW)`). The byte is consumed from
the device only after success (`peek()` then `read()`).

### 4.3 JiffyDOS, device sends, block mode (secondary `0x61`)

`transmitJiffyBlock` (`protocol/jiffydos.cpp:316-452`) sends up to `m_bufferSize` bytes per block
(`IEC_DEFAULT_FASTLOAD_BUFFER_SIZE` 128, `IECConfig.h:191`; clamped to 254, `IECBusHandler.cpp:386-396`).
- Empty block: DATA high, CLK pulsed high then low, 100 us each. This signals end of data (EOI) to the
  host.
- Otherwise: DATA low, CLK high, 60 us settle (VIC bad-line allowance), then per byte the same 6/17/27/39/50
  us bit-pair timing, with a blocking wait for the receiver's DATA low between bytes. Block ends with CLK low
  and DATA high.
- Before each block the handler waits until 175 us after the previous one (`IECBusHandler.cpp:1941-1948`).

### 4.4 Standard IEC and other loaders

Standard byte transfers, EOI timing (`waitPinCLK(LOW, 200)`, then DATA low 80 us acknowledge,
`IECBusHandler.cpp:955-966`), and the other loaders (Epyx, FC3, AR6, Dolphin, SpeedDOS, WiC64, Hypra-Load,
Turbodisk and more) are selected at build time (`IECConfig.h:79-117`). Only JiffyDOS is relevant to this
KERNAL.

## 5. LOAD, SAVE and EOI

- **LOAD (device talks)**: the stream comes from `IECFileDevice::read()`; EOI is derived from the channel
  (`m_eoi`, `IECFileDevice.cpp:343-345,413-416`), so the last byte
  carries EOI. A read returning 0 bytes is treated as EOI (`:416`).
- **SAVE (device listens)**: `write(data, eoi)` accumulates `m_eoi` (`IECFileDevice.cpp:464-491`), and
  the final buffered data is flushed with EOI (`:648`). Jiffy receive passes the EOI bit straight through
  (`protocol/jiffydos.cpp:160-180`).
- **EOI under ATN**: tolerated, acknowledged with DATA low for 80 us (`IECBusHandler.cpp:955-966`).
- **Directory** is delivered as a normal channel-0 file stream.

## 6. Timeouts and network-related stalls

| Item | Value | Where |
|---|---|---|
| Wait for CLK low after DATA high before EOI | 200 us | `IECBusHandler.cpp:955`, `:1051` |
| EOI acknowledge pulse | 80 us | `:963`, `:1060` |
| Between standard bytes | 200 us | `:2020-2022` |
| ATN accept delay | 100 us; CLK-low guard 5000 us | `:1803`, `:1729` |
| Jiffy block settle / inter-block wait | 60 us / 175 us | `protocol/jiffydos.cpp:351`, `IECBusHandler.cpp:1948` |
| Watchdog feeding in blocking loops | `IWDT_FEED_TIME` | `IECBusHandlerInternal.h:193` |
| HTTP request timeout | 10 s | `meatloaf:meatloaf/network/http.cpp:2540` |

Stall behaviour:
- `canRead()` / `canWrite()` run outside the blocking sections (`m_inTask=false`), so a slow device or
  network read does not hold the bus in a tight loop. The bus master simply keeps waiting; the stock
  KERNAL gives up on its own timeout and sets ST bit `$02` (`docs/KERNAL_INTEGRATION.md`). A stall
  of more than the host's timeout therefore shows up as a host-side `READ TIMEOUT` or `FILE NOT FOUND`, not
  as a Meatloaf fault.
- Inside Jiffy byte/block routines interrupts are disabled, bounded by ATN-low aborts and by the watchdog
  feed (briefly re-enabling interrupts).
- `waitTimeout()` counts expired waits (`m_dbgTimeouts`, `IECBusHandler.cpp:134`), exposed by the
  debug console (`:2117`).
- An HTTP read can take up to 10 s, well beyond host timeouts. The block-read path
  (`IECFileDevice::read(buffer, n)`, `:399`) is called **before** the block is sent, so a slow network
  read delays the *start* of a Jiffy block rather than interrupting one.

## 7. DOS commands and device capabilities

Command channel (secondary 15) in `meatloaf_dos.cpp` handles Meatloaf prefixes first
(`cmdMeatloafPrefix`, `:63`): `CD`, `E<x>+/-` fast-loader switch (`J` JiffyDOS, `E` Epyx, `A` AR6, `F` FC3,
`D` Dolphin), `F-P` file position, `U<0xCA>` hard reset, `T-C`/`T-I` tape images, and a special
`M-R` read for DolphinDOS copy tools. Then CBM DOS commands. JiffyDOS `@` reads the error channel and passes
extended commands (e.g. `@m:`) to the device (Meatloaf `.claude/skills/commodore64-jiffydos`).
Device types in `meatloaf:device/iec/`: drive, meatloaf, network, fuji, cpm, modem, printer, clock, voice,
openai.

## 8. Hardware variants

ESP32 board definitions in `references/meatloaf/boards/` (esp32-c3fn4, p4nrw32, s2fh4, s3-wroom-1-n16r8,
s3-wroom-1-n32r16, s3-wroom-1-n8r8, s3fh4r2, wroom32, wrover-16m/-4m/-8m: 11 files) with partition tables
for 4/8/16/32 MB. Only one PlatformIO environment exists in the pin
(`build-platforms/platformio.lolin-d32-pro.ini`, `env:lolin-d32-pro`). Parallel protocols (Dolphin,
SpeedDOS, WiC64) need extra pins and are out of scope. Jiffy timing depends on the CPU and RAM-function
execution (`RAMFUNC`), so it must be verified per board.

## 9. Computer side vs peripheral side

| Topic | This KERNAL (DolffyDOS-based, `dolffydos:`) | Meatloaf | Match |
|---|---|---|---|
| Detection | Probe before the last bit of a TALK/LISTEN command byte, CLK held, watch DATA for a low (`dolffydos:3879-3935`, `JD_LOOPCHK`/`JD_DOPROBE`) | Host-held CLK >200 us then DATA low 80 us (`IECBusHandler.cpp:981-995`) | yes |
| Probe window | `JD_WINDOW=$30` loop count; comment says ~633 us, header says ~400 us, marked "calibrate" (`:3893`) | reply within ~200 us after CLK held | yes, margin of ~2x; verify on hardware |
| Release wait | Waits for DATA release after the hit (`JD_HR`) | Releases after 80 us | yes |
| LOAD mode | Byte receive core `JT_RX` (`dolffydos:4306`) | Byte mode default; block only if SA `0x61` on TALK | yes; **no `0x61` TALK sent by this KERNAL found**, so block mode is unused. Stock SAVE `$61` (`dolffydos:3272`) is LISTEN, not TALK |
| SAVE | `JS_TX` send core, four slots, EOI marker (`dolffydos:2975`) | `receiveJiffyByte` slots at 14/27/38/51 us, EOI at 64 us | expected yes; hardware test T-SAVE |
| EOI | marker after last byte | CLK-high at 64 us | expected yes |
| VIC badline | Raster guard in `JS_TX` | 60/175 us block guards | n/a in byte mode |

## 10. Interoperability risks

1. Probe window is a placeholder in the DolffyDOS reference. A busy Meatloaf task loop answering later than
   the window leaves the KERNAL on the slow path (safe, not a crash).
2. `isFastLoaderEnabled` is the only gate. If the user sends `EJ-`, detection is silently off.
3. Only the first ATN byte probes. Hosts that probe on later bytes will not detect.
4. Network stalls surface as host timeouts, not fast-path failures.
5. Block mode (`0x61`) is untested with this KERNAL because the KERNAL never requests it.
6. No hardware run was possible in this analysis. Everything here is static.

## 11. Conclusion

No Meatloaf firmware modification is expected for the initial target. Detection, byte-mode LOAD and SAVE
framing and EOI line up with what the DolffyDOS-derived KERNAL does. The remaining unknowns (timing margin,
block mode, network stall behaviour) are covered by [MEATLOAF_TEST_PLAN.md](MEATLOAF_TEST_PLAN.md).

Command-level mapping (CD, mount, RTC, version, unsupported features): [MEATLOAF.md](MEATLOAF.md).
