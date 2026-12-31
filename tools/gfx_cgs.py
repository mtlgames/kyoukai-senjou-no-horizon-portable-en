"""Messages inside event pictures (group cgs): gfx/out/cgs/*.png, and the rects of gfx/cgs.tsv.

  python -X utf8 tools/gfx_cgs.py [ROW..]     (no argument: every picture; the tsv is always rewritten whole)

Each picture is a list of erase() areas (inpaint the Japanese) and text() lines, in texture pixels.
"""
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import gfx

ROOT = Path(__file__).resolve().parents[1]
FONTS = {'serif': 'LiberationSerif-Bold', 'sans': 'LiberationSans-Bold', 'narrow': 'LiberationSansNarrow-Bold',
         'thin': 'LiberationSansNarrow-Regular', 'heavy': 'Anton-Regular'}
S = 8  # supersampling
WHITE, BLACK = (235, 235, 235), (16, 16, 16)


def erase(poly, mode, thr=25, grow=1, size=9, fill=None):
    """mode: light/dark = stands out from its surroundings by thr; all = the whole polygon; or f(r, g, b) -> mask."""
    return 'erase', dict(poly=poly, mode=mode, thr=thr, grow=grow, size=size, fill=fill)


def text(s, at, h, color=WHITE, font='narrow', glow=None, edge=None, upright=False, behind=None, spread=0,
         align=0.5):
    """at = (x0, y0, x1, y1), the middle line of the lettering, or 4 corners TL TR BR BL. h = letter height.
    upright keeps the sides vertical; behind=N draws only where the original is darker than N (hair in front)."""
    if len(at) == 4 and not isinstance(at[0], tuple):
        x0, y0, x1, y1 = at
        d = np.array([x1 - x0, y1 - y0], float)
        n = np.array([0, 1.0]) if upright else np.array([-d[1], d[0]]) / np.hypot(*d)
        at = [tuple(p) for p in (np.array([x0, y0]) - n * h / 2, np.array([x1, y1]) - n * h / 2,
                                 np.array([x1, y1]) + n * h / 2, np.array([x0, y0]) + n * h / 2)]
    return 'text', dict(s=s, quad=at, color=color, font=font, glow=glow, edge=edge, behind=behind, spread=spread,
                        align=align)


def ribbon(s, points, h, fill, color=(235, 250, 250), glow=((150, 235, 235), 0.8, 0.5)):
    """Lettering along a curved band, spaced out to fill it. points = its middle line in reading order, h = letter
    height, fill = height of the strip that first gets the band's own colour (the darker pixels of each stretch)."""
    x, y = np.array(points, float).T
    t = np.r_[0, np.cumsum(np.hypot(np.diff(x), np.diff(y)))]
    fit = [np.polyfit(t, v, min(4, len(t) - 1)) for v in (x, y)]
    line = np.array([np.polyval(f, np.arange(0, t[-1], 0.25)) for f in fit]).T
    return 'ribbon', dict(s=s, line=line, h=h, fill=fill, color=color, glow=glow, quad=[tuple(p) for p in line])


def band(x0, y0, x1, y1, h):
    """The strip of height h around a line of lettering."""
    return [(x0, y0 - h / 2), (x1, y1 - h / 2), (x1, y1 + h / 2), (x0, y0 + h / 2)]


def bbox(points, pad, w, h):
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    x0, y0 = max(0, int(min(xs) - pad)), max(0, int(min(ys) - pad))
    x1, y1 = min(w, int(np.ceil(max(xs) + pad)) + 1), min(h, int(np.ceil(max(ys) + pad)) + 1)
    return x0, y0, x1 - x0, y1 - y0


