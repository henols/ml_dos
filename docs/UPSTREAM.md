# Upstream revision

| Item | Value |
|---|---|
| Upstream | https://github.com/mist64/c64rom |
| Revision | `5af165d73077625cbb0ebde68c603d7927a6110f` |
| Commit | "Fix Makefile for python3 and zsh compatibility" (2026-04-06) |
| Import method | merge commit with `--allow-unrelated-histories`; upstream history is preserved |
| Expected output | `basic.bin` == 901226-01, `kernal.bin` == 901227-03 |

`basic/*.s`, `kernal/*.s`, `checksum.py`, `rom.cfg` and `Makefile` were imported unchanged. KERNAL-014 then added the `-m rom.map` option and
`rom-budget` targets to `Makefile` and zero-size `JIFFYROM`/`EXTROM` areas to `rom.cfg`; see [ROM_BUDGET.md](ROM_BUDGET.md).
Verify with: `git diff 5af165d HEAD -- basic kernal checksum.py rom.cfg Makefile` (must be empty
until a later issue changes them deliberately).

## Updating

    git remote add upstream https://github.com/mist64/c64rom.git   # once
    git fetch upstream
    git merge upstream/master

Record the new revision in this file and in `NOTICE`.

The original upstream README is kept in `UPSTREAM_README.md`.

## Imported test harness

`test/harness/{vice,disk}.py` and `test/regress.py` are adapted from wallneradam/dolffydos
(`test/harness.py`, `test/regress.py`, `test/.env.example`) at commit
`66fa51d7f4fefc812c14625bd1e87ce5e8ae46ad` (MIT, Adam Wallner; `test/LICENSE.dolffydos`).
Changes: arbitrary KERNAL selection, deadlines on all waits, request-id response matching,
process-group kill, headless `-console`, structured results. DolphinDOS/JiffyDOS-drive modes
and `hyper_layout.py` were not imported. `harness/{config,ram,results}.py` are new MIT code.
To update, diff the upstream files against these and re-apply by hand.

## Ported JiffyDOS routines

`kernal/jiffy/` holds ca65 ports of the DolffyDOS routines at `66fa51d` (MIT, Adam Wallner). Provenance per routine, deviations and
the comparison method are in [JIFFY_PROVENANCE.md](JIFFY_PROVENANCE.md). When the pin moves, re-run `make jiffy-port`: it fails if
the upstream bytes of a ported routine changed.

## Reference analyses

- `OPENROMS_ANALYSIS.md`: MEGA65 Open ROMs JiffyDOS compared with DolffyDOS, with a feature candidate register (KERNAL-010).
