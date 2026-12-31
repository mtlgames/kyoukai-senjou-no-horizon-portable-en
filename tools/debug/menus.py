"""Menu tour of a build: walk every menu with full lists (stress.py), shoot it, log every string it draws.

    python -X utf8 tools/debug/menus.py [NAME..] [--rom ISO] [--out DIR] [--sheets SHEETS]

ROUTES: name -> 'START steps'. START is an earlier route's =state, `title` (title menu), `hub` (new game) or `full` (hub
after stress.fill). Steps: key; wN wait; aN N times circle, right (plays a battle), a shot whenever the text is new; t close
a first-visit tutorial; uSITE circle, right until that call site draws; vN[:SKIP] N gallery detail pages, a
shot for each new kind, use or value cell (SKIP list pages between two); +NAME shot; =NAME savestate; !NAME[:ARGUMENT] a change from CHANGES.
DIR/<name>_<shot>.png; DIR/draws/<name>.tsv: shot, call site, x, y, size, squeezed (0 = the patch does not know the call),
string; SHEETS/menu_<name>/sheet_<n>.png for the QA gate. The original for comparison:
    menus.py --rom "rom/Kyoukai Senjou no Horizon Portable.iso" --out work/qa/menus_jp --sheets work/qa/tour_jp
"""
import argparse
import re
import struct
import sys
import time
from pathlib import Path

from PIL import Image, ImageDraw

import warp  # first: puts tools/ on the path
import enginepatch
import stress
import tltext
import tour
from build import OUTPUT, ROOT
from psp_game import BASE

