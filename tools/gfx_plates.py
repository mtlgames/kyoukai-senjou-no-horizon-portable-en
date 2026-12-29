"""Battle skill sheets: gfx/plates.tsv -> gfx/out/plates/*.png.

  python -X utf8 tools/gfx_plates.py

Every label is one 16x40 cell; English is drawn 40x16 and rotated 90 degrees clockwise. The .bco sheets are a
different revision: they get the cells of their .gim:lo twin pasted onto their own decode, then their own labels.
"""
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont

import gfx

ROOT = Path(__file__).resolve().parents[1]
FONTS = ROOT / 'fonts'
W, H = 39, 15  # of the 40x16 cell: one pixel stays empty towards each neighbour
# a hyphen lets the one word that is too long for a line break; the wording itself is the script's (gfx.py check)
SHORT = {'Counterargument': 'Counter-argument'}
# largest first; Bold closes up at 8 px, so the smallest size is Regular
SIZES = ((11, 'Bold'), (10, 'Bold'), (9, 'Bold'), (8, 'Bold'), (8, 'Regular'))
S = 8


def font(size, weight):
    return ImageFont.truetype(str(FONTS / ('LiberationSansNarrow-%s.ttf' % weight)), size,
                              layout_engine=ImageFont.Layout.BASIC)


def line(text, size, weight, squeeze):
    """-> 'L' image of one line, baseline at row 16, cropped to its ink columns."""
    k = 1 if squeeze == 1 else S  # hinted at native size; supersampled only when condensed
    f = font(size * k, weight)
    img = Image.new('L', (int(f.getlength(text)) + 4 * k, 24 * k))
    ImageDraw.Draw(img).text((2 * k, 16 * k), text, font=f, fill=255, anchor='ls')
    if k > 1:
        img = img.resize((round(img.width * squeeze / k), 24), Image.Resampling.BOX)
    if k > 1 or weight == 'Regular':  # thin strokes come out grey: lift them towards the original's white
        img = img.point([round(255 * (v / 255) ** 0.7) for v in range(256)])
    x0, _, x1, _ = img.point(lambda v: 255 if v > 24 else 0).getbbox()
    return img.crop((x0, 0, x1, 24))


def stack(lines):
    """One or two lines (baseline images), as close as they get with one clear pixel between their ink."""
    width = max(i.width for i in lines)
    if len(lines) > 1:
        width = max(width, W)

    def place(img, x, top):
        layer = Image.new('L', (width, 64))
        layer.paste(img, (x, top))
        return layer

    def ink(img):
        return img.point(lambda v: 255 if v > 64 else 0)

    def crop(img):
        x0, y0, x1, y1 = img.point(lambda v: 255 if v > 24 else 0).getbbox()
        return img.crop((x0, y0, x1, y1))

    first = place(lines[0], (width - lines[0].width) // 2, 0)
    if len(lines) == 1:
        return crop(first)
    a = ink(first)
    near = ImageChops.lighter(a, ImageChops.lighter(ImageChops.offset(a, 0, 1), ImageChops.offset(a, 0, -1)))
    best, mid = None, (width - lines[1].width) // 2
    # the second line may slide sideways so that descenders miss ascenders
    for x in (x for x in (mid, mid - 1, mid + 1, mid - 2, mid + 2) if 0 <= x <= width - lines[1].width):
        for top in range(5, 30):
            layer = place(lines[1], x, top)
            if not ImageChops.darker(near, ink(layer)).getbbox():
                got = crop(ImageChops.lighter(first, layer))
                if best is None or got.height < best.height:
                    best = got
                break
    return best


def splits(text):
    yield [text]
    for i, c in enumerate(text):
        if c == ' ':
            yield [text[:i], text[i + 1:]]
        elif c == '-':
            yield [text[:i + 1], text[i + 1:]]


def label(text):
    """-> (40x16 'L' image, size, squeeze)."""
    for squeeze in (1, 0.92, 0.85, 0.78):
        for size, weight in SIZES:
            if squeeze < 1 and size > 8:
                continue
            fits = []
            for parts in splits(text):
                img = stack([line(p, size, weight, squeeze) for p in parts])
                if img.width <= W and img.height <= H:
                    fits.append((len(parts), img.width, img.height, img))
            if fits:
                img = min(fits, key=lambda t: t[:3])[3]
                cell = Image.new('L', (40, 16))
                cell.paste(img, ((40 - img.width) // 2, (16 - img.height) // 2))
                return cell, size, squeeze
    raise ValueError('does not fit: ' + text)


def sheets():
    """-> [(row, the sheet plates.tsv asks for)]."""
    rows = {r['texture']: r for r in gfx.rows() if r['group'] == 'plates'}
    done, sizes = {}, {}  # texture id -> {(x, y): rotated cell}
    for line_ in (ROOT / 'gfx/plates.tsv').read_text(encoding='utf-8').splitlines():
        tid, rect, en, jp = line_.split('\t')[:4]  # a fifth column is the script's name of a shortened plate
        if not jp:  # the "same cells" line: only declares rects
            continue
        x, y = map(int, rect.split(',')[:2])
        cell, size, squeeze = label(SHORT.get(en, en))
        sizes[size] = sizes.get(size, 0) + 1
        if squeeze < 1:
            print('condensed to %d%%: %s' % (100 * squeeze, en))
        done.setdefault(tid, {})[x, y] = cell.transpose(Image.Transpose.ROTATE_270)
    print('sizes', sizes)
    out = []
    for tid, row in rows.items():
        sheet = tid.split('/')[1].split('.')[0]  # ssn_01 / spn_01
        cells = {**done['DATA03/%s.gim:lo' % sheet], **done[tid]}
        img = gfx.original(row)
        for xy, cell in cells.items():
            img.paste(Image.merge('RGBA', (cell, cell, cell, Image.new('L', cell.size, 255))), xy)
        out.append((row, img))
    return out


def stale():
    """Committed sheets that no longer match plates.tsv."""
    return ['%s is stale: run tools/gfx_plates.py' % row['png'] for row, img in sheets()
            if Image.open(ROOT / row['png']).convert('RGBA').tobytes() != img.convert('RGBA').tobytes()]


def main():
    for row, img in sheets():
        img.save(ROOT / row['png'])


if __name__ == '__main__':
    main()
