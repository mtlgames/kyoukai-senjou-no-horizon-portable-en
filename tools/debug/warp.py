"""Debug tool: reach any scene, menu or string from a cold boot.

    python -X utf8 tools/debug/warp.py one SCENE [--rom ISO]          one row of scenes.tsv, or any script name (EV_..., SPT_...)
    python -X utf8 tools/debug/warp.py regen [--rom ISO] [--jobs 3]   every row; exit 1 lists the misses
    python -X utf8 tools/debug/warp.py view FILE:OFF [FILE:OFF..]     string viewer: show those script strings in the dialogue box
    python -X utf8 tools/debug/warp.py list-scripts                   regenerate the script rows of scenes.tsv

Output: work/states/<scene>.ppst + <scene>.png (proof shot). A row is "scene<TAB>route<TAB>proof".
route: space-separated steps. HUB = new game, skip the tutorial, land on the main command menu; key or key*N (hold N frames);
wN wait; t = tap circle until a first-visit tutorial box is gone; script:NAME = run that event script instead of the first one; e = wait until that script has drawn its scene.
proof: a substring of a logged load ("SCRIPT>EV_T000_00"), or script (the script's code is in RAM).
"""
import argparse, concurrent.futures, glob, hashlib, os, re, shutil, struct, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(HERE)
import save  # noqa: E402
from psp_game import ROOT, SPRINTF, Game, psp  # noqa: E402

ISO = os.path.join(ROOT, 'rom', 'Kyoukai Senjou no Horizon Portable.iso')
TSV = os.path.join(HERE, 'scenes.tsv')
OUT = os.path.join(ROOT, 'work', 'states')
SCRIPTS = os.path.join(ROOT, 'work', 'unpacked', 'DATA02')
SCRATCH = 0x10000            # PSP scratchpad: viewer strings and the swapped script name
HUB = 'circle w90 up w30 circle w300 w600 circle w300 w900'
SAVE = 'square w90 right circle w300 circle w200 up circle w300 circle w300'        # from HUB: slot 1, confirm
LOAD = 'down circle w300 circle w300 circle w300 up circle w300 circle w600'       # from the title menu
SLOT = 'ULJS00543KYP0000'


def rows():
    with open(TSV, encoding='utf-8') as f:
        return [l.rstrip('\n').split('\t') for l in f if l.strip() and not l.startswith('#')]


def script_code(name):
    """(bytes of the header+code, size) of a script: what to look for in RAM."""
    with open(os.path.join(SCRIPTS, name + '.bin'), 'rb') as f:
        d = f.read()
    start, size = struct.unpack('<8x2I', d[:16])
    return d[:start + min(size, 200)], d


def find_script(g, name):
    head, _ = script_code(name)
    ram = b''.join(g.mem(a, 0x100000) for a in range(0x08800000, 0x0A000000, 0x100000))
    pos = ram.find(head)
    return 0x08800000 + pos if pos >= 0 else None


def play(route, out, rom=ISO, on_load=None, **kw):
    """Run ROUTE; returns (game, log of loads). ON_LOAD(game, name) runs once the swapped script starts executing."""
    g = Game(rom, out, **kw)
    log, swap = [], {'name': None, 'of': '', 'done': False, 'loaded': False}

    def sprintf(g):
        fmt = g.cstr(g.reg('a1'))
        if '>' not in fmt: return
        arg = g.cstr(g.reg('a2')) if '%' in fmt else ''
        if fmt == 'SCRIPT>%s.bin' and swap['name'] and not swap['done'] and arg.startswith(swap['of']):
            swap['done'] = True
            arg = swap['name']
            g.write(SCRATCH + 0x3f00, arg.encode() + b'\0')
            g.set_reg('a2', SCRATCH + 0x3f00)
        elif swap['done'] and not swap['loaded']:
            swap['loaded'] = True
            if on_load: on_load(g, swap['name'])
        log.append(fmt.replace('%s', arg))

    g.hook(SPRINTF, sprintf)
    if 'state' not in kw:        # a state must be one taken on the title menu
        g.boot_to_menu()
    steps = route.split()
    while steps:
        c = steps.pop(0)
        if c == 'HUB': steps = HUB.split() + steps
        elif c.startswith('script:'):
            swap['name'] = c[7:]
            steps = 'circle w900 circle w90'.split() + steps
        elif c.startswith('greet:'):     # a morning greeting: swap the one the hub asks for
            swap['name'], swap['of'] = c[6:], 'EV_G'
        elif c == 'e': await_scene(g, swap)
        elif c == 't': dismiss(g)
        elif c[0] == 'w': g.run(int(c[1:]))
        else:
            k, _, h = c.partition('*')
            g.run(int(h or 6), [k]); g.run(30)
    return g, log