ROUTES = {
    # the hub and its system menu
    'hub': 'full +a down +b down +c down +d right +e up +f up +g up +h',
    'help': 'full down circle w150 +a cross w100 down circle w150 +b cross w100 down circle w150 +c',
    'system': 'full square w90 +a circle w120 +b triangle w60 +c triangle w60 +d triangle w60 +e cross w90 '
              'down circle w90 +f down down circle w60 +g cross w60 cross w60 down circle w90 +h',
    'crew': 'full square w90 down circle w200 +a rtrigger w60 +b rtrigger w60 +c ltrigger w30 ltrigger w60 '
            'down down down circle w60 +d',
    'rank': 'full !rank square w90 right circle w300 +a circle w200 +b circle w200 +c up circle w300 +d circle w300 +e',
    # off campus: party, missions
    'off': 'full circle w200 t w60 +a =off',
    'party': 'off circle w120 +a circle w90 +b circle w90 +c cross w60 cross w60 cross w60 +d',
    'party2': 'off circle w150 circle w90 circle w150 +a circle w60 +b circle w90 +c circle w90 +d',
    'order': 'off circle w150 circle w90 down circle w100 +a circle w60 +b',
    'missions': 'off circle w150 down circle w200 t w60 +a circle w150 +b circle w150 +c down down w30 +d square w120 +e '
                'circle w120 +f',
    # belongings
    'inv': 'full down circle w200 t w60 +a circle w120 =inv +b square w40 +c square w40 +d square w40 +e',
    'inv2': 'inv right w40 +a right w40 +b right w40 +c circle w60 +d square w60 +e cross w60 rtrigger w40 +f '
            'rtrigger w40 +g rtrigger w40 +h rtrigger w40 +i',
    'inv3': 'inv triangle w40 +a circle w60 +b square w60 +c right w40 +d down w40 +e right w40 +f',
    'inv4': 'inv triangle w40 rtrigger w40 +a rtrigger w40 +b down w30 +c circle w60 +d',
    'inv5': 'inv circle w60 circle w90 +a cross w60 down circle w60 +b circle w90 +c circle w60 +d',
    # shop
    'shop': 'full down down circle w300 t w60 =shop +a circle w120 +b circle w120 +c circle w90 +d',
    'shop2': 'shop circle w120 circle w120 rtrigger w60 +a rtrigger w60 +b circle w90 +c circle w90 +d circle w120 +e',
    'shop3': 'shop circle w120 down down down circle w120 +a rtrigger w60 +b circle w60 +c circle w60 +d circle w90 +e '
             'circle w90 +f',
    'shop4': 'shop circle w120 down circle w120 +a circle w90 +b cross w60 cross w60 down circle w120 +c circle w60 +d square w60 +e',
    # cafeteria
    'caf': 'full right circle w200 t w60 circle w200 =caf +a circle w120 +b circle w120 +c',
    'caf2': 'caf down circle w120 +a circle w60 +b up w20 +c circle w60 +d circle w90 +e circle w120 +f circle w120 +g',
    'caf3': 'caf down down circle w120 +a circle w120 +b',
    'caf4': 'caf down circle w120 circle w60 right w10 right w10 up w30 +a circle w60 +b circle w90 +c circle w90 +d '
            'circle w120 +e',
    # student council
    'cou': 'full right down circle w200 t w60 circle w200 =cou +a circle w120 +b circle w120 +c',
    'cou2': 'cou down circle w120 +a circle w60 +b circle w120 +c',
    'cou3': 'cou down down circle w120 +a circle w90 +b circle w60 +c circle w60 +d',
    'cou4': 'cou down down down circle w120 +a circle w90 +b circle w120 +c',
    # alchemy room
    'alc': 'full !alchemists down down down circle w200 t w60 circle w200 =alc +a circle w200 +b circle w120 +c '
           'circle w120 +d circle w120 +e circle w120 +f',
    'alc2': 'alc circle w200 square w60 +a cross w60 cross w100 down down circle w200 +b circle w100 +c circle w100 +d '
            'circle w120 +e',
    'alc3': 'alc down circle w200 +a circle w120 +b square w90 +c cross w60 down down down +d square w60 +e circle w90 +f '
            'circle w90 +g',
    'alc4': 'alc down down down circle w200 +a circle w100 +b circle w100 +c',
    # evening: classroom
    'night': 'full !rank !jobs right down down down w30 circle w200 t w60 +a circle w200 +b circle w300 =eve +c down down +d',
    'cls': 'eve right down down circle w200 t w60 circle w200 =cls +a circle w150 +b circle w120 +c square w60 +d cross w60 '
           'right w30 down w30 right w30 +e circle w90 +f circle w90 +g circle w90 +h circle w90 +i circle w90 +j =carry',
    'finish': 'carry up w30 +a circle w90 +b up w20 circle w150 +c circle w150 +d circle w150 +e',
    'carry': 'carry down circle w90 +a circle w90 +b down w20 circle w60 +c cross w90 +d circle w90 +e circle w90 +f '
             'circle w120 +g circle w120 +h',
    'cls2': 'cls down circle w120 +a circle w120 +b circle w120 +c',
    'mob': 'eve !mob:0 right down down circle w200 t w60 circle w200 cross w150 cross w200 circle w150 +a circle w150 +b '
           'circle w150 +c right w20 circle w20 circle w60 +d start w200 +e circle w200 +f',
    'mob2': 'eve !mob:1 right down down circle w200 t w60 circle w200 cross w150 cross w200 circle w150 +a',
    # title menu: options, gallery
    'title': 'title +a down w20 +b down w20 +c down w20 +d down w20 +e',
    'options': 'title down w20 down w20 down w20 circle w200 +a down w20 +b down w20 +c down w20 +d',
    'gal': 'title down w20 down w20 down w20 down w20 circle w200 +a circle w200 +b circle w200 +c left circle w300 +d '
           'circle w200 =gal +e circle w120 +f down w20 +g',
    'gal2': 'gal cross w90 down w20 circle w150 +a down w20 +b circle w90 +c cross w90 cross w90 down w20 circle w150 =coll '
            '+d circle w120 +e circle w90 +f',
    'gal3': 'gal cross w90 down w20 circle w150 rtrigger w60 +a rtrigger w60 +b',
    'coll': 'coll down w20 circle w120 +a circle w90 +b',
    'coll1': 'coll down w20 down w20 circle w120 +a circle w90 +b cross w90 down w20 +c rtrigger w60 +d',
    'coll2': 'coll down w20 down w20 down w20 circle w120 +a circle w90 +b v345',
    'kinds': 'coll circle w120 circle w90 v61:6',
    'kinds2': 'coll down w20 circle w120 circle w90 v20:6',
    'coll4': 'coll down w20 down w20 down w20 down w20 circle w120 +a circle w90 +b cross w90 down w20 +c rtrigger w60 +d',
    'coll3':'coll down w20 down w20 down w20 down w20 down w20 circle w120 +a circle w60 +b cross w60 rtrigger w60 +c '
             'rtrigger w60 +d',
    # fights
    'tutorial': 'title down w20 down w20 circle w200 circle w60 circle w60 circle w140 +a000a circle w60 +a000b circle w180 +a000c a260',
    'fight': 'title down w20 down w20 ' + 'circle w200 ' * 8 + '=bat +a circle w120 +b square w60 +c cross w60 triangle w60 '
             '+d ltrigger w60 +d2 cross w60 circle w200 +e',
    'fight2': 'bat right w20 right w20 +a circle w90 +b w90 +c w90 +d w120 +e a40',
    'mission': 'off !strong circle w150 down circle w200 t w60 circle w150 circle w120 circle w150 +a circle w150 +b circle w150 +c '
               'circle w150 +d a120',
    # its System menu, on a mission with rooms; retiring, then the evening and the next morning's list
    'field': 'off !offer:MH0001A circle w150 down circle w200 t w60 circle w150 circle w120 circle w150 +a circle w90 circle w90 '
             'circle w210 +b square w120 +c =fld down w20 +d down w20 +e down w20 +f down w20 +g',
    'field2': 'fld down circle w90 +a circle w60 +b circle w60 +c',
    'field3': 'fld down down down circle w90 +a',
    'field4': 'fld right down w20 +a down w20 +b down w20 +c circle w90 +d',
    'field5': 'fld right down down down down w20 +a circle w90 +b',
    'retire': 'fld right down down down circle w90 up w20 +a circle w200 circle w120 +b circle w120 +c circle w120 +d circle w120 '
              '+e circle w120 +f =late',
    'gameover': 'fld !gameover right down down down circle w90 up w20 circle w200 circle w120 circle w120 circle w120 circle w120 '
                'circle w180 +a w180 +b',
    'daily': 'fld !daily right down down down circle w90 up w20 circle w200 circle w120 circle w120 circle w180 +a w90 +b',
    'again': 'late right down down down ' + 'circle w150 ' * 9 + '+a down w20 circle w200 +b',
    # a story mission played to its end
    'result': 'off circle w150 down circle w200 t w60 circle w150 circle w120 ' + 'circle w60 ' * 66 + 'a36',
    # what a new game cannot do yet: leave port, eat to level up; the skill slots' own menu
    'port': 'cou !sail down down down circle w150 +a down w20 +b',
    'meal': 'caf !hungry circle w150 +a down w20 +b up w20 circle w120 +c down w20 +d circle w120 +e',
    'slots': 'inv circle w150 circle w150 circle w150 circle w150 triangle w60 +a down w20 +b',
}


