"""Graphics text: decode textures, encode English PNGs back, list archive members, check the survey.

  python -X utf8 tools/gfx.py decode NAME..   original -> gfx/out/<group>/<row>.orig.png
  python -X utf8 tools/gfx.py encode NAME..   English PNG -> what the game will show, work/gfx/preview/<row>.png
  python -X utf8 tools/gfx.py members         archive members the build would replace
  python -X utf8 tools/gfx.py check           exit 0 only when every survey row is settled

NAME is a row name, a texture id or a group of gfx/rows.tsv. Texture ids, relative to work/unpacked:
  DATA04/top_BN.psb:TBN_01    PSB texture (tree path without /source and /texture)
  DATA04/logo1.gim            GIM (":N" picks image N)
  DATA03/ssn_01.gim:lo        GIM, low-nibble coverage mask as grey (battle plates)
  DATA04/ssn_01.bco           4-bit plate copy, palette alpha as grey
  DATA06/Tn001_20a.tem        body picture of a dialogue portrait (alpha up to 128)
"""
import csv
import os
import re
import struct
import sys
import unicodedata
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image

from skill import SCRIPTS

sys.path.append(SCRIPTS)
PATH = sys.path[:]
import gim # noqa: E402
import rectcover  # noqa: E402
sys.path[:] = PATH  # rectcover puts its folder first: it has an iso9660.py too
from psb import PSB, textures  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
UNPACKED = ROOT / 'work/unpacked'
SURVEY = ROOT / 'docs/re/graphics.md'
ROWS = ROOT / 'gfx/rows.tsv'


@lru_cache(maxsize=64)
def read(rel):
    return (UNPACKED / rel).read_bytes()


def nearest(pal, old, new):
    """{changed colour: palette index}: the skill's gim._nearest, all colours of a picture at once."""
    a, b = (np.frombuffer(x, np.uint8).reshape(-1, 4) for x in (old, new))
    colours, p, out = np.unique(b[(a != b).any(1)], axis=0), np.array(pal, float), {}
    for n in range(0, len(colours), 4096):
        part = colours[n:n + 4096]
        c = part.astype(float)[:, None]
        far = (c[..., 3] + p[:, 3]) / 510 * ((c[..., :3] - p[:, :3]) ** 2).sum(2) + 3 * (c[..., 3] - p[:, 3]) ** 2
        out.update(zip(map(tuple, part.tolist()), far.argmin(1).tolist()))
    return out


class Tex:
    """One stored image: where its pixels are in the file, and how to read them."""

    def __init__(self, data, w, h, bits, off, length, pitch, rows, swz, pal, mask=None):
        assert not swz or pitch % 16 == 0, 'unsupported swizzle pitch'
        self.data, self.w, self.h, self.bits, self.off, self.pitch = data, w, h, bits, off, pitch
        self.length = min(length, pitch * rows)  # PSB drops trailing empty blocks
        self.rows, self.swz, self.pal = rows, swz, pal
        self.mask = mask or (1 << bits) - 1 if pal else None

    def linear(self):
        raw = self.data[self.off:self.off + self.length].ljust(self.pitch * self.rows, b'\0')
        return bytearray(gim.unswizzle(raw, self.pitch, self.rows) if self.swz else raw)

    def rgba(self):
        lin, out = self.linear(), bytearray()
        for y in range(self.h):
            row = lin[y * self.pitch:(y + 1) * self.pitch]
            if self.bits == 32:
                out += row[:4 * self.w]
                continue
            for x in range(self.w):
                v = row[x] if self.bits == 8 else row[x >> 1] >> 4 * (x & 1)
                out += bytes(self.pal[v & self.mask])
        return bytes(out)

    def encode(self, new, into=None):
        """-> file bytes showing `new` (w*h RGBA). Only pixels that differ from the original get a new index."""
        old, lin = self.rgba(), self.linear()
        assert len(new) == len(old), 'size differs from the original'
        cache = nearest(self.pal, old, new) if self.bits != 32 else {}
        for i in range(self.w * self.h):
            px = new[4 * i:4 * i + 4]
            if px == old[4 * i:4 * i + 4]:
                continue
            y, x = divmod(i, self.w)
            if self.bits == 32:
                lin[y * self.pitch + 4 * x:y * self.pitch + 4 * x + 4] = px
                continue
            v = cache[tuple(px)]
            if self.bits == 8:
                at = y * self.pitch + x
                lin[at] = lin[at] & ~self.mask & 255 | v
            else:
                at, s = y * self.pitch + (x >> 1), 4 * (x & 1)
                lin[at] = lin[at] & ~(15 << s) & 255 | v << s
        raw = gim.swizzle(bytes(lin), self.pitch, self.rows) if self.swz else bytes(lin)
        assert not any(raw[self.length:]), 'new pixels fall in blocks the file does not store'
        out = bytearray(self.data if into is None else into)
        out[self.off:self.off + self.length] = raw[:self.length]
        return bytes(out)

    def key(self):
        """Stored pixels + palette: textures with the same key are copies of each other."""
        return self.w, self.h, self.bits, self.data[self.off:self.off + self.length], tuple(self.pal or ())


