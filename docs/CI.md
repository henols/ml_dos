# CI pipeline

`.github/workflows/ci.yml` is the GitHub Actions workflow; it replaces the earlier `build.yml`.
Run the same steps locally with `make`.

## Jobs

| Job | Runs on | Secrets | Result |
|---|---|---|---|
| `build-and-test` | every PR, push to `main`, tag, manual | none | Mandatory: `tools-check`, `make`, `layout-check --stock`, `harness-test`, `docs-check` (documentation links and sections, KERNAL-042), `baseline`, `dolffydos-baseline`, `vice-smoke`, `stock-test`, `api-test` (public KERNAL API, KERNAL-025), `iec-test` (1541 only). `make dolffydos` (plain DolffyDOS reference) runs but is non-blocking and not part of the gate. The job installs the C64 and 1541 VICE ROMs first (the Ubuntu package ships none). Any failure fails the job. |
| `jiffydos` | not fork PRs | `JIFFYDOS_DRIVE_ROM_B64` (base64 of the licensed JiffyDOS 1541 ROM) | Runs the `jiffy-serial` tests. Without the secret they are reported **SKIPPED**, never PASS. A run that fails fails the job. |
| `release-validation` | tags `v*`, `release/*`, manual with `release=true` | same secret | Fails at once if the secret is missing. Runs `make release-tests` (every test of `tools/release_tests.txt`, gate with `--require-jiffy`: `jiffy-serial` must PASS for PAL and NTSC), then `make release` and `make release-check`, and uploads the bundle `release-bundle` (text, patches, utilities; no ROM image). See [RELEASE.md](RELEASE.md). |

Every job runs `make ci-gate` (`tools/ci-report.py`), which writes `build/ci/report.{md,json}`
and the job summary. `STEPS` holds each step's outcome; a step that never ran counts as FAIL.

## Artifacts

`make ci-guard` (`tools/ci-guard.sh`) copies an allowlist of text files (tool versions, hashes,
`rom.map`/`rom.sym` symbol maps, regress logs, throughput tables, CI report) to
`build/ci-artifacts/`; only that directory is uploaded (30-day retention, also when a job fails).
It never copies `*.bin`/`*.rom` images, reduces the manifest line about the JiffyDOS ROM to
`yes`/`no`, and fails if a file is binary or equals the hash of the JiffyDOS ROM, a VICE ROM or a
stock ROM. The JiffyDOS ROM exists only under `$RUNNER_TEMP`; the guard step must run before the
ROM is deleted (the guard hashes it), and the delete step runs last. The guard looks for VICE ROMs in
`$VICE_DATA_DIR`, else `/opt/vice/share/vice`, `/usr/share/vice` and `/usr/local/share/vice`.

## Notes

- `tools/ci-report.py` reads the DolffyDOS `regress.py` log for lines that start with a mark
  (check, cross or `-`) and contain `jiffy`. If upstream changes its output, a supplied ROM
  with no recognizable passing line is a FAIL, not a pass.
- `ci.yml` could not be validated with a YAML parser or actionlint in the build sandbox.

`make jiffy-error-test` (KERNAL-024) runs in the `jiffydos` job next to `recv-test`: host tests of the bounded waits and a VICE test that a failed fast transfer leaves the bus idle and the next SAVE byte-exact. It needs no drive ROM; the JiffyDOS-drive fault injection stays SKIPPED without `JIFFY_DRIVE_ROM`.
