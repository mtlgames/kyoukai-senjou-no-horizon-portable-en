"""Moving EBOOT strings must carry word references and lui/addiu pairs along, and leave a shared lui alone."""
import struct
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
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


def test_full():
    with pytest.raises(ValueError, match='no room'):
        elfstrings.place(elf(), {A: b'A' * 80, B: b'B', C: b'C', D: b'D'})
