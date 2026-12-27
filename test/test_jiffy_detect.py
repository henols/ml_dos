"""Host test for the KERNAL-018 JiffyDOS detection hooks, run on the linked build/jiffy/kernal.bin.

Executes JD_LOOPCHK / JD_CAP / JD_RELEASE on a minimal 6502 interpreter with a scripted DATA-IN line.
Run `make jiffy-config` first.
"""
import os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, 'build/jiffy')
COUNT, PRTY, JFLAG, BSOUR, D2PRA = 0xA5, 0x9B, 0x9E, 0x95, 0xDD00
ATN, DATA_IN = 0x08, 0x80


def labels():
    s = {}
    for ln in open(os.path.join(BUILD, 'rom.lbl')):
        p = ln.split(); s[p[2].lstrip('.')] = int(p[1], 16)
    return s


class Sim:
    def __init__(s, rom, data_in):
        s.m = bytearray(65536); s.m[0xE000:] = rom
        s.a = s.x = s.y = 0; s.z = s.c = 0; s.sp = 0xFF
        s.data_in = data_in      # f(read_index) -> True when DATA IN is high (released)
        s.reads = 0; s.atn = True

    def rd(s, a):
        if a == D2PRA:
            v = (DATA_IN if s.data_in(s.reads) else 0) | (ATN if s.atn else 0)
            s.reads += 1
            return v
        return s.m[a]

    def nz(s, v): s.z = int(v & 0xFF == 0)

    def run(s, pc, stops, limit=20000):
        for _ in range(limit):
            if pc in stops: return pc
            op = s.m[pc]; b1 = s.m[pc + 1]; ab = b1 | s.m[pc + 2] << 8
            if op == 0xC6: s.m[b1] = (s.m[b1] - 1) & 255; s.nz(s.m[b1]); pc += 2
            elif op == 0xF0: pc += 2 + ((b1 ^ 0x80) - 0x80 if s.z else 0)
            elif op == 0xD0: pc += 2 + ((b1 ^ 0x80) - 0x80 if not s.z else 0)
            elif op == 0xA5: s.a = s.m[b1]; s.nz(s.a); pc += 2
            elif op == 0x85: s.m[b1] = s.a; pc += 2
            elif op == 0xC9: v = s.a - b1; s.c = int(v >= 0); s.nz(v); pc += 2
            elif op == 0xAD: s.a = s.rd(ab); s.nz(s.a); pc += 3
            elif op == 0x29: s.a &= b1; s.nz(s.a); pc += 2
            elif op == 0x09: s.a |= b1; s.nz(s.a); pc += 2
            elif op == 0x8A: s.a = s.x; s.nz(s.a); pc += 1
            elif op == 0xAA: s.x = s.a; s.nz(s.x); pc += 1
            elif op == 0x48: s.m[0x100 + s.sp] = s.a; s.sp -= 1; pc += 1
            elif op == 0x68: s.sp += 1; s.a = s.m[0x100 + s.sp]; s.nz(s.a); pc += 1
            elif op == 0xA2: s.x = b1; s.nz(s.x); pc += 2
            elif op == 0xCA: s.x = (s.x - 1) & 255; s.nz(s.x); pc += 1
            elif op == 0x4C: pc = ab
            else: raise Exception('opcode %02x at %04x' % (op, pc))
        raise Exception('hang: no exit within %d instructions' % limit)


def probe(S, rom, cmd, data_in, x=0x55, atn=True, count=2):
    """Clock the 7th->8th bit edge of byte `cmd` through JD_LOOPCHK; return (sim, exit label)."""
    sim = Sim(rom, data_in)
    sim.atn = atn; sim.x = x; sim.y = 0x77
    sim.m[COUNT + 0] = count      # JD_LOOPCHK decrements first: 2 -> 1 means 'last bit next'
    sim.m[PRTY] = 0
    sim.m[BSOUR] = cmd
    # JD_CAP as spliced: BSOUR -> PRTY, then clklo
    end = sim.run(S['JD_CAP'], {S['clklo']})
    assert end == S['clklo'] and sim.m[PRTY] == cmd, 'JD_CAP must stash the byte'
    sim.sp = 0xFF
    end = sim.run(S['JD_LOOPCHK'], {S['isr01'], S['isour_ack']})
    return sim, end


def main():
    rom = open(os.path.join(BUILD, 'kernal.bin'), 'rb').read()
    S = labels(); S['isour_ack'] = 0xED92
    n = 0
    def ok(c, msg):
        nonlocal n
        assert c, msg; n += 1

    for name, cmd in (('TALK', 0x48),):
        s, e = probe(S, rom, cmd, lambda i: i >= 5)             # DATA pulled low for 5 polls then high
        ok(e == S['isr01'] and s.m[JFLAG] & 0x80, name + ': JiffyDOS drive detected')
        ok(s.x == 0x55 and s.y == 0x77, name + ': X/Y preserved (LOAD reloc flag)')
        s, e = probe(S, rom, cmd, lambda i: True)               # stock drive / absent: DATA stays high
        ok(e == S['isr01'] and not s.m[JFLAG] & 0x80, name + ': standard drive -> flag clear')
        ok(s.x == 0x55, name + ': X preserved when absent')
        ok(s.reads < 0x40 + 2, name + ': probe window bounded')
        s, e = probe(S, rom, cmd, lambda i: False)              # DATA stuck low: must not hang
        ok(e == S['isr01'] and s.m[JFLAG] & 0x80 and s.x == 0x55, name + ': stuck DATA bounded')
        ok(s.reads <= 2 * 0x30 + 2, name + ': stuck DATA read count bounded')

    # Issue #36: without the fast send path a LISTEN hit would make a JiffyDOS drive expect fast-sent
    # filename bytes and stall LOAD/SAVE, so LISTEN is not probed in this build.
    s, e = probe(S, rom, 0x28, lambda i: False)
    ok(e == S['isr01'] and not s.m[JFLAG] & 0x80 and s.reads == 1, 'LISTEN not probed without send path')
    s, e = probe(S, rom, 0x48, lambda i: False, atn=False)
    ok(e == S['isr01'] and not s.m[JFLAG] & 0x80 and s.reads == 1, 'data byte (ATN released) not probed')
    s, e = probe(S, rom, 0x6F, lambda i: False)
    ok(not s.m[JFLAG] & 0x80, 'secondary address not probed')
    s, e = probe(S, rom, 0x48, lambda i: False, count=5)
    ok(e == S['isr01'] and s.reads == 0, 'earlier bits not probed')
    s, e = probe(S, rom, 0x48, lambda i: False, count=1)
    ok(e == S['isour_ack'], 'count 0 goes to post-byte ACK')

    # stale state: a hit followed by a stock-drive talk clears the flag; release clears it too
    s, e = probe(S, rom, 0x48, lambda i: True)
    s.m[JFLAG] = 0x81
    end = s.run(S['JD_RELEASE'], {S['scatn']})
    ok(end == S['scatn'] and s.m[JFLAG] == 0x01 and s.x == 0x55, 'JD_RELEASE clears capability only')
    s2 = Sim(rom, lambda i: True); s2.m[JFLAG] = 0x80; s2.m[COUNT] = 2; s2.m[PRTY] = 0x48
    s2.run(S['JD_LOOPCHK'], {S['isr01']})
    ok(not s2.m[JFLAG] & 0x80, 'stale flag cleared by fresh probe')
    print('jiffy detect: %d checks passed' % n)


if __name__ == '__main__':
    main()
