"""Compare a built disc with the original: every byte, every archive member, and the Japanese left on it.

  python -X utf8 tools/disccheck.py [ISO]      an existing image (default: the build/ one)
  python -X utf8 tools/disccheck.py --fresh    build a temporary image from the current inputs first

Exits 1 when a byte differs that the expected files and their directory records do not account for (compared here and
with romdiff.py over the writes the build logged), when a member differs in anything but its translated strings
(tools/membercheck.py, which shares no code with the inserter), when a change is missing, or when a string slot
holds Japanese that docs/jp-kept.tsv does not list (tools/jpcheck.py).
"""
import mmap
import struct
import sys
import tempfile
from pathlib import Path

import enginepatch
import gfx
import insert
import iso9660
import jpcheck
import membercheck
import pack
import romdiff
from build import ISO, OUTPUT, ROOT

SECTOR = 2048


def leaves(old, new, path, out):
    """{member path: (original bytes, built bytes)} of every member that differs, nested archives opened."""
    a, b = pack.parse(old)[2], pack.parse(new)[2]
    assert [e[0] for e in a] == [e[0] for e in b], f'{"/".join(path)}: member list changed'
    for x, y in zip(a, b):
        if old[x[1]:x[1] + x[2]] == new[y[1]:y[1] + y[2]] and x[3:] == y[3:]:
            continue
        p, q = pack.extract(old, x), pack.extract(new, y)
        if p.startswith(b'PACK'):
            leaves(p, q, path + (x[0],), out)
        elif p != q:
            out['/'.join(path + (x[0],))] = p, q


def stray(old, new, writes):
    """Errors unless `new` is `old` with exactly `writes` [(offset, bytes, name)] applied. Both are buffers."""
    bad, at = [], 0
    for off, data, name in sorted(writes):
        if off < at:
            bad.append(f'{off:#x}: {name} overlaps the write before it')
        # Bytes past the end of the original may only come from a write.
        elif old[at:off] != new[at:off]:
            first = next((i for i in range(at, off) if old[i:i + 1] != new[i:i + 1]), at)
            bad.append(f'{first:#x}: changed outside every expected write')
        if new[off:off + len(data)] != data:
            bad.append(f'{off:#x}: {name} is not what was expected')
        at = off + len(data)
    if len(new) != max(len(old), at) or old[at:] != new[at:]:
        bad.append(f'{at:#x}: changed or appended outside every expected write')
    return bad


