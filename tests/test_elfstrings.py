"""Moving EBOOT strings must carry word references and lui/addiu pairs along, and leave a shared lui alone."""
import json
import struct
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ELF = ROOT / 'work/EBOOT.ELF'
sys.path.insert(0, str(ROOT / 'tools'))
import elfstrings
import elftext

TABLE, SIZE = 0x392c20, 0xd4498
A, B, C, D = 0x344000, 0x344010, 0x344020, 0x344030   # 16-byte slots, file offsets


def elf():
    out = bytearray(TABLE + SIZE)
    for off, text in ((A, b'aaaaaaaaaaaaaaa'), (B, b'bbb'), (C, b'ccccccccccccccc'), (D, b'ddddddddddddddd')):
        out[off:off + len(text)] = text
    code, rel = [], []

    def lui(reg, off):
        rel.append((len(code) * 4, 5))
        code.append(0x3c000000 | reg << 16 | (off - 0xc0 + 0x8000) >> 16)

    def low(reg, off):
        rel.append((len(code) * 4, 6))
        code.append(0x24000000 | reg << 21 | 4 << 16 | off - 0xc0 & 0xffff)

    lui(2, A), low(2, A)                      # alone
    lui(3, C), low(3, C), low(3, D)           # one lui, two strings
    struct.pack_into(f'<{len(code)}I', out, 0xc0, *code)
    struct.pack_into('<I', out, 0x300000, B - 0xc0)
    rel.append((0x300000 - 0xc0, 2))
    for i, r in enumerate(rel):
        struct.pack_into('<II', out, TABLE + 8 * i, *r)
    return bytes(out)


def test_moves_references():
    edits = {A: b'A', B: b'longer than its slot', C: b'C' * 15, D: b'DD'}
    out = elfstrings.place(elf(), edits)
    word = 0xc0 + struct.unpack_from('<I', out, 0x300000)[0]
    assert out[word:out.index(0, word)] == edits[B]
    found = {bytes(out[t:out.index(0, t)]) for t in elfstrings.pairs(out)}
    assert found >= {edits[A], edits[C], edits[D]}
    assert out[0xc0 + 8:0xc0 + 12] == elf()[0xc0 + 8:0xc0 + 12]  # the shared lui


def test_compared_string_stays(monkeypatch):
    monkeypatch.setattr(elfstrings, 'KEYS', {A, B})
    out = elfstrings.place(elf(), {A: b'A', B: b'B', C: b'C', D: b'D'})
    assert out[A:A + 16] == elf()[A:A + 16] and A in elfstrings.pairs(out)      # the code still compares the original
    word = 0xc0 + struct.unpack_from('<I', out, 0x300000)[0]
    assert out[word:word + 2] == b'B\0' and out[B:B + 4] == b'bbb\0'            # a table shows the English


@pytest.mark.skipif(not ELF.exists(), reason='needs the plain EBOOT')
def test_no_translated_string_is_compared():
    """What goes straight into strcmp is matched with data in Japanese: English there broke loot, styles and [name] tags."""
    b, strcmp = ELF.read_bytes(), 0x0c000000 | 0x20bf30 >> 2
    word = lambda at: struct.unpack_from('<I', b, at)[0]
    rows = json.loads((ROOT / 'script/EBOOT.ELF.json').read_text(encoding='utf8'))['strings']
    english = {int(r['id'][-6:], 16) for r in rows if r['en']}
    compared = set()
    for off, uses in elfstrings.pairs(b).items():
        for at, _ in uses:
            call = next((c for c in range(at - 4, at + 28, 4) if word(c) >> 26 == 3), None)
            if word(at) >> 26 == 9 and word(at) >> 16 & 31 in (4, 5) and call and word(call) == strcmp:
                compared.add(off)
    assert len(compared) > 100
    assert compared & english <= elfstrings.KEYS


def test_full():
    with pytest.raises(ValueError, match='no room'):
        elfstrings.place(elf(), {A: b'A' * 80, B: b'B', C: b'C', D: b'D'})
