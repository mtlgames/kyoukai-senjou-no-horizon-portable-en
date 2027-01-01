"""English credits in the ending movie (DATA10.DAT): gfx/credits.tsv -> work/movie/DATA10.DAT, which tools/build.py inserts.

  python -X utf8 tools/gfx_credits.py            draw and encode every keyframe group that shows credits (several minutes)
  python -X utf8 tools/gfx_credits.py preview FRAME ..   work/movie/preview.png: original over English, nothing encoded

The roll is three scrolls. A line at strip row y shows in frame i at y - speed * (i - first); the speeds were measured on the
original frames (docs/re/graphics.md). tools/pmf.py keeps the container: same frames, keyframes and sizes.
"""
import hashlib
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import pmf
from textscan import ISO, iso9660

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / 'work/movie'
OUT, STAMP = WORK / 'DATA10.DAT', WORK / 'DATA10.stamp'
LINES = ROOT / 'gfx/credits.tsv'
W, H, S = 480, 272, 8
# scroll: strip row 0 in this frame, px per frame, left edge on screen, right edge of the right column in the strip
SCROLLS = {'cast': (240, 1.518125, 230, 240), 'staff': (2190, 1.430625, 20, 236), 'last': (4380, 1.84375, 230, 246)}
INK = 228
CARD, CARD_BOX, CARD_SIZES = range(6549, 6701), (76, 104, 404, 172), (16, 16, 8.5, 8.5)  # the still card at the end, which fades


def lines():
    rows = [r.split('\t') for r in LINES.read_text(encoding='utf8').splitlines() if r[0] != '#']
    return [(s, float(y), int(x0), int(x1), en if en != '-' else '', right if right != '-' else '')
            for s, y, x0, x1, _, en, right, _ in rows]


def original():
    with ISO.open('rb') as f:
        for path, lba, size, _ in iso9660.listing(f):
            if path.endswith('/DATA10.DAT'):
                f.seek(lba * 2048)
                return f.read(size)
    raise FileNotFoundError('DATA10.DAT')


def ink(s, room, size=12.4):
    """One line, S rows per pixel, letters 9 px high, condensed only when wider than room."""
    font = ImageFont.truetype(str(ROOT / 'fonts/LiberationSans-Bold.ttf'), round(size * S))
    left, _, right, _ = font.getbbox(s, anchor='ls')
    img = Image.new('L', (right - left, 16 * S))
    ImageDraw.Draw(img).text((-left, 12.5 * S), s, font=font, fill=255, anchor='ls')
    width = min(room, round(img.width / S * 0.94))
    return np.asarray(img.resize((width, 16 * S), Image.Resampling.BOX), np.float32) / 255


def strips():
    """{scroll: (coverage of the English at S rows per pixel as a running sum, [bands of the Japanese])}"""
    out = {}
    for name, (_, _, left, edge) in SCROLLS.items():
        mine = [r[1:] for r in lines() if r[0] == name]
        cover = np.zeros((int(mine[-1][0] + 2 * H) * S, W - left), np.float32)
        for y, x0, _, en, right in mine:
            top, room = round((y - 8) * S), edge - x0
            if right:
                m = ink(right, 100)
                cover[top:top + m.shape[0], edge - m.shape[1]:edge] = m
                room = edge - m.shape[1] - 6 - x0
            if en:
                m = ink(en, room)
                cover[top:top + m.shape[0], x0:x0 + m.shape[1]] = m
        bands = [(y, x0, x1) for y, x0, x1, _, _ in mine]
        out[name] = np.vstack([np.zeros((1, W - left), np.float32), np.cumsum(cover, 0)]), bands
    return out


def card():
    x0, y0, x1, y1 = CARD_BOX
    cover = np.zeros((y1 - y0, x1 - x0), np.float32)
    for (_, y, x, _, en, _), size in zip([r for r in lines() if r[0] == 'card'], CARD_SIZES):
        m = ink(en, x1 - x, size).reshape(16, S, -1).mean(1)
        top = round(y - y0 - 12.5 + size * 0.36)  # centre the capitals on the original line
        cover[top:top + 16, x - x0:x - x0 + m.shape[1]] += m
    return np.minimum(cover, 1)