def expected_writes(old_disc, new_disc, files, new_size):
    """The writes that turn the original image into the built one, from the original's directory and the expected
    contents {path: bytes}: the file in place (or appended), its directory record, and the volume size."""
    old = {p: (lba, size, rec) for p, lba, size, rec in iso9660.listing(old_disc)}
    new = {p: (lba, size) for p, lba, size, _ in iso9660.listing(new_disc)}
    assert old.keys() == new.keys(), 'file list changed'
    end = old_disc.seek(0, 2) // SECTOR
    writes, bad = [], []
    for path, data in files.items():
        lba, size, rec = old[path]
        at = new[path][0]
        room, need = -(-size // SECTOR), -(-len(data) // SECTOR)
        if at != lba if need <= room else at < end:
            bad.append(f'{path}: placed at sector {at}')
        writes.append((at * SECTOR, data + bytes((max(room, need) if at == lba else need) * SECTOR - len(data)), path))
        writes += [(rec + 2, iso9660.both(at), f'{path} record sector'),
                   (rec + 10, iso9660.both(len(data)), f'{path} record size')]
    writes.append((16 * SECTOR + 80, iso9660.both(new_size // SECTOR), 'volume size'))
    return writes, bad


def expected(f, edits, members, tmp):
    """{disc path: whole expected file} of every file the inputs change, built from the original."""
    sources = [*edits, *members]
    out = {}
    for path, lba, size, _ in iso9660.listing(f):
        name = path.rpartition('/')[2]
        if path not in ('/PSP_GAME/PARAM.SFO', '/PSP_GAME/USRDIR/' + name) \
                or not any(s == name or s.startswith(name + '/') for s in sources):
            continue
        f.seek(lba * SECTOR)
        data = f.read(size)

        def edit(p, b):
            key = '/'.join(p)
            return members[key] if key in members else insert.replace_fields(p[-1], b, edits[key])

        def selected(p):
            key = '/'.join(p)
            return any(s == key or s.startswith(key + '/') for s in sources)

        if name in members or name == 'PARAM.SFO':
            out[path] = edit((name,), data)
        else:
            out[path] = bytes(pack.rebuild(data, edit, (name,), select=selected))
    out['/PSP_GAME/SYSDIR/EBOOT.BIN'] = insert.signed(edits['EBOOT.ELF'], tmp, enginepatch.apply)
    return out


def logged(old, new, writes, log):
    """romdiff.py over the image: the directory writes as the build logged them (old and new bytes), and the file
    contents as ranges worked out from the original's directory."""
    logs = romdiff.load_writes(log)
    ranges = [range(off, off + len(data)) for off, data, name in writes if name.startswith('/') and ' record ' not in name]
    errors = romdiff.check(old, new, ranges, logs)[0]
    if len(logs) != len(writes) - len(ranges):
        errors.append(f'{len(logs)} directory writes logged, {len(writes) - len(ranges)} expected')
    return ['romdiff: ' + e for e in errors]


def main(target):
    edits, members, bad, done = insert.translation(), gfx.members(), [], set()
    skill = None
    with tempfile.TemporaryDirectory(dir=ROOT / 'work') as tmp, ISO.open('rb') as f, open(target, 'rb') as g:
        files = expected(f, edits, members, tmp)
        writes, bad = expected_writes(f, g, files, g.seek(0, 2))
        with mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as old, \
                mmap.mmap(g.fileno(), 0, access=mmap.ACCESS_READ) as new:
            bad += stray(old, new, writes)
            bad += logged(old, new, writes, insert.writes_log(Path(target)))
        # The gate must see one stray byte: the volume identifier's first blank.
        with mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as old, \
                mmap.mmap(g.fileno(), 0, access=mmap.ACCESS_COPY) as new:
            new[0x8028] ^= 1
            if not any(x.startswith('0x8028:') for x in stray(old, new, writes)):
                bad.append('the byte comparison missed a change at 0x8028')
        old_files, new_files = ({p: (lba, size) for p, lba, size, _ in iso9660.listing(x)} for x in (f, g))

        def read(disc, entry):
            disc.seek(entry[0] * SECTOR)
            return disc.read(entry[1])
        elf = b''
        for path in old_files:
            a, b = read(f, old_files[path]), read(g, new_files[path])
            if path == '/PSP_GAME/SYSDIR/EBOOT.BIN':
                import pyeboot
                box, plain = Path(tmp) / 'built.BIN', Path(tmp) / 'built.elf'
                box.write_bytes(b)
                pyeboot.decrypt(str(box), str(plain))
                elf = plain.read_bytes()
                first = (ROOT / 'work/EBOOT.ELF').read_bytes()
                code = [(at + enginepatch.BASE, was or first[at + enginepatch.BASE:at + enginepatch.BASE + len(now)], now)
                        for at, was, now in enginepatch.patches()]
                bad += ['EBOOT.ELF: ' + x for x in membercheck.executable(first, elf, edits['EBOOT.ELF'], code)]
                done.add('EBOOT.ELF')
                continue
            if a == b:
                continue
            name = path.rpartition('/')[2]
            changed = {}
            if name.endswith('.DAT') and a.startswith(b'PACK'):
                leaves(a, b, (name,), changed)
            elif path == '/PSP_GAME/PARAM.SFO' or name in members:
                changed[name] = a, b
            else:
                bad.append(f'{path} changed')
            for member, (p, q) in changed.items():
                done.add(member)
                if member in members:
                    if q != members[member]:
                        bad.append(f'{member}: unexpected contents')
                elif member not in edits:
                    bad.append(f'{member}: changed')
                else:
                    bad += [f'{member}: {x}' for x in membercheck.problems(member.rpartition('/')[2], p, q, edits[member])]
                    if member == 'DATA02.DAT/skill.dat':
                        skill = p, bytearray(q)
        # The gate must see one wrong byte in a skill record, outside the text and its pointers.
        skill[1][0x14] ^= 1
        if not any(x.startswith('0x14:') for x in membercheck.problems('skill.dat', *skill, edits['DATA02.DAT/skill.dat'])):
            bad.append('the member check missed a change at 0x14 of skill.dat')
        bad +=[f'{m}: not on the disc' for m in sorted((edits.keys() | members.keys()) - done)]
        bad += jpcheck.check(g, elf)
    print('\n'.join(bad[:20]))
    print(f'{len(done)} members changed, {len(writes)} writes, {len(bad)} problems')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf8')
    if sys.argv[1:] == ['--fresh']:
        with tempfile.TemporaryDirectory(dir=ROOT / 'work') as tmp:
            image = Path(tmp) / OUTPUT.name
            insert.image(insert.translation(), image, gfx.members(), enginepatch.apply)
            code = main(image)
        sys.exit(code)
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else OUTPUT))
