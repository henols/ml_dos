# ROM optimization (KERNAL-033)

Measured with `make rom-savings` (`tools/rom_savings.py`), which compares the per-segment
size of every configuration in `$E000-$FFFF` (excluding LOBASIC) against
`docs/rom-baseline.json` (taken at KERNAL-032, HEAD a27e476). It fails if a segment grows,
a new segment appears, or STOCK differs from `baseline/stock.sha256`.

Rules: STOCK stays binary-identical to 901227-03; `basic/` and original `kernal/*.s` are not
touched; timing-critical code (JT_RX, JS_TX, JD_WINDOW, isour splice, ud60, raster IRQ) is not
reordered; no Open ROMs code is copied. The KERNAL-032 removal candidates (`docs/removals/`)
still await explicit approval and are not applied here.

## Accepted optimizations

| # | Change | File | Saved (wedge/defdev/util/keys) |
|---|--------|------|-------------------------------|
| 1 | Empty `@` command branches straight to `wedge_jcmd` (which already reaches `wedge_cmd`, directly or via `util_dispatch`, whose non-`!` path ends in `wedge_cmd`) instead of a separate `jmp wedge_cmd` trampoline | `kernal/extensions/wedge.s` | 3 bytes each (WEDGE_A 193 -> 190) |

Totals used: wedge 7845 -> 7842, defdev 7875 -> 7872, util 8034 -> 8031, keys 7963 -> 7960.
STOCK, JIFFY and JIFFY-SEND unchanged (7224 / 7353).

## Audited and rejected

- Tail calls (`jsr`+`rts`) in `kernal/extensions` and `kernal/jiffy`: none present.
- Other `jmp` trampolines in `wedge_exec` (`wedge_jset`, `wedge_jdir`): the targets are in other
  linker segments, so a branch cannot reach; no saving.
- Everything inside the timing-critical windows listed above: out of scope.
- Larger savings (datasette, RS232, tape buffer, duplicates) need approval of the
  corresponding `docs/removals/` candidate.
