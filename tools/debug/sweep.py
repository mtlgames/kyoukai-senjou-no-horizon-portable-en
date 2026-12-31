"""String sweep of a build: every English string outside the event scripts goes through the game's own drawing code.

  python -X utf8 tools/debug/sweep.py [NAME..] [--limit N]    play sweeps: shots, sheets, shown.txt
  python -X utf8 tools/debug/sweep.py --cover                  coverage logs of all sweeps and of the menu tour (menus.py)

A list sweep opens its screen once (a menus.py route), then stops at the menu draw call (enginepatch.DRAW) and hands it the
next strings instead of the row's own: position, squeeze, wrap and font are the game's. `talk` feeds the message box of an
event, `popup` the shared popup, `intro` loads every map file. %s and %d get the widest value tltext.args knows.
OUT/<name>/pNNNN.png are the crops, OUT/<name>/shown.txt has `shot<TAB>entry` for every string, sheets for the QA gate go to
work/qa/tour/sweep_<name>, logs for textcover.py to work/qa/cover/.
"""
import argparse
import ast
import collections
import functools
import itertools
import json
import re
import struct
import sys
import time
from pathlib import Path

from PIL import Image, ImageDraw

import menus
import tour
import warp
import elfstrings
import enginepatch
import tltext
from build import OUTPUT, ROOT
from psp_game import BASE, SPRINTF

PRELOAD = 0x19ec28          # (loader, string): the glyphs a screen will draw
POPUP, BUTTONS = 0x1586c, 0x159a8
TALKS = 4                   # the message box sweep is long: one part per process
FOOTER = (0x17ad0, 12)
PLATE = 0x1d788c            # name plates in battle
# name -> route to the screen (menus.ROUTES syntax), crop of a shot, {kind: call sites (site, x or None)}
LISTS = {
    'mission': ('off circle w150 down circle w200 t w60', (0, 40, 480, 272),
                {'title': [(0x1645a0, None), (0x165120, None)], 'summary': [(0x164be8, None)]}),
    'battle': ('bat right w20 right w20 circle w90', (0, 205, 480, 272),
               {'line': [(menus.BATTLE, None)], 'second': [(0x1dbb18, None)]}),
    'unit': ('bat right w20 right w20 circle w90', (240, 130, 480, 235), {'name': [(0x1d788c, None)]}),
    'gear': ('shop circle w120 down circle w120', (0, 70, 300, 200), {'name': [(0xedeec, 84)]}),
    'item': ('inv', (0, 40, 480, 272),
             {'name': [(0x841e8, None)], 'style': [(0x84434, None)], 'item': [(0x79dd8, None)], 'text': [FOOTER],
              'heading': [(0x7e9e0, None)], 'post': [(0x84684, None)]}),
    'skill': ('inv triangle w60', (0, 40, 480, 272),
              {'card': [(0x79dd8, 45)], 'heading': [(0x81384, None)], 'text': [FOOTER]}),
    'detail': ('inv triangle w60 square w60', (0, 40, 480, 240), {'heading': [(0x20dfc, 113)], 'text': [(0x20dfc, 24)]}),
    'swap': ('inv circle w150 circle w150 circle w150 circle w150 right w30 right w30 right w60', (0, 140, 480, 272),
             {'heading': [(0x90cc0, None)], 'text': [(0x9145c, None)]}),
    'title': ('coll down w20 down w20 down w20 down w20 down w20 circle w120 circle w90', (0, 20, 480, 272),
              {'left': [(0xd0574, 45)], 'right': [(0xd0574, 257)], 'how': [(0xd09a4, None)]}),
    'crew': ('cou down down circle w120', (0, 20, 480, 272),
             {'bonus': [(0xb0aac, 374)], 'text': [FOOTER], 'frame': [(0x17ad0, 10)]}),
    'council': ('cou', (0, 20, 480, 272), {'ship': [(0x17ad0, 304)], 'frame': [(0x17ad0, 314)], 'text': [FOOTER]}),
    'hub': ('full down circle w200 t w60 cross w200',(0, 200, 480, 272), {'text': [(0x5e574, 12)]}),
    'orb': ('alc circle w200 circle w120', (240, 20, 480, 200), {'ability': [(0x65ba8, None)]}),
    'log': ('bat u11add0 w120',(0, 180, 480, 272), {'line': [(0x11add0, None)]}),
    'style': ('cls circle w150 circle w120', (0, 180, 480, 272), {'text': [FOOTER], 'cost': [(0xa2674, 64)]}),
    'event': ('cls down circle w120', (0, 230, 480, 272), {'text': [FOOTER]}),
    'meal': ('caf', (0, 230, 480, 272), {'text': [FOOTER]}),
    'status': ('off circle w150 down circle w200 t w60', (0, 20, 480, 272), {'text': [(0x164e1c, None)], 'heading': [(0x165208, None)]}),
    'album': ('coll',(0, 230, 480, 272), {'text': [FOOTER]}),
    'port': ('cou !sail down down down circle w150', (240, 20, 480, 272), {'place': [(0xb0aac, 338)]}),
    'carry': ('carry',(0, 20, 240, 272), {'mode': [(0x9a6c8, 25)]}),
    'spell': ('fld down circle w90 circle w60', (0, 20, 480, 272), {'text': [(0x1219d0, 12)]}),
    'party': ('off circle w150 down circle w200 t w60 circle w150',(0, 20, 480, 272),
              {'line': [(0x13e688, 12)]}),
    'synth': ('alc down circle w200', (240, 20, 480, 200), {'mat': [(0x65ffc, None)]}),
}
# name -> route that draws the words, crop, tables of the executable (first and last pointer): every pointer of a table is
# set to its first string, then its second, ... before the route is played, so the game places each as it does its own.
TABLES = {
    'cells': ('inv triangle w60 square w60 +a', (0, 40, 480, 240),
              [(0x359094, 0x3590ac), (0x3590b4, 0x3590b8), (0x3590c0, 0x3590dc), (0x3590e0, 0x3590f8),
               (0x3590fc, 0x359108), (0x359110, 0x359138), (0x359140, 0x359154), (0x359160, 0x359178)]),
    'page': ('coll circle w120 circle w90 +a', (0, 20, 480, 272), [(0x3593e8, 0x359424), (0x359428, 0x359434), (0x359438, 0x359444)]),
    'kind': ('inv circle w150 circle w150 circle w150 circle w150 +a', (0, 20, 480, 272), [(0x35d584, 0x35d5c0), (0x35d5c4, 0x35d5d0)]),
    'system': ('full square w90 +a', (0, 20, 480, 272), [(0x3747c8, 0x3747fc)]),
    'range': ('off circle w150 down circle w200 t w60 circle w150 +a', (0, 20, 480, 272), [(0x373b70, 0x373b7c)]),
    'leader': ('full square w90 down circle w200 rtrigger w60 rtrigger w60 ltrigger w30 ltrigger w60 down down down circle w60 +a',
               (0, 20, 480, 272), [(0x36e720, 0x36e724)]),
}


