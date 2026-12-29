"""Pixel-size icons: gfx/icons.tsv -> gfx/out/icons/*.png.

  python -X utf8 tools/gfx_icons.py
"""
from collections import Counter

from PIL import Image

from gfx_keyguides import NARROW, SANS, pixel_mask, run, text_mask

# fill, outline or glow of the dispatch states, sampled from the originals
STATES = {'DISPATCH': ((255, 255, 255), (83, 130, 181)), 'STANDBY': ((62, 90, 132), None),
          'ACCEPTED': ((79, 50, 50), None), 'ACTIVE': ((255, 255, 255), (130, 160, 130, 150))}

# the game's own 5-pixel letters of the small job strip, and an E to match
SMALL = {'E': '### #.. ##. #.. ###', 'N': '#..# ##.# #.## #..# #..#', 'T': '### .#. .#. .#. .#.',
         'S': '.### #... .##. ...# ###.', 'H': '#..# #..# #### #..# #..#', 'R': '###. #..# ###. #..# #..#',
         'K': '#..# #.#. ##.. #.#. #..#', 'B': '###. #..# ###. #..# ###.', 'G': '.### #... #.## #..# .##.',
         'W': '#...# #.#.# #.#.# #.#.# ##.##'}


def colours(sheet, rect):
    """Original colours inside rect, commonest first."""
    x, y, w, h = rect
    return [c for c, _ in Counter(sheet.orig.getpixel((i, j)) for j in range(y, y + h)
                                  for i in range(x, x + w)).most_common()]


def centred(sheet, rect, mask, colour):
    x, y, w, h = rect
    assert mask.width <= w and mask.height <= h, (rect, mask.size)
    sheet.put((x + (w - mask.width) // 2, y + (h - mask.height) // 2), mask, colour)


def draw(sheet, rect, text, style):
    x, y, w, h = rect
    if style in ('tile', 'sex', 'job'):
        if style == 'job':  # the code box hangs over the black frame: repaint the whole cell
            sheet.erase(rect, sheet.orig.getpixel((x, y + 9)))
            x, y, w, h = x + 1, y + 1, 16, 16
        corners = [(i, j) for i in (x, x + w - 1) for j in (y, y + h - 1)]
        if style == 'sex':
            paper = (255, 255, 255, 255)
        else:  # the tile's own colour: blue or purple, never the grey of the text box or the white of the kanji
            paper = next(c for c in colours(sheet, (x, y, w, h)) if max(c[:3]) - min(c[:3]) > 30)
        sheet.erase((x, y, w, h), paper)
        for i, j in corners:  # a job tile's bottom corners are under the text box: mirror the top ones
            sheet.img.putpixel((i, j), sheet.orig.getpixel((i, y if style == 'job' else j)))
        if style == 'sex':
            mask, _ = text_mask(text, SANS, 13, w, h, 13, w, cx=w / 2)
            sheet.put((x, y), mask, (79, 50, 50))
        else:
            centred(sheet, (x, y, w, h), pixel_mask(text, 9), (255, 255, 255))
    elif style == 'strip':
        seen = [c for c in colours(sheet, rect) if c[3] > 200]
        ink = max(seen, key=lambda c: sum(c[:3]))
        rim = next(c for c in seen if sum(c[:3]) < 400)
        dots, pen = [], x + (w - 1 - sum(SMALL[c].index(' ') + 1 for c in text)) // 2 + 1
        for c in text:
            rows = SMALL[c].split()
            dots += [(pen + i, y + 1 + j) for j, row in enumerate(rows) for i, dot in enumerate(row) if dot == '#']
            pen += len(rows[0]) + 1
        sheet.erase(rect)
        for i, j in dots:
            for p in ((i + a, j + b) for a in (-1, 0, 1) for b in (-1, 0, 1)):
                sheet.img.putpixel(p, rim)
        for p in dots:
            sheet.img.putpixel(p, ink)
    elif style == 'room':
        seen = colours(sheet, rect)
        paper = seen[0]
        ink = max(seen, key=lambda c: sum(abs(a - b) for a, b in zip(c, paper)) * bool(c[3]))
        sheet.erase(rect, paper if paper[3] else None)
        centred(sheet, rect, pixel_mask(text, 9), ink)
    elif style == 'state':
        fill, edge = STATES[text]
        sheet.erase(rect)
        kw = dict(w=w, h=h, baseline=12, cx=w / 2)
        if edge:
            outline, _ = text_mask(text, NARROW, 11, maxw=w, stroke=1, **kw)
            sheet.put((x, y), outline, edge)
        mask, scale = text_mask(text, NARROW, 11, maxw=w - 2, **kw)
        sheet.put((x, y), mask, fill)
        return scale
    elif style == 'field':
        dark, light = (72, 39, 39), (255, 255, 255)
        sheet.erase(rect)
        kw = dict(w=w, h=h, baseline=12, cx=w / 2)
        outline, scale = text_mask(text, NARROW, 11, maxw=w, stroke=2, **kw)
        sheet.put((x, y), outline, dark)
        mask, _ = text_mask(text, NARROW, 11, maxw=w - 4, **kw)
        sheet.put((x, y), mask, light)
        return scale
    elif style == 'sign':
        sheet.erase(rect)
        mask, scale = text_mask(text, NARROW, 11, w, h, 12, w, cx=w / 2)
        sheet.put((x, y), mask, (128, 128, 128))
        return scale
    elif style == 'hud':
        paper = colours(sheet, rect)[0]
        # the kanji and the small caption only: the whole rect would cut the hexagon's slanted border
        sheet.erase((x + 1, y, 21, 19), paper)
        sheet.erase((x + 4, y + 20, 14, 8), paper)
        mask, scale = text_mask(text, NARROW, 15, w, h, 19, w, cx=w / 2)
        sheet.put((x, y), mask, (255, 255, 255))
        return scale
    else:
        raise ValueError(style)


if __name__ == '__main__':
    run('icons', draw)
