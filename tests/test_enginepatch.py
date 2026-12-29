"""The code patch must land only on the analysed bytes and stay position independent."""
import struct
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import elftext
import enginepatch as ep

ELF = ROOT / 'work/EBOOT.ELF'


def test_position_independent():
    (_, _, blob), *jumps = ep.patches()
    jumps = [j for j in jumps if j[0] != ep.WIDTHS_AT]     # data
    code = blob[:len(blob) - len(ep.SITES) * 8 - 4]
    for (word,) in struct.iter_unpack('<I', code + b''.join(new for _, _, new in jumps)):
        assert word >> 26 not in (2, 3), 'absolute j/jal needs a relocation'


def test_counter_widths():
    w = ep.widths()
    assert len(w) == 95 and w[0] == 38 and w[ord('W') - 32] == 71


@pytest.mark.skipif(not ELF.exists(), reason='plain EBOOT not dumped')
def test_nothing_jumps_into_the_overwritten_spans():
    """Branches, j/jal and data pointers may reach DRAW and COUNT themselves, never the second patched word of either;
    the cave has no way in from outside."""
    b = ELF.read_bytes()
    shoff, shnum = struct.unpack_from('<I', b, 0x20)[0], struct.unpack_from('<H', b, 0x30)[0]
    heads = [struct.unpack_from('<10I', b, shoff + 40 * i) for i in range(shnum)]
    code = [(h[3], h[4], h[5]) for h in heads if h[2] & 4]   # SHF_EXECINSTR: address, offset, size
    assert any(a <= ep.DRAW < a + n for a, _, n in code)
    inner = {ep.DRAW + 4, ep.COUNT + 4}
    caves = ep.CAVE, (ep.inlinetext.DEAD[0], ep.WIDTHS_AT + 96)
    bad = []
    for addr, off, size in code:
        for i, (w,) in enumerate(struct.iter_unpack('<I', b[off:off + size])):
            at, op = addr + 4 * i, w >> 26
            if op in (1, 4, 5, 6, 7, 20, 21, 22, 23) or op == 17 and w >> 21 & 31 == 8:
                to = at + 4 + ((w & 0xffff ^ 0x8000) - 0x8000) * 4
            elif op in (2, 3):
                to = (w & 0x3ffffff) * 4
            else:
                continue
            if to in inner or any(a <= to < z and not a <= at < z for a, z in caves):
                bad.append((hex(at), hex(to)))
    refs = elftext.references(b)[0]
    bad += [hex(r - ep.BASE) for r in refs if r - ep.BASE in inner or any(a <= r - ep.BASE < z for a, z in caves)]
    assert not bad


@pytest.mark.skipif(not ELF.exists(), reason='plain EBOOT not dumped')
def test_apply():
    original = ELF.read_bytes()
    out = bytearray(original)
    ep.apply(out)
    changed = {i for i, (a, b) in enumerate(zip(original, out)) if a != b}
    allowed = set()
    for at, _, new in ep.patches():
        allowed.update(range(at + ep.BASE, at + ep.BASE + len(new)))
    assert len(out) == len(original) and changed and changed <= allowed
    # no relocation entry may rewrite a patched word
    for off, info in struct.iter_unpack('<2I', original[0x392c20:0x392c20 + 0xd4498]):
        if not info >> 8 & 0xff:
            assert not allowed & set(range(off + ep.BASE, off + ep.BASE + 4)), hex(off)
    with pytest.raises(ValueError):
        ep.apply(out)