@functools.cache
def entries():
    """Every translated entry outside the event scripts, which tour.py plays: key -> entry."""
    return {k: e for k, e in tltext.load()[0].items()
            if e['en'] and not e['file'].rsplit('/', 1)[-1].startswith('EV_')}


def filled(e):
    """The text the game would draw: as the build stores it, with the widest arguments."""
    text = sorted(e['stored'], key=len)[-1]
    values = iter(tltext.args(e))
    text = re.sub('%s', lambda m: next(values), text)
    return re.sub(r'%[-+0-9l]*[dui]', '999', text).replace('%%', '%')


def some(*boxes, keys=None, but=()):
    """(key, text) of the entries drawn in one of BOXES (docs/boxes.tsv), or numbered from KEYS[0] to KEYS[1]."""
    return [(k, filled(e)) for k, e in sorted(entries().items())
            if (keys[0] <= k <= keys[1] if keys else set(boxes) & set(tltext.boxes_of(e))) and k not in but]


def screens(**kinds):
    """Frames that show every kind at once: KIND=(strings, how many a screen holds)."""
    cut = [[(kind, rows[i:i + per]) for i in range(0, len(rows), per)] for kind, (rows, per) in kinds.items()]
    return [dict(x for x in frame if x) for frame in itertools.zip_longest(*cut)]