def offer(g, ident):
    """Mission IDENT takes the place of a new game's only one, After School. Before Mission Select is entered."""
    ram = g.mem(0x08800000, 0x1800000)
    for m in re.finditer(b'MM0002A\0', ram):
        g.write(0x08800000 + m.start(), ident.encode())


def mob(g, girl):
    """The classroom entered next leads to the naming of a mob character, as it does when the story gets that far."""
    g.hook(0x4c57c, lambda g: g.set_reg('v0', 2))       # how far the story was on the way in
    g.hook(0x4c690, lambda g: g.set_reg('v0', 3))       # and is on the way out
    g.hook(0xe08a0, lambda g: g.set_reg('a1', int(girl)))


def sail(g):
    """The council room lets the Musashi leave port."""
    g.hook(0xb4f38, lambda g: g.set_reg('v0', 2))
    g.hook(0xb4f48, lambda g: g.set_reg('v0', 1))


def gameover(g):
    """Force the main state switch (0x4ad30) into state 0 (0x4c9b4) and both survival checks to 0 -> MENU>gameover.psb."""
    done = []
    def enter(g):
        if not done:
            done.append(1)
            g.set_reg('a2', 0)
    g.hook(0x4ad30, enter)
    g.hook(0x4cad4, lambda g: g.set_reg('v0', 0))
    g.hook(0x4cbc4, lambda g: g.set_reg('v0', 0))


