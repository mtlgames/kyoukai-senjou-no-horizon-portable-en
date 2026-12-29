"""Phase 5. Build a disposable ID image or verify its measured windows."""
import argparse
import hashlib
import json
import re
import string
import subprocess
import sys
import tempfile
import time
from collections import Counter, defaultdict
from pathlib import Path

import check_rom
import insert
from build import OUTPUT, ROOT
from textformats import require, u32
from textscan import original
from widths import widths

QA = ROOT / 'work/qa/marker'
TOKEN = re.compile(r'%(?:2|ll)?[ds]|\[(?:[qst]:\d+|モブ[夫妻子])\]')
ALPHABET = string.digits + string.ascii_uppercase
# Ranges are inclusive ELF file offsets, not virtual addresses. Exclude
# parameter keys, the save identifier, sprite names and debug traces.
SKIP = [(0x305270, 0x305dd8), (0x3082f0, 0x3082fc), (0x3090e4, 0x30938c),
        (0x349000, 0x34a508), (0x34c3cc, 0x34c4f4), (0x351af4, 0x351af4),
        (0x351ca0, 0x351ca0), (0x352874, 0x352904), (0x353e70, 0x353e9c),
        (0x353eb8, 0x35493c), (0x355100, 0x355130)]
ELF = {
    'hub': [(0x30959c, 0x3095ec)],
    'prompt': [(0x3098b8, 0x3098b8), (0x30a460, 0x30a460), (0x30b5d8, 0x30b5d8),
               (0x30c0a4, 0x30c0a4), (0x311f2c, 0x311f2c), (0x31536c, 0x31536c),
               (0x341c74, 0x341c74), (0x34c224, 0x34c224), (0x35205c, 0x35205c)],
    'command': [(0x30a48c, 0x30a4c0), (0x30b56c, 0x30b57c), (0x30b734, 0x30b754),
                (0x311f54, 0x311f80), (0x312224, 0x312258), (0x314e50, 0x314e5c),
                (0x315394, 0x3153ac), (0x342da8, 0x342ddc), (0x34c0ec, 0x34c128),
                (0x34c574, 0x34c594), (0x3522fc, 0x352364)],
    'footer': [(0x3095f4, 0x30987c), (0x309a74, 0x309b70), (0x30b598, 0x30b5bc),
               (0x30c038, 0x30c084), (0x310b24, 0x310b40), (0x314e68, 0x314ebc),
               (0x340d44, 0x340ee0), (0x341bac, 0x341c10), (0x342de8, 0x342e98),
               (0x34a588, 0x34ad60), (0x34c130, 0x34c210), (0x34c59c, 0x34c5f0),
               (0x352368, 0x3527b8)],
    'option': [(0x34197c, 0x3419b4)],
    'slot': [(0x341754, 0x34176c), (0x341b7c, 0x341ba8)],
    'personal': [(0x30b198, 0x30b1f8)],
    'style': [(0x306c30, 0x306c98), (0x30b2a0, 0x30b314), (0x3115c4, 0x311634)],
    'name': [(0x30520c, 0x30526c), (0x341a1c, 0x341ae0), (0x34ad64, 0x34b5ff),
             (0x353ea8, 0x353ea8)],
    'battle': [(0x353c68, 0x353c68), (0x354d54, 0x354d74)],
    'condition': [(0x34c980, 0x34dedc)],
    'location': [(0x306ad0, 0x306b10), (0x313df0, 0x313e50)],
    'notice': [(0x308400, 0x30905c), (0x30a000, 0x30a448), (0x30b880, 0x30b894),
               (0x34188c, 0x34194c), (0x341b14, 0x341b14), (0x34c600, 0x34c97f)],
    'save': [(0x3519bc, 0x351cf4)],
    'detail': [(0x30c0dc, 0x310b23), (0x312260, 0x31355c), (0x344400, 0x347148),
               (0x34faac, 0x3518d4)],
}
COLUMNS = {'item.3': 'inventory', 'item.13': 'footer', 'item_supplies.2': 'inventory',
           'item_supplies.7': 'footer', 'param_player.1': 'name', 'enemy.2': 'name',
           'param_enemy.2': 'name', 'param_arms.2': 'inventory', 'param_armor.2': 'inventory',
           'map-title': 'mission', 'map-briefing': 'briefing', 'frame': 'inventory',
           'battle': 'battle', 'system': 'save', 'title': 'save'}
RECORD = {'weapon': (112, {24: 'inventory', 28: 'footer'}),
          'mission': (136, {48: 'mission', 52: 'client', 56: 'briefing', 60: 'reward', 112: 'condition'}),
          'skill': (184, {144: 'skill', 148: 'card', 152: 'footer', 164: 'detail', 168: 'detail'})}


