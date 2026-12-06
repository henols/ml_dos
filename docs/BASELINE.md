# DolffyDOS reference baseline (KERNAL-006)

Baseline of the **unmodified** DolffyDOS Plain ROM (`references/dolffydos`, pinned at
`66fa51d`, MIT). Later KERNAL work is compared against these numbers. Nothing here
changes `kernal/`, `basic/` or the STOCK build.

## Reproduce

```
make dolffydos-baseline            # everything below; results in build/dolffydos-baseline/
JIFFY_DRIVE_ROM=/path/to/JiffyDOS_C1541.bin make dolffydos-baseline   # + jiffy-serial tests
```

`tools/dolffydos-baseline.sh` does, in order: build the DolffyDOS ROMs (plain by default; the manifest lists whichever variants exist) twice and compare the
sha256 (reproducibility); write `manifest.txt` (submodule SHA, tool versions, ROM hashes,
firmware hashes); run the DolffyDOS regression suite (`references/dolffydos/test/regress.py`)
on PAL and NTSC; run `test/baseline_throughput.py`. It exits non-zero on any failure.
`build/dolffydos-baseline/summary.txt` repeats the results.

Needs the toolchain of `docs/TOOLCHAIN.md` (acme 0.97, VICE 3.10 `x64sc`/`c1541`/`petcat`).
If `DISPLAY` is not set and `xvfb-run` exists, VICE runs under it.

## Reference identity (run of 2026-12-05, VICE 3.10, acme 0.97)

| Item | Value |
|---|---|
| DolffyDOS commit | `66fa51d7f4fefc812c14625bd1e87ce5e8ae46ad` (matches the submodule pin) |
| `dolffy.rom` | 8192 bytes, crc32 `5a6c0e3d`, md5 `1733d39137e9c23e4ec66bdcacd049ec`, sha256 `bab073ca98923d5940bbb88af2edfbf88d48b5093e85d027196daa29eee9b685` |
| `dolffy-quickrun.rom` | crc32 `6ad62072` |
| `dolffy-hyper.rom` | crc32 `8147bb98` |
| `dolffy-hyper-quickrun.rom` | crc32 `80178700` |
| `dolffy-ultimate.rom` | crc32 `160b1985` |
| Build reproducible | yes (two builds, identical sha256) |
| Stock `kernal-901227-03.bin` (VICE) | sha256 `83c60d47047d7beab8e5b7bf6f67f80daa088b7a6a27de0d7e016f6484042721` |
| 1541 DOS (VICE `dos1541-325302-01+901229-05.bin`) | sha256 `d1d45afb46fd4e2b48d93ca367b889d75654a3b7acf73044e51f6d880c09369e` |
| CMD FD-2000 (VICE `dos2000-cs-33cc6f.bin`) | sha256 `e6b9c7562cc51ebe5577840db29d10fb0a1b8540f7cd5fbee6cc2e15f49a9f72` |
| CMD FD-4000 (VICE `dos4000-fd-350022.bin`) | sha256 `39c6a84530dd9590548d2c0f7827020830b92b57ea37554b4d99897e22e88088` |
| JiffyDOS 1541 drive ROM | **not supplied** (see below) |

Upstream's own `REF_MD5` (`b3b0fa84…`) no longer matches: the Plain ROM has diverged from
the DolphinDOS 2 image it started from. That is expected, not a failure.

## Regression results (`regress.py`, upstream tests, unmodified)

| Suite | PAL | NTSC |
|---|---|---|
| `stock-serial` LOAD (16384 B, byte-exact) | PASS | PASS |
| `stock-serial` SAVE (2000 B round trip) | PASS | PASS |
| `jiffy-serial` LOAD / SAVE | **SKIP** (no drive ROM) | **SKIP** |
| `dolphin-parallel` | not run (needs proprietary DolphinDOS drive ROM) | not run |

The SKIP rows are **not passes**. The JiffyDOS regression criterion of KERNAL-006 is only met
once someone with a licensed JiffyDOS 1541 ROM runs `make dolffydos-baseline` with
`JIFFY_DRIVE_ROM` set and records the result here. Never commit that ROM or anything derived
from it; only its size and hash go into the local, git-ignored `build/dolffydos-baseline/manifest.txt`.
Upstream's `hyper_*` and `clock_*` scripts test Ultimate/Hyper/clock builds, not the Plain ROM,
and are not run.

## Throughput (16 KiB LOAD and SAVE, VICE 3.10, emulated time from CIA 1 TOD)

| video | drive | class | LOAD s (Dolffy / stock) | SAVE s (Dolffy / stock) | LOAD B/s | SAVE B/s | LOAD speedup | SAVE speedup |
|---|---|---|---|---|---|---|---|---|
| pal | fd2000 | JIFFY-FAST | 3.9 / 23.4 | 8.9 / 19.4 | 4201 | 1841 | 6.0x | 2.2x |
| pal | fd4000 | JIFFY-FAST | 4.0 / 23.4 | 9.0 / 19.4 | 4096 | 1820 | 5.8x | 2.2x |
| pal | 1541 | IEC-FALLBACK | 34.2 / 34.1 | 40.2 / 39.8 | 479 | 408 | 1.0x | 1.0x |
| ntsc | fd2000 | JIFFY-FAST | 4.0 / 23.2 | 8.8 / 18.8 | 4096 | 1862 | 5.8x | 2.1x |
| ntsc | fd4000 | JIFFY-FAST | 4.0 / 23.2 | 8.8 / 18.8 | 4096 | 1862 | 5.8x | 2.1x |
| ntsc | 1541 | IEC-FALLBACK | 34.4 / 33.9 | 40.1 / 39.3 | 476 | 409 | 1.0x | 1.0x |

