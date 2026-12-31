"""Scene tour of a build: play event scripts page by page, shoot every page, log every script string that ran.

  python -X utf8 tools/debug/tour.py [NAME..] [--rom ISO] [--out DIR] [--jobs 4]
  python -X utf8 tools/debug/tour.py --branches [NAME..]        replay scenes with unseen strings, every case of theirs
  python -X utf8 tools/debug/tour.py --missing [--out DIR]     English script lines no scene showed (id, text)
  python -X utf8 tools/debug/tour.py --sheets [--out DIR]       text-box sheets for the QA gate: DIR/<name>/sheet_<n>.png

NAME is a script (EV_A050_00_0_00); without one, every event script with English text. DIR/<name>/pNNN.png are the frames
and DIR/<name>/shown.txt has `page<TAB>id` for every English string on them (written last: a scene with one newer than the
ISO is skipped, so a stopped run goes on where it was).

Each worker keeps one emulator and loads one of its two savestates per scene. Both are taken at the moment the game asks
for a script file (the first one of a new game, or the hub's morning greeting), where the name is swapped.
"""
import argparse
import hashlib
import json
import queue
import struct
import sys
import threading
import traceback
from pathlib import Path

from PIL import Image, ImageDraw

import warp
from build import OUTPUT, ROOT
from psp_game import BASE, SPRINTF, psp

BOX = (30, 180, 450, 272)   # the message window with its speaker plate
TEXT = (40, 196, 410, 266)  # its text; the blinking cursor lies outside
ROWS = (46, 220, 410, 262)  # its rows: only text is white there, the window dims what is behind it (x 40 is a frame corner)
CHAR = 2                 # frames per typed character (measured)
IDLE = 20                   # presses without a new string before a scene counts as over (EV_A008 pans for 8)
FETCH = 0x1c1ba4            # script interpreter, opcode fetch: a0 = its object, a2 = the script in RAM
# title menu: Options, Message Speed: Instant (less than half the frames, the same boxes), back to New Game
INSTANT = 'down w20 down w20 down w20 circle w200 down w20 down w20 down w20 down w20 left w20 left w20 cross w200 up up up'
START = {'': 'circle w900 circle w600', 'EV_G': 'circle w90 up w30 circle w300 w600 circle w300 w900'}


class Reached(Exception):
    pass


class Worker(warp.Game):
    """An emulator past the title menu, with its own savestates: one loaded by another process draws no text."""
    def __init__(self, rom, out):
        super().__init__(str(rom), str(out))
        self.boot_to_menu()
        for step in INSTANT.split():
            self.run(int(step[1:])) if step[0] == 'w' else self.tap(step)
        self.states = {None: out / 'title.ppst'}
        self.save_state(str(self.states[None]))

    def load(self, state):
        for address in list(self.hooks):
            self.unhook(address - BASE)
        self.ws.call('game.state.load', path=str(state.resolve()), wait=True)
        self.base, self.f, self.keys = self.ws.call('cpu.status')['us'], 0, None

    def swap(self, name):
        """Stop where the game formats the path of its first script, or of its greeting for a greeting NAME, and make
        it load NAME instead."""
        of = 'EV_G' if name.startswith(('EV_G', 'EV_T000')) else ''
        if of not in self.states:
            self.load(self.states[None])
            self.hook(SPRINTF, lambda g: g.reached(of))
            try:
                for step in START[of].split():
                    if step[0] == 'w':
                        self.run(int(step[1:]))
                    else:
                        self.tap(step)
                raise RuntimeError(f'the game never asked for a script {of}')
            except Reached:
                pass
        self.load(self.states[of])
        self.write(warp.SCRATCH + 0x3f00, name.encode() + b'\0')
        self.set_reg('a2', warp.SCRATCH + 0x3f00)
        self._done = BASE + SPRINTF

    def reached(self, of):
        if self.cstr(self.reg('a1')) == 'SCRIPT>%s.bin' and self.cstr(self.reg('a2')).startswith(of):
            state = self.states[None].with_name(f'swap{of}.ppst')
            self.save_state(str(state))
            self.states[of] = state
            raise Reached


def rows(name):
    """The English strings of a script."""
    path = ROOT / f'script/DATA02.DAT/{name}.bin.json'
    return [r for r in json.loads(path.read_text(encoding='utf8'))['strings'] if r['en']]


def scripts():
    """Every event script with English text."""
    names = (p.name.removesuffix('.bin.json') for p in sorted((ROOT / 'script/DATA02.DAT').glob('EV_*.bin.json')))
    return [n for n in names if rows(n)]


def every_case(code):
    """The script with every `if` true and every case followed by the next one, so one run shows all the variants.
    Compiled: 0b X (jump unless true), 0a BODY, 0a X, X: 0a NEXT, BODY: ..., 0a END, NEXT: ..."""
    out = bytearray(code)

    def op(at):
        return (code[at], struct.unpack_from('<I', code, at + 1)[0]) if 32 <= at <= len(code) - 5 else (None, 0)

    for at in range(32, len(code) - 4, 5):
        x = op(at)[1]
        if op(at)[0] == 0x0b and op(at + 5) == (0x0a, x + 5) and op(at + 10) == (0x0a, x) and op(x)[0] == 0x0a:
            after = op(x)[1]
            struct.pack_into('<I', out, at + 1, at + 5)
            if op(after - 5)[0] == 0x0a and op(after - 5)[1] > after:
                struct.pack_into('<I', out, after - 4, after)
    return bytes(out)


