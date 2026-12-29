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
MOB = 'Ｗ' * 6    # the player names both mob characters; the PSP keyboard takes 6 characters (limit in the code at 0xe1690)
EXPAND = {'%d': '999', '%2d': '99', '%lld': '9999999', '[モブ夫]': MOB, '[モブ子]': MOB}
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


# What each %s is filled with, by the Japanese around it (first match): value classes in argument order.
ARGS = [(jp, classes.split()) for jp, classes in (
    (r'^%s【%s】$', 'gear rank'), (r'^【%s】$', 'rank'),
    (r'^素材[ＡＢ]?\n・%s|^・%s$', 'item'),
    (r'^%sの%sを(この玉で)?(強化|分解)', 'member gear'), (r'^武蔵（倉庫）の%s', 'gear'),
    (r'^%sを(合成しました|破棄しますか)|^%sを(%d個)?(購入|売却)します', 'goods'),
    (r'^%sは%sを%d個', 'member item'),   # counted pick-ups: items, not weapons
    (r'^報酬：%s|^%s×%d$', 'goods'), (r'^【%s】を\n獲得', 'skill'),   # the level-up window's only use (0xc6574)
    (r'^%sを%sから%sへ', 'member style style'), (r'^%s→%s\n換装', 'frame frame'),
    (r'^%s ： %s ： %s ： レベル', 'position member style'), (r'^%s ： なし', 'position'),
    (r'^%s　報酬：%s\n%s\n%s$', 'client reward condition briefing'),
    # The two functions that get these lines (0x15658c, 0x156688) only set flags: nothing prints them.
    (r'^武蔵さん : %s : .*%d倍数に達した%s', 'unread'),
    (r'称号を捨てる', 'title'), (r'の座に甘んじ', 'hero'),
    (r'^%sですね。\n治療費', 'ailment'),
    (r'^モブキャラクター\n「%s」|デフォルトネーム： %s', 'mob'),
    # A battle or log line about one actor, who may be an enemy.
    (r'^"?%sの「|^%sは何もしない$|^%sの先攻|^%sは自爆', 'fighter'),
    (r'^%s(を担当者|達$|様に|です|限定|以外|は|の)|^スタイルスキル引き継ぎ希望者：%s'
     r'|^寄付者：%s|^ターンオーバーにより%s', 'member'))]
# class: (box, script files whose English in that box can be the value)
VALUES = {
    'member': ('name', 'param_player'), 'fighter': ('name', 'param_player param_enemy enemy'),
    'gear': ('inventory', 'weapon param_armor param_arms'), 'item': ('inventory', 'item item_supplies'),
    'goods': ('inventory', 'weapon param_armor param_arms item item_supplies'),
    'skill': ('skill', 'skill'), 'rank': ('rank', ''), 'style': ('style', ''), 'frame': ('frame', ''), 'position': ('position', ''),
    'client': ('client', ''), 'reward': ('reward', ''), 'condition': ('condition', ''), 'briefing': ('briefing', ''),
}
# class: its one or widest value ('hero' and 'ailment' are built in the code: tools/inlinetext.py)
FIXED = {'mob': MOB, 'hero': 'Hero', 'ailment': 'Petrification', 'unread': ''}
TITLES = '1C4N', '1C4Q'    # keys of the four titles the code puts into the line (0xad490)


@lru_cache
def widest(cls):
    """The widest English that can fill a %s of this class."""
    if cls in FIXED:
        return FIXED[cls]
    if cls == 'title':
        return max((e['en'] for k, e in load()[0].items() if TITLES[0] <= k <= TITLES[1]), key=pixels)
    box, names = VALUES[cls]
    found = [line for e in load()[0].values()
             if box in e['boxes'] and e['en'] and '%s' not in e['en']
             and (not names or e['file'].rsplit('/', 1)[-1].split('.')[0] in names.split())
             for line in e['en'].split(BR)]
    return max(found, key=pixels)


def args(e):
    """One sample per %s of the entry, in order: None without a %s. A new %s line needs a rule in ARGS."""
    n = e['jp'].count('%s')
    if not n:
        return []
    jp = e['jp'].replace(BR, '\n')
    for pattern, classes in ARGS:
        if re.search(pattern, jp):
            return [widest(c) for c in (classes * n if len(classes) == 1 else classes)][:n]
    raise ValueError(f"{e['id']}: no value set for the %s in {jp!r} (tltext.ARGS)")


def pixels(line, script=False, values=None):
    """A drawn line's width. Codes in event scripts vanish, name codes and printf arguments get a long value (%s: the
    next of `values`, an iterator shared by all lines of one entry; without values nothing)."""
    def fill(m):
        if m[0] == '%s':
            return next(values, '') if values is not None else ''
        return EXPAND[m[0]] if m[0] in EXPAND else '' if script else m[0]
    line = CODE.sub(fill, line)
    advance = tables()[1]
    return sum(advance.get(c, 7 if '\uff61' <= c <= '\uff9f' else 14) for c in line)


# Executable lines the extraction files under `detail`, `notice` or `footer`, by the window their code opens.
WINDOW = {k: box for box, keys in {
    'gate': '1C46 1C4G 1C88 1C89 1C8A 1C8B 1C8C 1C8D 1C8E 1C8F 1C8G 1C8H 1C8I 1C8J 1C8K 1C8L 1C8M 1C8N 1C8O 1C8P 1C8Q '
            '1C8U 1C8V 1C8W 1CYT 1CYU 1D48',
    'gate-ask': '1C7L 1CHQ 1CHS 1CHT 1D9Q 1D9R',
    'council-help': '1C4I 1C4J 1C4K 1C4L 1C4M 1C4R 1C51 1C52 1C53 1C54 1C55',
    'recipe': '1BTZ 1BU0 1BU1'}.items() for k in keys.split()}
