# Error handling and recovery of the JIFFY paths (KERNAL-024)

Every fast path waits for the drive with a time limit, and every time limit ends in one routine,
`JE_RECOVER` (`kernal/jiffy/jiffy_error.s`). The failed transfer then leaves the same state each time.

## Status codes

| ST | Meaning | Raised by |
|----|---------|-----------|
| 1 | write timeout | `JS_ENTRY`: the drive kept DATA asserted for about 1 s (fast CIOUT) |
| 2 | read timeout | `JR_WAIT`: the drive never raised CLK for about 0.7 s (fast ACPTR) |
| 3 | framing error | stock engine, unchanged |
| $40 | EOI | unchanged |
| $80 | device not present | stock, unchanged |

Codes 1 and 2 are the stock timeout codes, so existing programs already understand them, and a read
failure is told from a write failure by the code.

## What `JE_RECOVER` does

`jmp` with A = 1 or 2, I flag set, return address already dropped by the caller:

1. clears the CIOUT pending flag (`$94` bit 7) and the EOI flag `R2D2`: the byte that failed is not sent
   again by itself;
2. `jmp csberr`: ST |= A, `cli`, carry clear, then `dlabye` releases ATN, CLK and DATA and
   `JD_RELEASE` clears `JFLAG` bit 7 (VIC bank bits of `$DD00` are never touched; `$DD02` is the stock `$3F`).

The next TALK/LISTEN works at once. Fast mode comes back only after a drive acknowledges a new
command byte.

## Rules

* No fallback to the standard protocol in the middle of a byte or a transfer. After a failure the
  transfer is over; the next byte is standard because `JFLAG` was cleared, i.e. at a safe boundary.
* No automatic retry. A failed write may have reached the drive in part, so repeating it could
  duplicate or corrupt data. The application restarts from its own checkpoint.
* A fault inside the cycle-critical burst (`JS_TX`, `JT_RX`) cannot be seen from inside the burst;
  it shows as a timeout at the next wait.
* `kernal/jiffy/jiffy_load.s` (`JT_GATE`, the fast LOAD body from KERNAL-016) is not linked into any
  ROM yet; LOAD uses ACPTR, and so `JR_WAIT`. When `JT_GATE` is linked it must wait for CLK high with a
  time limit before each `JT_RX` and end in `JE_RECOVER` with A = 2, as `JR_WAIT` does. Until then the
  LOAD body loop is the one fast path without a bound (follow-up KERNAL-024b, after KERNAL-022 / PR #34).
  Checklist for that follow-up:
  * put the wait outside the cycle-critical `JT_RX` window and keep `JT_RX` bytes identical
    (`make jiffy-port jiffy-timing` must pass);
  * if ROM space is short, share one parameterised wait with `JR_WAIT` instead of copying it;
  * keep the data already stored; `EAL`/`EAH` point after the last good byte;
  * test: LOAD with the drive removed returns ST = 2, the bus is idle, and the next LOAD works.
* `iecstate.s` (KERNAL-017) is not wired in, so `JE_RECOVER` does not clear it. Do that when it is wired.

## Tests

* `test/test_jiffy_recv.py`: read timeout ends in csberr with ST = 2, X restored, stack unwound,
  pending flags cleared.
* `test/test_jiffy_send.py`: the write timeout exit is `lda #1 / jmp JE_RECOVER`.
* `test/test_jiffy_fault_vice.py` (VICE, 1541): after recovery ST is 1 or 2, `JFLAG`, the pending flag
  and `R2D2` are clear, ATN/CLK/DATA are released and the next SAVE is byte-exact.
* Run all with `make jiffy-error-test`.

## Hardware fault injection (open item)

Needs a JiffyDOS drive; without `JIFFY_DRIVE_ROM` it is SKIPPED, never PASS. A person must run:
pull the serial cable (or power the drive off) in the middle of a fast LOAD and a fast SAVE; expect no
hang (control returns within about 1 s), ST = 2 for LOAD and 1 for SAVE, then reconnect and check
that `LOAD"$",8` and a SAVE work without a reset.