class Scene:
    """Script NAME, started in the running emulator G."""
    def __init__(self, g, name, branches=False):
        self.branches = branches
        self.g,self.rows, self.at, self.new = g, rows(name), None, []
        self.header = warp.script_code(name)[1][8:16]     # code start and size: unchanged by the build
        g.swap(name)
        g.hook(FETCH, self.fetch)

    def fetch(self, g):
        """First instruction of the script: learn its address and hook the handler of op 06, which pushes a string."""
        script, this = g.reg('a2'), g.reg('a0')
        if g.mem(script + 8, 8) != self.header:
            return
        self.at = script
        self.code = g.mem(script, 32 + struct.unpack('<I', self.header[4:])[0])
        if self.branches:
            self.code = every_case(self.code)
            g.write(script, self.code)
        self.of = {}
        for r in self.rows:
            for p in r['ptr']:
                self.of[struct.unpack_from('<I', self.code, p)[0]] = r
        delta, index, function = struct.unpack('<2hI', g.mem(this + 0x1c + 6 * 8, 8))
        if index:                                         # a virtual method: look it up like the game does
            table = struct.unpack('<I', g.mem(this + delta + function, 4))[0]
            function = struct.unpack('<I', g.mem(table + index * 8 + 4, 4))[0]
        g.unhook(FETCH)
        g.hook(function - BASE, self.push)

    def push(self, g):
        if row := self.of.get(g.reg('a1')):
            self.new.append(row)
            self.since = g.frame()

    def look(self):
        with Image.open(self.g.shot('_probe.png')) as im:
            im = im.convert('RGB')
        grey = im.convert('L')                                 # the open window's top border: one dark row, one white
        self.boxed = [grey.crop((240, y, 430, y + 1)).getextrema() for y in (216, 217)] == [(64, 64), (255, 255)]
        dark, light = grey.crop(ROWS).getextrema()
        self.ink = light >= 240 and dark < 200                 # a white fade is not text
        return im.crop(TEXT).tobytes()

    def settle(self):
        """Let the new string type out. No press to complete it: one that comes late skips the page."""
        size = max(len(r['en']) for r in self.new) * CHAR
        last, still = None, 0
        while self.g.f - self.since < size + 900:                 # a scene can fade in for 400 frames first
            self.g.run(12)
            now, spent = self.look(), self.g.f - self.since
            still = still + 1 if now == last else 0
            # the box can stand empty while a character moves in; narration has no box, but neither has a scene fading in
            if still >= 2 and self.ink and (self.boxed or spent > 400):
                return
            last = now

    def play(self, folder):
        """Shoot every page; returns [(page, string id)]."""
        g, shown, page, idle, last = self.g, [], 0, 0, None
        for _ in range(60):                               # no input until the script has drawn over the loading screen
            g.run(60)
            if self.at and (self.new or warp.lum(g, 60) < 250 or warp.lum(g, 150) < 250):
                break
        else:
            raise RuntimeError('the script never drew a screen' if self.at else 'the script never ran')
        while idle < IDLE:
            for _ in range(10):
                if self.new:
                    break
                g.run(12)
            if self.new:
                self.settle()
            shot = folder / f'p{page:03}.png'
            digest = hashlib.sha1(Path(g.shot(shot.name)).read_bytes()).digest()
            if self.new:
                shown += [(shot.stem, r['id']) for r in self.new]
                self.new, idle = [], 0
            else:
                idle += 1
                if g.mem(self.at, 16)[8:] != self.header or g.mem(self.at + 32, 32) != self.code[32:64]:
                    shot.unlink()                         # the script has left memory
                    break
                if digest == last or psp.blank(str(shot)):
                    shot.unlink()
            if shot.exists():
                page += 1
            last = digest
            g.run(6, ['circle'])
        return shown


def unseen(out, name):
    log = out / name / 'shown.txt'
    shown = {l.split('\t')[-1] for l in log.read_text(encoding='utf8').splitlines()} if log.exists() else set()
    return [r for r in rows(name) if r['id'] not in shown]


def missing(out):
    n = 0
    for name in scripts():
        for r in unseen(out, name):
            n += 1
            print(r['id'], json.dumps(r['en'], ensure_ascii=False), sep='\t')
    print(n, 'English script strings not shown', file=sys.stderr)
    return 1 if n else 0


def black(path):
    """A page of text on a black screen: it has no message window, its text runs over the whole frame."""
    with Image.open(path) as im:
        return sum(im.convert('L').histogram()[:8]) > 0.6 * im.width * im.height


