"""Compare the built disc with the original, file by file and archive member by archive member.

  python -X utf8 tools/disccheck.py [ISO]

Exits 1 when anything differs that script/, gfx/out/ or the engine patch does not account for, or when one of those
changes is missing from the disc.
"""
import sys
import tempfile
from pathlib import Path

import enginepatch
import gfx
import insert
import iso9660
import pack
from build import ISO, OUTPUT, ROOT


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


def main(target):
    edits, members, bad, done = insert.translation(), gfx.members(), [], set()
    with ISO.open('rb') as f, open(target, 'rb') as g:
        old, new = ({p: (lba, size) for p, lba, size, _ in iso9660.listing(x)} for x in (f, g))
        assert old.keys() == new.keys(), 'file list changed'

        def read(disc, entry):
            disc.seek(entry[0] * 2048)
            return disc.read(entry[1])
        for path in old:
            a, b = read(f, old[path]), read(g, new[path])
            if a == b:
                continue
            name = path.rpartition('/')[2]
            changed = {}
            if name.endswith('.DAT') and a.startswith(b'PACK'):
                leaves(a, b, (name,), changed)
            elif path == '/PSP_GAME/PARAM.SFO' or name in members:
                changed[name] = a, b
            elif path == '/PSP_GAME/SYSDIR/EBOOT.BIN':
                import pyeboot
                with tempfile.TemporaryDirectory(dir=ROOT / 'work') as tmp:
                    box, elf = Path(tmp) / 'EBOOT.BIN', Path(tmp) / 'plain.elf'
                    box.write_bytes(b)
                    pyeboot.decrypt(str(box), str(elf))
                    want = insert.elfstrings.place((ROOT / 'work/EBOOT.ELF').read_bytes(), edits['EBOOT.ELF'])
                    enginepatch.apply(want)
                    if elf.read_bytes() != want:
                        bad.append('EBOOT.BIN is not the translated and patched one')
                done.add('EBOOT.ELF')
            else:
                bad.append(f'{path} changed')
            for member, (p, q) in changed.items():
                if member in members:
                    ok = q == members[member]
                else:
                    ok = member in edits and q == insert.replace_fields(member.rpartition('/')[2], p, edits[member])
                done.add(member)
                if not ok:
                    bad.append(f'{member}: unexpected contents')
    bad += [f'{m}: not on the disc' for m in sorted((edits.keys() | members.keys()) - done)]
    print('\n'.join(bad[:20]))
    print(f'{len(done)} members changed, {len(bad)} problems')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf8')
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else OUTPUT))
