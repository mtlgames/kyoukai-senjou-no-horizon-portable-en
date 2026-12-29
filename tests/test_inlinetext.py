"""The English that replaces code-built Japanese: run the patched instructions and read the buffers."""
import struct
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import enginepatch as ep
import inlinetext as t

ELF = ROOT / 'work/EBOOT.ELF'
pytestmark = pytest.mark.skipif(not ELF.exists(), reason='plain EBOOT not dumped')
RAM, REG = 0x1000000, {n: i for i, n in enumerate(
    'zero at v0 v1 a0 a1 a2 a3 t0 t1 t2 t3 t4 t5 t6 t7 s0 s1 s2 s3 s4 s5 s6 s7 t8 t9 k0 k1 gp sp fp ra'.split())}


@pytest.fixture(scope='module')
def elf():
    out = bytearray(ELF.read_bytes())
    ep.apply(out)
    return out


def run(elf, at, stop, **regs):
    """Interprets the few instructions the patch uses until STOP; jal is skipped. Returns (memory writes, registers)."""
    r, mem, pc, after = [0] * 32, {}, at, at + 4
    r[29] = RAM
    for k, v in regs.items():
        r[REG[k]] = v
    for _ in range(3000):
        if pc == stop:
            return mem, r
        w, = struct.unpack_from('<I', elf, pc + t.BASE)
        op, rs, rt, rd, im = w >> 26, w >> 21 & 31, w >> 16 & 31, w >> 11 & 31, w & 0xffff
        signed = im - 0x10000 if im & 0x8000 else im
        to, jump = pc + 4 + 4 * signed, None
        if op == 15:
            r[rt] = im << 16
        elif op == 13:
            r[rt] = r[rs] | im
        elif op in (8, 9):
            r[rt] = r[rs] + signed & 0xffffffff
        elif op in (40, 41, 43):
            for k in range({40: 1, 41: 2, 43: 4}[op]):
                mem[r[rs] + signed + k] = r[rt] >> 8 * k & 255
        elif op == 36:
            a = r[rs] + signed
            r[rt] = mem[a] if a in mem else elf[a + t.BASE]
        elif op == 35:
            r[rt] = 0
        elif op == 4:
            jump = to if r[rs] == r[rt] else None
        elif op == 5:
            jump = to if r[rs] != r[rt] else None
        elif op == 1:
            assert rt == 17, hex(pc)
            r[31], jump = pc + 8, to
        elif op == 0 and w & 63 == 8:
            jump = r[rs]
        elif op == 0 and w & 63 in (0x21, 0x25):
            r[rd] = r[rs] + r[rt] if w & 63 == 0x21 else r[rs] | r[rt]
        elif op == 0 and w & 63 == 0:
            r[rd] = r[rt] << (w >> 6 & 31)
        elif op != 3:
            raise AssertionError(f'{pc:#x}: {w:08x}')
        r[0] = 0
        pc, after = after, after + 4 if jump is None else jump
    raise AssertionError('does not end')


def text(mem, at):
    out = bytearray()
    while mem[at]:
        out.append(mem[at])
        at += 1
    return out.decode()


def test_party_names(elf):
    for name, (first, _, delay) in t.PARTIES.items():
        mem, _ = run(elf, first, delay + 4, a0=RAM)
        assert text(mem, RAM) == name and len(name) <= 20     # the longest Japanese one has 20 bytes


@pytest.mark.parametrize('start, stop, index, scale', [(0x1d2550, 0x1d2698, 'a0', 4), (0x1db118, 0x1db240, 's1', 4)])
def test_styles(elf, start, stop, index, scale):
    for i, name in enumerate(t.STYLES[:15]):
        assert text(run(elf, start, stop, s4=RAM, **{index: i * scale})[0], RAM) == name


@pytest.mark.parametrize('start, stop, reg, want', [
    (0x1d2678, 0x1d2694, 's4', 'Monster'), (0x1d26a0, 0x1d26b8, 's4', 'Enemy'), (0x1d26d0, 0x1d26e0, 's4', 'Teacher'),
    (0x1db224, 0x1db240, 's4', 'Monster'), (0x1db244, 0x1db25c, 's4', 'Enemy'), (0x1db268, 0x1db278, 's4', 'Teacher'),
    (0x885b0, 0x885d8, 's0', 'Warehouse'), (0xd768c, 0xd769c, 's2', 'Hero'),
    (0xdccd0, 0xdcd18, 's5', 'Petrification'), (0xdcd00, 0xdcd18, 's5', 'KO'),
    (0xdd730, 0xdd778, 't2', 'Petrification'), (0xdd760, 0xdd778, 't2', 'KO')])
def test_words(elf, start, stop, reg, want):
    assert text(run(elf, start, stop, **{reg: RAM})[0], RAM) == want


def test_commander(elf):
    assert text(run(elf, 0xad4f8, 0xad5cc)[0], RAM + 0x2b6c).endswith('Splendid. --That is all."')
    mem, _ = run(elf, 0xad5d4, 0xad758)
    assert text(mem, RAM + 0x2b6c).startswith('"Some missions') and text(mem, RAM + 0x2c2c) == '"Reset. --That is all."'


def test_shared_tails_are_the_same_instructions():
    b = ELF.read_bytes()
    for at in (0xdcce0, 0xdd740):
        own = struct.unpack_from('<8I', b, at + t.BASE)
        other = struct.unpack_from('<7I', b, at + 0x38 + t.BASE)
        assert own[:6] + own[7:] == other and own[6] >> 16 == 0x1000


def test_only_style_tables_lead_into_the_spans():
    """No branch or jump from other code may land inside a replaced span, except on the start of one."""
    b = ELF.read_bytes()
    spans = [(a, a + len(n)) for a, _, n in t.patches()]
    for i, (w,) in enumerate(struct.iter_unpack('<I', b[t.BASE:t.BASE + t.CODE_END])):
        at, op = 4 * i, w >> 26
        if t.DEAD[0] <= at < ep.WIDTHS_AT + 96:
            continue
        if op in (1, 4, 5, 6, 7, 20, 21, 22, 23) or op == 17 and w >> 21 & 31 == 8:
            to = at + 4 + ((w & 0xffff ^ 0x8000) - 0x8000) * 4
        elif op in (2, 3):
            to = (w & 0x3ffffff) * 4
        else:
            continue
        for a, z in spans:
            assert not a < to < z or a <= at < z, (hex(at), hex(to))


def test_nothing_japanese_is_left(elf):
    assert len(t.japanese(ELF.read_bytes())) > 30 and not t.japanese(elf)