LOG = '1CK1', '1CN6'    # the mission screen's log: every entry goes through 0x2436f0 and gets one 14 px row

def boxes_of(e):
    """The entry's boxes under their docs/squeeze.tsv names: skill.dat's `detail` is the one measured panel, the
    executable lines filed under `detail` are drawn elsewhere and are not squeezed."""
    if e['id'] in WINDOW:
        return [WINDOW[e['id']]] * len(e['boxes'])
    if LOG[0] <= e['id'] <= LOG[1]:
        return ['log'] * len(e['boxes'])
    skill = e.get('file', '').endswith('/skill.dat.json')
    name = '%s' in e['jp']   # an item name in a label (%s×%d): wider than any fixed label
    return ['skill-info' if skill and b == 'detail' else 'label-name' if name and b == 'label' else b
            for b in e['boxes']]


def limits(e):
    """(px, lines, centred cells) over all windows. One line no wider than the Japanese original also passes; the rows
    are always the measured ones."""
    if e['jp'] == GAME:
        return 480, 1, 0
    measured = tables()[0]
    boxes = [(squeezed()[s], measured.get(s, measured[b])[1], 0) if s in squeezed() else measured.get(s, measured[b])
             for b, s in zip(e['boxes'], boxes_of(e))]
    px, count = min(b[0] for b in boxes), min(b[1] for b in boxes)
    cells = min((b[2] for b in boxes if b[2]), default=0)
    lines = e['jp'].split(BR)
    if count == 1 and len(lines) == 1:
        px = max(px, pixels(lines[0], not e['literal']))
    if cells:
        cells = max(cells, max(len(x) for x in lines))
    return px, count, cells


def wrap(text, px, script=False, values=None):
    """Fewest lines, then no word alone on the last one, then the most even ones. A word wider than the box stays on its own line for check to report."""
    words = text.split(' ')
    width = [pixels(w, script, values) for w in words]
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
            cost = px * px if last and 0 < start == end - 1 else 0 if last and total * 3 > px else slack * slack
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
    out, values = [], iter(args(e))
    for part in en.split(BR):
        out += wrap(part, px, not e['literal'], values) if count > 1 else [part]
    return out


def store(e, en):
    """English in the form the game stores, with the Japanese line's outer blanks and final line feed."""
    raw = e['raw'].replace(BR, '\n') if e['literal'] else e['raw']
    head = re.match('[\u3000\n]*', raw)[0]
    tail = re.search('[\u3000\n]*$', raw)[0] if len(head) < len(raw) else ''
    if 'narration' in e['boxes'] and head.endswith('\u3000' * 2):   # a caption: centred on x 240, text starts at x 50
        wide, rest = divmod(190 - pixels(en) / 2, 14)
        head = head.rstrip('\u3000') + '\u3000' * int(wide) + ' ' * round(rest / 5)
    elif 'narration' not in e['boxes'] and '\n' not in head:
        head = re.sub('\u3000', '  ', head) if e['box'] != 'quantity' else head
    if re.fullmatch('\u3000[^\u3000\n]', raw):  # one character padded to the width of two: the engine patch centres these
        head = ''
    if squeezable(e):  # one full-width byte, blank included, and the engine draws the string unscaled
        head, tail = head.replace('\u3000', ''), tail.replace('\u3000', '')
    text = head + '\n'.join(lines(e, en)) + tail
    return text.replace('\n', BR) if e['literal'] else text


def squeezable(e):
    """Drawn by a call the engine patch squeezes (docs/squeeze.tsv lists the speaker plate only for its limit)."""
    return any(b in squeezed() and b != 'speaker' for b in boxes_of(e))


def width_problems(e, en):
    px, count, cells = limits(e)
    drawn = lines(e, en)
    out = []
    if len(drawn) > count:
        out.append(f'{len(drawn)} lines, box has {count}')
    values = iter(args(e))
    wide = [(pixels(x, not e['literal'], values), x) for x in drawn]
    if worst := [(w, x) for w, x in wide if w > px]:
        out.append(f'{worst[0][0]} px, box has {px}: {worst[0][1]!r}')
    if squeezable(e) and not CODE.sub('', store(e, en)).replace('\n', '').isascii():
        out.append('full-width character: the engine would not squeeze this string')
    if cells and any(len(x) > cells for x in drawn):
        out.append(f'{max(map(len, drawn))} letters, centred box has {cells}')
    if e['max'] is not None and (n := len(store(e, en).encode('cp932', 'replace'))) > e['max']:
        out.append(f'{n} bytes, fixed slot has {e["max"]}')
    return out


def stored_problems(e):
    """The breaks as they are in script/, which a fresh wrap (width_problems) would not show."""
    px, count, _ = limits(e)
    out = []
    for stored in sorted(e['stored']):
        drawn = stored.replace(BR, '\n').strip('\u3000\n ').split('\n')
        values = iter(args(e))
        wide = max(pixels(x.strip('\u3000'), not e['literal'], values) for x in drawn)
        if len(drawn) > count or wide > px:
            out.append(f'{len(drawn)} lines up to {wide} px, box has {count} of {px}: {stored!r}')
        if squeezable(e) and not CODE.sub('', stored).replace(BR, '').replace('\n', '').isascii():
            out.append(f'full-width character stops the squeeze: {stored!r}')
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
