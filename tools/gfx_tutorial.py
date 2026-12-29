"""Tutorial screenshots with burned-in text: gfx/tutorial.tsv -> gfx/out/tutorial/*.png.

  python -X utf8 tools/gfx_tutorial.py

Column 5 is the style of the area:
  caption  black serif with a white outline; the old caption is inpainted
  swap:TID caption over battle art: the clean art is taken from the other slide TID, which has none there
  card     skill card: the face is refilled and gets the cell of the battle plates (gfx/out/plates, needed first)
  ui:F     a UI box refilled with its own background; font F = serif / narrow
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

import gfx

sys.path.append(gfx.SCRIPTS)
import typeset  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
FONTS = {'serif': 'LiberationSerif-Bold.ttf', 'narrow': 'LiberationSansNarrow-Bold.ttf'}
S = 8


def layer(text, font, size, box, stroke=0):
    """-> coverage mask of `box` size, text centred, condensed only when too wide."""
    w, h = box
    f = ImageFont.truetype(str(ROOT / 'fonts' / FONTS[font]), size * S)
    s = round(stroke * S)
    left, top, right, bottom = f.getbbox(text, stroke_width=s, anchor='ls')
    big = Image.new('L', (right - left, h * S))
    # baseline from the capitals, so lines with and without descenders sit alike
    cap = -f.getbbox('H', anchor='ls')[1]
    ImageDraw.Draw(big).text((-left, (h * S + cap) // 2), text, font=f, fill=255, anchor='ls',
                             stroke_width=s, stroke_fill=255)
    out_w = min(w, round(big.width / S))
    out = Image.new('L', box)
    out.paste(big.resize((out_w, h), Image.Resampling.BOX), ((w - out_w) // 2, 0))
    return out, out_w / (big.width / S)


def caption(img, rect, text):
    x, y, w, h = rect
    lines = text.split('|')
    pitch = h // len(lines)
    for n, line in enumerate(lines):
        rim, xs = layer(line, 'serif', 13, (w, pitch), stroke=1.6)
        ink, _ = layer(line, 'serif', 13, (w, pitch), stroke=0.2)
        img.paste((255, 255, 255, 255), (x, y + n * pitch), rim)
        # the fill is squeezed like the wider outline, so both stay concentric
        ink, _ = layer(line, 'serif', 13, (min(w, round(ink.width * xs)), pitch), stroke=0.2) if xs < 1 else (ink, 1)
        img.paste((0, 0, 0, 255), (x + (w - ink.width) // 2, y + n * pitch), ink)


def card(img, rect, jp):
    x, y, w, h = rect
    for line in (ROOT / 'gfx/plates.tsv').read_text(encoding='utf-8').splitlines():
        tid, area, _, japanese = line.split('\t')[:4]
        if tid == 'DATA03/ssn_01.gim:lo' and japanese == jp:
            break
    else:
        raise KeyError(jp)
    px, py, pw, ph = (int(v) for v in area.split(','))
    cell = Image.open(ROOT / 'gfx/out/plates/ssn_01.lo.png').convert('L').crop((px, py, px + pw, py + ph))
    ink = max((img.getpixel((i, j)) for j in range(y, y + h) for i in range(x, x + w)), key=lambda p: sum(p[:3]))
    for j in range(y, y + h):  # the face is a vertical gradient: refill row by row from its empty left column
        img.paste(img.getpixel((x - 1, j)), (x, j, x + w, j + 1))
    img.paste(ink, (x, y), cell)


def ui(img, rect, text, font):
    x, y, w, h = rect
    colours = sorted(img.crop((x, y, x + w, y + h)).getcolors(w * h), reverse=True)
    bg = colours[0][1]
    contrast = max(colours[:12], key=lambda c: abs(sum(c[1][:3]) - sum(bg[:3])))[1]
    img.paste(bg, (x, y, x + w, y + h))
    m, xs = layer(text, font, 9 if font == 'narrow' else 12, (w, h))
    img.paste(contrast, (x, y), m)
    return xs


def main():
    rows = {r['texture']: r for r in gfx.rows() if r['group'] == 'tutorial'}
    done = {}
    for line in (ROOT / 'gfx/tutorial.tsv').read_text(encoding='utf-8').splitlines():
        tid, area, text, jp, style = line.split('\t')
        x, y, w, h = rect = tuple(int(v) for v in area.split(','))
        img = done.setdefault(tid, gfx.original(rows[tid]))
        if style == 'card':
            card(img, rect, jp)
        elif style == 'caption':
            img.paste(typeset.inpaint(img, (x, y, x + w, y + h), white_min=215, dark_max=80).crop(
                (x, y, x + w, y + h)), (x, y))
            caption(img, rect, text)
        elif style.startswith('swap:'):
            img.paste(gfx.original(rows[style[5:]]).crop((x, y, x + w, y + h)), (x, y))
            if text:
                caption(img, rect, text)
        else:
            xs = ui(img, rect, text, style.split(':')[1])
            if xs < 0.99:
                print('%s condensed to %.0f%%: %s' % (rows[tid]['row'], 100 * xs, text))
    for tid, img in done.items():
        out = ROOT / rows[tid]['png']
        out.parent.mkdir(parents=True, exist_ok=True)
        img.save(out)


if __name__ == '__main__':
    main()
