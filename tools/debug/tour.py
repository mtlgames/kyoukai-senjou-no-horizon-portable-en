"""Scene tour of a build: play event scripts page by page and shoot every page.

  python -X utf8 tools/debug/tour.py [NAME..] [--rom ISO] [--out DIR] [--pages 40] [--jobs 4]

NAME is a script (EV_A050_00_0_00); without one, every event script with English text. Frames: DIR/<name>/pNN.png, sheets of
the text boxes: DIR/sheets/<name>.png. Scripts whose sheet is newer than the ISO are skipped, so a stopped run goes on
where it was. Every scene starts from one title-menu savestate, made on the same ISO.
"""
import argparse
import concurrent.futures
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import warp
from build import OUTPUT, ROOT
from psp_game import psp
from skill import SKILL

BOX = '0,176,480,96'     # the message window with its speaker plate
TYPING = 130             # frames until three full lines have typed


def menu_state(rom, out):
    state = out / 'title.ppst'
    if not state.exists() or state.stat().st_mtime < rom.stat().st_mtime:
        g = warp.Game(str(rom), str(out / '_title'))
        try:
            g.boot_to_menu()
            g.save_state(str(state))
        finally:
            g.close()
    return state


def route(name):
    """The scenes.tsv route, or the plain swap for a script without a row (greetings swap the hub's own)."""
    known = {r[0]: r[1] for r in warp.rows()}
    if name in known:
        return known[name]
    return f'greet:{name} circle w90 up w30 circle w300 e' if name.startswith('EV_G') else f'script:{name} e'


def lines(name):
    """Pages the script can show: its English lines (speaker names count too, which only adds slack)."""
    path = ROOT / f'script/DATA02.DAT/{name}.bin.json'
    return sum(bool(r['en']) for r in json.loads(path.read_text(encoding='utf8'))['strings'])


def scripts():
    """Every event script with English text."""
    names = (p.name.removesuffix('.bin.json') for p in sorted((ROOT / 'script/DATA02.DAT').glob('EV_*.bin.json')))
    return [n for n in names if lines(n)]


def typed(g):
    """Wait until the text area holds still for 24 frames (the blinking cursor lies outside it), at most TYPING."""
    last, still = None, 0
    for _ in range(TYPING // 12 + 1):
        g.run(12)
        _w, _h, bpp, px = psp.sheetmod.read_png(g.shot('_probe.png'))
        now = [bytes(row[40 * bpp:410 * bpp]) for row in px[196:266]]
        still = still + 1 if now == last else 0
        if still == 2:
            return
        last = now


def scene(name, rom, out, state, pages):
    folder, sheet = out / name, out / 'sheets' / f'{name}.png'
    if sheet.exists() and sheet.stat().st_mtime > rom.stat().st_mtime:
        return name, 'kept'
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob('p*.png'):
        old.unlink()
    g, _ = warp.play(route(name), str(folder), str(rom), state=str(state))
    try:
        g.unhook(warp.SPRINTF)          # every stop on it costs a round trip: half the run time
        head, at = warp.script_code(name)[0][:64], warp.find_script(g, name)
        last, same = None, 0
        for n in range(min(pages, lines(name) + 6)):
            shot = folder / f'p{n:02}.png'
            g.shot(shot.name)
            digest = hashlib.sha1(shot.read_bytes()).digest()
            same = same + 1 if digest == last else 0
            if digest == last:
                shot.unlink()
            last = digest
            if same > 4 or at and g.mem(at, 64) != head:   # stuck, or the script has left memory
                break
            g.run(6, ['circle'])
            typed(g)
    finally:
        g.close()
    shots = sorted(folder.glob('p*.png'))
    sheet.parent.mkdir(exist_ok=True)
    subprocess.run([sys.executable, '-X', 'utf8', os.path.join(SKILL, 'scripts', 'sheet.py'),
                    str(folder / 'p*.png'), '--crop', BOX, '--zoom', '2', '--cols', '2', '--out', str(sheet)],
                   check=True, capture_output=True)
    return name, f'{len(shots)} pages'


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('names', nargs='*')
    ap.add_argument('--rom', type=Path, default=OUTPUT)
    ap.add_argument('--out', type=Path, default=ROOT / 'work/qa/tour')
    ap.add_argument('--pages', type=int, default=200)
    ap.add_argument('--jobs', type=int, default=4)
    args = ap.parse_args()
    names = args.names or scripts()
    args.out.mkdir(parents=True, exist_ok=True)
    state, bad = menu_state(args.rom, args.out), 0
    with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
        jobs = {pool.submit(scene, n, args.rom, args.out, state, args.pages): n for n in names}
        for job in concurrent.futures.as_completed(jobs):
            try:
                print(*job.result(), flush=True)
            except (Exception, SystemExit) as e:
                bad += 1
                print('FAIL', jobs[job], repr(e)[:200], flush=True)
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