def lum(g, y=60):
    """Mean brightness of one row of the current frame."""
    w, h, bpp, px = psp.sheetmod.read_png(g.shot('_probe.png'))
    xs = range(20, 460, 10)
    return sum(px[y][x * bpp] + px[y][x * bpp + 1] + px[y][x * bpp + 2] for x in xs) / (3 * len(xs))


def dismiss(g):
    """Tap through a first-visit tutorial: it dims the screen."""
    for _ in range(80):
        if lum(g) > 110: return
        g.run(6, ['circle']); g.run(45)


def await_scene(g, swap):
    """Wait, without input, until the swapped script draws over the white LOADING screen, then let its text type."""
    for _ in range(60):
        g.run(60)
        if swap['loaded'] and (lum(g, 60) < 250 or lum(g, 150) < 250) and not psp.blank(g.shot('_probe.png')):
            g.run(240)
            return
    raise SystemExit('the script never drew a screen')


def one(scene, route, proof, rom):
    seen = []   # 'script' proof: in RAM at its first load (a short one is freed by the end of the route)
    check = (lambda g, name: seen.append(find_script(g, name))) if proof == 'script' else None
    g, log = play(route, os.path.join(OUT, '_run', scene), rom, on_load=check)
    try:
        ok = any(seen) if proof == 'script' else any(proof in l for l in log)
        shot = g.shot('final.png')
        for _ in range(12):                  # a fade or loading screen: give it longer
            if not psp.blank(shot): break
            g.run(6, ['circle']); g.run(150)
            shot = g.shot('final.png')
        ok = ok and not psp.blank(shot)
        os.replace(shot, os.path.join(OUT, scene + '.png'))
        if ok: g.save_state(os.path.join(OUT, scene + '.ppst'))
    finally:
        g.close()
    print(('SCENE_OK ' if ok else 'SCENE_FAIL ') + scene)
    if not ok: print('\n'.join(log[-30:]))
    return ok


def view(ids, rom=ISO, base='EV_A050_00_0_00'):
    """Point the base script's dialogue lines at the wanted strings and shoot every box."""
    strings = []
    for i in ids:
        name, off = i.rsplit(':', 1)
        d = script_code(name)[1]
        strings.append(d[int(off, 0):d.index(b'\0', int(off, 0))])
    _, bd = script_code(base)
    start, size = struct.unpack('<8x2I', bd[:16])
    lines = [p for p in range(start, start + size, 5)
             if bd[p] == 6 and bd[struct.unpack_from('<I', bd, p + 1)[0]:].startswith('「'.encode('cp932'))]
    assert len(strings) <= len(lines), f'at most {len(lines)} strings per run'
    state = {}

    def patch(g, _):
        at = find_script(g, base)
        assert at, 'base script not found in RAM'
        dest = SCRATCH
        for p, s in zip(lines, strings):
            g.write(dest, s + b'\0')
            g.write(at + p + 1, struct.pack('<I', (dest - at) & 0xffffffff))
            dest += (len(s) + 4) & ~3
        assert dest < SCRATCH + 0x3f00, 'strings exceed the scratch area: fewer per run'
        state['patched'] = True

    out = os.path.join(OUT, '_view')
    for f in glob.glob(os.path.join(out, 'box*.png')): os.remove(f)
    g, _ = play(f'script:{base} w300', out, rom, on_load=patch)
    try:
        g.run(120)
        for n in range(len(strings)):
            g.run(180)                       # let the typewriter finish
            g.shot(f'box{n:03d}.png')
            g.run(6, ['circle']); g.run(30)
    finally:
        g.close()
    assert state, 'script never loaded'
    print('shots in', out)


