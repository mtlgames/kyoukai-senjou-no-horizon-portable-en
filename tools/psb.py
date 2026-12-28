"""M2 PSB (version 2) reader: the UI motion files and their textures. Notes: docs/re/graphics.md.

  python -X utf8 tools/psb.py tree FILE.psb            top of the value tree
  python -X utf8 tools/psb.py png OUTDIR FILE.psb ..   one PNG per texture
"""
import collections
import glob
import json
import os
import struct
import sys


class Res(int):
    """Index into the resource (chunk) table."""


class PSB:
    def __init__(self, data):
        assert data[:4] == b'PSB\0'
        self.d = data
        ver, enc = struct.unpack_from('<HH', data, 4)
        assert not enc, 'encrypted header'
        (_, o_names, o_str, o_strdata, o_chunkoff, o_chunklen, o_chunkdata,
         o_root) = struct.unpack_from('<8I', data, 8)
        charset, p = self.array(o_names)
        namedata, p = self.array(p)
        index, _ = self.array(p)
        self.names = []
        for i in index:
            out, c = bytearray(), namedata[i]
            while c:
                parent = namedata[c]
                out.append(c - charset[parent])
                c = parent
            self.names.append(out[::-1].decode('utf-8', 'replace'))
        self.stroff, _ = self.array(o_str)
        self.strdata = o_strdata
        self.chunkoff, _ = self.array(o_chunkoff)
        self.chunklen, _ = self.array(o_chunklen)
        self.chunkdata = o_chunkdata
        self.root_off = o_root

    def uint(self, p, n):
        return int.from_bytes(self.d[p:p + n], 'little')

    def array(self, p):
        n = self.d[p] - 0x0C
        count = self.uint(p + 1, n)
        p += 1 + n
        size = self.d[p] - 0x0C
        p += 1
        return [self.uint(p + i * size, size) for i in range(count)], p + count * size

    def value(self, p):
        t = self.d[p]
        if t == 1:
            return None
        if t in (2, 3):
            return t == 3
        if 4 <= t <= 0x0C:
            return int.from_bytes(self.d[p + 1:p + 1 + t - 4], 'little', signed=True)
        if 0x0D <= t <= 0x14:
            return self.array(p)[0]
        if 0x15 <= t <= 0x18:
            s = self.strdata + self.stroff[self.uint(p + 1, t - 0x14)]
            return self.d[s:self.d.index(b'\0', s)].decode('utf-8', 'replace')
        if 0x19 <= t <= 0x1C:
            return Res(self.uint(p + 1, t - 0x18))
        if t == 0x1D:
            return 0.0
        if t == 0x1E:
            return struct.unpack_from('<f', self.d, p + 1)[0]
        if t == 0x1F:
            return struct.unpack_from('<d', self.d, p + 1)[0]
        if t == 0x20:
            off, data = self.array(p + 1)
            return [self.value(data + o) for o in off]
        assert t == 0x21, hex(t)
        keys, q = self.array(p + 1)
        off, data = self.array(q)
        return {self.names[k]: self.value(data + o) for k, o in zip(keys, off)}

    def root(self):
        return self.value(self.root_off)

    def chunk(self, res):
        """-> (file offset, length) of a resource."""
        return self.chunkdata + self.chunkoff[res], self.chunklen[res]


def textures(obj, path=''):
    """Yield (path, dict) for every dict that holds pixel data."""
    if isinstance(obj, dict):
        if isinstance(obj.get('pixel'), Res):
            yield path, obj
        for k, v in obj.items():
            yield from textures(v, path + '/' + k)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from textures(v, '%s/%d' % (path, i))


def pixels(psb, tex):
    """-> (width, height, RGBA8888 bytes) of one texture dict, palette order as stored (R,G,B,A assumed)."""
    w, h, kind = tex['width'], tex['height'], tex['type']
    off, n = psb.chunk(tex['pixel'])
    raw = psb.d[off:off + n]
    bits = {'CI4': 4, 'CI8': 8, 'RGBA8': 32}[kind]
    # PSP swizzle: blocks of 16 bytes x 8 rows; trailing empty blocks are not stored
    pitch, rows = max(16, w * bits // 8), (h + 7) // 8 * 8
    raw = raw.ljust(pitch * rows, b'\0')
    out, i = bytearray(pitch * rows), 0
    for by in range(0, rows, 8):
        for bx in range(pitch // 16):
            for y in range(8):
                at = (by + y) * pitch + bx * 16
                out[at:at + 16] = raw[i:i + 16]
                i += 16
    raw = bytes(out[y * pitch + x] for y in range(h) for x in range(w * bits // 8))
    if kind == 'RGBA8':
        return w, h, raw[:w * h * 4]
    off, n = psb.chunk(tex['pal'])
    pal = [psb.d[off + i:off + i + 4] for i in range(0, n, 4)]
    if kind == 'CI4':
        raw = bytes(v for b in raw for v in (b & 15, b >> 4))
    return w, h, b''.join(pal[c] for c in raw[:w * h])


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'tree':
        root = PSB(open(sys.argv[2], 'rb').read()).root()
        print(json.dumps(root, ensure_ascii=False, indent=1)[:6000])
    else:
        assert cmd == 'png'
        from PIL import Image

        out = sys.argv[2]
        os.makedirs(out, exist_ok=True)
        files = [g for f in sys.argv[3:] for g in glob.glob(f, recursive=True)]
        types = collections.Counter()
        for f in files:
            p = PSB(open(f, 'rb').read())
            for path, t in textures(p.root()):
                types[t['type']] += 1
                w, h, rgba = pixels(p, t)
                img = Image.frombytes('RGBA', (w, h), rgba)
                # mid grey behind, so white and black lettering both show
                img = Image.alpha_composite(Image.new('RGBA', (w, h), (96, 96, 96, 255)), img)
                name = '%s%s.png' % (os.path.basename(f)[:-4], path.replace('/source', '').replace('/texture', '')
                                     .replace('/', '_'))
                img.convert('RGB').save(os.path.join(out, name))
        print(len(files), 'files', dict(types))