def groups(row, b):
    """Source roles and stress patterns. See layouts() for actual screen limits."""
    box, pos = row['box'], offset(row)
    if box == 'script':
        calls = {u32(b, p + 5) for p in row['ptr'] if b[p+4] == 25}
        return sorted({{0: 'dialogue', 38: 'speaker'}[k] for k in calls & {0, 38}})
    if box == 'executable':
        if any(a <= pos <= z for a, z in SKIP):
            return []
        for key, ranges in ELF.items():
            if any(a <= pos <= z for a, z in ranges):
                return [key]
        return ['label' if len(row['jp']) <= 11 and '\n' not in row['jp'] else 'detail']
    if box in RECORD:
        stride, names = RECORD[box]
        return sorted({names[(p - 16) % stride] for p in row['ptr']})
    return [COLUMNS[box]] if box in COLUMNS and row['status'] != 'data' else []


def offset(r):
    return int(r['id'].split(':')[-1], 16)


def layouts(row, boxes):
    """Apply screen observations after choosing stress payloads, keeping IDs stable."""
    if not boxes:
        return []
    if row['box'] == 'script' and row['jp'].startswith('　\n'):
        return ['narration']
    if row['box'] == 'item.3':
        return ['inventory', 'material']
    if row['box'] == 'map-briefing':
        return ['map-intro']
    if row['box'] == 'frame':
        return ['frame']
    if row['box'] == 'skill' and 'footer' in boxes:
        return boxes + ['detail', 'battle']
    if row['box'] in ('weapon', 'skill', 'item.13', 'item_supplies.7') and 'footer' in boxes:
        return boxes + ['description']
    if row['box'] != 'executable':
        return boxes
    pos = offset(row)
    if pos in {0x314154, 0x3141b8, 0x341638, 0x341808, 0x343fd4, 0x34c68c, 0x3526dc}:
        return ['prompt']
    if 0x3522fc <= pos <= 0x352380:
        return ['system']
    if 0x30b734 <= pos <= 0x30b754:
        return ['item-action']
    if 0x34c574 <= pos <= 0x34c594:
        return ['outside']
    if 0x34b794 <= pos <= 0x34b7e8:
        return ['party']
    if 0x34c318 <= pos <= 0x34c324:
        return ['position']
    if pos in (0x34c328, 0x34c344):
        return ['party-line']
    if 0x30613c <= pos < 0x3063e8:
        if pos <= 0x306184 or 0x3061a8 <= pos <= 0x30620c or 0x3062a0 <= pos <= 0x306328:
            return ['skill-use']
        return ['skill-value']
    if pos == 0x35205c:
        return ['mission-prompt']
    if 0x3520a8 <= pos <= 0x3520f0:
        return ['mission-status']
    if pos in (0x352088, 0x35209c):
        return ['mission-label']
    if pos == 0x352190:
        return ['mission-summary']
    if 0x3519fc <= pos <= 0x351a30:
        return ['save-place']
    if 0x313b90 <= pos <= 0x313df0:
        return ['footer']
    if pos == 0x314180:
        return ['location']
    if 0x34b7f0 <= pos <= 0x34ba98:
        return ['ship-type']
    if 0x313730 <= pos <= 0x313b40:
        return ['frame' if 'フレーム' in row['jp'] and '。' not in row['jp'] else 'detail']
    if 0x312224 <= pos <= 0x312258:
        return ['command']
    if 0x312260 <= pos <= 0x312448:
        return ['footer']
    if 0x312470 <= pos < 0x313684:
        return ['slot-help']
    if pos == 0x313f74:
        return ['notice']
    if 0x352734 <= pos <= 0x3527b8 or 0x343e5c <= pos <= 0x343f78:
        return ['notice']
    if 0x34c93c <= pos <= 0x34dedc:
        return ['condition']
    if pos in (0x31162c, 0x311634, 0x313e04):
        return ['detail']
    if pos == 0x343e2c:
        return ['footer']
    if pos == 0x343d5c:
        return ['quantity']
    if 0x3065ac <= pos <= 0x306614:
        return ['weapon-type']
    if 0x306618 <= pos <= 0x306630:
        return ['rank']
    if pos in (0x306860, 0x30686c):
        return ['equipment-heading']
    if pos == 0x30b1f8:
        return ['separator']
    if pos in (0x351b38, 0x351b48, 0x351ce4, 0x351cf4):
        return ['save-slot']
    return boxes


def catalogue(*, stress=False):
    """Paths, source row and every measured layout. Use the default for batching."""
    scripts = dict(original((2,), lambda s: s.endswith('.bin')))
    for f in sorted((ROOT / 'script').rglob('*.json')):
        doc = json.loads(f.read_text(encoding='utf8'))
        paths = doc['sources']
        for row in doc['strings']:
            roles = groups(row, scripts.get(paths[0]))
            yield paths, row, roles if stress else layouts(row, roles)