def missions():
    """One frame per mission record: title, client, reward, condition and briefing as mission.dat combines them; then the
    conditions the executable adds."""
    path = ROOT / 'script/DATA07.DAT/mission.dat.json'
    at = {p: i for i, r in enumerate(json.loads(path.read_text(encoding='utf8'))['strings']) for p in r['ptr']}
    key = {i: (k, filled(e)) for k, e in entries().items() for f, i in e['refs'] if f == 'DATA07.DAT/mission.dat.json'}
    out, seen = [], set()
    for record in range(64, max(at) + 1, 136):
        parts = title, client, info, reward, terms = [key.get(at.get(record + o), ('', '')) for o in (0, 4, 8, 12, 64)]
        if (parts := tuple(parts)) in seen:
            continue
        seen.add(parts)
        summary = f'{client[1]} / Reward: {reward[1]}\n{terms[1]}\n{info[1]}'
        out.append({'title': [title], 'summary': [('+'.join(x[0] for x in (client, reward, terms, info) if x[0]), summary)]})
    for k, e in entries().items():
        if 'condition' in e['boxes'] and k not in {i for i, _ in key.values()}:
            out.append({'title': [('', 'Terms')], 'summary': [(k, f'Client / Reward: None\n{filled(e)}\nInfo')]})
    return out


def battle():
    """The box holds two lines, drawn one by one."""
    out = []
    for k, text in some('battle'):
        lines = text.replace('\\n', '\n').strip('\n').split('\n')
        for i in range(0, len(lines), 2):
            out.append({'line': [(k, lines[i])], 'second': [('', lines[i + 1] if i + 1 < len(lines) else ' ')]})
    return out


FRAMES = {
    'mission': missions,
    'battle': battle,
    'unit': lambda: screens(name=(some('name'), 2)),
    'gear': lambda: screens(name=(some('inventory', 'material'), 6)),
    'item': lambda: screens(text=(some('description'), 1), name=(some('name') + some(keys=('1BMO', '1BMO')), 1),
                            style=(some('style'), 1), post=(some(keys=('1BVZ', '1BW9')), 1), item=(some('inventory', 'material'), 2), heading=(some('inventory', 'material', 'label-name'), 1)),
    'skill': lambda: screens(text=(some('skill-info'), 1), heading=(some('skill'), 1), card=(some('card'), 8)),
    **{n: lambda: screens(text=(some('skill-info'), 1), heading=(some('skill'), 1)) for n in ('detail', 'swap')},
    'title': lambda: screens(left=(some(keys=('1C4N', '1C4Q')) + some(keys=('1CA4', '1CG8'))[::2], 9), right=(some(keys=('1CA4', '1CG8'))[1::2], 9),
                             how=(some(keys=('1CA4', '1CG8')), 1)),
    'crew': lambda: screens(text=(some('slot-help'), 1), bonus=(some(keys=('1C5T', '1C66')), 1), frame=(some('frame'), 1)),
    'council': lambda: screens(text=(some('council-help') + some(keys=('1C67', '1C6Y')), 1), ship=(some('ship-type'), 1),
                               frame=(some('frame'), 2)),
    'hub': lambda: screens(text=(some('footer', but=dict(some('description', 'battle'))), 1)),
    'orb': lambda: screens(ability=(some(keys=('1BND', '1BOL')) + some(keys=('1BSZ', '1BTJ'))
                                     + some(keys=('1BTN', '1BTW')), 1)),
    'log': lambda: screens(line=(some('log'), 1)),
    'style': lambda: screens(text=(some(keys=('1BWR', '1BX9')), 1), cost=(some(keys=('1C3S', '1C40')), 1)),
    'event': lambda: screens(text=(some(keys=('1BXA', '1C3R')), 1)),
    'meal': lambda: screens(text=(some(keys=('1C7U', '1C7X')) + some(keys=('1C86', '1C86')), 1)),
    'status': lambda: screens(text=(some('mission-status'), 1), heading=(some(keys=('1D8P', '1D8Q')), 1)),
    'port': lambda: screens(place=(some(keys=('1BOP', '1BOY')) + some(keys=('1C79', '1C79')) + some(keys=('1C7Q', '1C7Q')), 2)),
    'carry': lambda: screens(mode=(some(keys=('1C49', '1C4C')), 2)),
    'spell': lambda: screens(text=(some(keys=('1CNC', '1CNG')) + some(keys=('1CN8', '1CN8')), 1)),
    'party': lambda: screens(line=(some(keys=('1CXV', '1CXW')), 1)),
    'synth': lambda: screens(mat=(some(keys=('1BTZ', '1BTZ')), 1)),
    'album': lambda: screens(text=(some(keys=('1CGE', '1CGJ')) + some(keys=('1CG9', '1CG9')), 1)),
}


