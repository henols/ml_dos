#!/usr/bin/env python3
"""Static cycle-budget and placement checker for the JiffyDOS transfer cores (KERNAL-019).

Assembles kernal/jiffy at the comparison addresses (tools/jiffy_compare.py build_port), resolves the
zero-byte timing markers (labels such as JT_MK_T0) and walks the machine code between two markers,
summing 6510 cycles from a built-in opcode table. The result is checked against tools/jiffy-timing.txt:

  window NAME START END CYCLES [DECISIONS]   cycles from the first cycle of the instruction at START to
                                             the first cycle of the instruction at END. A memory access
                                             happens on the last cycle of its instruction, so the
                                             difference between two access instructions is the exact
                                             cycle distance between the accesses. DECISIONS is a
                                             comma list of T/N, one per conditional branch met on the
                                             path (T = taken). Default: no branch on the path.
  samepage NAME START END                    START..END must lie in one 256-byte page (loop branches
                                             must not cross a page).
  table NAME LABEL SIZE                      an indexed table that must not cross a page.

Errors (exit 1): a cycle count differs from the budget; a taken branch crosses a page (+1 cycle);
an indexed absolute access (page-cross dependent timing) on a timed path; a marker is missing;
a samepage/table rule is violated.
"""
import argparse
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

PAL_HZ = 985248
NTSC_HZ = 1022727
PAL_LINE, NTSC_LINE = 63, 65

# opcode -> (mnemonic, mode, cycles, page-cross-penalty)
OPS = {}


def _op(code, name, mode, cycles, pen=0):
    OPS[code] = (name, mode, cycles, pen)


for _b, _n in [(0x00, "ora"), (0x20, "and"), (0x40, "eor"), (0x60, "adc"), (0x80, "sta"),
               (0xA0, "lda"), (0xC0, "cmp"), (0xE0, "sbc")]:
    st = _n == "sta"
    _op(_b + 0x01, _n, "indx", 6)
    _op(_b + 0x05, _n, "zp", 3)
    if not st:
        _op(_b + 0x09, _n, "imm", 2)
    _op(_b + 0x0D, _n, "abs", 4)
    _op(_b + 0x11, _n, "indy", 6 if st else 5, 0 if st else 1)
    _op(_b + 0x15, _n, "zpx", 4)
    _op(_b + 0x19, _n, "absy", 5 if st else 4, 0 if st else 1)
    _op(_b + 0x1D, _n, "absx", 5 if st else 4, 0 if st else 1)
for _b, _n in [(0x00, "asl"), (0x20, "rol"), (0x40, "lsr"), (0x60, "ror")]:
    _op(_b + 0x06, _n, "zp", 5)
    _op(_b + 0x0A, _n, "acc", 2)
    _op(_b + 0x0E, _n, "abs", 6)
    _op(_b + 0x16, _n, "zpx", 6)
    _op(_b + 0x1E, _n, "absx", 7)
for _b, _n in [(0xC0, "dec"), (0xE0, "inc")]:
    _op(_b + 0x06, _n, "zp", 5)
    _op(_b + 0x0E, _n, "abs", 6)
    _op(_b + 0x16, _n, "zpx", 6)
    _op(_b + 0x1E, _n, "absx", 7)
_op(0xA2, "ldx", "imm", 2); _op(0xA6, "ldx", "zp", 3); _op(0xB6, "ldx", "zpy", 4)
_op(0xAE, "ldx", "abs", 4); _op(0xBE, "ldx", "absy", 4, 1)
_op(0xA0, "ldy", "imm", 2); _op(0xA4, "ldy", "zp", 3); _op(0xB4, "ldy", "zpx", 4)
_op(0xAC, "ldy", "abs", 4); _op(0xBC, "ldy", "absx", 4, 1)
_op(0x86, "stx", "zp", 3); _op(0x96, "stx", "zpy", 4); _op(0x8E, "stx", "abs", 4)
_op(0x84, "sty", "zp", 3); _op(0x94, "sty", "zpx", 4); _op(0x8C, "sty", "abs", 4)
_op(0xE0, "cpx", "imm", 2); _op(0xE4, "cpx", "zp", 3); _op(0xEC, "cpx", "abs", 4)
_op(0xC0, "cpy", "imm", 2); _op(0xC4, "cpy", "zp", 3); _op(0xCC, "cpy", "abs", 4)
_op(0x24, "bit", "zp", 3); _op(0x2C, "bit", "abs", 4)
_op(0x4C, "jmp", "abs", 3); _op(0x6C, "jmp", "ind", 5); _op(0x20, "jsr", "abs", 6)
_op(0x60, "rts", "imp", 6); _op(0x40, "rti", "imp", 6); _op(0x00, "brk", "imp", 7)
for _c, _n in [(0xEA, "nop"), (0xAA, "tax"), (0x8A, "txa"), (0xA8, "tay"), (0x98, "tya"),
               (0xBA, "tsx"), (0x9A, "txs"), (0xE8, "inx"), (0xC8, "iny"), (0xCA, "dex"),
               (0x88, "dey"), (0x18, "clc"), (0x38, "sec"), (0x58, "cli"), (0x78, "sei"),
               (0xB8, "clv"), (0xD8, "cld"), (0xF8, "sed")]:
    _op(_c, _n, "imp", 2)
