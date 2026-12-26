"""Host test for kernal/jiffy/iecstate.s: assemble, run on a tiny 6502 interpreter, check KERNAL-017 rules."""
import os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG = 'MEMORY { M: start=$C000, size=$1000, file=%S; }\nSEGMENTS { JIFFY: load=M, type=ro; }\n'


def build():
    d = tempfile.mkdtemp()
    o, b, l, c = (os.path.join(d, n) for n in ('t.o', 't.bin', 't.lbl', 't.cfg'))
    open(c, 'w').write(CFG.replace('%S', '"%s"' % b))
    src = os.path.join(ROOT, 'kernal/jiffy/iecstate.s')
    subprocess.check_call(['ca65', src, '-o', o])
    subprocess.check_call(['ld65', '-C', c, '-Ln', l, o])
    syms = {}
    for ln in open(l):
        p = ln.split()
        syms[p[2].lstrip('.')] = int(p[1], 16)
    return open(b, 'rb').read(), syms


class CPU:
    def __init__(s, code):
        s.m = bytearray(65536); s.m[0xC000:0xC000 + len(code)] = code
        s.a = s.x = s.y = 0; s.c = s.z = 0; s.sp = 0xFF

    def run(s, addr, a=0, x=0):
        s.a, s.x = a, x; pc = addr; s.sp = 0xFF
        s.push(0xFF); s.push(0xFE)
        while True:
            op = s.m[pc]; r = lambda n: s.m[pc + n]
            ab = lambda: r(1) | r(2) << 8
            def nz(v): s.z = int(v == 0)
            if op == 0xA9: s.a = r(1); nz(s.a); pc += 2
            elif op == 0x8D: s.m[ab()] = s.a; pc += 3
            elif op == 0xAD: s.a = s.m[ab()]; nz(s.a); pc += 3
            elif op == 0x48: s.push(s.a); pc += 1
            elif op == 0x68: s.a = s.pop(); nz(s.a); pc += 1
            elif op == 0x8A: s.a = s.x; nz(s.a); pc += 1
            elif op == 0x29: s.a &= r(1); nz(s.a); pc += 2
            elif op == 0x09: s.a |= r(1); nz(s.a); pc += 2
            elif op == 0xF0: pc += 2 + ((r(1) ^ 0x80) - 0x80 if s.z else 0)
            elif op == 0xC9: v = s.a - r(1); s.c = int(v >= 0); nz(v & 0xFF); pc += 2
            elif op == 0x38: s.c = 1; pc += 1
            elif op == 0x18: s.c = 0; pc += 1
            elif op == 0x60:
                lo = s.pop(); hi = s.pop(); pc = (lo | hi << 8) + 1
                if pc == 0xFFFF: return
            else: raise Exception('opcode %02x at %04x' % (op, pc))

    def push(s, v): s.m[0x100 + s.sp] = v & 0xFF; s.sp -= 1
    def pop(s): s.sp += 1; return s.m[0x100 + s.sp]


def main():
    code, S = build()
    cpu = CPU(code); m = cpu.m
    blk = lambda: tuple(m[0x3FC:0x400])
    def call(n, **k): cpu.run(S[n], **k)
    m[0x3FC:0x400] = b'\xff\xff\xff\xff'
    call('iec_state_init'); assert blk() == (0, 0, 0, 0), 'init'
    call('iec_state_address', a=8, x=1); assert blk() == (8, 0x09, 0, 0), 'talk'
    call('iec_state_fast'); assert not cpu.z, 'ATN phase must be standard'
    call('iec_state_set_jiffy'); call('iec_state_data')
    call('iec_state_fast'); assert cpu.z, 'fast in data phase'
    call('iec_state_address', a=9, x=2); assert blk() == (9, 0x0A, 0, 0), 'switch must not leak JIFFY'
    call('iec_state_data'); call('iec_state_fast'); assert not cpu.z, 'unsupported device stays standard'
    call('iec_state_release'); assert blk() == (0, 0, 0, 0), 'release'
    call('iec_state_set_jiffy'); assert m[0x3FD] == 0, 'no jiffy without device'
    call('iec_state_address', a=8, x=2); call('iec_state_set_pending', a=0x41)
    call('iec_state_set_eoi'); call('iec_state_set_error')
    call('iec_state_clear_error'); assert blk() == (0, 0, 0, 0), 'error recovery'
    call('iec_state_address', a=8, x=1); call('iec_state_set_pending', a=0x55)
    call('iec_state_take_pending'); assert cpu.c and cpu.a == 0x55
    call('iec_state_take_pending'); assert not cpu.c, 'pending consumed'
    print('iec state: 14 checks passed')


if __name__ == '__main__':
    main()
