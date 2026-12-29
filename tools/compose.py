"""System text built from parts: equipment and skill names with tiers, battle log lines, skill effect lists.

    python -X utf8 tools/compose.py parts    add missing parts to script/parts.tsv (JP, kind, count, letters, EN)
    python -X utf8 tools/compose.py split    work/tl/pNNN.tsv batches (JP, kind, letters, example) of untranslated parts
    python -X utf8 tools/compose.py merge pNNN ..   read work/tl/pNNN.out.tsv (JP<TAB>EN) into script/parts.tsv
    python -X utf8 tools/compose.py check [pNNN ..] parts of those batches (or all) and every line made from them
    python -X utf8 tools/compose.py build    write the composed English into script/

Kinds: name (gear or skill), tail (text after a name or a log line), effect (stat or skill class), value.
"""
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import batches
import tltext
from tltext import BR

ROOT = Path(__file__).resolve().parents[1]
PARTS = ROOT / 'script/parts.tsv'
TL = ROOT / 'work/tl'
NAMES = {'inventory', 'inventory+material', 'skill', 'card', 'card+skill'}
# Rank words in list names become numerals. Skills have four ranks, gear three.
SKILL = {'下位': 'I', '中位': 'II', '上位': 'III', '最上位': 'IV'}
GEAR = {'ベース': 'I', '並': 'I', '下位': 'I', '上位': 'II', '最上位': 'III'}
SILENT = {'デフォルト'}  # a "default gear" remark
WHOLE = ('真・ツルハシ', '三科・大専用巨大レンチ')  # one name in spite of its dot
ENEMY = re.compile('モンスター(武器|防具|$)|^[A-Z][01][0-9].+戦闘武器')
TARGET = {'自': 'Self', '相': 'Foe', '自全': 'All Allies', '相全': 'All Foes'}
LOG = re.compile(r'("?)%sの「(.+?)」！("?)(?:\\n(.+))?')
EFFECT = re.compile(r'([^\[\]「」]+)(?:\[(自全|相全|自|相)\])?(?:\[([^\]]+)\])?(?:「([^」]*)」)?(?:\(([^)]*)\)|（([^）]*)）)?')
KATAKANA = re.compile(r'(?<=[ァ-ヺー])・(?=[ァ-ヺ])')
PLAIN = re.compile(r'[-+=×x\d.,%/~ ]+')


def name(jp, ranks):
    """(base, numeral, other parts). A dot between two katakana words belongs to the word unless a rank follows."""
    ghost = '※霊' in jp
    jp = jp.replace('※デフォルト所持用', '')
    for whole in WHOLE:
        jp = jp.replace(whole, whole.replace('・', ''))
    pieces = [p.strip('\u3000 ') for p in KATAKANA.sub('\0', jp.replace('※霊', '')).split('・')]
    flat = []
    for p in pieces:
        run = []
        for word in p.split('\0') + ['']:
            if word and word not in ranks and word not in SILENT:
                run.append(word)
                continue
            flat += ['・'.join(run)] * bool(run) + [word] * (word in ranks)
            run = []
    rank = [p for p in flat[1:] if p in ranks]
    if ENEMY.search(flat[0]):  # never in the player's hands: the base name and rank are enough
        return flat[0], ranks[rank[0]] if rank else '', []
    rest = [p for p in flat[1:] if p not in ranks and not p.endswith('レンジ')] + rank[1:]
    return flat[0], ranks[rank[0]] if rank else '', rest + (['※霊'] if ghost else [])


def effects(jp):
    """[(what, target, bracket value, value, remark)] of a skill effect list, or None for ordinary prose."""
    out = []
    for part in re.findall(r'(?:「[^」]*」|[^。「])+', jp.replace(BR, '')):
        m = EFFECT.fullmatch(part.strip())
        if not m:
            return None
        out.append((m[1], m[2], m[3], m[4], m[5] or m[6]))
    return out if any(x[1] for x in out) else None


def recipe(e):
    """(parts it needs as (kind, JP), function from a {(kind, JP): EN} table to English), or None."""
    jp = e['jp']
    if e['box'] in NAMES:
        ranks = GEAR if e['box'].startswith('inventory') else SKILL
        base, rank, rest = name(jp, ranks)
        need = [('name', base)] + [('name', p) for p in rest]
        return need, lambda t: gear(t, base, rank, rest)
    if e['box'] == 'battle' and (m := LOG.fullmatch(jp)):
        base, rank, rest = name(m[2], SKILL)
        need = [('name', p) for p in [base] + rest] + ([('tail', m[4])] if m[4] else [])
        return need, lambda t: f"{m[1]}%s uses '{gear(t, base, rank, rest)}'!{m[3]}" + (
            BR + t['tail', m[4]] if m[4] else '')
    if e['box'] == 'detail' and (found := effects(jp)):
        need = []
        for what, _, inner, value, remark in found:
            need += [('effect', what)] + [('value', v) for v in (inner, value, remark) if v and not PLAIN.fullmatch(v)]
        return need, lambda t: ' '.join(sentence(t, *x) for x in found)
    return None