class Feed:
    """Hands the strings of a frame to the draw calls of SITES; rows of one kind take them from top to bottom."""
    def __init__(self, g, sites):
        self.g, self.sites, self.rows, self.frame, self.drawn = g, sites, {}, {}, set()

    def put(self, frame):
        at, self.frame, self.drawn, self.kinds = warp.SCRATCH + 4, {}, set(), set(frame)
        self.g.write(warp.SCRATCH, b'\0' * 4)             # an empty string for the rows left over
        for kind, texts in frame.items():
            for row, (_, text) in enumerate(texts):
                data = text.encode('cp932') + b'\0'
                self.g.write(at, data)
                self.frame[kind, row] = at
                at += len(data) + 3 & ~3
        assert at < warp.SCRATCH + 0x3800, 'strings exceed the scratch area'

    def draw(self, g):
        site = g.reg('ra') - BASE - 8
        if site == enginepatch.WIDGET:
            site = struct.unpack('<I', g.mem(g.reg('sp') + 0x68, 4))[0] - BASE - 8
        x, y = (int(v) for v in struct.unpack('<2f', g.mem(g.reg('a2'), 8)))
        for kind, calls in self.sites.items():
            for call in calls:
                if call in ((site, None), (site, x)):
                    rows = self.rows.setdefault(call, [])
                    if y not in rows:
                        rows.append(y)
                        rows.sort()
                    if kind in self.kinds:
                        new = self.frame.get((kind, rows.index(y)), warp.SCRATCH)
                        if site == PLATE:                 # the caller centred its own name at half a cell per byte
                            (px, py), (size,) = struct.unpack('<2f', g.mem(g.reg('a2'), 8)), struct.unpack('<f', g.mem(g.reg('t1'), 4))
                            px += (len(g.cstr(g.reg('a1'))) - len(g.cstr(new))) * size / 4
                            g.write(warp.SCRATCH + 0x3f00, struct.pack('<2f', px, py))
                            g.set_reg('a2', warp.SCRATCH + 0x3f00)
                        g.set_reg('a1', new)
                        self.drawn.add((kind, rows.index(y)))
                    return


def every_letter(g):
    """A screen loads the letters of its own strings as it opens and skips any other when it draws. Patch the loader in RAM
    to load the whole alphabet with each string: a screen makes 16,000 such calls, too many for a breakpoint. The swap screen
    has room for 72 letters: the ones the script uses most go first."""
    entry, stub, text = BASE + PRELOAD, warp.SCRATCH + 0x3800, warp.SCRATCH + 0x3900
    jump = lambda op, to: op << 26 | to >> 2 & 0x3ffffff
    first = struct.unpack('<2I', g.mem(entry, 8))
    if first[0] == jump(2, stub):
        return
    assert all(i >> 26 not in range(1, 8) for i in first), 'a branch at the loader cannot move'
    used = collections.Counter(''.join(e['en'].replace('\\n', '') for e in entries().values()))
    for ch in '0123456789/':
        used[ch] += 50000
    g.write(text, bytes(sorted(range(0x21, 0x7f), key=lambda c: -used[chr(c)])) + b'\0')
    code = [0x27bdfff0, 0xafbf0000, 0xafa40004, 0xafa50008,             # save ra, a0, a1
            0x3c050000 | text >> 16, 0x34a50000 | text & 0xffff, jump(3, stub + 48), 0,
            0x8fa40004, 0x8fa50008, 0x8fbf0000, 0x27bd0010,             # restore, then the game's own string
            *first, jump(2, entry + 8), 0]
    g.write(stub, struct.pack('<16I', *code))
    g.write(entry, struct.pack('<2I', jump(2, stub), 0))


def go(g, states, route, out, name='way'):
    start, _, steps = route.partition(' ')
    g.load(states[start])
    every_letter(g)
    g.run(10)
    menus.play(g, name, steps, out, states)


def cut(g, crop, path):
    with Image.open(g.shot('_probe.png')) as im:
        im.convert('RGB').crop(crop).save(path)