def do_erase(img, orig, op):
    h, w = img.shape[:2]
    if op['mode'] == 'line':
        cv2.polylines(img, [np.array(op['poly'], np.int32)], False, op['fill'], 1, cv2.LINE_AA)
        return
    area = np.zeros((h, w), np.uint8)
    cv2.fillPoly(area, [np.array(op['poly'], np.int32)], 255)
    if op['fill'] is not None:
        img[area > 0] = op['fill']
        return
    mode = op['mode']
    if mode == 'flat':  # a cloth banner: each stretch along it gets the darker colour across it, the cloth
        a, b, c, d = np.array(op['poly'], float)
        start, axis = (a + d) / 2, (b + c) / 2 - (a + d) / 2
        ys, xs = np.nonzero(area)
        u = np.round((np.stack([xs, ys], 1) - start) @ (axis / np.hypot(*axis))).astype(int)
        px = orig[ys, xs].astype(float)
        for k in np.unique(u):
            near = px[np.abs(u - k) <= 6]
            img[ys[u == k], xs[u == k]] = near[np.argsort(near.sum(1))[:max(1, len(near) * 2 // 5)]].mean(0)
        return
    if mode == 'all':
        mask = area
    else:
        if callable(mode):
            r, g, b = (orig[:, :, i].astype(int) for i in range(3))
            hit = mode(r, g, b)
        else:
            grey = cv2.cvtColor(orig, cv2.COLOR_RGB2GRAY)
            kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (op['size'],) * 2)
            kind = cv2.MORPH_TOPHAT if mode == 'light' else cv2.MORPH_BLACKHAT
            hit = cv2.morphologyEx(grey, kind, kernel) > op['thr']
        mask = hit.astype(np.uint8) * 255
        if op['grow']:
            mask = cv2.dilate(mask, np.ones((3, 3), np.uint8), iterations=op['grow'])
        mask &= area
    img[:] = cv2.inpaint(img, mask, 3, cv2.INPAINT_TELEA)


def coverage(op, size):
    """Lettering coverage 0..1 at picture size, warped into the quad."""
    w, h = size
    quad = np.array(op['quad'], np.float32)
    bw = int(round((np.linalg.norm(quad[1] - quad[0]) + np.linalg.norm(quad[2] - quad[3])) / 2 * S))
    bh = int(round((np.linalg.norm(quad[3] - quad[0]) + np.linalg.norm(quad[2] - quad[1])) / 2 * S))
    font = ImageFont.truetype(str(ROOT / ('fonts/%s.ttf' % FONTS[op['font']])), 200)
    s, track = op['s'], op['spread'] * 200
    top = font.getbbox('H', anchor='ls')[1]
    bottom = font.getbbox('p', anchor='ls')[3] if set(s) & set('gjpqy,') else 0
    width = sum(font.getlength(c) for c in s) + track * (len(s) - 1)
    canvas = Image.new('L', (int(width) + 80, bottom - top + 60))
    draw, x = ImageDraw.Draw(canvas), 40.0
    if track:
        for c in s:
            draw.text((x, 30 - top), c, font=font, fill=255, anchor='ls')
            x += font.getlength(c) + track
    else:
        draw.text((x, 30 - top), s, font=font, fill=255, anchor='ls')
    scale = bh / (bottom - top)
    out_w = min(bw, int(width * scale))  # condense only what does not fit
    ink = canvas.crop((40, 0, 40 + int(width), canvas.height))
    ink = ink.resize((max(1, out_w), max(1, int(ink.height * scale))), Image.Resampling.LANCZOS)
    pad = 4 * S
    box = Image.new('L', (bw + 2 * pad, bh + 2 * pad))
    box.paste(ink, (pad + int((bw - out_w) * op['align']), pad - int(30 * scale)))
    src = np.array([(pad, pad), (pad + bw, pad), (pad + bw, pad + bh), (pad, pad + bh)], np.float32)
    m = cv2.getPerspectiveTransform(src, quad * S)
    big = cv2.warpPerspective(np.array(box), m, (w * S, h * S), flags=cv2.INTER_LINEAR)
    return cv2.resize(big, (w, h), interpolation=cv2.INTER_AREA).astype(float) / 255


def do_ribbon(img, op):
    line, half = op['line'], op['fill'] / 2
    h, w = img.shape[:2]
    # place along (u) and across (v, down the letters) the band of every pixel, supersampled
    step = np.gradient(line, axis=0)
    step /= np.hypot(*step.T)[:, None]
    ys, xs = (np.mgrid[0:h * 4, 0:w * 4] + 0.5) / 4 - 0.5
    x0, y0, bw, bh = bbox(line, op['fill'], w, h)
    part = np.s_[y0 * 4:(y0 + bh) * 4, x0 * 4:(x0 + bw) * 4]
    px, py = xs[part].ravel(), ys[part].ravel()
    close = np.zeros((h, w), np.uint8)
    cv2.polylines(close, [np.round(line).astype(np.int32)], False, 1, int(op['fill']) + 6)
    close = np.repeat(np.repeat(close, 4, 0), 4, 1)[part].ravel() > 0
    near = np.zeros(px.size, int)
    near[close] = np.concatenate([
        np.argmin((a[:, None] - line[:, 0]) ** 2 + (b[:, None] - line[:, 1]) ** 2, 1)
        for a, b in zip(np.array_split(px[close], 100), np.array_split(py[close], 100))])
    d = np.array([px, py]).T - line[near]
    v = d[:, 1] * step[near, 0] - d[:, 0] * step[near, 1]
    u = d[:, 0] * step[near, 0] + d[:, 1] * step[near, 1]
    inside = close & (np.abs(u) < 0.5)  # past an end the nearest point is the end itself
    u = near * 0.25 + u

    def shrink(values):
        full = np.zeros((h * 4, w * 4))
        full[part] = np.where(inside, values, 0).reshape(full[part].shape)
        return cv2.resize(full, (w, h), interpolation=cv2.INTER_AREA)

    # the strip in the band's own colour: over 24 pixels of its length, the mean of the darkest fifth
    at = near.reshape(bh * 4, bw * 4)[2::4, 2::4] / 4
    strip = (np.abs(v) <= half - 1).reshape(bh * 4, bw * 4)[2::4, 2::4] & inside.reshape(bh * 4, bw * 4)[2::4, 2::4]
    crop = img[y0:y0 + bh, x0:x0 + bw].astype(float)
    places = np.arange(0, line.shape[0] / 4 + 6, 6)
    stretches = [(p, crop[strip & (np.abs(at - p) <= 12)]) for p in places]
    places, tones = [p for p, c in stretches if len(c)], []  # a stretch off the picture has no tone
    for c in (c for _, c in stretches if len(c)):
        tones.append(c[np.argsort(c.sum(1))[:max(1, len(c) // 5)]].mean(0))
    tone = np.stack([np.interp(at, places, [c[i] for c in tones]) for i in range(3)], 2)
    full = np.zeros((h, w, 3))
    full[y0:y0 + bh, x0:x0 + bw] = tone
    paint(img, shrink(np.abs(v) <= half), full)

    font = ImageFont.truetype(str(ROOT / 'fonts/LiberationSansNarrow-Bold.ttf'), 200)
    cap = -font.getbbox('H', anchor='ls')[1]
    k = cap / op['h']  # font pixels per picture pixel
    room, width = line.shape[0] / 4 * k, font.getlength(op['s'])
    track = min((room * 0.97 - width) / len(op['s']), cap * 0.25)
    canvas = Image.new('L', (int(room) + 1, cap + 80))
    draw, pen = ImageDraw.Draw(canvas), (room - width - track * (len(op['s']) - 1)) / 2
    for c in op['s']:
        draw.text((pen, cap + 40), c, font=font, fill=255, anchor='ls')
        pen += font.getlength(c) + track
    ink = np.array(canvas.filter(ImageFilter.GaussianBlur(k / 8)))
    where = [a.astype(np.float32).reshape(bh * 4, bw * 4) for a in (u * k, v * k + cap / 2 + 40)]
    cov = cv2.remap(ink, *where, cv2.INTER_LINEAR, borderValue=0).ravel()
    cov = np.clip(shrink(cov / 255) * 1.15, 0, 1)
    color, radius, strength = op['glow']
    paint(img, cv2.GaussianBlur(cov, (0, 0), radius) * strength, color)
    paint(img, cov, op['color'])


def paint(img, alpha, color):
    a = np.clip(alpha, 0, 1)[:, :, None]
    img[:] = np.round(img * (1 - a) + np.array(color, float) * a).astype(np.uint8)


def do_text(img, orig, op):
    cov = coverage(op, (img.shape[1], img.shape[0]))
    cov = np.clip(cov * 1.15, 0, 1)
    keep = 1.0
    if op['behind']:
        keep = (cv2.cvtColor(orig, cv2.COLOR_RGB2GRAY) < op['behind']).astype(float)
    if op['glow']:
        color, radius, strength = op['glow']
        halo = cv2.GaussianBlur(cv2.dilate(cov, np.ones((2, 2))), (0, 0), radius)
        paint(img, halo * strength * keep, color)
    if op['edge']:
        paint(img, cv2.dilate(cov, np.ones((3, 3))) * keep, op['edge'])
    paint(img, cov * keep, op['color'])


def box(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def ev13_121():
    g = ((190, 200, 185), 1.6, 0.55)
    return [
        erase(band(186, 168, 240, 136, 17), 'all'),
        erase(band(193, 187, 312, 111, 27), 'all'),
        erase(band(210, 210, 311, 144, 30), 'all'),
        erase(band(243, 224, 301, 185, 15), 'all'),
        text('Horizon-sama', (189, 166, 237, 136), 8, glow=g),
        text('3rd Safety Release', (197, 186, 308, 117), 13, font='serif', glow=g),
        text("'Soul Activation'", (214, 208, 307, 148), 15, (250, 240, 20), 'serif', glow=((150, 140, 0), 1.8, 0.7)),
        text('Please proceed', (247, 222, 298, 188), 7, glow=g),
    ]


def ev13_142_03():
    pink, gold = (196, 148, 190), (108, 74, 0)
    dim = (112, 92, 112)
    g = ((90, 50, 90), 1.2, 0.5)
    goldish = lambda r, g, b: (r > 40) & (g > 25) & (b < g)
    light = lambda r, g, b: (r > 65) & (b > 65)
    return [
        erase([(66, 0), (115, 0), (113, 17), (80, 14)], light),
        erase([(48, 13), (106, 24), (103, 45), (46, 36)], goldish, grow=2),
        text('...ase', (80, 3, 111, 9), 9, (150, 130, 150)),
        text('0 sec', (52, 24, 101, 36), 13, gold, 'serif', glow=((60, 40, 0), 1.5, 0.6)),
        erase([(167, 61), (172, 59), (205, 72), (202, 80), (168, 71)], 'light', 20),
        erase([(162, 79), (175, 83), (208, 96), (205, 106), (164, 94)], 'light', 20),
        erase([(160, 96), (184, 103), (182, 113), (161, 108)], 'light', 20),
        text('Gear Equip', (169, 65, 204, 77), 8, pink, glow=g),
        text('Link: Normal', (163, 86, 206, 100), 8, pink, glow=g),
        text('Verified', (162, 101, 184, 109), 7, pink, glow=g),
        erase([(322, 44), (361, 56), (357, 66), (320, 54)], 'light', 18),
        erase([(302, 53), (335, 64), (332, 76), (300, 66)], lambda r, g, b: (b > 110) & (r < 150) & (g > 80),
              grow=2),
        text('Emotion Input', (322, 48, 360, 61), 6, (170, 140, 170), glow=g),
        text('Accepted', (309, 61, 335, 70), 8, (100, 170, 210), glow=((30, 60, 90), 1.2, 0.5)),
        erase([(433, 123), (475, 137), (472, 148), (431, 134)], lambda r, g, b: (r > 35) & (b > 35), grow=1),
        erase([(428, 138), (462, 150), (459, 164), (426, 152)], goldish, grow=2),
        text('Safety', (436, 130, 471, 142), 8, dim),
        text('Soul', (431, 146, 458, 155), 10, gold, 'serif', glow=((60, 40, 0), 1.2, 0.5)),
        erase([(36, 201), (50, 206), (46, 214), (35, 210)], lambda r, g, b: r > 75),
        erase([(48, 214), (76, 222), (72, 234), (50, 228)], lambda r, g, b: (r > 60) & (r < 180), grow=1),
        erase([(72, 228), (113, 240), (108, 250), (72, 238)], lambda r, g, b: (r > 60) & (r < 180), grow=1),
        text('Horizon Ariadust', (33, 213, 112, 244), 10, (175, 125, 185), behind=75),
    ]


def ev14_311():
    white_on_green = lambda r, g, b: (r > 130) & (b > 130)
    return [
        erase([(281, 0), (432, 0), (438, 22), (418, 68), (380, 61), (345, 50), (313, 45), (279, 37)],
              lambda r, g, b: ((r > 225) & (b > 215) & (g > 190)) | ((r > 215) & (r - g > 40) & (b > 110)), grow=2),
        text('Asama Shrine', [(290, -1), (440, 29), (427, 63), (277, 33)], 0, (255, 250, 250), 'serif',
             glow=((230, 110, 120), 1.6, 0.9)),
        erase(band(372, 149, 480, 172, 9.5), white_on_green),
        text('Asama Shrine', (376, 150, 478, 171.5), 8, (250, 255, 250)),
        erase([(293, 215), (345, 224), (400, 236), (442, 247), (480, 253), (480, 272), (408, 272), (380, 262),
               (293, 243)], lambda r, g, b: (r > 110) & (g < 70) & (b < 80) & (r - g > 70), grow=2),
        text('School Entrance Ceremony', (297, 231, 478, 263), 15, (255, 10, 25), 'serif',
             glow=((120, 0, 10), 1.8, 0.8)),
    ]


def ev16_203_02():
    g = ((0, 0, 0), 1.0, 0.4)
    grey, ink = (170, 168, 165), (50, 44, 10)

    def row(x0, y0, x1, y1, pad=4.5):
        return [(x0, y0 - pad), (x1, y1 - pad), (x1, y1 + pad), (x0, y0 + pad)]

    ops = [
        erase([(221, 74), (389, 108), (386, 119), (219, 87)], 'light', 8, 2, 17),
        erase(row(182, 92, 238, 103, 4), 'light', 18),
        erase(row(207, 108.5, 355, 141), 'dark', 14),
        erase(row(205, 135.5, 401, 180), 'light', 18),
        erase(row(234, 151, 262, 157), 'light', 18),
        erase(row(202, 160.5, 377, 204.5), 'light', 18),
        erase(row(201, 186.5, 214, 189), 'light', 18),
        erase(row(226, 191, 344, 223), 'light', 18),
        erase([(199, 209), (216, 211), (297, 232), (295, 239), (268, 232), (199, 215)], 'light', 18),
        text('Inari SANCT', (226, 81, 385, 114), 11, (190, 160, 160), 'serif', glow=g, spread=0.05),
        text('Musashi Live Transmission', (183, 92, 262, 107.5), 6, (215, 180, 180)),
        text("Maru-Be: 'OK, while Shiro-kun buys time,", (209, 109, 354, 140), 6.5, ink, align=0),
        text("Asama: 'Mine can attach video and such, so if", (206, 135.5, 398, 179), 6.5, grey, align=0),
        text("you need it, go ahead.'", (233, 151, 318, 170), 6.5, grey, align=0),
        text("Asama: 'It lags, so please stop doing that!'", (203, 161, 378, 204.5), 6.5, grey, align=0),
        text('Me:', (202, 186.5, 215, 190), 6.5, grey, align=0),
        text("'D-Damn, no mercy, as usual!'", (227, 192, 343, 222), 6.5, grey, align=0),
        text('Me has reconnected.', (217, 213, 295, 235), 5.5, (150, 145, 140), align=0),
    ]
    # On-screen JIS kana keyboard at the bottom of the terminal -> English QWERTY
    ox, oy = 185.0, 219.5
    ux, uy = 16.31, 4.44
    vx, vy = -1.5, 13.5
    rows = ['1234567890-= ', 'QWERTYUIOP[] ', "ASDFGHJKL;'  ", 'ZXCVBNM,./   ', '             ']
    for r_i, keys in enumerate(rows):
        for c_i, ch in enumerate(keys):
            cx = ox + c_i * ux + r_i * vx
            cy = oy + c_i * uy + r_i * vy
            if cy - 7 >= 272 or cx - 6 >= 415:
                continue
            # Erase inside the keycap border while keeping the grey key outlines
            p = 0.42 if r_i == 4 else 0.35
            kx0, ky0 = cx - 0.35 * ux - p * vx, cy - 0.35 * uy - p * vy
            kx1, ky1 = cx + 0.35 * ux - p * vx, cy + 0.35 * uy - p * vy
            kx2, ky2 = cx + 0.35 * ux + p * vx, cy + 0.35 * uy + p * vy
            kx3, ky3 = cx - 0.35 * ux + p * vx, cy - 0.35 * uy + p * vy
            ops.append(erase([(kx0, ky0), (kx1, ky1), (kx2, ky2), (kx3, ky3)], 'all', fill=(28, 26, 26)))
            if ch != ' ' and cy < 270:
                ops.append(text(ch, (cx - 0.30 * ux, cy - 0.30 * uy, cx + 0.30 * ux, cy + 0.30 * uy),
                                7.2, (155, 152, 150), 'sans', glow=g))
    return ops


def ev16_322():
    bright = lambda r, g, b: (r > 110) & (g > 100) & (b > 100)
    return [
        erase([(184, 37), (217, 22), (221, 31), (188, 46)], lambda r, g, b: (g > 110) & (b > 110)),
        text('Inari SANCT', (187, 41, 219, 26), 5.5, (255, 225, 225)),
        erase([(183, 82), (220, 75), (220, 97), (183, 112)], 'all', fill=(49, 39, 45)),
        text('Approved', (180, 101, 224, 87), 11, (240, 240, 245), 'serif'),
    ]


def ev19_185():
    pale = ((255, 215, 205), 1.2, 0.6)
    return [
        erase([(73, 75), (245, 18), (249, 46), (81, 101)], 'light', 10, 2, 15),
        erase([(283, 24), (392, 101), (388, 128), (281, 51)], 'light', 12, 2, 15),
        erase(band(63, 124, 167, 241, 19), 'all'),
        erase(band(257, 245.5, 405, 164, 23), 'all'),
        text('Under Treatment', (94, 82, 232, 36), 13, (255, 253, 245), 'serif', edge=(228, 165, 130), upright=True),
        text('Under Treatment', (291, 45, 382, 110), 13, (255, 253, 245), 'serif', edge=(228, 165, 130),
             upright=True),
        text('Under Treatment', (65, 128, 165, 240), 13, (255, 240, 238), 'serif', glow=pale, upright=True),
        text('Under Treatment', (262, 243, 401, 167), 15, (255, 240, 238), 'serif', glow=pale, upright=True),
    ]


def ev23_216_01():
    g = ((90, 90, 80), 1.2, 0.6)
    edge = (40, 45, 20)
    return [
        erase([(25, 87), (45, 91), (101, 112), (97, 128), (60, 117), (26, 109)],
              lambda r, g, b: (b > 75) & (r > 75) & (g > 75), grow=2),
        text('Purification Ward', (27, 99, 98, 119), 13, WHITE, 'serif', glow=g, edge=edge),
        erase([(428, 49), (452, 56), (480, 70), (480, 93), (450, 80), (428, 70)],
              lambda r, g, b: (r > 75) & (b > 75), grow=2),
        text('Smite Evil', (431, 62, 479, 80), 12, WHITE, 'serif', glow=g, edge=edge),
        erase(band(212, 70.5, 314, 50.5, 8), lambda r, g, b: (r > 105) & (b > 105), grow=1),
        text('Asama Shrine', (216, 70, 310, 51.5), 8, (235, 250, 235)),
    ]


def ev08_084():
    return [
        erase(box(317, 119, 345, 130), 'all', fill=(198, 247, 255)),
        erase(box(345, 119, 367, 130), 'all', fill=(198, 247, 255)),
        text('Transmitting', (320, 124.5, 364, 124.5), 7.5, (80, 100, 215), 'sans'),
    ]


def ev08_093():
    ink = (28, 26, 30)

    def line(x0, y0, x1, y1, pad=7):
        return [(x0, y0 - pad), (x1, y1 - pad), (x1, y1 + pad), (x0, y0 + pad)]

    def rub(poly, thr=10):
        return erase(poly, 'dark', thr, 2, 9)

    return [
        rub([(322, 130), (472, 138), (474, 154), (322, 151)]),
        rub(line(345, 181, 480, 189.5)),
        rub(line(345, 205, 432, 214)),
        rub(line(328, 230, 480, 244, 6.5)),
        rub(line(305, 245, 480, 262.5, 6.5)),
        rub(line(294, 259, 425, 274, 5.5)),
        text('How to Save Her', (329, 142, 468, 148), 13, ink, 'thin', spread=0.05),
        text('Benefits of going', (378, 182, 480, 189), 9.5, ink, 'thin'),
        text('Secure sovereignty', (372, 208, 464, 215), 9.5, ink, 'thin'),
        text('Abilities a state needs:', (340, 229, 478, 242), 8.5, ink, 'thin'),
        text('1. To equal other states', (320, 245, 470, 260), 8, ink, 'thin'),
        text('2. To sustain the state', (305, 261, 424, 272), 7.5, ink, 'thin'),
    ]


def GGU_064_a():
    ivory = (232, 232, 225)
    return [
        erase(box(200, 227, 292, 236), lambda r, g, b: (r > 225) & (g > 215) & (b > 150)),
        text('Kitano Tenmangu', (207, 231.5, 284, 231.5), 6, (255, 252, 225)),
        erase(box(268, 239, 300, 246), lambda r, g, b: (r > 90) & (g > 90) & (b > 90), grow=1),
        text('Musashi', (270, 242.5, 298, 242.5), 5.5, ivory),
        erase(box(206, 244, 285, 253), lambda r, g, b: (r > 70) & (g > 70) & (b > 70), grow=1),
        text("Release Musashi's tow-belt link?", (207, 248.5, 284, 248.5), 6.5, ivory),
        erase(box(228, 255, 269, 272), 'all', fill=(245, 244, 240)),
        text('Approved', (230, 263, 267, 263), 11, BLACK, 'serif'),
    ]


def GGU_099_a():
    return [
        erase(box(184, 217, 252, 234), lambda r, g, b: (r > 80) & (g > 80) & (b > 90), grow=1),
        text('Receiving Audio', (185, 226, 251, 226), 9.5, (238, 238, 245), 'sans'),
    ]


def GGU_104_a():
    # the top of the speech bubble, which the Japanese heading overlapped: redrawn
    rim = [(275, 91), (281, 88), (288, 90), (294, 87), (300, 89), (305, 90), (311, 88), (316, 87), (322, 89),
           (327, 90)]
    return [
        erase(box(291, 57, 348, 61), lambda r, g, b: (r > 165) & (b > 165), grow=0),
        text('Asama Shrine', (294, 59, 344, 59), 4.5, (245, 255, 245)),
        erase(box(270, 66, 333, 87), lambda r, g, b: (r > 90) & (g > 80) & (b < g - 25), grow=2),
        erase(rim + [(327, 86), (275, 86)], 'all', fill=(72, 54, 46)),
        erase([(274, 91), (325, 88), (327, 101), (275, 105)], 'all', fill=(155, 36, 36)),
        erase(rim + [(327, 93), (275, 93)], 'all', fill=(155, 36, 36)),
        erase(rim, 'line', fill=(225, 195, 195)),
        erase(box(324, 90, 333, 100), lambda r, g, b: (g > 75) & (b > 75)),
        erase(box(295, 100, 360, 111), lambda r, g, b: (g > 75) & (b > 75)),
        erase([(341, 79), (344, 77), (358, 78), (362, 82), (359, 85), (345, 84)], 'all', fill=(245, 232, 232)),
        text('Try it!', (343, 81, 360, 81), 4.5, (170, 30, 40)),
        text('Recommended!!', (271, 79, 336, 76), 13, (250, 236, 30), 'heavy', glow=((110, 90, 0), 1.5, 0.7)),
        text('Ley line travel', (279, 96.5, 341, 94.5), 9, (250, 90, 20), 'sans', edge=(250, 190, 40)),
        text('is just what we advise!!', (290, 108, 361, 105), 8, (240, 225, 225), 'sans'),
    ]


def GGU_200_a():
    lit = lambda r, g, b: (r > 90) & (g > 90) & (b > 100)
    return [
        erase(box(0, 175, 39, 188), lit, grow=1),
        text('Transmitting', (1, 181.5, 39, 181.5), 8, (225, 232, 240), 'narrow'),
        erase(box(432, 183, 468, 197), lit, grow=1),
        text('Transmitting', (431, 189, 469, 191), 8, (225, 232, 240), 'narrow'),
    ]


def BG03_221():
    carve = dict(color=(62, 72, 68), font='serif', edge=None, glow=((215, 228, 215), 0.7, 0.55))

    def line(s, i, h=9.5):
        y = 94 + i * 21
        return text(s, (167, y, 308, y + 28), h, upright=True, **carve)

    return [
        # one area per vertical column, so the stone between them keeps its grain
        *[erase(box(*c), 'dark', 10, 1, 9) for c in ((172, 105, 188, 182), (217, 88, 232, 160),
                                                      (245, 95, 261, 212), (283, 106, 298, 170))],
        line('1638', 0, 11), line('For the repose of', 1), line('the girl Horizon A.', 2),
        line('All the people of Musashi', 3, 8.5),
    ]


def BG19_154_BG1():
    white = lambda r, g, b: r > 90
    return [
        erase(box(183, 68, 286, 76), white),
        erase([(4, 24), (52, 47), (52, 56), (4, 33)], white),
        erase([(419, 47), (471, 23), (471, 33), (419, 57)], white),
        text('Asama Shrine', (190, 71, 280, 71), 7),
        text('Asama Shrine', (6, 29, 50, 51), 7),
        text('Asama Shrine', (420, 53, 470, 28), 7),
    ]


def GGU_154_a():
    return [
        erase([(322, 0), (414, 0), (414, 19), (326, 38), (318, 38)], 'all'),
        text('Asama Shrine', (324, 21, 411, 6), 19, (255, 250, 252), glow=((250, 170, 190), 1.4, 0.6)),
        erase([(405, 165), (480, 148), (480, 186), (405, 200)], lambda r, g, b: (r > 80) & (b > 90), grow=2),
        text('YES', [(476, 158), (411, 172), (414, 194), (479, 180)], 21, (250, 250, 250), 'serif',  # seen from behind
             glow=((200, 210, 240), 2, 0.6)),
    ]


def GGU_176_a():  # the big signs are seen from behind: right to left
    pale = lambda r, g, b: r > 60
    glow = ((180, 120, 130), 1.6, 0.6)
    return [
        erase([(300, 9), (388, 5), (388, 43), (345, 46), (300, 45)], pale, grow=2),
        text('Asama Shrine', [(384, 14), (304, 20), (304, 41), (384, 36)], 20, glow=glow),
        erase([(174, 20), (262, 14), (262, 34), (174, 39)], pale, grow=2),
        text('White Sand Pedestal', [(257, 20), (178, 24), (178, 36), (257, 32)], 11, edge=(150, 50, 80)),
        erase([(88, 0), (134, 0), (134, 41), (122, 34), (106, 22)], lambda r, g, b: r > 75, grow=1),
        text('Asama', [(132, 10), (94, -14), (94, 6), (132, 32)], 17, glow=glow),
        erase([(35, 28), (97, 66), (97, 75), (35, 38)], lambda r, g, b: r > 100),
        text('Asama Shrine', (38, 35, 95, 69), 7),
        erase(box(244, 95, 289, 101), lambda r, g, b: r > 125),
        text('Asama Sh', (247, 99, 288, 98), 6),  # the rest is behind her hand
    ]


def ev12_166():
    yellow = (255, 255, 0)
    return [
        erase(box(82, 74, 148, 90), 'all', fill=yellow),
        text('Metabo Rip-Off', (83, 82, 147, 82), 11, BLACK, 'heavy'),
        erase(box(102, 97, 127, 104), 'all', fill=yellow),
        text('Ohiroshiki', (102, 101, 127, 101), 6, (70, 70, 0), 'narrow'),
    ]


def ev18_116_02():
    face = [(222, 0), (360, 0), (364, 72), (338, 172), (208, 152), (214, 60)]
    at = (207, 77, 361, 97)
    return [
        erase(face, 'dark', 5, 4, 21),
        erase(face, 'light', 5, 4, 21),
        text('ENGLAND', tuple(v + 1.5 for v in at), 36, (255, 212, 196), 'serif'),
        text('ENGLAND', at, 36, (186, 74, 62), 'serif'),
    ]


def GGU_053_a():  # the purification prayer (harae kotoba): the plates carry its refrain, the rings its text
    lit = dict(color=(240, 253, 253), glow=((0, 225, 232), 2.2, 1.0))
    return [
        ribbon('AWAGIHARA', [(121, 3), (116, 9), (112, 22), (110.5, 36), (111.5, 50)], 6, 9),
        ribbon('CLEANSE US, PURIFY US', [(106, 74), (107.5, 85), (110, 101), (114, 121), (118.5, 139), (125, 157),
                                         (131, 173), (136, 184)], 7.5, 14),
        ribbon('HEAR US', [(149, 196), (153, 206), (158.5, 218), (165, 230)], 5.5, 9),
        ribbon('CLEANSE, PURIFY', [(231, 57), (234, 72), (240, 94), (246, 113), (249.5, 123), (253, 134)], 6.5, 10),
        erase(band(133, 241.5, 260.5, 228, 17), 'all'),
        text('CLEANSE US, PURIFY US', (134, 241.5, 260, 228.2), 13, **lit),
        erase([(104, 256), (123, 253), (123, 265), (104, 267)], 'all'),
        text('SEAL', (105, 261, 122, 259.5), 9, **lit),
    ]


def ev25_130_02():  # as GGU_053_a; the right side of the ring is its back, so it runs upwards
    return [
        ribbon('CLEANSED AT AWAGIHARA, THE GREAT GODS CAME FORTH',
               [(133, -7), (130, 1), (125, 14), (121.5, 32), (119.5, 60), (120, 85), (123, 112), (128, 148), (135, 180),
                (144, 204), (157, 232), (174, 260), (188, 280)], 7, 12),
        ribbon('CLEANSE US, PURIFY US', [(105, 114), (107, 130), (111, 149), (117, 171), (123, 193), (130, 214),
                                         (138.5, 233), (148, 251), (160, 269), (166, 278)], 11, 16),
        ribbon('ALL EVIL, SIN AND IMPURITY, CLEANSE AND PURIFY',
               [(342, 280), (346, 270), (351, 258), (356, 243), (361, 224), (365, 204), (368, 184), (369.5, 160),
                (369.5, 136), (367.5, 112), (364, 88), (361, 74), (357.5, 60), (350.5, 41)], 7, 12),
        ribbon('CLEANSE US', [(377, 96), (376, 82), (373, 66), (369, 50), (364.5, 34)], 7, 11),
        erase([(62, 205), (102, 210), (102, 236), (62, 231)], lambda r, g, b: b > 50, grow=2),
        text('Internal', [(100, 211), (64, 206), (64, 217), (100, 222)], 0, (80, 215, 220), 'serif',  # seen from behind
             glow=((20, 110, 115), 1.5, 0.6)),
        text('Ether', [(96, 223), (68, 219), (68, 230), (96, 234)], 0, (80, 215, 220), 'serif',
             glow=((20, 110, 115), 1.5, 0.6)),
    ]


def ev03_bg():
    ink = dict(color=(50, 50, 56), edge=(245, 248, 255))
    rows = [(77, 'Release Date:', 'February 28, 2013'), (93, 'Price:', 'First-Run Limited Edition  10,479 yen (tax incl.)'),
            (109, '', 'Standard Edition  6,279 yen (tax incl.)'), (133, 'Publisher:', 'Kadokawa Games'),
            (149, 'Planning/Production:', 'ASCII Media Works'), (165, 'Developer:', 'Tenky'),
            (181, 'Genre:', 'Academy Sengoku RPG')]
    letters = lambda r, g, b: b < 150  # and their white rims, by grow; the sky's blue is brighter
    out = [erase(box(13, 38, 212, 59), letters, grow=3),
           text('Horizon in the Middle of Nowhere', (17, 50, 211, 50), 15, font='serif', **ink),
           erase(box(28, 66, 294, 192), letters, grow=3)]
    for y, label, value in rows:
        for s, x0, x1, align in ((label, 24, 105, 1), (value, 110, 294, 0)):
            tail = 2 * bool(set(s) & set('gjpqy,'))  # text() fits letters and descenders into h
            out.append(text(s, (x0, y + tail / 2, x1, y + tail / 2), 8 + tail, align=align, **ink))
    return out


def thumbnail_GGU_999_a(img):
    """Card: replace the upright Japanese on the black half; the upside-down EVENT CG is the original design."""
    big = Image.new('L', (96 * S, 54 * S))
    ImageDraw.Draw(big).ellipse([(48 - 23.7) * S, (27 - 23.7) * S, (48 + 23.7) * S, (27 + 23.7) * S],
                                outline=110, width=int(0.6 * S))
    ring = np.array(big.resize((96, 54), Image.Resampling.BOX))
    img[5:26, 12:84] = ring[5:26, 12:84, None]
    do_text(img, img.copy(), text('MEMORIES', (15, 17.5, 81, 17.5), 11, (0, 0, 0), 'serif',
                                  edge=(200, 200, 200))[1])
    return [(12, 5, 72, 21)]


# ---- scenery signs (D10) ----

WOOD, PALE = (45, 26, 12), (236, 234, 244)


def keep(poly, where=None):
    """Put the original pixels back inside poly (where=f(r, g, b): only those): things in front of a sign."""
    return 'keep', dict(poly=poly, where=where)


def sign(x0, y0, x1, y1, words, color=WOOD, thr=10, font='sans'):
    """A name board: erase the dark kanji in the box and stack the words of 'A|B' in it."""
    words = words.split('|')
    step = (y1 - y0) / len(words)
    return [erase(box(x0, y0, x1, y1), 'dark', thr, 1, 21),
            *[text(w, (x0 + 0.5, y0 + step * (i + 0.5), x1 - 0.5, y0 + step * (i + 0.5)), min(step * 0.86, 16),
                   color, font) for i, w in enumerate(words)]]


def strip(x0, y0, x1, y1, w):
    """band() for a steep line: w across the line, not up and down."""
    n = np.array([y1 - y0, x0 - x1], float) * w / 2 / np.hypot(x1 - x0, y1 - y0)
    a, b = np.array([x0, y0], float), np.array([x1, y1], float)
    return [tuple(p) for p in (a - n, b - n, b + n, a + n)]


def banner(s, x0, y0, x1, y1, h, color=PALE, wide=None, spread=0.04):
    """Lettering running down a hanging banner from (x0, y0) to (x1, y1), letter tops facing right."""
    return [erase(strip(x0, y0, x1, y1, wide or h * 1.35), 'flat'),
            text(s, (x0, y0, x1, y1), h, color, 'sans', spread=spread)]


def ring(points, h, color=(255, 255, 255), glow=((150, 250, 250), 0.8, 0.5), fill=None):
    """The purification prayer repeated along one arc of a magic circle, clockwise."""
    length = sum(np.hypot(*np.subtract(b, a)) for a, b in zip(points, points[1:]))
    words, s = 'CLEANSE US, PURIFY US,'.split(), []
    while len(' '.join(s)) * h * 0.55 < length * 0.92:
        s.append(words[len(s) % len(words)])
    return ribbon(' '.join(s).rstrip(','), points, h, fill or h + 1, color, glow)


def BG00_002_1():
    pink, ink = (165, 35, 60), (28, 24, 26)
    return [
        erase(box(283, 43, 301, 58), 'dark', 18, 1, 15),
        text('FEST.', (283.5, 51, 300.5, 52), 9, pink, 'heavy'),
        erase([(193, 189), (213, 196), (213, 228), (193, 220)], 'dark', 14, 1, 13),
        text('STUDENT', (193.5, 197, 212.5, 203), 9, ink, upright=True),
        text('ASSEMBLY', (193.5, 209, 212.5, 215), 9, ink, upright=True),
        erase(box(414, 182, 429, 197), 'dark', 14, 1, 17),
        text('TEA', (414, 191, 429, 188.5), 10, ink, 'serif', upright=True),
        erase(box(452, 169, 467, 178), 'dark', 14, 1, 9),
        text('ARCHERY', (453, 175, 466.5, 172), 6, ink, upright=True),
    ]


BG00_102_1 = BG00_002_1


def BG06_229_239():
    ink = (30, 26, 28)
    return [
        erase(box(160, 131, 171, 152), 'dark', 8, 1, 13),
        text('STUDENT', (168.5, 131, 168.5, 152), 5.5, ink),
        text('ASSEMBLY', (162.5, 131, 162.5, 152), 5.5, ink),
        erase(box(178, 135, 187, 144), 'dark', 10, 1, 11),
        text('TEA', (178, 140, 187, 140), 6.5, ink, 'serif'),
    ]


def BG01_091_351():
    white = (172, 184, 204)
    return [
        *sign(438.5, 82, 450, 104, 'TA|MA'),
        erase([(0, 190), (16, 190), (21, 241), (0, 242)], 'light', 10, 1, 25),
        erase([(12, 188), (26, 188), (48, 241), (28, 242)], 'light', 10, 1, 21),
        text('BIZENDO', (4, 182, 12, 239), 12, white, 'sans'),
        text('DRY GOODS WHOLESALER', (20, 192, 37, 242), 9, white),
        erase([(185, 186), (193, 185), (203, 221), (193, 221)], 'light', 10, 1, 9),
        text('DRY GOODS WHOLESALER', (188, 187, 199, 220), 6, white),
        *[x for s, a, b in (('BI', (141, 182), (143, 192)), ('ZEN', (143, 196), (147, 208)),
                            ('DO', (146, 213), (152, 224)))
          for x in (erase(strip(*a, *b, 8), 'light', 10, 1, 11), text(s, (*a, *b), 6.5, white, 'sans'))],
    ]


def BG01_113():
    return sign(309, 142, 327, 172, 'TA|MA')


def BG03_052_r():
    return [
        *sign(294, 13, 310, 45, 'TA|MA'), *sign(398, 65, 410, 88, 'TA|MA'), *sign(356.5, 101, 366, 116, 'TA|MA'),
        *sign(379, 134, 386, 147, 'TA|MA'),
        erase([(451, 52), (467, 56), (466, 106), (450, 104)], 'dark', 14, 1, 25),
        text('SAKE', (459, 57, 457, 102), 14, (34, 30, 30), 'serif'),
    ]


def BG03_054r():
    return [
        *sign(271.5, 68, 288.5, 95, 'TA|MA'), *sign(199.5, 122, 212, 142, 'TA|MA'), *sign(262, 143, 271, 161, 'TA|MA'),
        *sign(220.5, 162, 227.5, 177, 'TA|MA', font='narrow'),
        *banner('WELCOME', 185.5, 123, 168.5, 196, 12, (250, 255, 248), 15),
        *banner('WELCOME', 231, 191, 222, 224, 7, (250, 250, 255), 9),
    ]


def BG03_099_r():
    return [
        *sign(285, 1, 306, 28, 'MURA|YAMA'), *sign(201.5, 112, 212, 126, 'MURA|YAMA', font='narrow'),
        *sign(260, 101, 270.5, 115, 'MURA|YAMA', font='narrow'),
    ]


def BG03_129():
    navy, shade = (32, 40, 78), (15, 20, 45)

    def tea(x):
        return [
            erase(box(x + 1, 220, x + 18, 234), lambda r, g, b: (b < 75) & (r < 45), grow=1),
            erase(box(x + 1, 233, x + 18, 241), lambda r, g, b: r < 140, grow=1),
            text('TEA', (x + 1, 232, x + 18, 232), 10, shade, 'serif', edge=(105, 112, 125)),
        ]

    return [
        erase(box(192.5, 153, 200.5, 179), 'dark', 14, 1, 15),
        *[text(s, (192.5, y, 200.5, y), 6.5, WOOD) for s, y in (('MU', 156), ('RA', 163), ('YA', 170), ('MA', 177))],
        *tea(51), *tea(87),
        erase(box(120, 200, 128, 208), 'light', 25, 1, 9),
        text('TEA', (119.5, 204, 128.5, 204), 5.5, (230, 232, 245), 'sans'),
    ]


def BG05_120_132r():
    ink = (110, 30, 10)
    return [
        erase([(261, 83), (275, 90), (269, 108), (256, 101)], 'dark', 25, 1, 13),
        text('TEN', (260, 91, 273, 97.5), 9, ink, 'sans'),
        text('KA', (257.5, 99.5, 269.5, 105.5), 9, ink, 'sans'),
    ]


def BG05_309():
    moon = (122, 134, 160)
    return [
        *banner('WELCOME', 151, 0, 133, 109, 16, moon, 20),
        *banner('WELCOME', 312, 0, 330, 110, 16, moon, 21),
    ]


def BG05_323():
    moon, curtain = (135, 155, 185), (105, 125, 152)
    return [
        *sign(100, 24, 112, 50, 'TA|MA', (16, 14, 14), 5), *sign(154, 60, 162, 77, 'TA|MA', (16, 14, 14), 5),
        *banner('WELCOME', 190, 49, 196, 111, 12, (140, 170, 215), 16),  # the lamp hides the banner above y 46
        *banner('WELCOME', 169, 75, 178, 122, 7, (140, 170, 215), 9),
        erase([(463, 103), (480, 103), (480, 165), (470, 215), (458, 272), (396, 272), (410, 250), (428, 215),
               (437, 160), (445, 125)], 'light', 10, 2, 41),
        text('BIZENDO', (466, 108, 427, 268), 34, curtain, 'serif'),
    ]


def BG05_325():
    white = (125, 152, 180)
    return [
        *sign(408, 1, 421.5, 35, 'TA|MA', (16, 14, 14), 5),
        *banner('WELCOME', 446, 113, 436, 150, 6.5, (112, 122, 135), 9),
        erase([(178, 123), (187, 121), (222, 213), (211, 219)], 'light', 8, 1, 13),
        ribbon('DRY GOODS WHOLESALER', [(182.5, 125), (187, 146), (195, 171), (204, 193), (215, 214)], 7.5, 5,
               white, ((0, 0, 0), 1, 0)),
        *[x for s, a, b in (('BI', (123, 114), (129, 130)), ('ZEN', (136, 149), (146, 172)),
                            ('DO', (156, 199), (167, 217)))
          for x in (erase(strip(*a, *b, 11), 'light', 8, 1, 13), text(s, (*a, *b), 8, white, 'sans'))],
    ]


def BG07_106_r():
    brown = (48, 24, 10)
    return [
        *sign(322.5, 36, 338.5, 68, 'OKU|TAMA', brown), *sign(287, 139, 295, 159, 'OKU|TAMA', brown, font='narrow'),
        *banner('WELCOME', 241, 21, 209, 160, 17, wide=25),
        *banner('WELCOME', 277, 137, 260, 205, 10, wide=14),
        *banner('WELCOME', 332.5, 150, 346, 204, 8, wide=11),
    ]


def BG07_107():
    return [
        *sign(244, 62, 261, 101, 'OKU|TAMA', (40, 20, 8)),
        *banner('WELCOME', 93, 145, 69, 252, 17, wide=24),
        *banner('WELCOME', 236.5, 104, 227, 150, 8.5, wide=12),
    ]


def BG07_169_174():
    ink = (78, 76, 78)
    return [
        erase(box(305, 127, 325, 147), 'dark', 8, 2, 21),
        text('TEN', (305, 137, 325, 137), 11, ink, 'sans'),
        erase(box(259, 128, 269, 147), 'dark', 6, 2, 21),
        text('EN', (259, 137, 268, 137), 9, (110, 108, 110), 'sans'),
    ]


def BG09_309():
    brown = (60, 36, 14)
    return [*sign(83, 49, 95, 71, 'OKU|TAMA', brown), *sign(426.5, 49, 439, 71, 'OKU|TAMA', brown)]


def BG09_353():
    return [
        erase([(424.5, 110), (431, 109.5), (437, 170), (430.5, 171)], 'dark', 20, 1, 11),
        text('MUSASHI ARIADUST ACADEMY', (427.5, 111, 433.7, 170), 6, (24, 20, 18)),
    ]


def BG13_231():
    far = (118, 166, 200)
    return [
        *sign(264, 48, 278, 74, 'TA|MA', (14, 12, 14), 5),
        erase([(0, 15), (52, 25), (40, 85), (0, 80)], 'light', 6, 2, 41),
        text('ME', (31, 18, 15, 84), 34, (52, 70, 98), 'sans'),
        *banner('WELCOME', 190.5, 66, 169, 157, 13, far, 16),
    ]


def BG13_246():
    return [
        *sign(347, 67, 369, 101, 'TA|MA', (12, 16, 18), 5),
        *banner('WELCOME', 231, 64, 201, 208, 18, (66, 96, 135), 24),
        *banner('WELCOME', 362, 190, 370, 232, 7.5, (80, 112, 148), 10),
    ]


def BG17_256():
    return [
        erase(box(417, 84, 477, 102), lambda r, g, b: r < 185, grow=1),
        text('YAKITORI', (416, 93, 477, 93), 14, (45, 24, 30), 'heavy'),
    ]


def barashiya(night):
    ink, rim, strip = (((28, 14, 16), (150, 112, 100), (132, 100, 90)) if night else
                       ((24, 20, 24), (245, 242, 232), (244, 243, 236)))
    black = ((lambda r, g, b: (r < 60) & (g < 45) & (b < 50)) if night else
             (lambda r, g, b: (r < 95) & (g < 95) & (b < 105)))
    return [
        erase(box(151, 69, 186, 98), black, grow=3),
        erase(box(151, 98, 243, 123), black, grow=3),
        text('BARA', (154, 86, 204, 86), 25, ink, 'heavy', edge=rim, spread=0.08),
        text('SHIYA', (155, 111, 243, 111), 24, ink, 'heavy', edge=rim, spread=0.16),
        erase(box(182, 167, 190, 236), 'all', fill=strip),
        text('BARASHIYA SHORT STORY REVIEWS', (186, 168, 186, 235), 7, ink),
    ]


def BG17_290_317_BG0():
    return barashiya(False)


def BG17_290_317_BG1():
    return barashiya(True)


def BG19_050():
    return [
        erase(box(45, 89, 89, 101), lambda r, g, b: (g > 135) & (r > 180), grow=1),
        text('YAKITORI', (45, 95, 89, 95), 9, (255, 242, 90), 'sans'),
    ]


def BG26_360():
    cream, ink, gold = (236, 226, 212), (36, 30, 30), (255, 232, 40)
    return [
        erase([(4, 0), (124, 0), (122, 66), (8, 74)], lambda r, g, b: (r < 90) | (g > 95), grow=2),
        text('TORI', [(16, 14), (116, 4), (116, 58), (16, 70)], 0, ink, 'heavy', edge=cream),
        erase([(154, 8), (159, 7), (183, 35), (183, 81), (155, 66)], 'all', fill=(253, 143, 121)),
        text('YAKITORI', (161.5, 12, 179.5, 75), 13, ink, 'sans', edge=cream),
        erase([(221, 91), (229, 91), (233, 95), (233, 103), (229, 107), (221, 107), (217, 103), (217, 95)], 'all',
              fill=(44, 34, 34)),
        text('BE', (217.5, 99.5, 232.5, 99.5), 10, (255, 250, 245), 'sans'),
        erase(box(366, 95, 396, 105), lambda r, g, b: (r > 135) & (g > 115) & (b < 130), grow=2),
        erase(box(404, 95, 432, 105), lambda r, g, b: (r > 135) & (g > 115) & (b < 130), grow=2),
        text("HASSAN'S", (367, 100, 395, 100), 8, gold, 'sans'),
        text('CURRY', (405, 100, 431, 100), 8, gold, 'sans'),
    ]


def GGU_008_a():  # the frame is seen from behind: mirrored
    return [
        erase(box(236, 230, 302, 240), lambda r, g, b: (g > 110) & (b > 100), grow=1),
        text('Inari SANCT', [(299, 231), (239, 231), (239, 239), (299, 239)], 0, (255, 240, 240), 'sans'),
        erase([(270, 193), (279, 193), (283, 197), (283, 205), (279, 209), (270, 209), (265, 205), (265, 197)],
              'all', fill=(30, 26, 30)),
        text('BE', [(281, 196), (267, 196), (267, 206), (281, 206)], 0, (240, 240, 240), 'sans'),
    ]


def GGU_020_a():
    return [
        ring([(3, 71), (14, 55), (27, 46), (45, 35), (72, 23), (104, 13), (135, 6), (175, 0)], 12, fill=20),
        ring([(174, -1), (208, -2), (250, -1), (294, 7)], 9, fill=12),
        ring([(294, 7), (322, 24), (350, 44), (380, 63), (402, 79)], 12, fill=19),
        ring([(402, 79), (420, 97), (434, 117), (446, 142), (455, 168), (461, 192), (466, 222), (468, 250), (468, 272)],
             12, fill=19),
        ring([(93, 268), (83, 255), (73, 228), (69, 200), (72, 173), (87, 148), (105, 137)], 6.5),
    ]


def GGU_034_a():
    pink = dict(color=(255, 252, 255), glow=((255, 170, 245), 0.8, 0.5))
    return [
        ring([(2, 172), (15, 149), (38, 124), (68, 99), (105, 76)], 8, **pink),
        ring([(105, 76), (143, 57), (180, 44), (218, 34), (255, 27), (288, 24)], 7, **pink),
        ring([(288, 25), (320, 27), (360, 33), (400, 45), (430, 62), (448, 83), (457, 99)], 9, fill=15, **pink),
        ring([(457, 99), (465, 122), (467, 145), (461, 167), (449, 188), (425, 208), (399, 228), (372, 245),
              (342, 261), (316, 272)], 12, fill=18, **pink),
        ring([(34, 274), (13, 254), (1, 232), (-4, 208), (-4, 190), (3, 170)], 11, fill=17, **pink),
        ring([(118, 160), (125, 136), (142, 116), (167, 99), (197, 87), (217, 82)], 5, **pink),
        ring([(217, 82), (243, 77), (280, 80), (305, 87), (322, 104)], 5, **pink),
        ring([(322, 104), (327, 119), (320, 139), (302, 159), (275, 179)], 5.5, **pink),
        ring([(275, 179), (238, 194), (205, 200), (172, 201), (147, 196)], 5.5, **pink),
        keep([(292, 30), (307, 30), (316, 70), (288, 70)], lambda r, g, b: (r < 225) & (g > 110)),
    ]


def GGU_035_a():
    ink = (105, 28, 14)
    dark = lambda r, g, b: (r < 190) & (g < 100)
    pale = lambda r, g, b: (r < 235) & (g < 150) & (b < 90)
    return [
        erase(box(58, 10, 77, 98), dark, grow=2),
        erase(box(108, 20, 125, 103), dark, grow=2),
        erase(box(131, 20, 142, 103), dark, grow=2),
        erase(box(157, 40, 172, 108), pale, grow=2),
        erase(box(225, 18, 260, 102), dark, grow=2),
        erase(box(190, 60, 204, 135), pale, grow=1),
        text('MOTONOBU', (68, 12, 68, 98), 17, ink, 'serif'),
        text('MOTONOBU', (116, 21, 116, 107), 16, ink, 'serif'),
        text('MOTONOBU', (165, 43, 164, 108), 13, ink, 'serif'),
        text('MOTONOBU', (243, 18, 241, 104), 26, ink, 'serif'),
        text('MOTONOBU', (197, 62, 196, 133), 10, (170, 60, 20), 'serif'),
        keep(box(52, 10, 57, 75)),
    ]


def GGU_036_a():
    return [erase([(435, 0), (456, 0), (453, 17), (431, 17)], 'all'),
            text('TAMA', (432, 9, 454, 9), 11, (16, 44, 48), 'sans')]


def GGU_049_a():
    return [
        erase([(447, 71), (463, 66), (463, 97), (447, 97)], 'dark', 12, 1, 13),
        text('STUDENT', (458.5, 68, 458.5, 96), 6, (60, 52, 50)),
        text('ASSEMBLY', (451, 68, 451, 96), 6.5, (60, 52, 50)),
    ]


def GGU_107_a():
    return [
        erase(box(167, 178, 193, 196), lambda r, g, b: (r > 90) & (g < 165) & (b < 165), grow=1),
        text('FESTIVAL', (167.5, 188, 193, 187), 11, (170, 35, 40), 'heavy'),
    ]


def GGU_123_a():
    return sign(319.5, 181, 335, 209, 'OKU|TAMA', (100, 66, 44), 12)


def GGU_145_a():
    ink = (42, 40, 46)
    return [
        erase(box(219.5, 19, 227, 27), 'dark', 15, 1, 9),
        text('M', (220, 23.5, 227, 23), 7, ink, 'sans'),
        erase(box(69.5, 73, 76.5, 79), 'dark', 15, 1, 9),
        text('M', (70, 76.5, 77, 76), 6, ink, 'sans'),
    ]


def ev03_204():
    ink, red = (52, 50, 66), (40, 34, 36)

    def column(s, x0, y0, x1, y1, h=7):  # the form lies on its side: read from the bottom up
        return text(s, (x0, y0, x1, y1), h, ink)

    return [
        erase([(164, 62), (189, 58), (194, 134), (170, 138)], 'dark', 10, 1, 9),
        column("Item: 'Pure Love Virgin Queen'", 175, 136, 170, 64),
        column('Elizabeth First Press', 185, 128, 181, 64),
        erase([(150, 146), (212, 140), (219, 197), (158, 204)], 'dark', 10, 1, 9),
        column('310-07 002', 169, 199, 162, 146),
        column('Far East, Musashi', 179, 198, 172, 145),
        column('Okutama, Musashi', 188, 197, 181, 144),
        column('Ariadust Academy', 197, 196, 190, 143),
        column('Student Council Room', 207, 195, 200, 142),
        erase([(231, 140), (240, 138), (248, 196), (238, 198)], 'dark', 10, 1, 9),
        column('Lightning Shop', 243, 194, 235.5, 142),
        erase([(96, 58), (122, 77), (110, 96), (95, 84)], 'all', fill=(152, 150, 146)),
        text('FRAGILE', (99, 63, 112, 93), 11, (150, 40, 32), 'heavy'),
        erase([(282, 4), (288, 3), (294, 26), (288, 27)], 'dark', 12, 1, 9),
        text('FRAGILE', (284, 2, 291, 28), 6, red),
        erase([(297, 3), (305, 2), (314, 46), (307, 47)], 'dark', 12, 1, 11),
        text('FRAGILE', (299, 3, 311, 49), 8.5, red, 'sans'),
    ]


def ev06_248_02():
    ink = (80, 46, 56)
    return [
        erase(box(374, 114, 405, 127), 'dark', 12, 1, 11),
        text('CLEANING', (374, 117.5, 404, 118), 6, ink),
        text('ROSTER', (376, 123.5, 402, 124), 6, ink),
    ]


def ev09_344_01_3():
    return [
        erase(box(36, 0, 63, 32), 'dark', 20, 1, 31),
        text('OKU', (37, 5, 62, 5), 13, (55, 34, 40), 'sans'),
        text('TAMA', (36, 21, 63, 21), 15, (55, 34, 40), 'sans'),
    ]


def ev09_353():
    return [
        erase([(422.5, 100), (432, 99), (436, 128), (426, 129)], 'dark', 14, 1, 11),
        text('MUSASHI ARIADUST', (426.5, 100, 431, 129), 7, (40, 30, 24)),
    ]


def ev09_354_1():
    return [
        erase(box(393, 211, 406, 224), lambda r, g, b: (r > 115) & (g > 185), grow=1),
        text('TREASURER', (393.5, 217, 418, 220.5), 7, (232, 250, 244)),
    ]


def ev09_354_2():
    return [
        erase(box(4, 178, 20, 192), lambda r, g, b: (r > 115) & (g > 185), grow=1),
        text('TREASURER', (0.5, 187, 24, 182.5), 7, (232, 250, 244)),
    ]


def ev10_055():  # the Latin SIRASAGO under the pedestal's kanji stays
    magenta = (160, 60, 72)
    return [
        erase([(58, 72), (81, 66), (82, 85), (59, 93)], lambda r, g, b: (r > 205) & (g > 195), grow=1),
        text('ASAMA', [(60, 73), (81, 68), (81, 76), (60, 81)], 0, magenta, 'sans'),
        text('SHRINE', [(60, 83), (81, 78), (81, 86), (60, 91)], 0, magenta, 'sans'),
        erase([(91, 63), (114, 56), (116, 68), (92, 74)], 'all', fill=(167, 187, 164)),
    ]


def ev12_032():
    white = (240, 232, 220)
    return [
        erase([(298, 142), (326, 151), (325, 167), (298, 158)], 'light', 18, 1, 9),
        text('ASAMA', [(299, 144), (325, 152), (325, 159), (299, 151)], 0, white, 'sans'),
        text('SHRINE', [(299, 151.5), (325, 159.5), (325, 166.5), (299, 158.5)], 0, white, 'sans'),
        erase([(342, 156), (368, 163), (368, 173), (342, 167)], 'light', 14, 1, 9),
        text('SIRASAGO', (343, 162, 367, 169), 8, white),
    ]


def ev13_246():
    return [
        *sign(327, 56, 349, 90, 'TA|MA', (105, 130, 140), 5),
        *banner('WELCOME', 214, 22, 181, 146, 17, (84, 108, 158), 26),
    ]


def ev19_182():
    green = lambda r, g, b: (g > 165) & (r < 190) & (b < 190)
    white = lambda r, g, b: (r > 145) & (g > 105) & (b > 115) & ~green(r, g, b)
    pink = dict(color=(250, 228, 232), font='sans', glow=((120, 20, 50), 1.2, 0.5))
    signs = [([(54, 17), (131, 1), (132, 30), (55, 52)], 'ASAMA SHRINE'),
             ([(345, 1), (394, 9), (393, 40), (345, 30)], 'ASAMA SHRINE'),
             ([(212, 57), (298, 68), (298, 83), (212, 72)], 'ASAMA SHRINE'),
             ([(232, -4), (319, 1), (319, 12), (232, 7)], 'ASAMA SHRINE')]
    signs[1] = ([(337, 20), (394, 23), (393, 42), (337, 34)], 'ASAMA SHRINE')  # below the Latin SIRASAGO
    # the kanji reach past the English quads
    out = [erase(q, white, grow=2) for q in([(50, 0), (97, 0), (132, 1), (132, 30), (53, 55), (50, 55)],
                                             [(316, 0), (397, 0), (395, 44), (316, 32)])]
    for quad, s in signs:
        out += [erase(quad, white, grow=1), text(s, quad, 0, **pink)]
    return out + [keep(box(0, 0, 440, 110), green)]


def ev21_092():
    pink = dict(color=(245, 215, 225), font='sans')
    return [
        erase(box(190, 180, 222, 190), lambda r, g, b: (r > 180) & (g > 130) & (b > 140), grow=1),
        text('ASAMA SHRINE', (190.5, 185.5, 222, 185), 7, edge=(110, 30, 70), **pink),
        erase(box(230, 181, 272, 189), lambda r, g, b: (r > 165) & (g > 100) & (b > 120), grow=1),
        text('SIRASAGO', (232, 185, 272, 185), 6.5, **pink),
    ]


# row -> (English, Japanese) for the tsv
NOTES = {
    'BG00_002_1': ('FEST. / STUDENT ASSEMBLY / TEA / ARCHERY', '祭り 生徒総会 茶 弓道'),
    'BG00_102_1': ('FEST. / STUDENT ASSEMBLY / TEA / ARCHERY', '祭り 生徒総会 茶 弓道'),
    'BG06_229_239': ('STUDENT ASSEMBLY / TEA', '生徒総会 茶'),
    'BG01_091_351': ('TAMA / BIZENDO / DRY GOODS WHOLESALER', '多摩 備前堂 呉服太物問屋'),
    'BG01_113': ('TAMA', '多摩'),
    'BG03_052_r': ('TAMA / SAKE', '多摩 酒処'),
    'BG03_054r': ('TAMA / WELCOME', '多摩 千客萬来'),
    'BG03_099_r': ('MURAYAMA', '村山'),
    'BG03_129': ('MURAYAMA / TEA', '村山 茶'),
    'BG05_120_132r': ('TENKA', '天下'),
    'BG05_309': ('WELCOME', '千客萬来'),
    'BG05_323': ('TAMA / WELCOME / BIZENDO', '多摩 千客萬来 備前堂'),
    'BG05_325': ('TAMA / WELCOME / BIZENDO / DRY GOODS WHOLESALER', '多摩 萬来 備前堂 呉服太物問屋'),
    'BG07_106_r': ('OKUTAMA / WELCOME', '奥多摩 千客萬来'),
    'BG07_107': ('OKUTAMA / WELCOME', '奥多摩 千客萬来'),
    'BG07_169_174': ('TEN', '天'),
    'BG09_309': ('OKUTAMA', '奥多摩'),
    'BG09_353': ('MUSASHI ARIADUST ACADEMY', '武蔵アリアダスト教導院'),
    'BG13_231': ('TAMA / WELCOME', '多摩 千客萬来'),
    'BG13_246': ('TAMA / WELCOME', '多摩 千客萬来'),
    'BG17_256': ('YAKITORI', '焼き鳥'),
    'BG17_290_317_BG0': ('BARASHIYA / BARASHIYA SHORT STORY REVIEWS', 'バラシ屋 バラシ屋短編小説批評'),
    'BG17_290_317_BG1': ('BARASHIYA / BARASHIYA SHORT STORY REVIEWS', 'バラシ屋 バラシ屋短編小説批評'),
    'BG19_050': ('YAKITORI', 'やきとり'),
    'BG26_360': ("TORI / YAKITORI / BE / HASSAN'S CURRY", 'とり やきとり べ ハッサンのカレー'),
    'GGU_008_a': ('Inari SANCT / BE (mirrored)', '稲荷SANCT べ'),
    'GGU_020_a': ('CLEANSE US, PURIFY US', '祓詞'),
    'GGU_034_a': ('CLEANSE US, PURIFY US', '祓詞'),
    'GGU_035_a': ('MOTONOBU', '元信'),
    'GGU_036_a': ('TAMA', '多摩'),
    'GGU_049_a': ('STUDENT ASSEMBLY', '生徒総会'),
    'GGU_107_a': ('FESTIVAL', '祭り'),
    'GGU_123_a': ('OKUTAMA', '奥多摩'),
    'GGU_145_a': ('M (Musashi)', '武'),
    'ev03_204': ('Shipping form and FRAGILE stickers', '送り状 純愛ヴァージンクイーン エリザベス初回盤 生徒会室'),
    'ev06_248_02': ('CLEANING ROSTER', '清掃当番表'),
    'ev09_344-01_3': ('OKUTAMA', '奥多摩'),
    'ev09_353': ('MUSASHI ARIADUST (ACADEMY)', '武蔵アリアダスト教導院'),
    'ev09_354_1': ('TREASURER', '会計'),
    'ev09_354_2': ('TREASURER', '会計'),
    'ev10_055': ('ASAMA SHRINE', '浅間神社 白砂代座'),
    'ev12_032': ('ASAMA SHRINE / SIRASAGO', '浅間神社 白砂代座'),
    'ev13_246': ('TAMA / WELCOME', '多摩 千客萬来'),
    'ev19_182': ('ASAMA SHRINE', '浅間神社'),
    'ev21_092': ('ASAMA SHRINE / SIRASAGO', '浅間神社 白砂代座'),
    'ev13_121': ("Horizon-sama / 3rd Safety Release / 'Soul Activation' / Please proceed",
                 'ホライゾン様 第3セイフティ解除 "魂の起動" お願い致します'),
    'ev13_142-03': ('0 sec / Gear Equip / Link: Normal / Verified / Emotion Input / Accepted / Safety / Soul / '
                    'Horizon Ariadust', '0秒 式装 接続:正常化 認識 個体感情 セイフティ 魂の アリアダスト'),
    'ev14_311': ('Asama Shrine / School Entrance Ceremony', '浅間神社 等部入学式'),
    'ev16_203_02': ('Inari SANCT / Musashi Live Transmission / chat log', '稲荷SANCT 武蔵内実況通神'),
    'ev16_322': ('Inari SANCT / Approved', '稲荷SANCT 承認'),
    'ev19_185': ('Under Treatment', '治療中'),
    'ev23_216_01': ('Purification Ward / Smite Evil / Asama Shrine', '禊祓結界 破邪顕正 浅間神社'),
    'ev08_084': ('Transmitting', '通神中'),
    'ev08_093': ('How to Save Her / notes', '救う方法'),
    'GGU_064_a': ("Kitano Tenmangu / Release Musashi's tow-belt link? / Approved",
                  '北野天満宮 武蔵牽引帯接続を解除しますか。 承認'),
    'GGU_099_a': ('Receiving Audio', '音声受信中'),
    'GGU_104_a': ('Recommended!! Ley line travel is just what we advise!!', 'オススメ!! 地脈間移動をお薦め致します!!'),
    'GGU_200_a': ('Transmitting', '通神中'),
    'thumbnail.GGU_999_a': ('MEMORIES', '回想画像'),
    'BG03_221': ('1638 For the repose of the girl Horizon A. All the people of Musashi',
                 '一六三八年 少女ホライゾン・Aの冥福を祈って 武蔵住人一同'),
    'BG19_154_BG1': ('Asama Shrine', '浅間神社'),
    'GGU_154_a': ('Asama Shrine / YES', '浅間神社 有り'),
    'GGU_176_a': ('Asama Shrine / White Sand Pedestal', '浅間神社 白砂代座'),
    'ev12_166': ('Metabo Rip-Off / Ohiroshiki', '滅多ボリ屋 御広敷家'),
    'ev18_116_02': ('ENGLAND', '英国'),
    'GGU_053_a': ('CLEANSE US, PURIFY US / AT AWAGIHARA / HEAR US / SEAL', '祓比給閉清米給閉 祓詞 関合'),
    'ev25_130_02': ('CLEANSE US, PURIFY US / the purification prayer / Internal Ether', '祓比給閉清米給閉 祓詞 拝気'),
    'ev03.bg': ('Horizon in the Middle of Nowhere PORTABLE: release date, prices, publisher, developer, genre',
                '境界線上のホライゾン PORTABLE 発売予定日 価格 発売 企画・製作 開発 ジャンル'),
}


def build(row):
    orig = np.array(gfx.original(row))
    h, w = orig.shape[:2]
    rgb = orig[:, :, :3].copy()
    fn = globals()[row['row'].replace('-', '_').replace('.', '_')]
    if row['row'].startswith('thumbnail'):
        rects, work = None, rgb.copy()
        rects = fn(work)
    else:
        work, rects = rgb.copy(), []
        for kind, op in fn():
            if kind == 'erase':
                do_erase(work, rgb if op['fill'] is None else work, op)
                rects.append(bbox(op['poly'], 0, w, h))
            elif kind == 'keep':
                area = np.zeros((h, w), np.uint8)
                cv2.fillPoly(area, [np.array(op['poly'], np.int32)], 255)
                if op['where']:
                    area[~op['where'](*(rgb[:, :, i].astype(int) for i in range(3)))] = 0
                work[area > 0] = rgb[area > 0]
            elif kind == 'ribbon':
                do_ribbon(work, op)
                rects.append(bbox(op['quad'], op['fill'], w, h))
            else:
                do_text(work, rgb, op)
                rects.append(bbox(op['quad'], 4, w, h))
    out = orig.copy()
    for x, y, rw, rh in rects:
        out[y:y + rh, x:x + rw, :3] = work[y:y + rh, x:x + rw]
    path = ROOT / row['png']
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(out).save(path)
    return rects


def main():
    wanted = sys.argv[1:]
    rows = {r['row']: r for r in gfx.rows() if r['group'] == 'cgs' and r['row'] in NOTES}
    lines = []
    for name, (en, jp) in NOTES.items():
        if wanted and name not in wanted:
            old = (ROOT / 'gfx/cgs.tsv').read_text(encoding='utf-8').splitlines()
            lines += [x for x in old if x.split('\t')[0] == rows[name]['texture']]
            continue
        rects = build(rows[name])
        lines.append('\t'.join([rows[name]['texture'], ' '.join('%d,%d,%d,%d' % r for r in rects), en, jp]))
    (ROOT / 'gfx/cgs.tsv').write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