_op(0x48, "pha", "imp", 3); _op(0x08, "php", "imp", 3)
_op(0x68, "pla", "imp", 4); _op(0x28, "plp", "imp", 4)
for _c, _n in [(0x10, "bpl"), (0x30, "bmi"), (0x50, "bvc"), (0x70, "bvs"),
               (0x90, "bcc"), (0xB0, "bcs"), (0xD0, "bne"), (0xF0, "beq")]:
    _op(_c, _n, "rel", 2)

LENGTH = {"imp": 1, "acc": 1, "imm": 2, "zp": 2, "zpx": 2, "zpy": 2, "indx": 2, "indy": 2,
          "rel": 2, "abs": 3, "absx": 3, "absy": 3, "ind": 3}


class TimingError(Exception):
    pass


def walk(mem, base, start, end, decisions=""):
    """Sum cycles from address START to END over memory MEM (mem[0] is address BASE).
    Returns (cycles, notes). Raises TimingError on a placement violation."""
    pc, total, notes = start, 0, []
    dec = [d for d in decisions.split(",") if d]
    n = 0
    while pc != end:
        n += 1
        if n > 400 or pc < base or pc - base >= len(mem):
            raise TimingError(f"path from ${start:04X} does not reach ${end:04X}")
        code = mem[pc - base]
        if code not in OPS:
            raise TimingError(f"unknown opcode ${code:02X} at ${pc:04X}")
        name, mode, cyc, pen = OPS[code]
        nxt = pc + LENGTH[mode]
        if mode == "rel":
            if not dec:
                raise TimingError(f"{name} at ${pc:04X} on a timed path has no T/N decision")
            take = dec.pop(0) == "T"
            if take:
                off = mem[pc + 1 - base]
                tgt = nxt + (off - 256 if off >= 128 else off)
                cyc += 1
                if (tgt >> 8) != (nxt >> 8):
                    raise TimingError(f"taken {name} at ${pc:04X} crosses a page (${nxt:04X} -> ${tgt:04X}): +1 cycle")
                nxt = tgt
                notes.append(f"{name}@{pc:04X} taken")
        elif name in ("jmp", "jsr", "rts", "rti", "brk"):
            raise TimingError(f"{name} at ${pc:04X} on a timed path")
        elif pen:
            raise TimingError(f"indexed access ({name} {mode}) at ${pc:04X} on a timed path: page-cross dependent")
        total += cyc
        pc = nxt
    if dec:
        raise TimingError(f"unused decisions {dec} for path ${start:04X}-${end:04X}")
    return total, notes


def read_labels(path):
    labels = {}
    for line in open(path):
        parts = line.split()
        if len(parts) == 3 and parts[0] == "al":
            labels[parts[2].lstrip(".")] = int(parts[1], 16)
    return labels


def parse_budget(path):
    rules = []
    for line in open(path):
        line = line.split("#")[0].strip()
        if line:
            rules.append(line.split())
    return rules


def check(mem, base, labels, rules):
    """Returns (report lines, error lines)."""
    rep, err = [], []

    def lab(name):
        if name not in labels:
            raise TimingError(f"marker {name} not found (exported by the jiffy sources?)")
        return labels[name]

    for r in rules:
        kind = r[0]
        try:
            if kind == "window":
                _, name, a, b, want, *rest = r
                got, notes = walk(mem, base, lab(a), lab(b), rest[0] if rest else "")
                us = lambda hz: got * 1e6 / hz
                line = (f"{name:22} {a}->{b}: {got:3} cycles  PAL {us(PAL_HZ):6.2f} us  NTSC {us(NTSC_HZ):6.2f} us"
                        f"  (line {PAL_LINE}/{NTSC_LINE}: {got / PAL_LINE:.2f}/{got / NTSC_LINE:.2f})")
                rep.append(line)
                if got != int(want):
                    err.append(f"{name}: {got} cycles, budget {want}")
            elif kind == "samepage":
                _, name, a, b = r
                if lab(a) >> 8 != lab(b) >> 8:
                    err.append(f"{name}: ${lab(a):04X}..${lab(b):04X} crosses a page")
                else:
                    rep.append(f"{name:22} {a}..{b}: page ${lab(a) >> 8:02X} ok")
            elif kind == "table":
                _, name, a, size = r
                lo, hi = lab(a), lab(a) + int(size, 0) - 1
                if lo >> 8 != hi >> 8:
                    err.append(f"{name}: table ${lo:04X}..${hi:04X} crosses a page")
                else:
                    rep.append(f"{name:22} {a} ${lo:04X}..${hi:04X}: page ${lo >> 8:02X} ok")
            else:
                err.append(f"unknown budget rule {kind}")
        except TimingError as e:
            err.append(f"{r[1]}: {e}")
    return rep, err


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=os.path.join(ROOT, "kernal", "jiffy"))
    ap.add_argument("--out", default=os.path.join(ROOT, "build", "jiffy-timing"))
    ap.add_argument("--budget", default=os.path.join(ROOT, "tools", "jiffy-timing.txt"))
    args = ap.parse_args(argv)
    os.makedirs(args.out, exist_ok=True)
    import jiffy_compare
    port, _ = jiffy_compare.build_port(args.src, args.out)
    rep, err = check(port, 0xE000, read_labels(os.path.join(args.out, "port.lbl")), parse_budget(args.budget))
    print("\n".join(rep))
    if err:
        print("\n".join("ERROR " + e for e in err), file=sys.stderr)
        return 1
    print(f"jiffy timing: {len(rep)} rules ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
