"""Japanese left in the built text, string by string with what points at it. Run by tools/disccheck.py on the built disc.

docs/jp-kept.tsv has one row per string that keeps any kana or kanji (half-width and single characters included):
member, the places that point at it, box, text, and the code of the reason it stays (legend at the top of the file).
A place is the offset of the built file's own pointer (`p1a4`); pointers sit in front of the text, so they do not move
when text does. `u12` is the 12th string of a pool that nothing points at, `@31f0a0` an offset in the executable with no
reference, `f20` a fixed slot. Animation comments have no pointers: one row holds their count and hash.
A string that is new, gone, changed or pointed at from elsewhere fails, and loses its reason until someone gives one.

    python -X utf8 tools/jpcheck.py ISO PLAIN_ELF --write [BOX=CODE ...]     rewrite the list; rows that did not change keep
                                                               their code, new rows of BOX get CODE, others none
"""
import bisect
import hashlib
import json
import re
import sys
from concurrent.futures import ProcessPoolExecutor

import inlinetext
import iso9660
import membercheck
import pack
from build import ROOT
from textformats import fields

KEPT = ROOT / 'docs/jp-kept.tsv'
JP = re.compile('[ぁ-ヺ㐀-鿿ｦ-ﾟ々]')
CONTROL = re.compile('[\x01-\x08\x0b-\x1f\x7f-\xa0\ue000-\uf8ff]')
ELF_DATA = (0x304c00, 0x355134)
FRAMES = [0x35ff30 + 168 * i for i in range(16)]


def branches(sources):
    """Every member path with text, and every archive above one."""
    return {s[:i] for s in sources for i in [*(m.start() for m in re.finditer('/', s)), len(s)]}


def archive_rows(job):
    """Rows of all text members below some entries of one archive. JOB: (path, [(name, packed bytes, size, flags)], wanted)."""
    path, entries, wanted = job
    out = []
    for name, raw, size, flags in entries:
        member = path + '/' + name
        if member not in wanted:
            continue
        data = pack.extract(raw, (name, 0, len(raw), size, flags))
        if data.startswith(b'PACK'):
            out += archive_rows((member, unpacked(data), wanted))
        else:
            out += member_rows(member, data)
    return out


def unpacked(blob):
    return [(name, blob[off:off + csize], size, flags) for name, off, csize, size, flags in pack.parse(blob)[2]]


def line(text):
    return text.replace('\\', '\\\\').replace('\r', '\\r').replace('\n', '\\n').replace('\t', '\\t')


def member_rows(member, data):
    """(member, places, box, text) of each Japanese string of one built data member."""
    for n, item in enumerate(fields(member.rpartition('/')[2], data)):
        text = data[item.start:item.end].decode(item.encoding, 'replace')
        if not JP.search(text):
            continue
        if item.ptr:
            places = ','.join(f'p{p:x}' for p in sorted(item.ptr))
        else:
            places = f'u{n}' if item.status == 'unreferenced' else f'f{n}'
        yield member, places, item.box, line(text)


def elf_rows(elf, slots):
    """The same for the plain executable: what each reference points at, then the strings nothing points at.
    One lone Japanese character without a reference counts only if it is a known string (`slots`)."""
    a, z = ELF_DATA
    aims = {}
    for at, to in membercheck.targets(elf)[0].items():
        if a <= to < z:
            aims.setdefault(to, []).append(at)
    starts = {}
    for to, ats in aims.items():
        starts[to] = ','.join(f'p{x:x}' for x in sorted(ats))
    order = sorted(aims)
    for m in re.finditer(rb'[^\0]+', elf[a:z]):
        at = a + m.start()
        # Reached if any reference lands in it; a tail reference shows the tail only.
        if bisect.bisect_left(order, at) == bisect.bisect_left(order, a + m.end()):
            starts[at] = f'@{at:x}'
    starts |= {at: f'f{at:x}' for at in FRAMES}
    for at, places in sorted(starts.items()):
        try:
            text = elf[at:elf.index(0, at)].decode('cp932')
        except UnicodeDecodeError:
            continue
        if not CONTROL.search(text) and (len(JP.findall(text)) >= 2 or JP.search(text) and text in slots):
            yield 'EBOOT.ELF', places, 'executable', line(text)


