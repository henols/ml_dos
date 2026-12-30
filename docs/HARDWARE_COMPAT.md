# Hardware compatibility (KERNAL-043)

This is the checklist for tests on real hardware. The emulator tests (VICE) do not replace it.

**Status: no hardware test has been done.** Every result below is `NOT TESTED`. Nobody may write `PASS`
or `FAIL` without a real test, the date, and the person who did it. `tools/release.py` counts the rows with a
`PASS` or `FAIL` result and puts the number in `RELEASE_NOTES.md`. With 0 tested rows the notes say
"No hardware verification".

## How to test

1. Build the release bundle (`make release`) and apply the patch of the configuration to your own stock ROM:
   `python3 tools/make_patch.py apply 901227-03.bin configs/JIFFY/kernal.patch kernal.bin`
2. Program `kernal.bin` and `basic.bin` into an 8 KB ROM (or a ROM adapter) and fit it to the C64.
3. Do the check. Write the result, date and tester in the table below in the same commit as the release.

## Results

| ID | Check | Configuration | Result | Date | Tester | Notes |
|---|---|---|---|---|---|---|
| HW-01 | Power on: READY prompt, normal colors | STOCK | NOT TESTED | | | |
| HW-02 | LOAD and SAVE of a PRG with a 1541 (stock DOS) | STOCK | NOT TESTED | | | |
| HW-03 | Power on: READY prompt, normal colors | JIFFY | NOT TESTED | | | |
| HW-04 | LOAD from a 1541 with a JiffyDOS drive ROM (fast transfer) | JIFFY | NOT TESTED | | | |
| HW-05 | LOAD from a 1541 with the stock drive ROM (slow fallback) | JIFFY | NOT TESTED | | | |
| HW-06 | SAVE to a 1541 with a JiffyDOS drive ROM | JIFFY | NOT TESTED | | | |
| HW-07 | PAL machine and NTSC machine both load a PRG | JIFFY | NOT TESTED | | | |
| HW-08 | Disk wedge and file browser start and run | util | NOT TESTED | | | |
| HW-09 | Fault: LOAD with the drive off and with the cable pulled ends in an error, no hang | JIFFY | NOT TESTED | | | |

## Known limits

- The known defects with a JiffyDOS drive (see `docs/COMPAT_MATRIX.md`, Findings) are expected on hardware too.
- The JiffyDOS timing is cycle exact. VICE gives no proof of the timing with a real drive and bus.
