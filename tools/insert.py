"""Insert selected strings by original file offset. No changes to opaque records."""
import struct
import hashlib
import json
from pathlib import Path

import elfstrings
import iso9660
import pack
from build import ISO, ROOT
from elftext import ELF_SHA256
from textformats import fields, require, u32


def put(out, pos, value):
    struct.pack_into('<I', out, pos, value)


def replace_fields(name, b, edits):
    """Rebuild a text member, including all aliases, lengths and suffix offsets."""
    items = list(fields(name, b))
    require(edits.keys() <= {i.start for i in items}, f'{name}: unknown field')
    if not edits:
        return b
    out = bytearray()
    cursor = 0
    table = b.startswith(b'STRTBL10')
    for item in items:
        out.extend(b[cursor:item.start])
        raw = edits.get(item.start, b[item.start:item.end])
        require(b'\0' not in raw, 'embedded NUL')
        if item.capacity is not None:
            require(len(raw) <= item.capacity, f'{name}: fixed field too long')
            if name == 'PARAM.SFO':
                put(out, item.ptr[0] - 8, len(raw) + 1)
            out.extend(raw.ljust(item.capacity + 1, b'\0'))
            cursor = item.start + item.capacity + 1
        elif name == 'systext.csv':
            require(not any(c in raw for c in b'"\r\n'), 'bad CSV payload')
            out.extend(raw)
            cursor = item.end
        else:
            for ptr in item.ptr:
                require(u32(out, ptr) == item.start, f'{name}: wrong pointer')
                put(out, ptr, len(out))
                if table:
                    put(out, ptr - 4, len(raw) + 1)
            out.extend(raw + b'\0')
            cursor = item.end + 1
            if not table:
                out.extend(bytes(-len(out) % 4))
                cursor += -cursor % 4
    delta = len(out) - cursor
    out.extend(b[cursor:])
    if table:
        put(out, 8, len(out))
    elif b.startswith(b'SCPT') and u32(b, 20):
        put(out, 20, u32(b, 20) + delta)
    elif b.startswith(b'WEPN'):
        for pos in range(16, 16 + u32(b, 8) * 112, 112):
            for p in (pos + 32, pos + 36):
                if u32(b, p):
                    require(u32(b, p) >= cursor, 'weapon binary pointer before suffix')
                    put(out, p, u32(b, p) + delta)
    # Independently walk the result. This also proves every adjusted reference
    # still hits a field boundary after alignment, including the last field.
    out = bytes(out)
    for old, new in zip(items, fields(name, out), strict=True):
        require(old.ptr == new.ptr and out[new.start:new.end] == edits.get(old.start, b[old.start:old.end]),
                f'{name}: lost field at {old.start:#x}')
    return bytes(out)


def translation():
    """{member path: {offset: English bytes}} for every translated row of script/."""
    edits = {}
    for f in sorted((ROOT / 'script').rglob('*.json')):
        doc = json.loads(f.read_text(encoding='utf-8'))
        rows = {int(r['id'].rpartition(':')[2], 16): r['en'].encode('cp932') for r in doc['strings'] if r['en']}
        if rows:
            edits.update(dict.fromkeys(doc['sources'], rows))
    return edits


def signed(edits, directory, patch=None):
    import pyeboot
    b = (ROOT / 'work/EBOOT.ELF').read_bytes()
    require(hashlib.sha256(b).hexdigest() == ELF_SHA256, 'wrong plain EBOOT')
    out = elfstrings.place(b, edits)
    if patch:
        patch(out)
    elf, eboot, check = [Path(directory) / f for f in ('plain.elf', 'EBOOT.BIN', 'check.elf')]
    elf.write_bytes(out)
    pyeboot.sign(str(elf), str(eboot), '1')
    pyeboot.decrypt(str(eboot), str(check))
    require(check.read_bytes() == out, 'signed EBOOT differs')
    return eboot.read_bytes()


def image(edits, target, members=None, patch=None):
    """Build just the touched archive trees, preserving other compressed members.

    edits: {path: {offset: new text bytes}}; members: {path: whole new file}; patch: function that edits the plain ELF."""
    members = members or {}
    require(not edits.keys() & members.keys(), 'a member has both text edits and new contents')
    changes = {}
    seen = set()
    paths = {tuple(k.split('/')) for k in [*edits, *members]}
    branches = {p[:i] for p in paths for i in range(1, len(p) + 1)}

    def edit(path, data):
        key = '/'.join(path)
        seen.add(key)
        return members[key] if key in members else replace_fields(path[-1], data, edits[key])

    with ISO.open('rb') as f:
        for path, lba, size, _ in iso9660.listing(f):
            name = path.split('/')[-1]
            if (name,) not in branches or path not in ('/PSP_GAME/PARAM.SFO', '/PSP_GAME/USRDIR/' + name):
                continue
            f.seek(lba * 2048)
            b = f.read(size)
            if name == 'PARAM.SFO' or name in members:  # a movie is a whole file, not an archive
                changes[path] = edit((name,), b)
            else:
                changes[path] = pack.rebuild(b, edit, (name,), select=branches.__contains__)
            print(name, size, '->', len(changes[path]), flush=True)
    if 'EBOOT.ELF' in edits:
        changes['PSP_GAME/SYSDIR/EBOOT.BIN'] = signed(edits['EBOOT.ELF'], target.parent, patch)
        seen.add('EBOOT.ELF')
    want = edits.keys() | members.keys()
    require(seen == want, f'unused: {sorted(want - seen)[:3]}')
    log = []
    iso9660.patch(ISO, target, changes, log)
    # Every directory write with the bytes it replaced, for tools/disccheck.py (romdiff.py --writes format).
    writes_log(target).write_text('\n'.join(log) + '\n', encoding='utf8', newline='\n')


def writes_log(target):
    return target.with_suffix('.writes')