def gear(t, base, rank, rest):
    text = t['name', base] + (' ' + rank if rank else '')
    return text + (f" ({', '.join(t['name', p] for p in rest)})" if rest else '')


def sentence(t, what, target, inner, value, remark):
    say = [v if PLAIN.fullmatch(v) else t['value', v] for v in (inner, value) if v]
    text = t['effect', what] + (f' ({TARGET[target]})' if target else '')
    text = text.replace(') (', ', ') + (': ' + ' '.join(say) if say else '')
    if remark:
        text += f" ({remark if PLAIN.fullmatch(remark) else t['value', remark]})"
    return text + '.'


def recipes():
    for e in tltext.load()[0].values():
        if r := recipe(e):
            yield e, *r


def table():
    """[[JP, kind, count, letters, EN]]"""
    if not PARTS.exists():
        return []
    return [line.split('\t') for line in PARTS.read_text(encoding='utf8').splitlines() if line]


def save(rows):
    PARTS.write_text(''.join('\t'.join(map(str, r)) + '\n' for r in rows), encoding='utf8', newline='\n')


def parts():
    count, room, example = Counter(), defaultdict(lambda: 999), {}
    for e, need, _ in recipes():
        for p in dict.fromkeys(need):
            count[p] += 1
            example.setdefault(p, e['jp'])
            if p[0] == 'name' and e['box'] != 'battle' and need[0] == p:
                room[p] = min(room[p], tltext.limits(e)[0] // 8 - (4 if '・' in e['jp'] else 0))
    old = {(r[1], r[0]): r[4] for r in table()}
    rows = [[jp, kind, n, '' if room[kind, jp] == 999 else room[kind, jp],
             old.get((kind, jp)) or (jp if jp.isascii() else '')] for (kind, jp), n in count.items()]
    save(rows)
    print(Counter(r[1] for r in rows), 'missing English:', sum(not r[4] for r in rows))
    return example


def split(size=200):
    example = parts()
    todo = [r for r in table() if not r[4]]
    order = {'effect': 0, 'value': 1, 'tail': 2, 'name': 3}
    todo.sort(key=lambda r: order[r[1]])
    for n in range(0, len(todo), size):
        rows = [f'{jp}\t{kind}\t{room}\t{example[kind, jp]}' for jp, kind, _, room, _ in todo[n:n + size]]
        (TL / f'p{n // size + 1:03}.tsv').write_text('\n'.join(rows) + '\n', encoding='utf8', newline='\n')
    print(-(-len(todo) // size), 'batches')


def output(batch):
    want = [r[:2] for r in batches.read_tsv(TL / f'{batch}.tsv')]
    got = [r for r in batches.read_tsv(TL / f'{batch}.out.tsv')]
    if [r[0] for r in got] != [w[0] for w in want] or any(len(r) != 2 or not r[1].strip() for r in got):
        lost = [w[0] for w in want if w[0] not in {r[0] for r in got}]
        sys.exit(f'{batch}: rows must be JP<TAB>EN, same JP, same order, none empty; missing {lost[:5]}')
    return {(kind, jp): en for (jp, kind), (_, en) in zip(want, got)}


def check(names):
    """Problems in every line these batches' parts complete (all lines without names)."""
    t = {(r[1], r[0]): r[4] for r in table() if r[4]}
    fresh = {}
    for b in names:
        fresh |= output(b)
    t |= fresh
    bad, done, seen = [], 0, set()
    terms = batches.glossary()
    for e, need, make in recipes():
        if any(p not in t for p in need) or names and not set(need) & fresh.keys():
            continue
        done += 1
        en = make(t)
        for p in batches.problems(e, en, terms):
            # One line per part and rule is enough to fix it.
            if (need[0], p[:12]) not in seen:
                seen.add((need[0], p[:12]))
                bad.append(f"{e['jp']} [{e['box']}]: {p}: {en!r}")
    print(f'{done} lines composed, {len(bad)} problems')
    print('\n'.join(bad[:150]))
    return len(bad)


def main(argv):
    mode, names = argv[0], argv[1:]
    if mode == 'parts':
        parts()
    elif mode == 'split':
        split()
    elif mode == 'merge':
        fresh = {}
        for b in names:
            fresh |= output(b)
        save([r[:4] + [fresh.get((r[1], r[0]), r[4])] for r in table()])
    elif mode == 'check':
        return 1 if check(names) else 0
    elif mode == 'build':
        t = {(r[1], r[0]): r[4] for r in table() if r[4]}
        new, terms = {}, batches.glossary()
        for e, need, make in recipes():
            if all(p in t for p in need) and make(t) != e['en']:
                if batches.problems(e, make(t), terms):  # these were shortened by hand: `batches.py fix` changes them
                    print('by hand:', e['id'], e['box'], '|', e['jp'], '|', e['en'], '|', make(t))
                else:
                    new[e['id']] = make(t)
        print(len(new), 'lines,', tltext.write(new), 'rows changed')
    return 0


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf8')
    sys.exit(main(sys.argv[1:]))
