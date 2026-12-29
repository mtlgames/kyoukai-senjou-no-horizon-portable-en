"""Mission event cards: gfx/events.tsv -> gfx/out/events/*.png.

  python -X utf8 tools/gfx_events.py

Rects are the sprite rects of the PSB layout (the grey squares beside them are separate sprites).
The barrier signs carry one rect per sign: only sign-face pixels (black or yellow) inside it change.
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

import gfx

ROOT = Path(__file__).resolve().parents[1]
FONT = str(ROOT / 'fonts/LiberationSerif-Bold.ttf')
S = 8  # supersampling
GREY, BOLD = (128, 128, 128), 0.3
# Japanese ink ends 4 px inside the right edge of its sprite
INSET, SIZE = 4, 20


def mask(text, size, maxw, h, baseline, bold=BOLD):
    """-> L image of the text, `h` tall, condensed only when wider than `maxw`."""
    font = ImageFont.truetype(FONT, round(size * S))
    stroke = round(bold * S)
    left, _, right, _ = font.getbbox(text, stroke_width=stroke, anchor='ls')
    big = Image.new('L', (right - left, h * S))
    ImageDraw.Draw(big).text((-left, baseline * S), text, font=font, fill=255, anchor='ls',
                             stroke_width=stroke, stroke_fill=255)
    w = min(maxw, round(big.width / S))
    return big.resize((w, h), Image.Resampling.BOX), w / (big.width / S)


def card(old, areas, text):
    img, scales = old.copy(), []
    for x, y, w, h in areas:  # sprite rect
        alpha = Image.new('L', (w, h))
        # short sprites (under 100 px) take a smaller size so the squeeze stays legible
        m, xs = mask(text, SIZE if w > 100 else SIZE - 3, w - 1 - INSET, h, 18)
        alpha.paste(m, (w - INSET - m.width, 0))
        sprite = Image.new('RGBA', (w, h), GREY + (0,))
        sprite.putalpha(alpha)
        # keep the original bytes wherever both are fully transparent
        for j in range(h):
            for i in range(w):
                if alpha.getpixel((i, j)) or old.getpixel((x + i, y + j))[3]:
                    img.putpixel((x + i, y + j), sprite.getpixel((i, j)))
        scales.append(xs)
    return img, min(scales)


def is_face(p):
    r, g, b, a = p
    return a > 0 and (max(r, g, b) < 24 or (r > 30 and g > 30 and b < min(r, g) * 0.5))


def signs(old, areas, text):
    img, scales = old.copy(), []
    colours = sorted(old.getcolors(65536), reverse=True)
    black = next(c for _, c in colours if c[3] == 255 and max(c[:3]) < 24)
    yellow = next(c for _, c in colours if c[3] == 255 and c[0] > 200 and c[1] > 200 and c[2] < 80)
    # text centre and font size per rect, in gfx/events.tsv order: top-left (half hidden), top-right,
    # middle, bottom-left, bottom-right
    place = [(24.5, 26, 9, 23), (75.5, 32.5, 7.5, 12), (49, 59.5, 13.5, 32), (21, 86.5, 11, 23), (74.5, 84.5, 7.5, 14)]
    for (x, y, w, h), (cx, cy, size, maxw) in zip(areas, place, strict=True):
        full = Image.new('L', old.size)
        m, xs = mask(text, size, maxw, round(size) + 4, round(size * 0.66) + 2, bold=0.2)
        full.paste(m, (round(cx - m.width / 2), round(cy - (round(size * 0.66) / 2 + 2))))
        for j in range(y, y + h):
            for i in range(x, x + w):
                if is_face(old.getpixel((i, j))):
                    a = full.getpixel((i, j)) / 255
                    img.putpixel((i, j), tuple(round(b + (f - b) * a) for b, f in zip(black, yellow)))
        scales.append(xs)
    return img, min(scales)


def main():
    rows = {r['texture']: r for r in gfx.rows() if r['group'] == 'events'}
    done = {}  # a texture with several strings has one line per string
    for line in (ROOT / 'gfx/events.tsv').read_text(encoding='utf-8').splitlines():
        tid, areas, text = line.split('\t')[:3]
        areas = [tuple(int(v) for v in r.split(',')) for r in areas.split()]
        row = rows[tid]
        base = done.get(tid) or gfx.original(row)
        done[tid], xs = (signs if 'card_1' in tid else card)(base, areas, text)
        out = ROOT / row['png']
        out.parent.mkdir(parents=True, exist_ok=True)
        done[tid].save(out)
        if xs < 0.99:
            print('%s condensed to %.0f%%: %s' % (row['row'], 100 * xs, text))


if __name__ == '__main__':
    main()
