# CI workflow (pending install)

`build.yml` is the intended GitHub Actions workflow. The automation that created this repository
could not push files under `.github/workflows/` (the GitHub App lacks the `workflow` permission).
A maintainer should install it:

    mkdir -p .github/workflows && git mv docs/ci/build.yml .github/workflows/build.yml

It checks out submodules, records tool versions, runs `make`, `make dolffydos` (non-blocking) and `make vice-smoke`, `make stock-test`, and asserts `kernal.bin` and `basic.bin` are 8,192 bytes.

The `make dolffydos` step is non-blocking (`continue-on-error`): it builds only the plain `dolffy.rom`
reference, which is not a drive ROM, so an upstream breakage must not fail the build. Set
`DOLFFY_VARIANTS=all` to build all five variants. The script initialises `references/dolffydos` itself;
`submodules: recursive` in the workflow is kept but is not required for the build.
