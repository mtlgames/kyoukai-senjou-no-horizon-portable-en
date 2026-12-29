"""The code patch must land only on the analysed bytes and stay position independent."""
import struct
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import enginepatch as ep

ELF = ROOT / 'work/EBOOT.ELF'


def test_position_independent():
    (_, _, blob), *jumps = ep.patches()
    code = blob[:len(blob) - len(ep.SITES) * 8 - 4 - 95]
    for (word,) in struct.iter_unpack('<I', code + b''.join(new for _, _, new in jumps)):
        assert word >> 26 not in (2, 3), 'absolute j/jal needs a relocation'


def test_counter_widths():
    w = ep.widths()
    assert len(w) == 95 and w[0] == 38 and w[ord('W') - 32] == 71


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