def daily(g):
    """Force state 5 (0x4dee0 -> 0x46594) to show the daily income / Musashi status summary (frame_income_01)."""
    done = []
    def enter(g):
        if not done:
            done.append(1)
            g.set_reg('a2', 5)
    g.hook(0x4ad30, enter)


CHANGES = {
    'offer': offer,
    'mob': mob,
    'sail': sail,
    'gameover': gameover,
    'daily': daily,
    'hungry': lambda g: g.hook(0xc2e04, lambda g: g.set_reg('s6', 1)),    # everyone has the EXP for the next level
    'strong': stress.strong,
    'alchemists': lambda g: stress.crew(g, jobs=[8]),
    'jobs': lambda g: stress.crew(g, jobs=list(range(20))),
    'rank': lambda g: g.write(stress.state(g) + 0x10, b'\3\0\0\0'),    # Musashi Rank Top
}


BATTLE = 0x1db8b0           # draws the message under a battle


def known(site, x, cell):
    keys = enginepatch.SITES
    return (site, None) in keys or (site, x) in keys or (site, enginepatch.CELL + cell) in keys


def draws(g):
    """Every menu string of the next frames: {(call site, x, y, size, known to the patch, string)}."""
    seen = {}

    def log(g):
        site, cell = g.reg('ra') - BASE - 8, -1
        if site == enginepatch.WIDGET:
            sp = g.reg('sp')
            site = struct.unpack('<I', g.mem(sp + 0x68, 4))[0] - BASE - 8
            cell = struct.unpack('<i', g.mem(sp + 0x38, 4))[0]
        x, y = struct.unpack('<2f', g.mem(g.reg('a2'), 8))
        size = struct.unpack('<f', g.mem(g.reg('t1'), 4))[0]
        seen[site, int(x), int(y), round(size), int(known(site, int(x), cell)), g.cstr(g.reg('a1'), 500)] = None

    g.hook(enginepatch.DRAW, log)
    g.run(3)
    g.unhook(enginepatch.DRAW)
    return list(seen)


def play(g, name, steps, out, states):
    """Run STEPS; returns [(shot, draw)]."""
    found, g.out = [], str(out)
    for step in steps.split():
        if step[0] == '+':
            g.shot(f'{name}_{step[1:]}.png')
            found += [(f'{name}_{step[1:]}', d) for d in draws(g)]
        elif step[0] == '=':
            states[step[1:]] = out / 'states' / f'{step[1:]}.ppst'
            g.save_state(str(states[step[1:]]))
        elif step[0] == '!':
            change, *of = step[1:].split(':')
            CHANGES[change](g, *of)
        elif step[0] in 'am' and step[1:].isdigit():
            seen = set()
            for _ in range(int(step[1:])):
                g.tap('circle', 50)
                new = draws(g)
                text = tuple(sorted((d[0], d[5]) for d in new if d[5].strip()))
                if step[0] == 'm' and any(d[0] == BATTLE for d in new):
                    continue
                if text and text not in seen:
                    seen.add(text)
                    g.shot(f'{name}_a{len(seen):03}.png')
                    found += [(f'{name}_a{len(seen):03}', d) for d in new]
                g.tap('right', 10)
        elif step[0] == 'v' and step[1].isdigit():        # detail pages: a shot for every value cell not seen before
            left = {e['en'] for e in tltext.load()[0].values() if {'weapon-type', 'skill-use', 'skill-value'} & set(e['boxes'])}
            times, _, skip = step[1:].partition(':')
            for page in range(int(times)):
                new = draws(g)
                if fresh := left & {d[5] for d in new}:
                    left -= fresh
                    g.shot(f'{name}_v{page:04}.png')
                    found += [(f'{name}_v{page:04}', d) for d in new]
                if skip:                                  # back to the list, SKIP pages on, open again
                    g.tap('cross', 40)
                    for _ in range(int(skip)):
                        g.tap('rtrigger', 12)
                    g.tap('circle', 40)
                else:
                    g.tap('rtrigger', 12)
        elif step[0] == 'u' and step != 'up':
            for _ in range(90):
                if any(d[0] == int(step[1:], 16) for d in draws(g)):
                    break
                g.tap('circle', 50)
                g.tap('right', 10)
            else:
                raise RuntimeError(f'{step}: that call never drew')
        elif step == 't':
            warp.dismiss(g)
        elif step[0] == 'w' and step[1:].isdigit():
            g.run(int(step[1:]))
        else:
            g.tap(step)
    return found


