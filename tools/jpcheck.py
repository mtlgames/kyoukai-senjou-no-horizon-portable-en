"""Japanese left in the built text, slot by slot. Run by tools/disccheck.py on the built disc.

Data members: every string slot (tools/textformats.py) of every text member, decompressed. Any kana or kanji counts,
half-width and single characters included; docs/jp-kept.tsv pins each column (box) over all members by count and hash
of member and string, with why it stays. Executable: every NUL-terminated string of the data range with two such characters (or one, if it is a known
slot), listed one by one. Anything new, gone or changed fails.

    python -X utf8 tools/jpcheck.py ISO PLAIN_ELF --write      refresh counts and hashes; new rows get no reason
"""
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict

import iso9660
import pack
from build import ROOT
from textformats import fields

KEPT = ROOT / 'docs/jp-kept.tsv'
JP = re.compile('[ぁ-ヺ㐀-鿿ｦ-ﾟ々]')
CONTROL = re.compile('[\x01-\x08\x0b-\x1f\x7f-\xa0\ue000-\uf8ff]')
ELF_DATA = (0x304c00, 0x355134)
FRAMES = [0x35ff30 + 168 * i for i in range(16)]


def members(blob, path, sources):
    for entry in pack.parse(blob)[2]:
        name = path + '/' + entry[0]
        if not any(s == name or s.startswith(name + '/') for s in sources):
            continue
        data = pack.extract(blob, entry)
        if data.startswith(b'PACK'):
            yield from members(data, name, sources)
        else:
            yield name, data


def left(disc, elf):
    """{(where, what): [strings]} of the Japanese on the built disc (a file object) and its plain executable."""
    scripts = [json.loads(f.read_text(encoding='utf8')) for f in sorted((ROOT / 'script').rglob('*.json'))]
    sources = {s for doc in scripts for s in doc['sources']}
    found = defaultdict(list)
    for path, lba, size, _ in iso9660.listing(disc):
        name = path.rpartition('/')[2]
        if path != '/PSP_GAME/PARAM.SFO' and not any(s.startswith(name + '/') for s in sources):
            continue
        disc.seek(lba * 2048)
        blob = disc.read(size)
        for member, data in ([(name, blob)] if name == 'PARAM.SFO' else members(blob, name, sources)):
            for item in fields(member.rpartition('/')[2], data):
                s = data[item.start:item.end].decode(item.encoding, 'replace')
                if JP.search(s):
                    found['data', item.box].append(f'{member}: {s}')
    slots = {r['jp'] for doc in scripts if 'EBOOT.ELF' in doc['sources'] for r in doc['strings'] if not r['en']}
    chunks = [m[0] for m in re.finditer(rb'[^\0]+', elf[ELF_DATA[0]:ELF_DATA[1]])]
    chunks += [elf[at:elf.index(0, at)] for at in FRAMES]
    for raw in chunks:
        try:
            s = raw.decode('cp932')
        except UnicodeDecodeError:
            continue
        if not CONTROL.search(s) and (len(JP.findall(s)) >= 2 or JP.search(s) and s in slots):
            found['EBOOT.ELF', s.replace('\n', '\\n')].append(s)
    return found


def pin(strings):
    return str(len(strings)), hashlib.sha1('\0'.join(sorted(strings)).encode('utf8')).hexdigest()[:10]


def kept():
    """{(where, what): (count, hash, reason)}"""
    if not KEPT.exists():
        return {}
    rows = [r.split('\t') for r in KEPT.read_text(encoding='utf8').split('\n') if r and r[0] != '#']
    return {(r[0], r[1]): tuple(r[2:5]) for r in rows}


def problems(found, listed):
    bad = []
    for key in sorted(found.keys() | listed.keys()):
        where = ' '.join(key)
        if key not in listed:
            bad.append(f'Japanese left, not in {KEPT.name}: {where}: {found[key][:3]}')
        elif key not in found:
            bad.append(f'{KEPT.name}: no longer on the disc: {where}')
        elif listed[key][:2] != pin(found[key]):
            bad.append(f'{KEPT.name}: changed: {where}: {Counter(found[key]).most_common(3)}')
        elif not listed[key][2].strip():
            bad.append(f'{KEPT.name}: no reason: {where}')
    return bad


def check(disc, elf):
    return problems(left(disc, elf), kept())


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf8')
    iso, plain, flag = sys.argv[1:]
    assert flag == '--write'
    with open(iso, 'rb') as disc, open(plain, 'rb') as elf:
        found, listed = left(disc, elf.read()), kept()
    rows = ['\t'.join((*key, *pin(v), listed.get(key, ('', '', ''))[2])) for key, v in sorted(found.items())]
    KEPT.write_text('#where\tbox or string\tcount\tsha1\treason\n' + '\n'.join(rows) + '\n', encoding='utf8',
                    newline='\n')
    print(f'{len(rows)} rows to {KEPT}')