def sheets(out, rom, per=16):
    """DIR/<name>/sheet_<n>.png: text boxes at double size, 2 x 8 to a sheet; a page without new text is a whole frame.
    Also what qa_gate.py scopes a re-tour by: build/strings.tsv (every string's number), build/text.tsv (its English)
    and DIR/../cover/<name>/log.txt (the numbers a scene showed)."""
    number, text, english = {}, ['id\ten'], set()           # tools/jpcheck.py answers for the strings without English
    for path in sorted((ROOT / 'script').rglob('*.json')):
        for r in json.loads(path.read_text(encoding='utf8'))['strings']:
            number[r['id']] = len(number)
            text.append(f"{r['id']}\t{json.dumps(r['en'], ensure_ascii=False)}")
            if r['en']:
                english.add(r['id'])
    (ROOT / 'build/strings.tsv').write_text(''.join(f'{i}\t{n:x}\n' for i, n in number.items() if i in english), encoding='utf8')
    (ROOT / 'build/text.tsv').write_text('\n'.join(text) + '\n', encoding='utf8')
    w, h = (BOX[2] - BOX[0]) * 2, (BOX[3] - BOX[1]) * 2
    count = 0
    for name in scripts():
        log = out / name / 'shown.txt'
        if not log.exists() or log.stat().st_mtime < rom.stat().st_mtime:
            continue                                      # qa_gate.py takes a rewritten sheet for one of the newest build
        shown = [l.split('\t') for l in log.read_text(encoding='utf8').splitlines()]
        cover = out.parent / 'cover' / name
        cover.mkdir(parents=True, exist_ok=True)
        (cover / 'log.txt').write_text(''.join(f'TEXT {number[i]:x}\n' for _, i in shown), encoding='utf8')
        pages = sorted((out / name).glob('p*.png'))
        boxed = {p for p, _ in shown if not black(out / name / f'{p}.png')}
        for old in (out / name).glob('sheet_*.png'):
            old.unlink()
        for i in range(0, len(pages), per):
            part = pages[i:i + per]
            pairs = [part[k:k + 2] for k in range(0, len(part), 2)]
            heights = [14 + (h if all(p.stem in boxed for p in pair) else 272) for pair in pairs]
            sheet, y = Image.new('RGB', (2 * w + 6, sum(heights)), (0, 0, 60)), 0
            for pair, height in zip(pairs, heights):
                for x, p in zip((0, w + 6), pair):
                    with Image.open(p) as im:
                        im = im.convert('RGB')
                        sheet.paste(im.crop(BOX).resize((w, h), Image.NEAREST) if p.stem in boxed else im, (x, y + 14))
                    ImageDraw.Draw(sheet).text((x + 2, y + 1), f'{name}/{p.stem}', fill=(255, 255, 0))
                y += height
            sheet.save(out / name / f'sheet_{i // per:02}.png')
            count += 1
    print(count, 'sheets')
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('names', nargs='*')
    ap.add_argument('--rom', type=Path, default=OUTPUT)
    ap.add_argument('--out', type=Path, default=ROOT / 'work/qa/tour')
    ap.add_argument('--jobs', type=int, default=4)
    ap.add_argument('--branches', action='store_true')
    ap.add_argument('--missing', action='store_true')
    ap.add_argument('--sheets', action='store_true')
    args = ap.parse_args()
    if args.missing:
        return missing(args.out)
    if args.sheets:
        return sheets(args.out, args.rom)
    args.out.mkdir(parents=True, exist_ok=True)
    todo, bad = queue.Queue(), []
    for name in args.names or scripts():
        log = args.out / name / 'shown.txt'
        old = not log.exists() or log.stat().st_mtime < args.rom.stat().st_mtime
        if (unseen(args.out, name) if args.branches else old):
            todo.put((name, 1))
    print(todo.qsize(), 'scenes to play', flush=True)
    if todo.empty():
        return 0

    def work(n):
        g = None
        while True:
            try:
                name, tries = todo.get_nowait()
            except queue.Empty:
                break
            try:
                folder = args.out / name
                folder.mkdir(exist_ok=True)
                for old in folder.glob('*.*'):
                    if old.is_file():
                        old.unlink()
                g = g or Worker(args.rom, args.out / f'_worker{n}')
                g.out = str(folder)
                played = Scene(g, name, args.branches)
                shown = played.play(folder)
                (folder / '_probe.png').unlink(missing_ok=True)
                (folder / 'shown.txt').write_text(''.join(f'{p}\t{i}\n' for p, i in shown), encoding='utf8')
                print(name, len(list(folder.glob('p*.png'))), 'pages', len({i for _, i in shown}), 'of',
                      len(played.rows), 'strings', flush=True)
            except Exception as e:                        # a dead or confused emulator: replace it, retry once
                if g:
                    g.close()
                    g = None
                if tries:
                    todo.put((name, tries - 1))
                else:
                    bad.append(name)
                    print('FAIL', name, repr(e)[:200], traceback.format_exc()[-300:], flush=True)
        if g:
            g.close()

    pool = [threading.Thread(target=work, args=(n,)) for n in range(args.jobs)]
    for t in pool:
        t.start()
    for t in pool:
        t.join()
    print(len(bad), 'failed', *bad)
    return 1 if bad else 0


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.exit(main())
