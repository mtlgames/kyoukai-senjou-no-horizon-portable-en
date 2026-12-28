"""Inspect the battle plate masks, invisible under their embedded white palette."""
import sys
from pathlib import Path

from skill import SCRIPTS

sys.path.append(SCRIPTS)
import gim


def main():
    for name in ('ssn_01', 'spn_01'):
        b = Path(f'work/unpacked/DATA03/{name}.gim').read_bytes()
        img, = gim.parse(b)
        assert img.bpp == 8 and img.w % 16 == 0
        raw = b[img.pix:img.pix + img.w * img.h]
        if img.swz:
            raw = gim.unswizzle(raw, img.w, img.h)
        for shift in (0, 4):
            rows = []
            for y in range(img.h):
                row = raw[y * img.w:(y+1) * img.w]
                rows.append(b''.join(bytes([(v >> shift & 15) * 17] * 3 + [255]) for v in row))
            gim.save_png(f'work/{name}-{shift}.png', img.w, img.h, rows)


if __name__ == '__main__':
    main()
