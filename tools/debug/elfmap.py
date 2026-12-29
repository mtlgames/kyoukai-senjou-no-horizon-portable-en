"""Imports, callers and disassembly of the plain EBOOT, by file offset minus 0xC0 (= module address).

    python -X utf8 tools/debug/elfmap.py imports [NAME]    library, NID, stub address
    python -X utf8 tools/debug/elfmap.py callers ADDR ..   jal/j sites of an address
    python -X utf8 tools/debug/elfmap.py dis ADDR [COUNT]  MIPS with FPU opcodes and lui+addiu values resolved
"""
import struct
import sys
from pathlib import Path

ELF = (Path(__file__).resolve().parents[2] / 'work/EBOOT.ELF').read_bytes()
BASE = 0xC0  # file offset of module address 0
TEXT = 0x304B54


def word(a):
    return struct.unpack_from('<I', ELF, a + BASE)[0]


def text(a):
    return ELF[a + BASE:ELF.index(0, a + BASE)].decode('cp932', 'replace')


def imports():
    """(library, nid, stub address) from the module info's stub table."""
    info = struct.unpack_from('<8I', ELF, struct.unpack_from('<I', ELF, 28)[0])[3] & 0x7fffffff
    start, end = struct.unpack_from('<II', ELF, info + 4 + 28 + 4 + 8)
    p = start
    while p < end:
        name, _, sizes, nids, stubs = struct.unpack_from('<5I', ELF, p + BASE)
        for i in range(sizes >> 16):
            yield text(name), word(nids + 4 * i), stubs + 8 * i
        p += 4 * (sizes & 0xff)


def callers(target):
    want = {op << 26 | (target >> 2 & 0x3ffffff): name for op, name in ((3, 'jal'), (2, 'j'))}
    return [(a, want[w]) for a in range(0, TEXT, 4) if (w := word(a)) in want]


def function(a):
    """Start of the function holding a: after the last jr ra and its delay slot."""
    while a > 0 and word(a - 8) != 0x03e00008:
        a -= 4
    return a


def dis(start, count):
    from capstone import CS_ARCH_MIPS, CS_MODE_LITTLE_ENDIAN, CS_MODE_MIPS32, Cs
    md = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 + CS_MODE_LITTLE_ENDIAN)
    names = {s: f'{lib}:{nid:08X}' for lib, nid, s in imports()}
    high = {}
    for a in range(start, start + 4 * count, 4):
        w = word(a)
        ins = next(md.disasm(struct.pack('<I', w), a), None)
        line = f'{ins.mnemonic} {ins.op_str}' if ins else f'.word {w:#010x}'
        op, rs, rt, imm = w >> 26, w >> 21 & 31, w >> 16 & 31, w & 0xffff
        note = ''
        if op == 15:
            high[rt] = imm << 16
            note = f'float {struct.unpack("<f", struct.pack("<I", imm << 16))[0]:g}'
        elif op in (9, 32, 33, 35, 36, 37, 40, 41, 43, 49, 57) and rs in high:
            v = high[rs] + (imm - 0x10000 if imm & 0x8000 else imm)
            note = f'{v:#x}'
            if 0x304b54 <= v < 0x355134:
                note += ' ' + repr(text(v))[:40]
        elif op in (2, 3):
            t = (w & 0x3ffffff) << 2
            note = names.get(t, f'fn {t:#x}')
        print(f'{a:06x}  {line:36} {note}')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf8')
    mode, *args = sys.argv[1:]
    if mode == 'imports':
        for lib, nid, stub in imports():
            if not args or args[0].lower() in lib.lower():
                print(f'{lib} {nid:08X} {stub:#x} callers {[hex(a) for a, _ in callers(stub)][:12]}')
    elif mode == 'callers':
        for t in args:
            print(t, [(hex(a), n, hex(function(a))) for a, n in callers(int(t, 16))])
    else:
        dis(int(args[0], 16), int(args[1]) if len(args) > 1 else 60)
