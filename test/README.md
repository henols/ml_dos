# Test harness

Python harness that drives `x64sc` (VICE) through its binary monitor. Imported from
[wallneradam/dolffydos](https://github.com/wallneradam/dolffydos) `test/` (MIT, commit
`66fa51d7f4fefc812c14625bd1e87ce5e8ae46ad`); licence in `LICENSE.dolffydos`.

| Path | Purpose |
|------|---------|
| `harness/vice.py` | Launch/control VICE: read/write RAM, inject BASIC (`type_line`), screen text, free-run, quit-flush. Every wait has a deadline. |
| `harness/disk.py` | Create, list and extract D64 images with `c1541`. |
| `harness/ram.py` | RAM injection and comparison. |
| `harness/config.py` | Tool/ROM discovery and `test/.env` loading. |
| `harness/results.py` | `PASS`/`FAIL`/`SKIPPED`/`BLOCKED`/`NOT APPLICABLE`, watchdog runner, JSON log. |
| `regress.py` | LOAD/SAVE byte-exact regression of any KERNAL on a true 1541. |
| `test_harness.py` | Self-tests of the harness (`make harness-test`). |
| `iec_test.py` | Pre-existing IEC test (unchanged). |

```
make harness-test                              # harness self-tests
make regress                                   # build, then test ./kernal.bin
python3 test/regress.py --kernal other.bin     # any 8192-byte KERNAL
python3 test/regress.py --stock --json out.json
```

Exit status: 0 all pass, 1 any FAIL, 2 BLOCKED (tool or ROM missing) with no FAIL.
Each test is killed after `TEST_TIMEOUT` seconds (default 60). Without `DISPLAY`, VICE runs with `-console`.
Configuration: copy `.env.example` to `.env`.

Not imported: DolphinDOS/JiffyDOS-drive modes, `hyper_layout.py` and the Ultimate tests (not applicable here).

Tool tests: `test_layout.py` (`tools/check-layout.py`, needs a built ROM), `test_ci_report.py`
(`tools/ci-report.py`) and `test_ci_guard.py` (`tools/ci-guard.sh`) run with plain `python3 test/<file>`;
`make harness-test` runs all of them.