def psb_textures(data):
    """-> {key name: Tex} of one PSB file."""
    p, out = PSB(data), {}
    for path, t in textures(p.root()):
        bits = {'CI4': 4, 'CI8': 8, 'RGBA8': 32}[t['type']]
        off, n = p.chunk(t['pixel'])
        pal = None
        if bits != 32:
            o, m = p.chunk(t['pal'])
            pal = [tuple(data[o + i:o + i + 4]) for i in range(0, m, 4)]
        w, h = t['width'], t['height']
        name = path.replace('/source/', '').replace('/texture', '').lstrip('/')
        out[name] = Tex(data, w, h, bits, off, n, max(16, w * bits // 8), (h + 7) // 8 * 8, True, pal)
    return out


def load(tid, data=None):
    """Texture id -> Tex."""
    rel, _, key = tid.partition(':')
    data = read(rel) if data is None else data
    if rel.endswith('.psb'):
        return psb_textures(data)[key]
    if rel.endswith('.bco'):
        assert data[:4] == b'BCO '
        w, h = struct.unpack_from('<2I', data, 4)
        pal = [(data[19 + 4 * i],) * 3 + (255,) for i in range(16)]
        return Tex(data, w, h, 4, 80, w * h // 2, w // 2, h, False, pal)
    if rel.endswith('.tem'):  # the body is a TIM2 picture: 8-bit pixels, then 256 RGBA colours (rows 1 and 2 of 4 swapped)
        at = data.index(b'TIM2\x04\0\x01\0') + 16         # inside a wrapper that starts with TIM2 and a length
        _, clut, size, head, n, _, _, kind, bpp, w, h = struct.unpack_from('<3I2H4B2H', data, at)
        assert (clut, n, kind, bpp, size) == (1024, 256, 3, 5, w * h), 'unsupported TIM2'
        o = at + head + size
        pal = [tuple(data[o + 4 * i:o + 4 * i + 4]) for i in (i & ~24 | (i & 8) << 1 | (i & 16) >> 1 for i in range(256))]
        return Tex(data, w, h, 8, at + head, size, w, h, False, pal)
    im = gim.parse(data)[0 if key in ('', 'lo') else int(key)]
    assert im.fmt in (3, 4, 5), 'unsupported GIM format %s' % gim.FMT.get(im.fmt, im.fmt)
    pitch = (im.w * im.bpp // 8 + 15) // 16 * 16
    rows = (im.h + 7) // 8 * 8 if im.swz else im.h
    pal, mask = gim.palette(data, im) if im.fmt != 3 else None, None
    if key == 'lo':
        pal, mask = [(v * 17,) * 3 + (255,) for v in range(16)], 15
    return Tex(data, im.w, im.h, im.bpp, im.pix, pitch * rows, pitch, rows, im.swz, pal, mask)


def rows():
    with ROWS.open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE))


def select(names):
    got = [r for r in rows() if {r['row'], r['texture'], r['group']} & set(names)]
    missing = set(names) - {r[k] for r in got for k in ('row', 'texture', 'group')}
    assert not missing, 'not in gfx/rows.tsv: %s' % sorted(missing)
    return got


def original(row):
    t = load(row['texture'])
    return Image.frombytes('RGBA', (t.w, t.h), t.rgba())


def english(row):
    img = Image.open(ROOT / row['png']).convert('RGBA')
    t = load(row['texture'])
    assert img.size == (t.w, t.h), '%s is %dx%d, the texture is %dx%d' % (row['png'], *img.size, t.w, t.h)
    return img.tobytes()


def rects(row):
    """Declared redraw areas: column 2 of every gfx/<group>.tsv line for this texture."""
    out = []
    for line in (ROOT / ('gfx/%s.tsv' % row['group'])).read_text(encoding='utf-8').splitlines():
        cells = line.split('\t')
        if cells[0] == row['texture'] and len(cells) > 1:
            out += [tuple(int(v) for v in r.split(',')) for r in cells[1].split()]
    return out


@lru_cache(maxsize=1)
def files():
    """[(path, size)] of every unpacked file. A directory listing holds the sizes; 60,000 stat calls take 12 s."""
    out, todo = [], [UNPACKED]
    while todo:
        with os.scandir(todo.pop()) as found:
            for e in found:
                if e.is_dir():
                    todo.append(e.path)
                else:
                    out.append((Path(e.path), e.stat().st_size))
    return out


def copies(tids):
    """{texture id: [ids of every identical texture, itself included]}."""
    want = {tid: load(tid).key() for tid in tids}
    out = {tid: [] for tid in tids}
    for suffix in sorted({Path(t.partition(':')[0]).suffix for t in tids}):
        mine = [t for t in tids if t.partition(':')[0].endswith(suffix)]
        stored = {t: load(t).data for t in mine}
        sizes = {len(data) for data in stored.values()}
        for p, size in files():
            if p.suffix != suffix or suffix != '.psb' and size not in sizes:
                continue
            rel, data = p.relative_to(UNPACKED).as_posix(), p.read_bytes()
            if suffix == '.psb':
                near = [t for t in mine if want[t][3] in data]
                if near:
                    for name, tex in psb_textures(data).items():
                        for t in near:
                            if tex.key() == want[t]:
                                out[t].append(rel + ':' + name)
            else:  # GIM/BCO copies are files of one size; the header may differ (missionmap.pak's room_01.gim)
                for t in mine:
                    part = t[len(t.partition(':')[0]):]
                    if want[t][3] in data and load(rel + part, data).key() == want[t]:
                        out[t].append(rel + part)
    return out


def member_path(rel):
    """work/unpacked path -> the path tools/insert.py and pack.py use."""
    data, *rest = rel.split('/')
    return '/'.join([data + '.DAT'] + [p.removesuffix('.d').replace('__', '>') for p in rest])


def members():
    """-> {archive member path: new bytes} for every done row, all copies included."""
    done = {r['texture']: r for r in rows() if r['status'] == 'done'}
    out, written = {}, {}
    for tid, found in copies(list(done)).items():
        new = english(done[tid])
        for other in found:
            rel = other.partition(':')[0]
            assert written.setdefault(other, new) == new, 'two different PNGs for one texture: ' + other
            # offsets are those of the untouched file; pixels are written into the accumulated one
            out[rel] = load(other).encode(new, into=out.get(rel))
    import gfx_credits  # it reads the disc through build.py, which imports this module
    return {**{member_path(rel): data for rel, data in out.items()}, 'DATA10.DAT': gfx_credits.movie()}


def survey():
    """-> {texture id: may be kept} from the first and last cell of every survey table row."""
    out, bad = {}, []
    for line in SURVEY.read_text(encoding='utf-8').splitlines():
        if not line.startswith('|') or re.match(r'\|[\s:|-]+\|$', line):
            continue
        cells = [c.strip() for c in line.strip('|').split('|')]
        if cells[0] == 'Texture':
            continue
        ids = re.findall(r'`([^`]+)`', cells[0])
        if not ids:
            bad.append('survey row without a texture id: ' + cells[0])
        for i in ids:
            out[i] = cells[-1].lower().startswith('keep')
    return out, bad


def plate_names():
    """Battle plates worded differently from the skill's name in the script."""
    def flat(jp):
        return re.sub(r'[\s・]', '', unicodedata.normalize('NFKC', jp))

    names, bad = {}, []
    for line in (ROOT / 'script/parts.tsv').read_text(encoding='utf-8').splitlines():
        jp, kind, _, _, en = line.split('\t')
        if kind == 'name':
            names.setdefault(flat(jp), set()).add(en)
    for line in (ROOT / 'gfx/plates.tsv').read_text(encoding='utf-8').splitlines():
        _, rect, en, jp, *full = line.split('\t')
        want = names.get(flat(full[0] if full else jp))
        if want and en not in want:
            bad.append('gfx/plates.tsv: %s %s: %r, the script says %s' % (rect, jp, en, sorted(want)))
        elif full and not want:
            bad.append('gfx/plates.tsv: %s %s: no name %s in script/parts.tsv' % (rect, jp, full[0]))
    return bad


def check():
    """-> list of problems."""
    keep, bad = survey()
    bad += plate_names()
    import gfx_plates  # it imports this module
    bad += gfx_plates.stale()
    table = rows()
    by_tex = {r['texture']: r for r in table}
    if len(by_tex) != len(table) or len({r['row'] for r in table}) != len(table):
        bad.append('gfx/rows.tsv: duplicate row name or texture')
    bad += ['missing from gfx/rows.tsv: ' + t for t in keep if t not in by_tex]
    for r in table:
        status = r['status']
        try:
            if status == 'done':
                tex, new = load(r['texture']), english(r)
                assert tex.encode(new) != tex.data, 'same as the original'
                areas = rects(r)
                assert areas, 'no rects in gfx/%s.tsv' % r['group']
                old, new = ([[b[4 * (y * tex.w + x):4 * (y * tex.w + x) + 4] for x in range(tex.w)]
                             for y in range(tex.h)] for b in (tex.rgba(), new))
                out = rectcover.outside(old, new, areas)
                assert not out, '%d pixels changed outside the rects, first %s' % (len(out), out[0])
            elif status.startswith('kept:') and status[5:].strip():
                assert keep.get(r['texture']), 'the survey does not mark it keep'
            else:
                bad.append('%s: %s' % (r['row'], status))
        except (AssertionError, OSError, KeyError, ValueError) as e:
            bad.append('%s: %s: %s' % (r['row'], type(e).__name__, e))
    if not bad:
        members()
    return bad


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    cmd, *names = sys.argv[1:] or ['']
    if cmd in ('decode', 'encode') and names:
        for r in select(names):
            if cmd == 'decode':
                out = ROOT / 'gfx/out' / r['group'] / (r['row'] + '.orig.png')
                img = original(r)
            else:
                out = ROOT / 'work/gfx/preview' / (r['row'] + '.png')
                t = load(r['texture'])
                shown = load(r['texture'], t.encode(english(r)))
                img = Image.frombytes('RGBA', (t.w, t.h), shown.rgba())
            out.parent.mkdir(parents=True, exist_ok=True)
            img.save(out)
            print(out.relative_to(ROOT).as_posix())
    elif cmd == 'members':
        for path, data in members().items():
            print(path, len(data))
    elif cmd == 'check':
        bad = check()
        print('\n'.join(bad[:40]))
        print('%d problems, %d rows' % (len(bad), len(rows())))
        sys.exit(bool(bad))
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main()