def play_list(g, name, out, states, limit):
    route, crop, sites = LISTS[name]
    go(g, states, route, out)
    shown, s = [], Feed(g, sites)
    s.put({})
    g.hook(enginepatch.DRAW, s.draw)
    g.run(3)                                              # learn the rows before the first string
    frames = list(itertools.islice(FRAMES[name](), limit))
    for n, frame in enumerate(frames):
        if not (out / f'p{n:04}.png').exists():           # a restarted sweep goes on where it died
            s.put(frame)
            for _ in range(10):                           # a busy screen can skip a frame
                g.run(3)
                missing = {(k, r) for k, t in frame.items() for r in range(len(t))} - s.drawn
                if not missing:
                    break
            assert not missing, f'{name} {n}: {missing} never drawn'
            cut(g, crop, out / f'p{n:04}.png')
        shown +=[(f'p{n:04}', k) for t in frame.values() for keys, _ in t for k in keys.split('+') if k]
    return shown


class Talk(tour.Scene):
    """An event whose spoken lines are replaced by TEXT; `mine` tells that one was."""
    text, mine = None, False

    def push(self, g):
        row = self.of.get(g.reg('a1'))
        super().push(g)
        if row and row['en'].startswith('"') and not self.mine:
            self.mine = True
            g.write(warp.SCRATCH, self.text.encode('cp932') + b'\0')
            g.set_reg('a1', warp.SCRATCH - self.at & 0xffffffff)


def play_talk(g, name, out, states, limit, base='EV_R017_00'):
    """The spoken lines of BASE, one after the other, with other words; from its first line again when it is over."""
    todo = some('dialogue', 'narration')[int(name[4:])::TALKS][:limit]
    s, before, old = Talk(g, base), out / 'before.ppst', None
    s.text = '---'

    def page():
        nonlocal old
        s.new, s.mine, last = [], False, None
        g.run(6, ['circle'])
        for _ in range(150):                              # instant text: done when two looks at the inked box agree
            g.run(4)
            if s.mine:
                now = s.look()
                if now == last != old and s.ink and s.boxed:
                    old = now
                    return True
                last = now
        return False                                      # the event is over, or the line never came
    for _ in range(40):
        g.save_state(str(before))
        if page():
            break
    hooks, fresh = dict(g.hooks), False
    for n, (key, s.text) in enumerate(todo):
        if (out / f'p{n:04}.png').exists():
            continue
        while not page():
            assert not fresh, f'{key}: no line came'
            g.load(before)                                # drops the hooks
            old = None
            for address, act in hooks.items():
                g.hook(address - BASE, act)
            fresh = True
        fresh = False
        cut(g, tour.BOX, out / f'p{n:04}.png')
    return [(f'p{n:04}', key) for n, (key, _) in enumerate(todo)]


def play_popup(g, name, out, states, limit):
    """NEW GAME asks whether to skip the tutorial: the same popup with other words. Mode and height as the callers pass them."""
    items = [(k, t, 0) for k, t in some('gate')] + [(k, t, 2) for k, t in some('gate-ask')]
    items += [(k, t, 1) for k, t in some('notice') + some(keys=('1D46', '1D7Z')) + some(keys=('1CQH', '1CQI'))
              + some(keys=('1CXA', '1CXD')) + some(keys=('1CND', '1CND')) + some(keys=('1CNI', '1CNN'))]
    items += [(k, t, 3 if t.endswith('?') else 1) for k in ('1C41', '1C4E', '1C4F', '1C7M', '1C7N', '1C7O', '1C82', '1C87', '1C8T', '1CHI', '1CHJ',
                                                         '1CX6', '1CX7', '1CX8', '1CX9', '1CXE')
              for k, t in some(keys=(k, k))]
    shown = []
    for n, (key, text, mode) in enumerate(items[:limit]):
        text = text.replace('\\n', '\n')

        def swap(g):
            g.write(warp.SCRATCH, text.encode('cp932') + b'\0')
            tall = mode == 3 or mode == 1 and text.count('\n') > 2                # 3: the band with Yes and No
            for r, v in ('a2', warp.SCRATCH), ('a1', mode & 1), ('a3', int(tall)):
                g.set_reg(r, v)
        g.load(states['title'])
        g.hook(POPUP, swap)
        if mode < 2:
            g.hook(BUTTONS, lambda g: g.set_reg('a2', 0))
        g.tap('circle', 150)
        cut(g, (0, 0, 480, 272), out / f'p{n:04}.png')
        shown.append((f'p{n:04}', key))
    return shown


