# Release validation (KERNAL-043)

A release is a tag `v*` or `release/*`. The `release-validation` CI job does all the steps below.
The same commands work on a machine that has the tools and the licensed JiffyDOS drive ROM.

## Steps

1. `make release-tests`: runs every test of `tools/release_tests.txt` (build of all configurations, layout and
   ROM budget checks, stock regression, API, IEC, utilities, DolffyDOS baseline and the compat matrix with the
   JiffyDOS drive). All steps run, also after a failure. Each log is in `build/release-tests/<name>.log`.
   The gate (`tools/ci-report.py --require-jiffy`) writes `build/ci/report.{md,json}`.
   It fails when a test fails, does not run, or is SKIPPED. A missing JiffyDOS ROM fails the gate.
   `RELTEST_ARGS="--no-require-jiffy"` is for local work only: `make release` refuses that report.
2. `make release`: refuses unless the report passed for the commit that is checked out, builds all
   configurations twice (the images must be identical), and writes `build/release/<tag-or-describe>/`.
   It refuses a dirty tree. `REL_ARGS=--allow-dirty` makes a local bundle named `...-dirty`; the gate is
   still required. For a local bundle without the gate call `python3 tools/release.py --allow-dirty`.
3. `make release-check`: checks the bundle again: no ROM image, every file in `SHA256SUMS`, hashes match
   `PROVENANCE.json`, bundle commit equals HEAD.
4. Hardware: do `docs/HARDWARE_COMPAT.md` and write the results in the table. Until then the release notes
   say "No hardware verification".

## Bundle

| File | Content |
|---|---|
| `SHA256SUMS` | SHA-256 of every other file |
| `PROVENANCE.json` | commit, describe, dirty flag, tool versions, submodule commits, CI run, SHA-256 of every file |
| `ROM-HASHES.txt` | SHA-256 and CRC32 of each full ROM image (hashes only) |
| `RELEASE_NOTES.md` | configurations, test result, hardware status, known issues |
| `configs/<CONFIG>/`, `variants/<name>/` | `rom.map`, `rom.txt`, `features.txt`, `config.txt`, `kernal.patch`, `basic.patch` |
| `utilities/fbrowser/` | `fb.prg`, `fb.map` |

Apply a patch to your own stock ROM:
`python3 tools/make_patch.py apply 901227-03.bin configs/JIFFY/kernal.patch kernal.bin`.
The tool checks the SHA-256 of the source and of the result.

## Licensing

The bundle holds no ROM image, no VICE ROM and no JiffyDOS ROM. The reasons and the open question for the
maintainer are in [RELEASE_LICENSING.md](RELEASE_LICENSING.md).

## Not covered

- Tests on real hardware (checklist only, no results yet).
- The known defects with a JiffyDOS drive: they are in the release notes (see `docs/COMPAT_MATRIX.md`).
- `dolffydos` reference build and `jiffy-timing` stay non-blocking.
- `make release-test` tests the tools and builds a bundle. The CI job itself needs the secret, Xvfb and VICE ROMs
  and was not run in the build sandbox.
