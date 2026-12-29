"""Screen-title banners (top_BN.psb): gfx/banners.tsv -> gfx/out/banners/*.png.

  python -X utf8 tools/gfx_banners.py

The pilot for the other groups: tsv columns are texture id, rects, English, Japanese.
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

import gfx

ROOT = Path(__file__).resolve().parents[1]
FONT = str(ROOT / 'fonts/LiberationSerif-Bold.ttf')
S = 8  # supersampling
# measured on the originals: grey 128 with alpha coverage, no outline; centred at x=78, ink rows 3..21, 140 px at most
# the plate cuts lettering off at x=160 (seen on "Student Council Room"), so long titles are condensed to end at 150
GREY, CENTRE, BASELINE, SIZE, TRACK, MAXW, BOLD = (128, 128, 128), 78, 19, 23, 0.4, 146, 0.3


def banner(text, w, h):
    font = ImageFont.truetype(FONT, SIZE * S)
    track, stroke = round(TRACK * S), round(BOLD * S)
    width = sum(font.getlength(c) + track for c in text) - track + 2 * stroke
    big = Image.new('L', (round(width) + 2, h * S))
    draw, x = ImageDraw.Draw(big), stroke
    for c in text:
        draw.text((x, BASELINE * S), c, font=font, fill=255, anchor='ls', stroke_width=stroke, stroke_fill=255)
        x += font.getlength(c) + track
    out_w = min(MAXW, round(big.width / S))  # condense only what does not fit
    small = big.resize((out_w, h), Image.Resampling.BOX)
    alpha = Image.new('L', (w, h))
    alpha.paste(small, (max(4, CENTRE - out_w // 2), 0))
    img = Image.new('RGBA', (w, h), GREY + (0,))
    img.putalpha(alpha)
    return img, out_w / (big.width / S)


def main():
    rows = {r['texture']: r for r in gfx.rows() if r['group'] == 'banners'}
    for line in (ROOT / 'gfx/banners.tsv').read_text(encoding='utf-8').splitlines():
        tid, _, text = line.split('\t')[:3]
        if tid not in rows:
            continue
        t = gfx.load(tid)
        img, xscale = banner(text, t.w, t.h)
        # keep the original bytes wherever both are fully transparent
        old = gfx.original(rows[tid])
        img = Image.composite(img, old, Image.frombytes('L', img.size, bytes(
            255 if a or b else 0 for a, b in zip(img.getchannel('A').tobytes(), old.getchannel('A').tobytes()))))
        out = ROOT / rows[tid]['png']
        out.parent.mkdir(parents=True, exist_ok=True)
        img.save(out)
        if xscale < 0.99:
            print('%s condensed to %.0f%%: %s' % (rows[tid]['row'], 100 * xscale, text))


if __name__ == '__main__':
    main()