* The CMD FD-2000/FD-4000 ROMs speak the JiffyDOS serial protocol, but they are **not** a
  JiffyDOS 1541. These rows show that the fast path works against a JiffyDOS-protocol drive; they
  are not JiffyDOS-1541 numbers. A JiffyDOS-1541 row needs the licensed ROM.
* The stock 1541 is the standard-IEC fallback case. Dolffy is as slow as stock there, as it should be.
* Times are emulation results in warp mode, with 0.1 s resolution. Repeated runs of the same case
  gave identical times; they are not measurements of real hardware.
* One run of the NTSC FD-2000 Dolffy case ended with no result file (the program did not
  finish); three reruns of the same case and a full rerun passed. Cause not determined; treat it as a
  rare intermittent failure of the test setup (a drive reset race is the suspect, see the delay loop in
  `test/iec_test.py`). `baseline_throughput.py` reports such a case as FAIL and does not retry.

### How a transfer is classified

Speed alone does not prove a JiffyDOS transfer, so `test/baseline_throughput.py` counts executions
of three Dolffy routines with VICE trace checkpoints (`trace exec <addr>`, addresses from an acme
label dump of the same source): `JD_HIT` (the drive answered the JiffyDOS probe), `JS_TX` (fast send)
and `JT_RX` (fast receive). A run is `JIFFY-FAST` when send and receive both ran, `IEC-FALLBACK` when
none did, `PARTIAL` otherwise. Observed: FD drives hit all three (JD_HIT 8, JS_TX about 16,400,
JT_RX about 210,000 per run); the 1541 hit none.

## Which KERNAL operations are accelerated

From `references/dolffydos/kernal/kernal.asm` (Plain build, `JD_ENABLE = 1`). Line numbers refer to
the pinned commit.

| API / path | Stock behaviour | Dolffy behaviour | Fast-path condition | Source |
|---|---|---|---|---|
| LOAD (`$FFD5`), file body | bytewise ACPTR over serial | `$EECA` jumps to `JT_GATE`, which receives the body with the JiffyDOS receiver (`JT_BL`/`JT_RX`); other devices use the stock body | active talker flagged JiffyDOS (`$9E` bit 7); LOAD, not VERIFY | 2068-2070, 2223 |
| ACPTR (`$FFA5`), single byte | serial receive | `$EE18` jumps to `JDISP`: fast single-byte receive (`JR_ONE`) for a JiffyDOS device, else the stock/DolphinDOS path | `$9E` bit 7 | 1966-1968, 4285-4289 |
| CIOUT (`$FFA8`) / SAVE (`$FFD8`) data bytes | serial send | `$ED41` jumps to `JS_GATE`, which sends with `JS_TX` | `$9E` bit 7 and ATN not asserted (not in a command phase) | 1838-1840, 4056 |
| TALK / LISTEN, serial command bytes | standard IEC | not accelerated; `$ED5F` and `$ED8E` hooks (`JD_CAP`, `JD_LOOPCHK`) watch the TALK command to run the JiffyDOS detection probe | probe on TALK; `$9E` bit 7 set only if the drive pulls DATA low in the window (`JD_WINDOW`) | 1858-1860, 1891-1893, 3881-3935 |
| Detection | none | JiffyDOS capability flag is set per talk | a non-JiffyDOS drive leaves the flag clear: standard IEC | 3893-3935 |
| OPEN, CLOSE, CHKIN, CKOUT | standard | not changed by this source (no fork at these entries) | n/a | n/a |
| Directory load (name starts with `$`) | standard | `$EEC6` compares the first name byte with `$` before the `JT_GATE` jump; which side takes the gate was not traced | not determined | 2064-2070 |
| DolphinDOS parallel | none | `PARALLEL_MODE_ENTRY` sets up a parallel transfer; not testable without the proprietary drive ROM | needs DolphinDOS drive and cable | 1826 |
| Ultimate/Hyper DMA LOAD (`HLOAD_*`) | none | only in Hyper/Ultimate builds, not in Plain | UCI present | 2439+ |

Rows are read from the source, not all traced. Only LOAD, SAVE and the JiffyDOS detection are
confirmed by the throughput run (trace hits on `JD_HIT`, `JS_TX`, `JT_RX`).

## Licensing and hygiene

* `references/` stays read-only: the build runs on a copy in `build/dolffydos/`, and `regress.py`
  runs with bytecode writing off and temporary work folders.
* No proprietary ROM is in the repository. `.env` files are git-ignored.
* DolffyDOS is MIT licensed (Adam Wallner); see `NOTICE`.
