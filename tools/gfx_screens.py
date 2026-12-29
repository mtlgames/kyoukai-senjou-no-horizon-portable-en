"""Boot notice, loading ticker and game-over title: gfx/screens.tsv -> gfx/out/screens/*.png.

  python -X utf8 tools/gfx_screens.py

`|` splits the lines of the notice (an empty part is a blank line). The two game-over sprites are the left and
right halves of one line, shown edge to edge: the line is drawn once at double width and cut.
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

import gfx
from gfx_events import mask

ROOT = Path(__file__).resolve().parents[1]
FONT = str(ROOT / 'fonts/LiberationSerif-Bold.ttf')
PAPER, INK = (255, 255, 255), (50, 50, 50)


def notice(img, areas, text):
    """Black on white: the first area is the title, the second the body."""
    lines = text.split('|')
    for (x, y, w, h), part, size, pitch in zip(areas, (lines[:1], lines[1:]), (36, 15), (0, 17)):
        sheet = Image.new('RGB', (w, h), PAPER)
        draw = ImageDraw.Draw(sheet)
        font = ImageFont.truetype(FONT, size)
        for n, line in enumerate(part):
            assert font.getlength(line) <= w, 'too wide: ' + line
            draw.text((w / 2, n * pitch + round(size * 0.8)), line, font=font, fill=INK, anchor='ms')
        img.paste(sheet.convert('RGBA'), (x, y))


def ticker(img, areas, text):
    (x, y, w, h), = areas
    m, _ = mask(text, 13, w - 2, h, 12, bold=0.15)
    alpha = Image.new('L', (w, h))
    alpha.paste(m, (w - m.width, 0))  # ends where the Japanese did, just before NOW LOADING
    for j in range(h):
        for i in range(w):
            a = alpha.getpixel((i, j))
            if a or img.getpixel((x + i, y + j))[3]:
                img.putpixel((x + i, y + j), (128, 128, 128, a))


def gameover(img, areas, text):
    """Black mincho with a white glow, above the horizon line."""
    w, h = 2 * areas[0][2], areas[0][3]
    ink, glow = Image.new('L', (w, h)), Image.new('L', (w, h))
    for big, bold in ((ink, 0.2), (glow, 2.5)):
        m, _ = mask(text, 25, 284, h, 29, bold=bold)
        big.paste(m, ((w - m.width) // 2, 0))
    glow = glow.filter(ImageFilter.GaussianBlur(1.2))
    line = Image.new('RGBA', (w, h))
    line.putdata([(*[round(255 * (1 - i / 255))] * 3, max(i, g)) for i, g in zip(ink.tobytes(), glow.tobytes())])
    for n, (x, y, half, _) in enumerate(areas):
        img.paste(line.crop((n * half, 0, (n + 1) * half, h)), (x, y))


def main():
    rows = {r['texture']: r for r in gfx.rows() if r['group'] == 'screens'}
    for line in (ROOT / 'gfx/screens.tsv').read_text(encoding='utf-8').splitlines():
        tid, areas, text = line.split('\t')[:3]
        areas = [tuple(int(v) for v in r.split(',')) for r in areas.split()]
        row = rows[tid]
        img = gfx.original(row)
        {'logo1': notice, 'loading.loading_part': ticker, 'gameover.gameover_01': gameover}[row['row']](img, areas, text)
        out = ROOT / row['png']
        out.parent.mkdir(parents=True, exist_ok=True)
        img.save(out)


if __name__ == '__main__':
    main()
