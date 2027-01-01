"""Build the PSP image directly from the verified dump.

python -X utf8 tools/build.py              English image: script/, gfx/out/ and the engine patch
python -X utf8 tools/build.py --identity   unedited rebuild, compared byte for byte
"""
import argparse
import hashlib
import shutil
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import check_rom
import iso9660
import pack

ROOT = Path(__file__).resolve().parents[1]
ISO = ROOT / 'rom' / 'Kyoukai Senjou no Horizon Portable.iso'
OUTPUT = ROOT / 'build' / 'horizon-portable_en.iso'
ELF = ROOT / 'work' / 'EBOOT.ELF'
UNPACKED = ROOT / 'work' / 'unpacked'


def original(path):
    """One file of the original disc."""
    with ISO.open('rb') as disc:
        lba, size = {p: (lba, size) for p, lba, size, _ in iso9660.listing(disc)}[path]
        disc.seek(lba * 2048)
        return disc.read(size)


def unpack_archive(name, out):
    pack.unpack(original(f'/PSP_GAME/USRDIR/{name}.DAT'), str(Path(out) / name))


def prepare():
    """Make the inputs git ignores from the dump, when missing: work/EBOOT.ELF and work/unpacked (1.3 GB)."""
    if ELF.exists() and UNPACKED.exists():
        return
    check_rom.check()
    ELF.parent.mkdir(exist_ok=True)
    if not ELF.exists():
        import pyeboot
        with tempfile.TemporaryDirectory(dir=ELF.parent) as tmp:
            signed, plain = Path(tmp) / 'EBOOT.BIN', Path(tmp) / 'EBOOT.ELF'
            signed.write_bytes(original('/PSP_GAME/SYSDIR/EBOOT.BIN'))
            pyeboot.decrypt(str(signed), str(plain))
            plain.replace(ELF)
    if not UNPACKED.exists():
        print('Unpacking the archives (first build only)', flush=True)
        part = UNPACKED.with_name('unpacked.part')  # renamed when whole, so a stopped run is never taken for a full one
        shutil.rmtree(part, ignore_errors=True)
        names = [f'DATA{i:02}' for i in range(1, 8)]  # DATA08 holds no graphics
        with ProcessPoolExecutor(4) as pool:
            list(pool.map(unpack_archive, names, [str(part)] * len(names)))
        part.rename(UNPACKED)


def rebuild_disc(src, dst, edit=None):
    """Patch one archive at a time to bound memory use."""
    if src.resolve() == dst.resolve():
        raise ValueError('the output must be a separate image')
    with src.open('rb') as disc:
        files = {p: (lba, size) for p, lba, size, _ in iso9660.listing(disc)}
        for i in range(1, 9):
            name = f'DATA{i:02}.DAT'
            path = '/PSP_GAME/USRDIR/' + name
            lba, size = files[path]
            disc.seek(lba * 2048)
            rebuilt = pack.rebuild(disc.read(size), edit, (name,))
            # First patch copies the disc. Further patches update that copy.
            iso9660.patch(src if i == 1 else dst, dst, {path: rebuilt})
            print(f'{name} rebuilt ({len(rebuilt):,} bytes)', flush=True)
            del rebuilt


def verify_identity(src, dst):
    digest = hashlib.sha1()
    with src.open('rb') as original, dst.open('rb') as rebuilt:
        while True:
            offset = original.tell()
            a, b = original.read(1024 * 1024), rebuilt.read(1024 * 1024)
            if a != b:
                at = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
                raise ValueError(f'ISO mismatch at {offset + at:#x}')
            if not a:
                break
            digest.update(b)
    print(f'Byte-identical ISO ({offset:,} bytes), SHA-1 {digest.hexdigest()}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--identity', action='store_true', help='rebuild without edits and compare every byte')
    args = parser.parse_args()
    start = time.monotonic()
    check_rom.check()
    OUTPUT.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=OUTPUT.parent) as tmp:
        image = Path(tmp) / OUTPUT.name
        if args.identity:
            rebuild_disc(ISO, image)
            verify_identity(ISO, image)
        else:
            prepare()
            import enginepatch  # these import this module
            import gfx
            import insert
            insert.image(insert.translation(), image, gfx.members(), enginepatch.apply)
            insert.writes_log(image).replace(insert.writes_log(OUTPUT))
        image.replace(OUTPUT)
    print(f'Built {OUTPUT.relative_to(ROOT)} in {time.monotonic() - start:.1f}s')


if __name__ == '__main__':
    main()