def sheets(out, name, folder, per=3):
    """A route's shots at double size, PER to a sheet: FOLDER/sheet_<n>.png."""
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob('*.png'):
        old.unlink()
    shots = sorted(out.glob(f'{name}_*.png'))
    for i in range(0, len(shots), per):
        part = shots[i:i + per]
        sheet = Image.new('RGB', (960, len(part) * 560), (0, 0, 60))
        for k, shot in enumerate(part):
            with Image.open(shot) as im:
                sheet.paste(im.convert('RGB').resize((960, 544), Image.NEAREST), (0, k * 560 + 16))
            ImageDraw.Draw(sheet).text((2, k * 560 + 2), shot.stem, fill=(255, 255, 0))
        sheet.save(folder / f'sheet_{i // per:02}.png')


def providers(routes):
    """The routes that save the states ROUTES start from, all the way back."""
    found, todo = set(), {r.split()[0] for r in routes}
    while todo:
        state = todo.pop()
        for name, route in ROUTES.items():
            if f'={state}' in route.split() and name not in found:
                found.add(name)
                todo.add(route.split()[0])
    return found | ({'rank'} if 'gal' in found else set())   # the gallery loads the save that `rank` makes


def boot(rom, out):
    """A running game and its first states: title, hub (new game), full (hub with full lists)."""
    (out / 'states').mkdir(parents=True, exist_ok=True)
    g = tour.Worker(rom, out / 'states')
    states = {'title': g.states[None]}
    play(g, 'hub', 'circle w90 up w30 circle w300 w600 circle w300 w900 =hub', out, states)
    stress.fill(g)
    states['full'] = out / 'states/full.ppst'
    g.save_state(str(states['full']))
    return g, states


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('names', nargs='*')
    ap.add_argument('--rom', type=Path, default=OUTPUT)
    ap.add_argument('--out', type=Path, default=ROOT / 'work/qa/menus')
    ap.add_argument('--sheets', type=Path, default=ROOT / 'work/qa/tour')
    args = ap.parse_args()
    (args.out / 'draws').mkdir(parents=True, exist_ok=True)
    (g, states), bad, t = boot(args.rom, args.out), [], time.time()
    wanted = set(args.names) | providers(ROUTES[n] for n in args.names)
    for name, route in ROUTES.items():
        start, _, steps = route.partition(' ')
        if args.names and name not in wanted:
            continue
        for old in args.out.glob(f'{name}_*.png'):
            old.unlink()
        try:
            g.load(states[start])
            g.run(10)
            rows = play(g, name, steps, args.out, states)
        except Exception as e:                            # a dead emulator: replace it, go on with the next route
            bad.append(name)
            print('FAIL', name, repr(e)[:200], flush=True)
            g.close()
            g = tour.Worker(args.rom, args.out / 'states')
            continue
        (args.out / f'draws/{name}.tsv').write_text(''.join(
            '\t'.join((shot, f'{d[0]:x}', *map(str, d[1:5]), repr(d[5]))) + '\n' for shot, d in rows), encoding='utf8')
        sheets(args.out, name, args.sheets / f'menu_{name}')
        print(name, round(time.time() - t), 's', flush=True)
    g.close()
    print(len(bad), 'failed', *bad)
    return 1 if bad else 0


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.exit(main())
