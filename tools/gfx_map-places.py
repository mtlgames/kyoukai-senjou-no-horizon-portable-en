"""Calendar and world-map place names: gfx/map-places.tsv -> gfx/out/map-places/*.png.

  python -X utf8 tools/gfx_map-places.py

Rects are the sprite rects of the PSB layout; each name is centred in its sprite. An empty English cell blanks
the sprite (the calendar's day glyph: its label now says "days").
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

import gfx

ROOT = Path(__file__).resolve().parents[1]
SERIF, NARROW = (str(ROOT / 'fonts' / f) for f in ('LiberationSerif-Bold.ttf', 'LiberationSansNarrow-Bold.ttf'))
S = 8  # supersampling
INK, PAPER, GREY = (8, 8, 8), (254, 254, 254), (128, 128, 128)


def layers(font_path, text, size, w, h, strokes):
    """-> one w*h coverage mask per stroke width (same geometry), and the horizontal squeeze."""
    font = ImageFont.truetype(font_path, round(size * S))
    widest = round(max(strokes) * S)
    left, top, right, bottom = font.getbbox(text, stroke_width=widest, anchor='ls')
    baseline = (h * S - (bottom - top)) // 2 - top
    big = [Image.new('L', (right - left, h * S)) for _ in strokes]
    for img, stroke in zip(big, strokes):
        ImageDraw.Draw(img).text((-left, baseline), text, font=font, fill=255, anchor='ls',
                                 stroke_width=round(stroke * S), stroke_fill=255)
    out_w = min(w, round((right - left) / S))
    out = []
    for img in big:
        canvas = Image.new('L', (w, h))
        canvas.paste(img.resize((out_w, h), Image.Resampling.BOX), ((w - out_w) // 2, 0))
        out.append(canvas)
    return out, out_w / ((right - left) / S)


def label(text, w, h, size, calendar):
    """-> RGBA sprite, squeeze. Narrow sans only where the serif would be squeezed past reading."""
    strokes = (1.2, 0.1) if calendar else (0.15,)
    masks, xs = layers(SERIF, text, size, w, h, strokes)
    if xs < 0.65:
        masks, xs = layers(NARROW, text, size, w, h, strokes)
    if not calendar:
        img = Image.new('RGBA', (w, h), GREY + (0,))
        img.putalpha(masks[0])
        return img, xs
    img = Image.new('RGBA', (w, h))
    for i, (outer, inner) in enumerate(zip(masks[0].tobytes(), masks[1].tobytes())):
        t = min(1, inner / outer) if outer else 0
        img.putpixel((i % w, i // w), tuple(round(p + (k - p) * t) for p, k in zip(PAPER, INK)) + (outer,))
    return img, xs


def main():
    rows = {r['texture']: r for r in gfx.rows() if r['group'] == 'map-places'}
    done = {}
    for line in (ROOT / 'gfx/map-places.tsv').read_text(encoding='utf-8').splitlines():
        tid, areas, text = line.split('\t')[:3]
        x, y, w, h = (int(v) for v in areas.split(','))
        calendar = tid.endswith('calender')
        img = done.setdefault(tid, gfx.original(rows[tid]))
        sprite, xs = Image.new('RGBA', (w, h)), 1
        if text:
            size = 17 if h > 16 else 13 if calendar else 12
            sprite, xs = label(text, w, h, size, calendar)
        for j in range(h):
            for i in range(w):
                new = sprite.getpixel((i, j))
                if new[3] or img.getpixel((x + i, y + j))[3]:
                    img.putpixel((x + i, y + j), new)
        if xs < 0.99:
            print('%s condensed to %.0f%%: %s' % (rows[tid]['row'], 100 * xs, text))
    for tid, img in done.items():
        out = ROOT / rows[tid]['png']
        out.parent.mkdir(parents=True, exist_ok=True)
        img.save(out)


if __name__ == '__main__':
    main()
