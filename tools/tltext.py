"""The text to translate as batches.py sees it: short keys, shared duplicates, scene order, wrapping, stored form.

An entry is one distinct string per role. Its key is the row's position in script/ in base 36 (the extraction is
pinned by tools/extract.py check, so keys don't move). `refs` lists every (file, row) that takes the same English.
"""
import hashlib
import json
import math
import os
import re
import time
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

import marker
import scenes
from widths import widths

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'script'
CACHE = ROOT / 'work/tl/plan.json'
BR = '\\n'  # how a hard line break is written in batches, reviews and fixes
CODE = re.compile(r'\[(?:[a-z]:\d+|モブ[夫妻子])\]|%(?:2|ll)?[ds]')
EXPAND = {'%s': 'Mitotsudaira', '%d': '999', '%2d': '99', '%lld': '9999999'}
SYMBOLS = {c: 14 for c in '★☆♪♥●○■□◆◇△▽▲▼※→←↑↓×α∞'}
GAME = '境界線上のホライゾン PORTABLE'  # the title in the PSP's own menus, which take no line break
SPOKEN = {'dialogue', 'narration'}


def key(i):
    return ''.join(marker.ALPHABET[i // 36**n % 36] for n in (3, 2, 1, 0))


def files():
    return sorted(SCRIPT.rglob('*.json'))


def plan():
    """[[key, layouts, literal, speakers, [[file, row index], ..]], ..] and {scene file: [key, ..]} in playing order."""
    # Raise the number when the grouping below changes. Keys in work/tl batches depend on it.
    stamp = hashlib.sha1(b'plan 1' + b''.join((ROOT / 'tools' / f).read_bytes() for f in
                                              ('marker.py', 'scenes.py', 'textformats.py'))).hexdigest()
    if CACHE.exists():
        saved = json.loads(CACHE.read_text(encoding='utf8'))
        if saved['stamp'] == stamp:
            return saved
    entries, shared, order, i = {}, {}, {}, 0
    for f in files():
        doc = json.loads(f.read_text(encoding='utf8'))
        binary = scenes.binaries().get(doc['sources'][0])
        name = f.relative_to(SCRIPT).as_posix()
        said, played = defaultdict(list), []
        if binary is not None:
            for who, row in scenes.scene(doc):
                played.append(row['id'])
                if who and who['jp'] not in said[row['id']]:
                    said[row['id']].append(who['jp'])
        keys = {}
        for n, row in enumerate(doc['strings']):
            i += 1
            boxes = marker.layouts(row, marker.groups(row, binary))
            if not boxes:
                continue
            speakers = said[row['id']]
            # A short cry may need different English per scene. Everything else said twice is said the same way.
            scope = name if SPOKEN & set(boxes) and len(row['jp']) < 15 else \
                name[:24] if '/SPT_' in name else ''
            same = json.dumps([row['jp'], boxes, row['max'], speakers, scope])
            k = shared.setdefault(same, key(i))
            literal = BR in row['jp'] or row['box'] not in ('script', 'executable')
            entries.setdefault(k, [k, boxes, literal, speakers, []])[4].append([name, n])
            keys[row['id']] = k
        first = [keys[r] for r in dict.fromkeys(played) if r in keys]
        order[name] = list(dict.fromkeys(first + list(keys.values())))
    result = {'stamp': stamp, 'entries': list(entries.values()), 'order': {k: v for k, v in order.items() if v}}
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    replace(CACHE, json.dumps(result, ensure_ascii=False))
    return result


def load():
    """({key: entry}, {script file: [entry, ..] in playing order})."""
    p = plan()
    rows = {f.relative_to(SCRIPT).as_posix(): json.loads(f.read_text(encoding='utf8'))['strings'] for f in files()}
    entries = {}
    for k, boxes, literal, speakers, refs in p['entries']:
        name, n = refs[0]
        row = rows[name][n]
        stored = {rows[a][b]['en'] for a, b in refs}
        e = dict(id=k, raw=row['jp'], boxes=boxes, literal=literal, speakers=speakers, refs=refs, max=row['max'],
                 file=name, stored=stored, box='+'.join(boxes))
        e['jp'] = shown(row['jp'], literal)
        e['en'] = shown(next(iter(stored)), literal, soft=bool(SPOKEN & set(boxes))).strip(' ') if len(stored) == 1 else ''
        entries[k] = e
    names = {e['jp']: e['en'] for e in entries.values() if e['boxes'] == ['speaker'] and e['en']}
    for e in entries.values():
        e['speaker'] = ' / '.join(names.get(s, s) for s in e['speakers'])
    return entries, {name: [entries[k] for k in keys] for name, keys in p['order'].items()}


def shown(text, literal, soft=False):
    """Stored text as translators read it: outer blanks and the hanging indent of a JP line off, breaks as \\n."""
    text = text.replace(BR, '\n') if literal else text
    lines = [re.sub('^\u3000+(?=.)', '', x) for x in text.strip('\u3000\n').split('\n')]
    return (' ' if soft else BR).join(lines)


@lru_cache
def tables():
    return marker.measurements(), {**widths(), **SYMBOLS}


@lru_cache
def squeezed():
    """{box: px} for windows where the engine patch narrows wide text."""
    rows = (ROOT / 'docs/squeeze.tsv').read_text(encoding='utf8').splitlines()
    return {b: int(px) for b, px in (r.split('\t') for r in rows if r and r[0] != '#')}


def pixels(line, script=False):
    """A drawn line's width. Codes in event scripts vanish, printf arguments get a long value."""
    line = CODE.sub(lambda m: EXPAND.get(m[0], '') if m[0][0] == '%' else '' if script else m[0], line)
    advance = tables()[1]
    return sum(advance.get(c, 7 if '\uff61' <= c <= '\uff9f' else 14) for c in line)


def limits(e):
    """(px, lines, centred cells) over all windows. Text no wider or longer than the Japanese original also passes."""
    if e['jp'] == GAME:
        return 480, 1, 0
    boxes = [(squeezed()[b], tables()[0][b][1], 0) if b in squeezed() else tables()[0][b] for b in e['boxes']]
    px, count = min(b[0] for b in boxes), min(b[1] for b in boxes)
    cells = min((b[2] for b in boxes if b[2]), default=0)
    lines = [x for x in e['jp'].split(BR)]
    wide = [pixels(x, not e['literal']) for x in lines]
    if count == 1 and len(lines) == 1:
        px = max(px, wide[0])
    # A Japanese line a little over the budget still sits on one row in the game; a quarter over is a second row.
    count = max(count, len(lines), sum(max(1, math.ceil(w / px - .25)) for w in wide))
    if cells:
        cells = max(cells, max(len(x) for x in lines))
    return px, count, cells


def wrap(text, px, script=False):
    """Fewest lines, then the most even ones. A word wider than the box stays on its own line for check to report."""
    words = text.split(' ')
    width = [pixels(w, script) for w in words]
    space = tables()[1][' ']
    best = [(0, 0, 0)] + [None] * len(words)  # (lines, raggedness, start of last line)
    for end in range(1, len(words) + 1):
        total = -space
        for start in range(end - 1, -1, -1):
            total += width[start] + space
            if total > px and start != end - 1:
                break
            slack = max(px - total, 0)
            last = end == len(words)
            cost = 0 if last and total * 3 > px else slack * slack
            option = (best[start][0] + 1, best[start][1] + cost, start)
            if best[end] is None or option < best[end]:
                best[end] = option
    out, end = [], len(words)
    while end:
        start = best[end][2]
        out.insert(0, ' '.join(words[start:end]))
        end = start
    return out


def lines(e, en):
    """The English as the window shows it: each hard-broken part wrapped if the window has room for lines."""
    px, count, _ = limits(e)
    out = []
    for part in en.split(BR):
        out += wrap(part, px, not e['literal']) if count > 1 else [part]
    return out


def store(e, en):
    """English in the form the game stores, with the Japanese line's outer blanks and final line feed."""
    raw = e['raw'].replace(BR, '\n') if e['literal'] else e['raw']
    head = re.match('[\u3000\n]*', raw)[0]
    tail = re.search('[\u3000\n]*$', raw)[0] if len(head) < len(raw) else ''
    if 'narration' not in e['boxes'] and '\n' not in head:
        head = re.sub('\u3000', '  ', head) if e['box'] != 'quantity' else head
    text = head + '\n'.join(lines(e, en)) + tail
    return text.replace('\n', BR) if e['literal'] else text


def width_problems(e, en):
    px, count, cells = limits(e)
    drawn = lines(e, en)
    out = []
    if len(drawn) > count:
        out.append(f'{len(drawn)} lines, box has {count}')
    if worst := [x for x in drawn if pixels(x, not e['literal']) > px]:
        out.append(f'{pixels(worst[0], not e["literal"])} px, box has {px}: {worst[0]!r}')
    if cells and any(len(x) > cells for x in drawn):
        out.append(f'{max(map(len, drawn))} letters, centred box has {cells}')
    if e['max'] is not None and (n := len(store(e, en).encode('cp932', 'replace'))) > e['max']:
        out.append(f'{n} bytes, fixed slot has {e["max"]}')
    return out


def write(new):
    """{key: English} into every script/ row of those entries. Returns the number of rows changed."""
    entries, _ = load()
    by_file, changed = defaultdict(list), 0
    for k, en in new.items():
        value = store(entries[k], en) if en else ''
        for name, n in entries[k]['refs']:
            by_file[name].append((n, value))
    for name, edits in by_file.items():
        doc = json.loads((SCRIPT / name).read_text(encoding='utf8'))
        for n, value in edits:
            changed += doc['strings'][n]['en'] != value
            doc['strings'][n]['en'] = value
        replace(SCRIPT / name, json.dumps(doc, ensure_ascii=False, indent=1) + '\n')
    return changed


def replace(path, text):
    """Whole-file swap: translators' checks read these files while others are merged."""
    part = path.with_name(f'{path.name}.{os.getpid()}.part')
    part.write_text(text, encoding='utf8', newline='\n')
    for attempt in range(40):  # Windows refuses the swap while a reader has the file open
        try:
            return part.replace(path)
        except PermissionError:
            time.sleep(0.1)
    part.unlink()
    raise PermissionError(path)
