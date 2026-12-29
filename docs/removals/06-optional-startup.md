# 06 Optional startup functionality

## Affected code

The $8000 cartridge autostart hook, the only startup feature a configuration can omit without
altering hardware initialisation (`ioinit`, `ramtas`, `cint` are required).

| Part | Bytes |
|------|------:|
| `a0int` + `tbla0r` signature test ($FD02-$FD14) | 19 |
| `start`: `jsr a0int` / `bne` / `jmp ($8000)` | 8 |
| `nnmi18`: `jsr a0int` / `bne` / `jmp ($8002)` (NMI cartridge hook) | 8 |
| **Gross** | **35** |

Net 29 bytes: a plain `jmp` to the cold start stays at `start1` (6 bytes), per
`make removal-eval`.

## Shared dependencies

`a0int` is called from `start` and from the NMI path in `rs232nmi.s`; both call sites must change
together. Other startup items were checked and rejected: `ramtas` and the `size` memory test (needed
to find `memtop`), `restor`/`vector` (the public vector API), `iokeys` (keyboard scan). Tape-only
startup parts (`bsit`, the buffer setup) belong to [01](01-datasette.md) and [03](03-tape-buffer.md).

## Compatibility impact

Cartridges with the `CBM80` signature at $8004 no longer autostart, and cartridges that hook
the NMI (e.g. freezers, monitors) stop working. This breaks a documented KERNAL behaviour; the
`kernal/extensions` features (WEDGE, DEFDEV, KEYS) do not depend on it.

## Behaviour after removal

Reset always continues to BASIC; RUN/STOP-RESTORE does warm start (`timb`) without a cartridge
check. No error is printed.

## Entry points that remain

All 48. No jump table entry targets `a0int` (`make removal-eval`: none).

## Implementation sketch

`.ifndef NOCART` in `init.s` and `rs232nmi.s` around the three fragments; keep `tbla0r`
out of the build; STOCK defaults to cartridges enabled.

## Alternatives

Keep the hook: 29 bytes do not justify the compatibility loss. Choose this only if the ROM
budget is short after 01 and 02.

## Risk

Medium: cartridge compatibility is visible to users and is in the compatibility matrix
(`docs/COMPAT_MATRIX.md`).

Status: PROPOSED — awaiting explicit approval