def tag(i):
    require(i < 36**3, 'marker id overflow')
    return ''.join(ALPHABET[i // n % 36] for n in (1296, 36, 1))


LENGTHS = dict(dialogue=35, speaker=14, battle=37, footer=45, inventory=16, name=11,
               hub=8, command=11, option=6, prompt=15, personal=12, skill=14, card=7,
               mission=18, client=13, briefing=32, reward=17, condition=20, label=6,
               style=5, location=7, notice=32, slot=12, detail=31, save=26)


def sample(row, boxes, ident):
    s = row['jp']
    tokens = ''.join(TOKEN.findall(s))
    n = min(LENGTHS[k] for k in boxes)
    cap = row['max']
    if row['box'] == 'executable':
        cap = len(s.encode('cp932')) | 3
    reserved = len(tokens.encode('cp932'))
    n = max(3, n - reserved)
    if cap is not None:
        n = min(n, cap - reserved)
    prefix = tag(ident)
    require(n >= 3, f'{row["id"]}: no room for {prefix} and {tokens}')
    line = (prefix + ' Quick brown fox jumps over the lazy dog. 123456789')[:n]
    if 'dialogue' in boxes:
        if 'EV_A050_00_0_00.bin:0006D4' in row['id']:
            return '\n'.join([''.join(map(chr, range(a, z))) + '  ' + t for a, z, t in
                              [(32, 64, prefix), (64, 96, '02'), (96, 127, '03')]])
        return tokens + line + '\n' + '0123456789'*3 + '0123\n' + '0123456789'*3 + '012'
    return line + tokens


def plan():
    QA.mkdir(parents=True, exist_ok=True)
    edits = defaultdict(dict)
    counts = Counter()
    num = 0
    with (QA / 'text.tsv').open('w', encoding='utf8') as f:
        for paths, row, boxes in catalogue(stress=True):
            counts['rows'] += 1
            if not boxes:
                continue
            num += 1
            value = sample(row, boxes, num)
            for path in paths:
                edits[path][offset(row)] = value.encode('cp932')
            for i, box in enumerate(layouts(row, boxes)):
                counts[box] += 1
                key = row['id'] + (f'#{i+1}' if i else '')
                print(key, box, escape(row['jp']), escape(value), tag(num), sep='\t', file=f)
    require(counts['rows'] == 63977 and num == 35553, 'incomplete source tree or changed marker numbering')
    print(num, 'markers', dict(counts), flush=True)
    return edits


def escape(s):
    return s.replace('\t', r'\t').replace('\n', r'\n').replace('\r', r'\r')


def measurements():
    """Additional fields after the skill columns: lines, centered cell cap (0 if unused)."""
    result = {}
    for line in (ROOT / 'docs/boxes.tsv').read_text(encoding='utf8').splitlines():
        if not line or line.startswith('#'):
            continue
        name, wrap, pixels, shot, note, lines, cells = line.split('\t')
        require(name not in result and wrap == 'px' and note, f'bad box: {name}')
        require(int(pixels) > 0 and int(lines) > 0 and int(cells) >= 0, name)
        result[name] = (int(pixels), int(lines), int(cells))
    return result


def fits(text, box, advances):
    """For drawn text, with controls stripped and variables already expanded."""
    pixels, count, cells = box
    lines = text.split('\n')
    return (len(lines) <= count and all((not cells or len(line) <= cells)
            and sum(advances.get(ch, 14) for ch in line) <= pixels for line in lines))


def gate():
    subprocess.run([sys.executable, '-X', 'utf8', 'tools/skill.py', 'boxes.py',
                    QA / 'text.tsv', 'docs/boxes.tsv'], check=True, cwd=ROOT)
    boxes = measurements()
    advances = widths()
    require(set(advances) == set(map(chr, range(32, 127))) and min(advances.values()) > 0,
            'incomplete ASCII widths')
    samples = set()
    for line in (QA / 'text.tsv').read_text(encoding='utf8').splitlines():
        key, group, jp, text, ident = line.split('\t')
        require(ident in text, f'unmarked {key}')
        if fits(text.replace(r'\n', '\n'), boxes[group], advances):
            samples.add(group)
    print('Stress-only groups (all markers exceed conservative limits):', sorted(boxes.keys() - samples))
    with OUTPUT.open('rb') as f:
        digest = hashlib.file_digest(f, 'sha1').hexdigest()
    require(digest == '16db6f3964defbbcc5d0ed14d15a730659458a62', 'wrong marker ISO')
    for name in ['smoke/final', 'story/glyphs']:
        require((QA / (name + '.png')).is_file(), 'missing ' + name)
    print(len(boxes), 'measured groups, marker image', digest)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('mode', choices=['build', 'check', 'plan'])
    args = ap.parse_args()
    start = time.monotonic()
    check_rom.check()
    edits = plan()
    if args.mode == 'build':
        OUTPUT.parent.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=OUTPUT.parent) as tmp:
            target = Path(tmp) / OUTPUT.name
            insert.image(edits, target)
            target.replace(OUTPUT)
        with OUTPUT.open('rb') as f:
            print(hashlib.file_digest(f, 'sha1').hexdigest(), round(time.monotonic()-start, 1), 's')
    elif args.mode == 'check':
        gate()


if __name__ == '__main__':
    main()
