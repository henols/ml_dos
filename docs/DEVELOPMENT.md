# Development guide

Conventions in full: [CONVENTIONS.md](CONVENTIONS.md). Agent rules: [../AGENTS.md](../AGENTS.md).

## Rules

1. The ROM stays exactly 8,192 bytes. Check `wc -c kernal.bin` after every build.
2. STOCK stays binary-identical to 901227-03 (`make baseline`).
3. Do not edit `basic/` or the original `kernal/*.s` outside agreed config guards.
4. Put new code in `kernal/jiffy/` or `kernal/extensions/`, behind `.ifdef`/`.if` flags.
5. `references/` is read-only. Check the licence ([PROVENANCE.md](PROVENANCE.md), `NOTICE`) before reuse.
   GPL code is never copied into ROM sources.
6. CI never uploads proprietary ROMs (JiffyDOS, VICE) or ROM images.
7. A missing optional JiffyDOS ROM is reported SKIPPED, never PASS.
8. The public KERNAL contract (jump table, vectors) does not change ([KERNAL_API.md](KERNAL_API.md)).

The full list of 18 coding-agent rules from the specification is not in the repository yet
(see `AGENTS.md`); this guide does not invent them.

## Workflow

1. Name branches and commits after the work item (`KERNAL-NNN`).
2. Build with `make` and the relevant `make <name>-config`; see [BUILDING.md](BUILDING.md).
3. Run the check for your area, then `make baseline`, `make stock-test` and `make api-test`.
4. Add a test for new behaviour in `test/` (unittest style; VICE tests use `test/harness/`).
5. Update the matching document; run `make docs-check`.
6. A feature that needs ROM space needs an approved budget change ([ROM_BUDGET.md](ROM_BUDGET.md)).
   Removal proposals live in `docs/removals/` and stay PROPOSED until explicitly approved.

## Layout

| Path | Contents |
|---|---|
| `kernal/jiffy/` | Fast IEC: detect, receive, send, load, error recovery, state |
| `kernal/extensions/` | `wedge.s`, `defdev.s`, `keys.s`, `utils.s`, `notape.s`, `keymap/` |
| `utilities/` | Stand-alone programs (file browser) |
| `test/`, `tools/` | Tests and build/analysis tools |
