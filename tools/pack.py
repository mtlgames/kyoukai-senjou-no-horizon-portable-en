"""PACK archives (DATA01-08.DAT and nested .pak). Format: docs/re/pack.md.

  python -X utf8 tools/pack.py unpack work/disc/PSP_GAME/USRDIR work/unpacked [DATA02 ...]
"""
import os
import struct
import sys


def xor(data, key):
    return bytes(c ^ key[i % len(key)] for i, c in enumerate(data))


def parse(blob):
    """-> (key, header fields, [(name, data_off, csize, usize, flags)])."""
    assert blob[:4] == b'PACK'
    klen = struct.unpack_from('<I', blob, 4)[0]
    key = blob[8:8 + klen]
    f = struct.unpack_from('<9I', blob, 8 + klen)
    tab_off, tab_len, name_off, name_len, data_base, _, flags, count, rec = f
    assert rec == 20 and tab_len == count * rec
    tab, names = blob[tab_off:tab_off + tab_len], blob[name_off:name_off + name_len]
    if flags & 1:
        tab, names = xor(tab, key), xor(names, key)
    entries = []
    for i in range(count):
        n, off, csize, usize, fl = struct.unpack_from('<5I', tab, i * 20)
        name = names[n:names.index(b'\0', n)].decode('cp932')
        entries.append((name, data_base + off, csize, usize, fl))
    return key, f, entries


def unlzss(b):
    """Type 1: u32 item count, then the flag bits (LSB first, 1 = literal), then the items."""
    n = struct.unpack_from('<I', b)[0]
    pos = 4 + (n + 7) // 8
    out, win, wpos = bytearray(), bytearray(4096), 1
    for i in range(n + 1):
        if i < n and b[4 + i // 8] >> (i & 7) & 1:
            chunk = (b[pos],)
            pos += 1
        else:
            w = b[pos] | b[pos + 1] << 8
            pos += 2
            off = w >> 4
            if not off:
                break
            chunk = None
            for k in range((w & 15) + 2):
                c = win[(off + k) & 0xFFF]
                out.append(c)
                win[wpos] = c
                wpos = (wpos + 1) & 0xFFF
        if chunk:
            out.append(chunk[0])
            win[wpos] = chunk[0]
            wpos = (wpos + 1) & 0xFFF
    return bytes(out)


def unbpe(b):
    """Type 2: u32 input length, then Gage byte-pair blocks with a little-endian block size."""
    end = 4 + struct.unpack_from('<I', b)[0]
    pos, out = 4, bytearray()
    while pos < end:
        left, right = list(range(256)), [0] * 256
        i = 0
        count = b[pos]
        pos += 1
        while True:
            if count > 127:
                i += count - 127
                count = 0
            if i == 256:
                break
            for _ in range(count + 1):
                left[i] = b[pos]
                pos += 1
                if left[i] != i:
                    right[i] = b[pos]
                    pos += 1
                i += 1
            if i == 256:
                break
            count = b[pos]
            pos += 1
        size = b[pos] | b[pos + 1] << 8
        pos += 2
        # expand each pair code once, then map the block
        table = {}

        def expand(c):
            if c not in table:
                table[c] = bytes((c,)) if left[c] == c else expand(left[c]) + expand(right[c])
            return table[c]

        out += b''.join(map(expand, b[pos:pos + size]))
        pos += size
    return bytes(out)


def extract(blob, entry):
    name, off, csize, usize, flags = entry
    raw = blob[off:off + csize]
    assert not flags & 0x10, name + ': encrypted entry, none seen on this disc'
    data = {0: lambda r: r, 1: unlzss, 2: unbpe}[flags & 15](raw)
    assert len(data) == usize, (name, len(data), usize, flags)
    return data


def rebuild(blob, edit=None, path=(), *, select=None):
    """Reconstruct a PACK from its members, including all nested PACKs.

    edit(path_tuple, decoded_leaf) returns the desired bytes. With no editor,
    verify identity at every level, before reusing any compressed parent.
    """
    key, fields, entries = parse(blob)
    flags = fields[6]
    align = struct.unpack_from('<I', blob, 44 + len(key))[0]
    table_off = 48 + len(key)
    name_off = table_off + 20 * len(entries)
    table, names = bytearray(), bytearray()
    for name, *_ in entries:
        names.extend(name.encode('cp932') + b'\0')
        names.extend(bytes(-len(names) % 4))
    base = name_off + len(names)
    base += -base % align
    out = bytearray(base)
    name_pos = 0
    for entry in entries:
        name, off, size, usize, mode = entry
        member = path + (name,)
        payload = memoryview(blob)[off:off + size]
        if edit is None or select is None or select(member):
            original = extract(blob, entry)
            if original.startswith(b'PACK'):
                data = rebuild(original, edit, member, select=select)
            else:
                data = original if edit is None else edit(member, original)
            if data != original:
                payload, usize = data, len(data)
                mode &= ~15
        table.extend(struct.pack('<5I', name_pos, len(out) - base, len(payload), usize, mode))
        name_pos = (names.index(0, name_pos) + 4) & ~3
        out.extend(payload)
        out.extend(bytes(-len(out) % align))

    struct.pack_into('<4sI', out, 0, b'PACK', len(key))
    out[8:8 + len(key)] = key
    struct.pack_into('<10I', out, 8 + len(key), table_off, len(table), name_off, len(names),
                     base, len(out) - base, flags, len(entries), 20, align)
    out[table_off:name_off] = xor(table, key) if flags & 1 else table
    out[name_off:name_off + len(names)] = xor(names, key) if flags & 1 else names
    if edit is None and out != blob:
        at = next((i for i, (a, b) in enumerate(zip(out, blob)) if a != b), min(len(out), len(blob)))
        raise ValueError(f"{'/'.join(path)}: PACK mismatch at {at:#x}, {len(out)} vs {len(blob)} bytes")
    return out


def unpack(blob, outdir):
    """Write every entry, recursing into nested packs as <name>.d/."""
    os.makedirs(outdir, exist_ok=True)
    for e in parse(blob)[2]:
        data = extract(blob, e)
        path = os.path.join(outdir, e[0].replace('>', '__'))
        if data[:4] == b'PACK':
            unpack(data, path + '.d')
        else:
            with open(path, 'wb') as f:
                f.write(data)


if __name__ == '__main__':
    cmd, src, out, *only = sys.argv[1:]
    assert cmd == 'unpack'
    for i in range(1, 9):
        stem = 'DATA%02d' % i
        if only and stem not in only:
            continue
        with open(os.path.join(src, stem + '.DAT'), 'rb') as f:
            blob = f.read()
        unpack(blob, os.path.join(out, stem))
        print(stem, 'done', flush=True)