def draw(frames, done):
    """Repaint frames[i] for every i of done: {index: picture}. Returns the indices with credits in them."""
    changed, table, last = [], strips(), card()
    for i in done:
        if i in CARD:
            x0, y0, x1, y1 = CARD_BOX
            box = frames[i][y0:y1, x0:x1]
            box[:] = (last * box.max())[:, :, None].astype(np.uint8)
            changed.append(i)
            continue
        for name, (first, speed, left, _) in SCROLLS.items():
            total, bands = table[name]
            shift = speed * (i - first)
            shown = [(y - shift, x0, x1) for y, x0, x1 in bands if -10 < y - shift < H + 10]
            if not shown:
                continue
            pic = frames[i]
            for y, x0, x1 in shown:
                pic[max(0, round(y) - 9):max(0, round(y) + 10), max(0, left + x0 - 4):left + x1 + 6] = 0
            at = np.clip(np.round((shift + np.arange(H + 1)) * S).astype(int), 0, len(total) - 1)
            cover = (total[at[1:]] - total[at[:-1]]) / S
            pic[:, left:] = np.maximum(pic[:, left:], (cover * INK)[:, :, None]).astype(np.uint8)
            changed.append(i)
    return changed


def decode(data):
    """All frames as a file on disk: 2.6 GB is too much for memory."""
    WORK.mkdir(parents=True, exist_ok=True)
    src, raw = WORK / 'original.pmf', WORK / 'frames.rgb'
    src.write_bytes(data)
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', str(src), '-map', '0:v', '-fps_mode', 'passthrough', '-f', 'rawvideo',
                    '-pix_fmt', 'rgb24', str(raw)], check=True)
    src.unlink()
    return np.memmap(raw, np.uint8, 'r+').reshape(-1, H, W, 3)


def preview(wanted):
    data = original()
    src = WORK / 'original.pmf'
    src.write_bytes(data)
    pick = '+'.join(f'eq(n\\,{i})' for i in wanted)
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(src), '-vf', f'select={pick}', '-fps_mode', 'passthrough',
                          '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True, check=True).stdout
    src.unlink()
    before = np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3)
    after = {i: b.copy() for i, b in zip(sorted(wanted), before)}
    draw(after, sorted(wanted))
    Image.fromarray(np.hstack([np.vstack([b, a]) for b, a in zip(before, after.values())])).save(WORK / 'preview.png')


def stamp():
    """What the movie is made from, kept beside it: a changed line or drawing rule makes it stale."""
    return hashlib.sha1(LINES.read_bytes().replace(b'\r', b'') + Path(__file__).read_bytes().replace(b'\r', b'')).hexdigest()


def movie():
    """The English movie's bytes, encoded first when it is missing or older than its lines."""
    if not STAMP.exists() or STAMP.read_text() != stamp() or not OUT.exists():
        encode()
    return OUT.read_bytes()


def encode():
    WORK.mkdir(parents=True, exist_ok=True)
    data = original()
    frames = decode(data)
    count = len(pmf.access_units(pmf.es(data)))
    assert len(frames) == count, f'{len(frames)} pictures decoded, the movie has {count}'
    changed = sorted(set(draw(frames, range(count))))
    new = pmf.replace(data, frames, changed)
    assert len(new) == len(data)
    OUT.write_bytes(new)
    STAMP.write_text(stamp())
    del frames
    (WORK / 'frames.rgb').unlink()
    print(f'{len(changed)} of {count} frames redrawn: {OUT}')


def main(argv):
    if argv[:1] == ['preview']:
        return preview([int(a) for a in argv[1:]])
    encode()


if __name__ == '__main__':
    main(sys.argv[1:])
