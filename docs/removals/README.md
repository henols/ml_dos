# Removal evaluation (KERNAL-032)

Evaluation of functionality the KERNAL could drop to free ROM bytes. **Nothing is removed by this
change.** The STOCK ROM stays binary-identical to 901227-03. A removal needs its decision document
below to be approved explicitly, and then a separate change; until then its bytes are not counted
in [ROM_BUDGET.md](../ROM_BUDGET.md).

Numbers come from `make removal-eval` (`tools/removal_eval.py`), which reads the STOCK build
(`rom.map`, `rom.txt`, `kernal.bin`) and, when present, the NOTAPE build (`build/jiffy/rom.map`).

| # | Candidate | Gross bytes | Net bytes | Decision document | Status |
|---|-----------|------------:|----------:|-------------------|--------|
| 1 | Datasette support | 1462 | 1404 (+77 outside TAPE) | [01-datasette.md](01-datasette.md) | PROPOSED |
| 2 | Software RS232 | 738 | 738 before glue | [02-rs232.md](02-rs232.md) | PROPOSED |
| 3 | Tape buffer management | 42 | 24 (RAM: 192 + 2 ZP) | [03-tape-buffer.md](03-tape-buffer.md) | PROPOSED |
| 4 | Unused error messages | 57 (tape-only, counted in #1) | 0 | [04-messages.md](04-messages.md) | PROPOSED |
| 5 | Duplicate routines | 63 | 28 | [05-duplicates.md](05-duplicates.md) | PROPOSED |
| 6 | Optional startup functionality | 35 | 29 | [06-optional-startup.md](06-optional-startup.md) | PROPOSED |

Net figures overlap: #3 and #4 partly sit inside #1, and tape code inside #5 is excluded from the
tool's duplicate list. Do not add the column. Approximate non-overlapping total if every proposal
were approved: 1404 + 77 + 738 + 24 + 28 + 29 = about 2300 bytes, against the 512 bytes the
JiffyDOS extension needs. Padding ($E4B7-$E4D2, $EC78-$EC7F, $ECB9-$ECC9, 53 bytes) is fragmented
and is not counted.

## Common acceptance rules

Every removal, if approved, must keep:

- the ROM at exactly 8,192 bytes and the checksum balance of the build;
- every jump table entry ($FF81-$FFF3), the default indirect vectors (`vectss`) and the hardware
  vectors, checked by `baseline/entry-points.txt` and `make rom-budget`;
- a defined error for a removed device: OPEN, LOAD, SAVE and VERIFY on device 1 end in
  `?ILLEGAL DEVICE NUMBER`, and on device 2 in the same error (or a documented alternative);
- the STOCK build unchanged. A removal is a configuration (like NOTAPE), never an edit of the
  Commodore sources outside config guards.

## Document template

Affected symbols, shared dependencies, compatibility impact, post-removal behaviour, public entry
points that stay, implementation sketch, alternatives, risk, status line.
