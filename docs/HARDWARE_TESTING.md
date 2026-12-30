# Hardware testing

## Status

No test has been run on real hardware. Every hardware case is reported SKIPPED, never PASS.
The suites run in VICE; Meatloaf cases are written but not run ([MEATLOAF_TEST_PLAN.md](MEATLOAF_TEST_PLAN.md)).

## Procedure

1. Build the image under test ([BUILDING.md](BUILDING.md)); confirm 8,192 bytes and note `sha256sum`.
2. Install it ([INSTALL.md](INSTALL.md)). Keep the original ROM to swap back.
3. Run the baseline set: cold boot, `LOAD"$",8`, `LIST`, LOAD and SAVE of a program, VERIFY, `OPEN 15,8,15`.
4. For the Meatloaf device run cases T-DET-1..4, T-DIR, T-LOAD-S/L/B, T-SAVE-S/L, T-ERR, T-ATN, T-STALL,
   T-HOT, T-DIR-WEDGE, T-MULTI and T-UTIL-1..5 from [MEATLOAF_TEST_PLAN.md](MEATLOAF_TEST_PLAN.md).
5. For JiffyDOS drives compare against [JIFFYDOS.md](JIFFYDOS.md) section 11.3 verification tasks.
6. A logic analyser trace of ATN/CLK/DATA helps; compare with `tools/iec_trace.py` (`make iec-trace`).

## Recording

For each case record: date, image name and hash, computer model and video standard, drive or device and its
firmware version (Meatloaf: commit `1afd1c35` or the one used), cable, result PASS / FAIL / SKIPPED, and
raw observations. Do not report PASS for a case that was not run. Add results to
[MEATLOAF_TEST_PLAN.md](MEATLOAF_TEST_PLAN.md) or [COMPAT_MATRIX.md](COMPAT_MATRIX.md), and update
[KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) when status changes.