def left(disc, elf):
    """Every row of the Japanese on the built disc (a file object) and in its plain executable."""
    scripts = [json.loads(f.read_text(encoding='utf8')) for f in sorted((ROOT / 'script').rglob('*.json'))]
    sources = {s for doc in scripts for s in doc['sources']}
    wanted, rows, jobs = branches(sources), [], []
    for path, lba, size, _ in iso9660.listing(disc):
        name = path.rpartition('/')[2]
        if path != '/PSP_GAME/PARAM.SFO' and not (name in wanted and name.endswith('.DAT')):
            continue
        disc.seek(lba * 2048)
        blob = disc.read(size)
        if name == 'PARAM.SFO':
            rows += member_rows(name, blob)
        else:
            entries = [e for e in unpacked(blob) if name + '/' + e[0] in wanted]
            jobs += [(name, entries[i:i + 40], wanted) for i in range(0, len(entries), 40)]
    with ProcessPoolExecutor(8) as pool:   # the archives' Python decoder takes minutes in one process
        for part in pool.map(archive_rows, jobs):
            rows += part
    comments = ['\t'.join(r) for r in rows if r[2] == 'animation-comment']
    found = {r for r in rows if r[2] != 'animation-comment'}
    digest = hashlib.sha1('\n'.join(sorted(comments)).encode('utf8')).hexdigest()[:16]
    found.add(('*', '-', 'animation-comment', f'{len(comments)} strings, sha1 {digest}'))
    slots = {r['jp'] for doc in scripts if 'EBOOT.ELF' in doc['sources'] for r in doc['strings'] if not r['en']}
    return found | set(elf_rows(elf, slots))


def kept():
    """({row: reason code}, {code: reason})"""
    rows, reasons = {}, {}
    for r in KEPT.read_text(encoding='utf8').split('\n') if KEPT.exists() else ():
        if r.startswith('='):
            code, reason = r[1:].split('\t')
            reasons[code] = reason
        elif r and r[0] != '#':
            *row, code = r.split('\t')
            rows[tuple(row)] = code
    return rows, reasons


def problems(found, listed, reasons):
    bad = [f'Japanese left or newly pointed at, not in {KEPT.name}: {" ".join(r)}' for r in sorted(found - listed.keys())]
    bad += [f'{KEPT.name}: no longer on the disc: {" ".join(r)}' for r in sorted(listed.keys() - found)]
    return bad + [f'{KEPT.name}: no reason: {" ".join(r)}' for r, code in sorted(listed.items())
                  if r in found and not reasons.get(code, '').strip()]


def check(disc, elf):
    return problems(left(disc, elf), *kept()) + [
        f'Japanese written by code at {at:#x}: {text!r}' for at, text in inlinetext.japanese(elf)]


def write(found, codes, listed, reasons):
    rows = ['\t'.join((*r, listed.get(r) or codes.get(r[2], ''))) for r in sorted(found)]
    head = ['#member\tplaces\tbox\ttext\treason', *(f'={k}\t{v}' for k, v in sorted(reasons.items()))]
    KEPT.write_text('\n'.join(head + rows) + '\n', encoding='utf8', newline='\n')
    print(f'{len(rows)} rows to {KEPT}, {sum(r.endswith(chr(9)) for r in rows)} without a reason')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf8')
    iso, plain, flag, *codes = sys.argv[1:]
    assert flag == '--write'
    with open(iso, 'rb') as disc, open(plain, 'rb') as elf:
        write(left(disc, elf.read()), dict(c.split('=', 1) for c in codes), *kept())
