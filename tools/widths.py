"""Measure the stock PSP Latin glyphs from the local QA emulator's Japanese PGF.

No font is inserted or distributed. The checked-in TSV holds numeric advances
only. Recompute with python -X utf8 tools/widths.py > docs/widths.tsv
"""
import os
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def pgf(data):
    """Revision 2. Follow the character map, 4-byte pointers and advance table."""
    def bit_field(start, index, bits):
        offset = index * bits
        p = start + offset // 8
        return (int.from_bytes(data[p:p+4], 'little') >> (offset % 8)) & ((1 << bits) - 1)

    def words(n, bits):
        return (n * bits + 31) // 32 * 4

    if data[4:12] != b'PGF0\x02\0\0\0' or data[182:184] != b' \0' or any(data[364:368]):
        raise ValueError('expected PSP jpn0 revision 2 without shadow map')
    n, m, a, c = struct.unpack_from('<4I', data, 16)
    advances = 392 + sum(data[258:261]) * 8
    cmap = advances + data[261] * 8
    pointers = cmap + words(n, a)
    glyphs = pointers + words(m, c)
    for ch in range(32, 127):
        index = bit_field(cmap, ch - 32, a)
        start = glyphs + 4 * bit_field(pointers, index, c)
        flags = data[start+5] >> 2
        pos = start + 8 + sum(1 if flags & bit else 8 for bit in (4, 8, 16))
        if flags & 32:
            pos = advances + data[pos] * 8
        advance, = struct.unpack_from('<i', data, pos)
        if not 0 < advance <= 20 * 64:
            raise ValueError(f'invalid advance for {ch}')
        yield chr(ch), advance


def widths():
    return {line[0]: int(line[2:]) for line in
            (ROOT / 'docs/widths.tsv').read_text(encoding='utf8').splitlines()}


if __name__ == '__main__':
    font = Path(os.environ['LOCALAPPDATA']) / 'translate-retro-game/ppsspp-headless/assets/flash0/font/jpn0.pgf'
    for ch, advance in pgf(font.read_bytes()):
        # Round each cell up for fit checks. 10 digits span 108 pixels at
        # native size and 44 narrow i's span 158. This leaves a small margin.
        print(ch, ((advance // 64 + 1) * 72 + 99) // 100, sep='\t')
