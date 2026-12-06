# CI pipeline

`ci.yml` is the GitHub Actions workflow. The automation that created this repository cannot push
files under `.github/workflows/` (its GitHub App lacks the `workflow` permission), so a maintainer
must install it:

    mkdir -p .github/workflows && git mv docs/ci/ci.yml .github/workflows/ci.yml

(It replaces the earlier pending `build.yml`.) Until then, run the same steps locally with `make`.

## Jobs

| Job | Runs on | Secrets | Result |
|---|---|---|---|
| `build-and-test` | every PR, push to `main`, tag, manual | none | Mandatory: `tools-check`, `make`, `layout-check --stock`, `harness-test`, `dolffydos`, `baseline`, `dolffydos-baseline`, `vice-smoke`, `stock-test`. Any failure fails the job. |
| `jiffydos` | not fork PRs | `JIFFYDOS_DRIVE_ROM_B64` (base64 of the licensed JiffyDOS 1541 ROM) | Runs the `jiffy-serial` tests. Without the secret they are reported **SKIPPED**, never PASS. A run that fails fails the job. |
| `release-validation` | tags `v*`, `release/*`, manual with `release=true` | same secret | Fails at once if the secret is missing. Gate runs with `--require-jiffy`: `jiffy-serial` must PASS for PAL and NTSC. |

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
- `docs/ci/ci.yml` could not be validated with a YAML parser or actionlint in the build sandbox.
