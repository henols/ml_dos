# Development conventions

- Branches and commits reference the issue ID (`KERNAL-NNN`). Commit messages explain why.
- Do not edit `basic/*.s` or the original `kernal/*.s` except behind agreed config guards.
  The STOCK configuration must assemble to a ROM identical to 901227-03.
- New code goes in `kernal/jiffy/` or `kernal/extensions/`. Select features with `.ifdef`/`.if` config flags.
- The ROM must stay exactly 8,192 bytes. Check `wc -c kernal.bin` after every build.
- Updating upstream: see `UPSTREAM.md`. Updating a reference pin: see `../references/README.md`.
- Reference repositories are read-only. Check the license before reusing any code (see `NOTICE`).
- Review checklist: size is 8,192 bytes; STOCK checksum unchanged; `git diff 5af165d HEAD -- basic` shows only intended changes; CI passes.
- New RAM variable: add a row to `MEMORY_MAP.md` (address, size, owner, lifetime) and run `make memmap-check`.
- Ported JiffyDOS routines (`kernal/jiffy/`): keep upstream comments and instruction order, tag each file with its `ORIGIN`, mark every deviation with `PORT:`, give every routine a `CONTRACT` block, and run `make jiffy-port` after any change (see `JIFFY_PROVENANCE.md`).
