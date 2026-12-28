"""Independent unmasked scan of the original PACK members for names and kana.

python -X utf8 tools/textscan.py > work/textscan.tsv
"""
import re
from collections import Counter
from pathlib import Path

import check_rom
import iso9660
import pack
from build import ISO


def members(blob, path, select):
    for entry in pack.parse(blob)[2]:
        name = path + '/' + entry[0]
        if not select(name):
            continue
        data = pack.extract(blob, entry)
        if data.startswith(b'PACK'):
            yield from members(data, name, select)
        else:
            yield name, data


def original(numbers, select=lambda path: True):
    with ISO.open('rb') as f:
        for path, lba, size, _ in iso9660.listing(f):
            name = path.rsplit('/', 1)[-1]
            if name == 'PARAM.SFO' and path == '/PSP_GAME/PARAM.SFO':
                f.seek(lba * 2048)
                yield name, f.read(size)
            if name in {f'DATA{i:02}.DAT' for i in numbers}:
                f.seek(lba * 2048)
                yield from members(f.read(size), name, select)


def japanese_run(minimum):
    names = ['トーリ', 'ホライゾン', '正純', '点蔵', 'ネシンバラ', 'ミトツダイラ', 'シロジロ']
    return re.compile(rb'(?:\x82[\x9f-\xf1]|\x83[\x40-\x7e\x80-\x96]){%d,}|' % minimum
                      + b'|'.join(re.escape(s.encode('cp932')) for s in names))


def main():
    check_rom.check()
    pattern = japanese_run(4)
    totals = Counter()
    for path, b in original(range(1, 9)):
        totals[path[:6], Path(path).suffix] += 1
        for m in pattern.finditer(b):
            print(path, hex(m.start()), m[0].decode('cp932'), sep='\t')
    for (archive, suffix), count in sorted(totals.items()):
        print('#', archive, suffix, count, sep='\t', flush=True)


if __name__ == '__main__':
    main()
