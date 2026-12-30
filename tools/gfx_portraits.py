"""Lettering on dialogue portraits (group portraits, DATA06 .tem): gfx/out/portraits/*.png and the rects of gfx/portraits.tsv.

  python -X utf8 tools/gfx_portraits.py

The body picture of a portrait has alpha 0-128. Only pixels that are opaque in the original are painted.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import gfx

ROOT = Path(__file__).resolve().parents[1]
FONT = {'heavy': 'Anton-Regular', 'sans': 'LiberationSans-Bold'}
S = 8                                    # supersampling
SEALS = ['Tb001_20a', 'Tn001_20a', 'Tn001_20b', 'Tu001_20a']   # Tu001_20b ends above the sign


def lettering(text, font, size, w, h, angle):
    """Coverage (0..1) of TEXT centred in a W x H area, its letters SIZE px high, turned clockwise by ANGLE."""
    path = ROOT / f'fonts/{FONT[font]}.ttf'
    side = 2 * max(w, h) * S
    im = Image.new('L', (side, side))
    face = ImageFont.truetype(str(path), 100)
    top, bottom = face.getbbox('H')[1::2]
    face = ImageFont.truetype(str(path), round(100 * size * S / (bottom - top)))
    x0, y0, x1, y1 = face.getbbox(text)
    ImageDraw.Draw(im).text(((side - x0 - x1) / 2, (side - y0 - y1) / 2), text, font=face, fill=255)
    im = im.rotate(-angle, Image.BICUBIC).crop(((side - w * S) // 2, (side - h * S) // 2, (side + w * S) // 2, (side + h * S) // 2))
    return np.asarray(im.resize((w, h), Image.BOX), float) / 255


def paint(px, box, cover, colour):
    x, y, w, h = box
    part = px[y:y + h, x:x + w, :3]
    part[:] = part + (np.array(colour, float) - part) * cover[..., None]


def seal(px):
    """The forbidden sign (kin, in a ring) on Tori's loincloth says NO, at the tilt of the character."""
    r, g, b, a = (px[..., i] for i in range(4))
    ys, xs = np.nonzero((r > 110) & (r < 200) & (g < 50) & (b < 50) & (a > 100))
    # the ring is the largest red thing: take the middle rows and columns of the red pixels
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    cx, cy, radius = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0 + y1 - y0) / 4
    red = np.median(px[ys, xs, :3], axis=0)
    ground = np.median(px[y0 - 4:y0 - 1, x0:x1, :3].reshape(-1, 3), axis=0)
    n = int(np.ceil(radius))
    box = int(cx) - n, int(cy) - n, 2 * n + 1, 2 * n + 1
    yy, xx = np.mgrid[box[1]:box[1] + box[3], box[0]:box[0] + box[2]] + 0.5
    inside = np.clip(radius * 0.86 -np.hypot(xx - cx, yy - cy) + 0.5, 0, 1)
    paint(px, box, inside, ground)
    paint(px, box, lettering('NO', 'heavy', radius,box[2], box[3], 25) * (inside > 0), red)
    return [box]


def ledger(px):
    """The merchant's account book (daifukucho), its title brushed on the cover: turned lettering, black on the paper."""
    x, y, w, h = LEDGER
    part = px[y:y + h, x:x + w, :3]
    light = part.min(2) > 95                                 # the paper; its shade grows lighter downwards
    grey = part.max(2).astype(int) - part.min(2) < 24
    paper = np.array([np.median(part[max(0, i - 6):i + 7][(light & grey)[max(0, i - 6):i + 7]], axis=0) for i in range(h)])
    part[:] = np.where(grey[..., None], paper[:, None], part)
    paint(px, (x, y, w, h), lettering('LEDGER', 'sans', w * 0.56, w, h, 90 - 5) * grey, (16, 12, 12))
    return [(x, y, w, h)]


LEDGER = 108, 238, 16, 67


def main():
    out = ROOT / 'gfx/out/portraits'
    out.mkdir(parents=True, exist_ok=True)
    lines = []
    for name, work, en, jp in [(n, seal, 'NO', '禁') for n in SEALS] + [('Tn037_17a', ledger, 'LEDGER', '大福帳')]:
        tid = f'DATA06/{name}.tem'
        t = gfx.load(tid)
        px = np.frombuffer(t.rgba(), np.uint8).reshape(t.h, t.w, 4).astype(float)
        old = px.copy()
        rects = work(px)
        px[old[..., 3] < 100] = old[old[..., 3] < 100]
        Image.fromarray(px.round().astype(np.uint8)).save(out / f'{name}.png')
        lines.append(f'{tid}\t{" ".join("%d,%d,%d,%d" % r for r in rects)}\t{en}\t{jp}\n')
    (ROOT / 'gfx/portraits.tsv').write_text(''.join(lines), encoding='utf8', newline='\n')


if __name__ == '__main__':
    sys.exit(main())
