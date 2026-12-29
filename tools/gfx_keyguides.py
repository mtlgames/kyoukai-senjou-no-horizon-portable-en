"""Button guides, and the label drawing shared by the menus, options-status and icons scripts.

  python -X utf8 tools/gfx_keyguides.py

gfx/<group>.tsv columns: texture id, rect (x,y,w,h), English, Japanese, style.
"""
from collections import Counter
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont

import gfx

ROOT = Path(__file__).resolve().parents[1]
S = 8  # supersampling, used only to condense
SANS, NARROW, NARROWR, SERIF = ('LiberationSans-Bold', 'LiberationSansNarrow-Bold',
                                'LiberationSansNarrow-Regular', 'LiberationSerif-Bold')

# 7-row pixel letters; the last row is the baseline
GLYPHS = {k: v.split() for k, v in {
    'A': '010 101 101 111 101 101 101', 'B': '110 101 101 110 101 101 110', 'C': '011 100 100 100 100 100 011',
    'D': '110 101 101 101 101 101 110', 'E': '111 100 100 110 100 100 111', 'F': '111 100 100 110 100 100 100',
    'G': '011 100 100 101 101 101 011', 'H': '101 101 101 111 101 101 101', 'I': '1 1 1 1 1 1 1',
    'K': '101 101 110 100 110 101 101', 'L': '100 100 100 100 100 100 111',
    'M': '10001 11011 10101 10101 10001 10001 10001', 'N': '1001 1101 1101 1011 1011 1001 1001',
    'O': '010 101 101 101 101 101 010', 'P': '110 101 101 110 100 100 100', 'R': '110 101 101 110 101 101 101',
    'S': '011 100 100 010 001 001 110', 'T': '111 010 010 010 010 010 010', 'U': '101 101 101 101 101 101 111',
    'W': '10001 10001 10001 10101 10101 11011 10001', 'X': '101 101 101 010 101 101 101',
    'Y': '101 101 101 010 010 010 010', 'Z': '111 001 001 010 100 100 111',
    '-': '00 00 00 11 00 00 00', '.': '0 0 0 0 0 0 1',
}.items()}


def pixel_mask(text, height=7):
    """Pixel lettering as an L mask; height 9 repeats two rows."""
    glyphs = [GLYPHS[c] for c in text]
    img = Image.new('L', (sum(len(g[0]) + 1 for g in glyphs) - 1, 7))
    x = 0
    for g in glyphs:
        for y, row in enumerate(g):
            for i, bit in enumerate(row):
                if bit == '1':
                    img.putpixel((x + i, y), 255)
        x += len(g[0]) + 1
    if height == 9:
        out = Image.new('L', (img.width, 9))
        for y, src in enumerate((0, 1, 1, 2, 3, 4, 5, 5, 6)):
            out.paste(img.crop((0, src, img.width, src + 1)), (0, y))
        return out
    return img


def text_mask(text, font, size, w, h, baseline, maxw, cx=None, left=None, stroke=0.0):
    """-> (w*h L mask, horizontal scale). Hinted at 1x when it fits, supersampled and condensed otherwise."""
    f = ImageFont.truetype(str(ROOT / 'fonts' / (font + '.ttf')), size)
    natural = f.getlength(text) + 2 * stroke
    s = 1 if natural <= maxw and stroke == int(stroke) else S
    f = ImageFont.truetype(str(ROOT / 'fonts' / (font + '.ttf')), round(size * s))
    sw = round(stroke * s)
    big = Image.new('L', (round(f.getlength(text)) + 2 * sw, h * s))
    ImageDraw.Draw(big).text((sw, baseline * s), text, font=f, fill=255, anchor='ls',
                             stroke_width=sw, stroke_fill=255)
    out_w = min(maxw, round(big.width / s))
    small = big if s == 1 else big.resize((out_w, h), Image.Resampling.BOX)
    mask = Image.new('L', (w, h))
    mask.paste(small, (left if left is not None else max(0, round(cx - small.width / 2)), 0))
    return mask, small.width * s / big.width


class Sheet:
    """One texture being redrawn: the decoded original plus the English on top."""

    def __init__(self, row):
        self.row, self.orig = row, gfx.original(row)
        self.img = self.orig.copy()
        data = self.orig.tobytes()
        clear = Counter(data[i:i + 4] for i in range(0, len(data), 4) if not data[i + 3])
        self.clear = tuple(clear.most_common(1)[0][0]) if clear else (0, 0, 0, 0)

    def erase(self, rect, colour=None):
        x, y, w, h = rect
        self.img.paste(colour or self.clear, (x, y, x + w, y + h))

    def ink(self, rect):
        """-> bbox of the visible original pixels inside rect, relative to it."""
        x, y, w, h = rect
        return self.orig.crop((x, y, x + w, y + h)).getchannel('A').point(lambda a: 255 if a > 90 else 0).getbbox()

    def put(self, xy, mask, colour):
        """Lay `colour` through `mask` over what is there."""
        layer = Image.new('RGBA', mask.size, colour[:3] + (0,))
        layer.putalpha(mask.point(lambda a: a * (colour[3] if len(colour) > 3 else 255) // 255))
        self.img.alpha_composite(layer, xy)

    def save(self):
        old, new = self.orig.tobytes(), bytearray(self.img.tobytes())
        for i in range(0, len(new), 4):
            if not old[i + 3] and not new[i + 3]:
                new[i:i + 4] = old[i:i + 4]
        out = ROOT / self.row['png']
        out.parent.mkdir(parents=True, exist_ok=True)
        Image.frombytes('RGBA', self.img.size, bytes(new)).save(out)


def run(group, draw):
    """Call draw(sheet, rect, text, style) for every tsv line of the group, then save each PNG."""
    rows, sheets = {r['texture']: r for r in gfx.rows() if r['group'] == group}, {}
    for line in (ROOT / ('gfx/%s.tsv' % group)).read_text(encoding='utf-8').splitlines():
        tid, rect, text, _, style = line.split('\t')
        sheet = sheets.get(tid) or sheets.setdefault(tid, Sheet(rows[tid]))
        r = tuple(map(int, rect.split(',')))
        if '.psb:' in tid:  # the tsv rect is the sprite plus its 1 px gutter: clear all of it, draw inside
            sheet.erase(r)
            r = (r[0] + 1, r[1] + 1, r[2] - 2, r[3] - 2)
        x = draw(sheet, r, text, style)
        if x and x < 0.99:
            print('%s condensed to %.0f%%: %s' % (rows[tid]['row'], 100 * x, text))
    for sheet in sheets.values():
        sheet.save()


def key(sheet, rect, text, style):
    """Black narrow bold, starting where the Japanese starts, inside the sprite rect."""
    x, y, w, h = rect
    box = sheet.ink(rect)
    sheet.erase(rect)
    mask, scale = text_mask(text, NARROW, 11, w, h, box[3] - 1, w - 1, left=1)
    if scale < 0.85:  # a smaller size keeps its thin strokes better than heavy condensing
        mask, scale = text_mask(text, NARROW, 10, w, h, box[3] - 1, w, left=0)
    sheet.put((x, y), mask, (0, 0, 0))
    return scale


if __name__ == '__main__':
    run('keyguides', key)