def savecheck(rom=ISO):
    """Make a save in game, edit it, load the edited copy from the title: the edited money must be in RAM."""
    plain = dict(extra=['--appendconfig=' + os.path.join(HERE, 'plain-saves.ini')])
    out = os.path.join(OUT, '_save')
    made, edited = os.path.join(out, 'memstick'), os.path.join(out, 'edited')
    shutil.rmtree(out, ignore_errors=True)
    g, _ = play('HUB ' + SAVE, out, rom, memstick=made, **plain)
    g.close()
    money = 987654321
    save.edit(os.path.join(made, 'PSP', 'SAVEDATA', SLOT), os.path.join(edited, SLOT), money)
    loadms = os.path.join(out, 'loadms')
    psp.seed_saves(loadms, edited)
    g, _ = play(LOAD, os.path.join(out, 'load'), rom, memstick=loadms, **plain)
    try:
        ram = b''.join(g.mem(a, 0x100000) for a in range(0x08800000, 0x0A000000, 0x100000))
        ok = struct.pack('<I', money) in ram
        os.replace(g.shot('final.png'), os.path.join(OUT, 'edited_save.png'))
    finally:
        g.close()
    print('SCENE_OK edited_save' if ok else 'SCENE_FAIL edited_save')
    return ok


def script_row(name):
    """The scenes.tsv row for one event script. G scripts and EV_T000_00 hang when started from the title: the hub runs them."""
    hub = name.startswith(('EV_G', 'EV_T000_00'))
    route = f'greet:{name} circle w90 up w30 circle w300 e' if hub else f'script:{name} e'
    return [name, route, 'script']


def list_scripts():
    """One script row per chapter group (EV_A000, EV_C001, ...): its first script. SPT_* are pools of lines the game
    picks from, not scenes: see them with `view`."""
    first = {}
    for p in sorted(glob.glob(os.path.join(SCRIPTS, '*.bin'))):
        n = os.path.basename(p)[:-4]
        m = re.match(r'(EV_[A-Z]\d{3})_', n)
        if m: first.setdefault(m[1], n)
    with open(TSV, encoding='utf-8') as f:
        keep = f.read().split('# --- scripts (generated: warp.py list-scripts) ---\n')[0]
    with open(TSV, 'w', encoding='utf-8', newline='\n') as f:
        f.write(keep + '# --- scripts (generated: warp.py list-scripts) ---\n')
        f.writelines('\t'.join(script_row(n)) + '\n' for n in first.values())
    print(len(first), 'script rows')


def regen(rom, jobs):
    st = os.stat(rom)
    tool = b''.join(open(os.path.join(HERE, f), 'rb').read() for f in ('warp.py', 'psp_game.py'))

    def run(row):
        scene, route, proof = row
        stamp = hashlib.sha1(tool + f'{st.st_size} {st.st_mtime_ns} {route} {proof}'.encode()).hexdigest()
        mark = os.path.join(OUT, scene + '.ok')
        if os.path.exists(mark) and open(mark).read() == stamp: return None
        r = subprocess.run([sys.executable, '-X', 'utf8', __file__, 'one', scene, '--rom', rom],
                           capture_output=True, text=True, encoding='utf-8', errors='replace')
        if r.returncode:
            return f'{scene}: {(r.stdout + r.stderr).strip()[-600:]}'
        with open(mark, 'w') as f: f.write(stamp)
        print('ok', scene, flush=True)

    os.makedirs(OUT, exist_ok=True)
    with concurrent.futures.ThreadPoolExecutor(jobs) as pool:
        bad = [r for r in pool.map(run, rows()) if r]
    if not savecheck(rom): bad.append('edited_save')
    print(f'{len(rows()) + 1 - len(bad)}/{len(rows()) + 1} scenes reached')
    for b in bad: print('MISS', b)
    return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('cmd', choices=['one', 'regen', 'view', 'savecheck', 'list-scripts'])
    ap.add_argument('args', nargs='*')
    ap.add_argument('--rom', default=ISO)
    ap.add_argument('--jobs', type=int, default=3)
    a = ap.parse_args()
    if a.cmd == 'list-scripts': return list_scripts()
    if a.cmd == 'view': return view(a.args, a.rom)
    if a.cmd == 'savecheck': sys.exit(0 if savecheck(a.rom) else 1)
    if a.cmd == 'regen': sys.exit(regen(a.rom, a.jobs))
    scene = a.args[0]
    row = next((r for r in rows() if r[0] == scene), None) or script_row(scene)
    sys.exit(0 if one(*row, rom=a.rom) else 1)


if __name__ == '__main__':
    main()
