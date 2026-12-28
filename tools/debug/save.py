"""Save editor for plain saves (made with tools/debug/plain-saves.ini).

    python -X utf8 tools/debug/save.py SRC_DIR DEST_DIR --money N [--set OFF=U32 ..]

SRC_DIR is a save folder (PSP/SAVEDATA/ULJS00543KYP0000). GAMEDATA.DAT: "KYPG" header, CRC32 of everything from 0x20
at 0x10; the party's money at 0x58 and 0x70 (PARAM.SFO's detail text keeps the old figure until the game saves again).
"""
import argparse, os, shutil, struct, zlib

MONEY = (0x58, 0x70)


def seal(d):
    struct.pack_into('<I', d, 0x10, zlib.crc32(bytes(d[0x20:])))
    return d


def edit(src, dest, money=None, sets=()):
    shutil.copytree(src, dest, dirs_exist_ok=True)
    path = os.path.join(dest, 'GAMEDATA.DAT')
    with open(path, 'rb') as f:
        d = bytearray(f.read())
    assert d[:4] == b'KYPG' and struct.unpack_from('<I', d, 0x10)[0] == zlib.crc32(bytes(d[0x20:])), 'not a plain save'
    if money is not None:
        for off in MONEY: struct.pack_into('<I', d, off, money)
    for off, val in sets: struct.pack_into('<I', d, off, val)
    with open(path, 'wb') as f:
        f.write(seal(d))


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('src'); ap.add_argument('dest')
    ap.add_argument('--money', type=int)
    ap.add_argument('--set', action='append', default=[], metavar='OFF=U32')
    a = ap.parse_args()
    edit(a.src, a.dest, a.money, [[int(x, 0) for x in s.split('=')] for s in a.set])
