"""Extract and check the original PSP text without overwriting translations.

python -X utf8 tools/extract.py dump [--lang en]
python -X utf8 tools/extract.py check
"""
import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

import check_rom
from build import ROOT
from elftext import executable
from tbl import Table
from textformats import fields, require
from textscan import japanese_run, original

RUN = japanese_run(2)
EXPECTED = {'fields': 152988, 'bytes': 2546971, 'rows': 63977, 'escapes': 0,
            'script': 29822, 'operands': 41060, 'system': 11, 'battle': 3701,
            'mission': 1572, 'map-title': 1406, 'map-briefing': 1269,
            'skill': 3856, 'weapon': 712, 'executable': 2446, 'frame': 16, 'title': 1}


def codec(encoding):
    # Use the game's preferred byte spellings first. tbl escapes other
    # spellings and unknown bytes, even if Python normalizes them on encode.
    table = Table([])
    if encoding == 'cp932':
        for key in (b'\xfb\xa7', b'\xfa\x52'):
            table.enc[key.decode(encoding)] = key
        for i in range(65536):
            raw = i.to_bytes(1 if i < 256 else 2, 'big')
            try:
                char = raw.decode(encoding)
            except UnicodeDecodeError:
                continue
            if len(char) == 1:
                table.dec[raw] = char
                table.enc.setdefault(char, raw)
        table.keylen = 2
    return table


def decode(table, raw, encoding):
    if encoding == 'utf-8':
        for char in raw.decode(encoding):
            key = char.encode(encoding)
            table.dec[key] = char
            table.enc[char] = key
            table.keylen = max(table.keylen, len(key))
    jp, used = table.decode(raw, 0, length=len(raw))
    require(used == len(raw) and table.encode(jp) == raw, f'roundtrip failed for {jp!r}')
    return jp


def selected(path):
    if path.startswith('DATA04'):
        return path.endswith('.csv')
    return path.endswith(('.bin', '.pak', '.dat', '.csb', '.csv', '.lst',
                          '.tbl', '.tfl', '.lt', '.tbv', '.map'))


def sources():
    # Deduplicate only identical members with matching filenames. For example
    # table.pak/message.tbl differs from the loose message.tbl.
    groups = {}
    for path, b in original((2, 3, 4, 7), selected):
        key = (path.split('/')[0], path.split('/')[-1], hashlib.sha256(b).digest())
        if key not in groups:
            groups[key] = ([], b)
        groups[key][0].append(path)
    for paths, b in groups.values():
        yield sorted(paths, key=lambda p: (p.count('/'), p)), b
    yield ['EBOOT.ELF'], (ROOT / 'work/EBOOT.ELF').read_bytes()


def coverage(name, b, items):
    """Scan unmasked bytes independently of row pointers and NUL boundaries."""
    regions = [(0, len(b))]
    if name == 'EBOOT.ELF':
        regions = [(0x304c00, 0x355134), (0x35ff30, 0x3609b0)]
    if name in ('systext.csv', 'PARAM.SFO'):
        # UTF-8 text has explicit quoted fields or typed SFO records.
        return
    seq = iter(items)
    row = next(seq, None)
    for start, end in regions:
        for match in RUN.finditer(b, start, end):
            while row and row.end <= match.start():
                row = next(seq, None)
            require(row and row.start <= match.start() and match.end() <= row.end,
                    f'uncovered Japanese run at {match.start():#x}')


def strings(path, b, codecs, lang, totals):
    name = path.split('/')[-1]
    items = list(executable(b) if name == 'EBOOT.ELF' else fields(name, b))
    coverage(name, b, items)
    last = 0
    for item in items:
        start, end = item.start, item.end
        require(last <= start <= end <= len(b), f'overlap or invalid end at {start:#x}')
        last = end
        raw = b[start:end]
        totals['fields'] += 1
        totals['bytes'] += len(raw)
        jp = decode(codecs[item.encoding], raw, item.encoding)
        if not raw or (raw.isascii() and item.box != 'script'):
            continue  # numeric values, identifiers, empty fields
        totals['rows'] += 1
        totals[item.box] += 1
        if item.box == 'script':
            totals['operands'] += len(item.ptr)
        totals['escapes'] += len(re.findall(r'\[[0-9A-F]{2}\]', jp))
        yield {'id': f'{path}:{start:06X}', 'ptr': item.ptr, 'jp': jp, lang: '',
               'max': item.capacity, 'box': item.box, 'status': item.status, 'notes': ''}


def verify(doc, expected, lang):
    require(doc['sources'] == expected['sources'], 'source aliases changed')
    rows = doc['strings']
    want = expected['strings']
    require(len(rows) == len(want), 'wrong number of strings')
    for row, src in zip(rows, want):
        for key in ('id', 'jp', 'ptr'):
            require(row[key] == src[key], f'{src["id"]}: {key} changed')
        require(isinstance(row.get(lang), str), f'{src["id"]}: missing {lang} text')


def run(mode, lang, directory):
    require(re.fullmatch('[a-z]{2,3}', lang) and lang not in ('id', 'jp', 'ptr', 'max', 'box'),
            'expected a target language code, e.g. en')
    check_rom.check()
    codecs = {k: codec(k) for k in ('cp932', 'utf-8')}
    totals = Counter()
    files = set()
    for paths, b in sources():
        path = paths[0]
        try:
            rows = list(strings(path, b, codecs, lang, totals))
            if not rows:
                continue
            doc = {'sources': paths, 'strings': rows}
            dest = directory / (path + '.json')
            require(dest not in files, 'duplicate output')
            files.add(dest)
            if mode == 'dump' and not dest.exists():
                dest.parent.mkdir(parents=True, exist_ok=True)
                with dest.open('x', encoding='utf-8', newline='\n') as f:
                    json.dump(doc, f, ensure_ascii=False, indent=1)
                    f.write('\n')
            verify(json.loads(dest.read_text(encoding='utf-8')), doc, lang)
        except Exception as e:
            raise ValueError(f'{path}: {e}') from e
    extra = set(directory.rglob('*.json')) - files
    require(not extra, f'unexpected files: {sorted(extra)[:3]}')
    print(f'{len(files)} documents, {totals["rows"]} rows, {totals["escapes"]} hex escapes')
    print(f'Roundtrip: {totals["fields"]} fields, {totals["bytes"]} payload bytes')
    for key, count in EXPECTED.items():
        require(totals[key] == count, f'{key}: expected {count}, got {totals[key]}')
    print('Original text coverage OK, including nested aliases, tables, SFO and EBOOT')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('dump', 'check'))
    parser.add_argument('--lang', default='en')
    parser.add_argument('--directory', type=Path, default=ROOT / 'script')
    args = parser.parse_args()
    run(args.mode, args.lang, args.directory)
