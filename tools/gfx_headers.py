"""Small white labels of the location/screen headers (BGpart): gfx/headers.tsv -> gfx/out/headers/*.png.

  python -X utf8 tools/gfx_headers.py

Rects are the label sprites of the PSB layout; the label is centred in its sprite.
"""
from pathlib import Path

from PIL import Image

import gfx
from gfx_events import mask

ROOT = Path(__file__).resolve().parents[1]
INK = 219 / 255  # peak alpha of the original lettering


def main():
    rows = {r['texture']: r for r in gfx.rows() if r['group'] == 'headers'}
    done = {}
    for line in (ROOT / 'gfx/headers.tsv').read_text(encoding='utf-8').splitlines():
        tid, areas, text = line.split('\t')[:3]
        x, y, w, h = (int(v) for v in areas.split(','))
        img = done.setdefault(tid, gfx.original(rows[tid]))
        bg = img.getpixel((x, y))[3]  # bg_f000's label sits on a faint box, the others on nothing
        size = 14 if w < 100 else 18
        m, xs = mask(text, size, w - 2, h, (h + round(size * 0.66)) // 2, bold=0.15)
        alpha = Image.new('L', (w, h))
        alpha.paste(m, ((w - m.width) // 2, 0))
        for j in range(h):
            for i in range(w):
                a = max(bg, round(alpha.getpixel((i, j)) * INK))
                if a or img.getpixel((x + i, y + j))[3]:
                    img.putpixel((x + i, y + j), (254, 254, 254, a))
        if xs < 0.99:
            print('%s condensed to %.0f%%: %s' % (rows[tid]['row'], 100 * xs, text))
    for tid, img in done.items():
        out = ROOT / rows[tid]['png']
        out.parent.mkdir(parents=True, exist_ok=True)
        img.save(out)


if __name__ == '__main__':
    main()