def play_intro(g, name, out, states, limit):
    """The words before a mission: every map file, loaded in place of the first mission's."""
    go(g, states, 'off circle w150 down circle w200 t w60 circle w150 =intro', out)
    maps = {}
    for k, e in sorted(entries().items()):
        if 'map-intro' in e['boxes']:
            maps[Path(next(f for f, _ in e['refs'] if f.endswith('.map.json'))).name.split('.')[0]] = k
    shown = []
    for n, (file, key) in enumerate(itertools.islice(maps.items(), limit)):
        g.load(states['intro'])
        swapped = []

        def swap(g):
            if g.cstr(g.reg('a1')) == 'MISSION>%s.map':
                g.write(g.reg('a2'), file.encode().ljust(8, b'\0'))   # in place: the file's own id is checked against it
                swapped.append(file)
        g.hook(SPRINTF, swap)
        g.tap('circle', 120)
        assert swapped, f'{file} was not loaded'
        g.tap('circle', 150)
        cut(g, (0, 0, 480, 272), out / f'p{n:04}.png')
        shown.append((f'p{n:04}', key))
    return shown


def play_table(g, name, out, states, limit):
    route, crop, tables = TABLES[name]
    rows = json.loads((ROOT / 'script/EBOOT.ELF.json').read_text(encoding='utf8'))['strings']
    row = {p - elfstrings.BASE: i for i, r in enumerate(rows) for p in r['ptr'] if isinstance(p, int)}
    key = {i: k for k, e in entries().items() for f, i in e['refs'] if f == 'EBOOT.ELF.json'}
    start, _, steps = route.partition(' ')
    g.load(states[start])
    slots = [[(a, *struct.unpack('<I', g.mem(BASE + a, 4))) for a in range(lo, hi + 1, 4)] for lo, hi in tables]
    words = [[(key[row[a]], at) for a, at in t if row.get(a) in key] for t in slots]
    shown = []
    for n in range(min(max(map(len, words)), limit or 999)):
        g.load(states[start])
        every_letter(g)
        g.run(10)
        page = {}
        for t, w in zip(slots, words):
            k, at = w[n % len(w)]
            page[k] = g.cstr(at)
            for a, old in t:
                if old:
                    g.write(BASE + a, struct.pack('<I', at))
        drawn = [d[5] for _, d in menus.play(g, name, steps, out, states)]
        missing = [t for t in page.values() if not any(t in d for d in drawn)]
        assert not missing, f'{name} {n}: {missing} never drawn'
        with Image.open(out / f'{name}_a.png') as im:
            im.convert('RGB').crop(crop).save(out / f'p{n:04}.png')
        shown += [(f'p{n:04}', k) for k in page]
    return shown


PLAY = {**{n: play_list for n in LISTS}, **{n: play_table for n in TABLES}, 'popup': play_popup, 'intro': play_intro,
        **{f'talk{i}': play_talk for i in range(TALKS)}}


