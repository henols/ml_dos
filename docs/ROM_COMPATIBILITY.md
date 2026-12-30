# ROM compatibility

What this ROM is compatible with, and how that is known. Detail: [COMPAT_MATRIX.md](COMPAT_MATRIX.md),
[STOCK_QUIRKS.md](STOCK_QUIRKS.md), [KERNAL_API.md](KERNAL_API.md).

## Configurations

| Configuration | Relation to 901227-03 |
|---|---|
| STOCK | Binary-identical (`make baseline`) |
| JIFFY, JIFFY_SEND | Same public jump table and RAM vectors; fast IEC added |
| WEDGE, DEFDEV, UTILS, KEYS | Hook the CHRIN, LOAD and SAVE vectors; BASIC ROM unchanged |
| MEATLOAF, DEBUG | Currently byte-identical to STOCK (no feature code yet) |

The jump table `$FF81-$FFF3`, hardware vectors `$FFFA-$FFFF` and RAM vectors `$0314-$0333` are kept identical
([KERNAL_API.md](KERNAL_API.md)). Original quirks are kept on purpose ([STOCK_QUIRKS.md](STOCK_QUIRKS.md)).

## Software compatibility

Checked by `make stock-test`, `make api-test` and `make compat-test` in VICE on a true 1541 drive. Programs that
use only documented KERNAL entry points are expected to work. Programs that depend on code addresses inside the
original ROM can break in any configuration other than STOCK. Zero-page and RAM use of the extensions:
[DOS_WEDGE.md](DOS_WEDGE.md), [MEMORY_MAP.md](MEMORY_MAP.md). No real-computer results exist yet
([HARDWARE_TESTING.md](HARDWARE_TESTING.md)).

## Drives

| Drive | Status |
|---|---|
| 1541 (stock DOS) | Tested in VICE |
| 1541 with JiffyDOS ROM | Tested in VICE only when the optional ROM is supplied; else SKIPPED. Known defects: [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) |
| Meatloaf | Static analysis only; hardware cases SKIPPED ([MEATLOAF_TEST_PLAN.md](MEATLOAF_TEST_PLAN.md)) |
| Other IEC drives, sd2iec | Not tested |