def sheets(name, out):
    """Three or more columns of crops, about 1450 x 1000 px."""
    shots = sorted(out.glob('p*.png'))
    folder = ROOT / f'work/qa/tour/sweep_{name}'
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob('sheet_*.png'):
        old.unlink()
    with Image.open(shots[0]) as im:
        w, h = im.width, im.height + 14
    across = 1460 // w
    per = across * (1000 // h)
    for i in range(0, len(shots), per):
        part = shots[i:i + per]
        sheet = Image.new('RGB', (across * (w + 6), (len(part) + across - 1) // across * h), (0, 0, 60))
        for k, shot in enumerate(part):
            x, y = k % across * (w + 6), k // across * h
            with Image.open(shot) as im:
                sheet.paste(im, (x, y + 14))
            ImageDraw.Draw(sheet).text((x + 2, y + 1), f'{name}/{shot.stem}', fill=(255, 255, 0))
        sheet.save(folder / f'sheet_{i // per:03}.png')
    return (len(shots) + per - 1) // per


def cover(out):
    """work/qa/cover/<scene>/log.txt: the numbers (build/strings.tsv) of the strings a sweep or a menu route drew."""
    number = dict(l.split('\t') for l in (ROOT / 'build/strings.tsv').read_text(encoding='utf8').splitlines())
    files, ids, drawn, patterns = {}, {}, {}, []
    for k, e in entries().items():
        for f, i in e['refs']:
            if f not in files:
                files[f] = json.loads((ROOT / 'script' / f).read_text(encoding='utf8'))['strings']
            ids.setdefault(k, []).append(number[files[f][i]['id']])
        drawn.setdefault(filled(e).replace('\\n', '\n').strip(), []).append(k)
        raw = sorted(e['stored'], key=len)[-1].replace('\\n', '\n').strip()
        if '%' in raw:
            pat = re.escape(raw).replace('%%', '%')
            pat = re.sub(r'%(?:\\[-+0-9l]*)?[dui]', r'\\d+', pat)
            pat = re.sub(r'%s', r'.+', pat)
            patterns.append((re.compile('^' + pat + '$', re.S), k))
    seen = {f'sweep_{p.parent.name}': {l.split('\t')[1] for l in p.read_text(encoding='utf8').splitlines()}
            for p in out.glob('*/shown.txt')}
    for p in (ROOT / 'work/qa/menus/draws').glob('*.tsv'):
        texts = {ast.literal_eval(l.split('\t')[6]).replace('\\n', '\n').strip() for l in p.read_text(encoding='utf8').splitlines()}
        hit = {k for t in texts for k in drawn.get(t, ())}
        hit |= {k for pat, k in patterns if any(pat.match(t) for t in texts)}
        seen[f'menu_{p.stem}'] = hit
    if (ROOT / 'work/qa/menus/daily_a.png').exists():     # Today's Finances renders via 0x19e3d4 texture, not DRAW
        seen.setdefault('menu_daily', set()).update(('1BPX', '1BPY', '1BPZ', '1BQ0', '1BQ1'))
    for scene, keys in seen.items():
        folder = ROOT / 'work/qa/cover' / scene
        folder.mkdir(parents=True, exist_ok=True)
        (folder / 'log.txt').write_text(''.join(f'TEXT {n}\n' for k in sorted(keys) for n in ids.get(k, ())), encoding='utf8')
    missing = [k for k in entries() if k not in set().union(*seen.values())]
    print(len(entries()) - len(missing), 'of', len(entries()), 'entries drawn')
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('names', nargs='*')
    ap.add_argument('--rom', type=Path, default=OUTPUT)
    ap.add_argument('--out', type=Path, default=ROOT / 'work/qa/sweeps')
    ap.add_argument('--limit', type=int)
    ap.add_argument('--cover', action='store_true')
    ap.add_argument('--resume', action='store_true', help='keep the shots already there and make the rest')
    ap.add_argument('--sheets', action='store_true', help='only make the sheets of finished sweeps again')
    args = ap.parse_args()
    if args.sheets:
        for name in args.names or [p.parent.name for p in args.out.glob('*/shown.txt')]:
            print(name, sheets(name, args.out / name), 'sheets')
        return 0
    if args.cover:
        return cover(args.out)
    names, t = args.names or list(PLAY), time.time()
    base = args.out / f'_{names[0]}'                      # processes run side by side: a boot folder for each
    needed = menus.providers([(LISTS | TABLES)[n][0] for n in names if n in LISTS | TABLES] +['off'] * ('intro' in names))

    def boot():
        if all(n.startswith('talk') for n in names):      # events only: no filled hub
            (base / 'states').mkdir(parents=True, exist_ok=True)
            return tour.Worker(args.rom, base / 'states'), {}
        g, states = menus.boot(args.rom, base)
        for name, route in menus.ROUTES.items():
            if name in needed:
                go(g, states, route, base, name)
        return g, states
    (g, states), bad = boot(), []
    for name in names:
        out = args.out / name
        out.mkdir(parents=True, exist_ok=True)
        for old in out.glob('*.*'):
            if not args.resume:
                old.unlink()
        shown = None
        for _ in range(4):
            g.out = str(out)
            for address in list(g.hooks):
                g.unhook(address - BASE)
            try:
                shown = PLAY[name](g, name, out, states, args.limit)
                break
            except OSError as e:                          # the emulator died: a new one goes on after the last shot
                print(name, repr(e), 'after', len(list(out.glob('p*.png'))), 'shots', flush=True)
                g.close()
                g, states = boot()
            except AssertionError as e:
                print(name, 'FAILED', e, flush=True)
                break
        if shown is None:
            bad.append(name)
            continue
        (out / 'shown.txt').write_text(''.join(f'{p}\t{k}\n' for p, k in shown), encoding='utf8')
        print(name, len({k for _, k in shown}), 'strings', sheets(name, out), 'sheets', round(time.time() - t), 's', flush=True)
    g.close()
    return bool(bad)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.exit(main())
