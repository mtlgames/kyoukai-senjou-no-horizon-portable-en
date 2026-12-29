"""Cold-boot marker measurements. Named checkpoints are +NAME, pauses wFRAMES."""
import argparse
import concurrent.futures
import warp
from build import OUTPUT, ROOT

BASE = ROOT / 'work/qa/marker'
BRANCHES = {
    'port': 'from:route2/hub +start right down circle w300 +intro t w90 +hubmenu circle w180 '
            '+council down down down w90 +choice circle w240 +port down w90 +next',
    'council': 'from:route2/hub +start right down circle w300 +intro t w90 +hubmenu circle w180 '
               '+council down down down w90 +choice circle w180 +sail circle w180 +dest',
    'detail': 'from:route2/hub +start square w90 circle w120 triangle w90 triangle w90 +skill '
              'square w90 +skilldetail right w90 +page2 down w90 +page3',
    'reload': 'from:route2/hub +start square w90 right down circle w200 +menu circle w200 +load '
              'triangle w120 +metadata',
}
ROUTES = {
    'fight': 'circle w90 circle w480 +early w420 +intro x30 +half x23 +late x6 w180 +battle '
             'x3 w180 +b1 x3 w180 +b2 x3 w180 +b3 x3 w180 +b4 x3 w180 +turn3',
    'route2': 'HUB +hub circle w300 +first t w100 +outside circle w200 t w120 +party '
              'down circle w240 t w100 +missions circle w120 +select',
    'story': 'script:EV_A050_00_0_00 w640 +glyphs circle w360 +story circle w360 +third',
    'tutorial': 'circle w90 +skip circle w900 circle w480 +narration ' +
                'circle w90 '*38 + 'w240 +battle ' + 'circle w180 +turn1 circle w180 +turn2 circle w180 +turn3',
    'info': 'HUB +hub square w90 +system down circle w120 +options cross w90 up circle w120 +profile '
            'triangle w90 +profile2 triangle w90 +profile3',
    'save': 'HUB square w90 right circle w300 +slots circle w200 +saving up circle w300 +saved circle w300 +after',
    'shop': 'HUB down down circle w360 +intro t w90 +shop circle w200 +buy circle w160 +weapons '
            'down w60 +more circle w120 +purchase',
    'items': 'HUB down circle w360 +intro t w90 +items circle w120 +inventory square w90 +itemdetail '
             'cross w60 right w120 +skills circle w90 +equip square w90 +skilldetail',
    'mission': 'HUB circle w360 +intro t w90 +outside circle w200 t w90 +party down circle w200 t w90 '
               '+missions circle w160 +select circle w200 +client circle w180 +confirm',
}


def run(pair):
    name, route = pair
    start, _, rest = route.partition('+')
    out = BASE / name
    out.mkdir(exist_ok=True, parents=True)
    if name == 'reload':
        warp.psp.seed_saves(str(out / 'memstick'), str(BASE / 'save/memstick/PSP/SAVEDATA'))
    if start.startswith('from:'):
        state = BASE / (start[5:].strip() + '.ppst')
        g = warp.Game(str(OUTPUT), str(out), state=str(state))
        log = [str(state)]
    else:
        g, log = warp.play(start, str(out), str(OUTPUT))
    try:
        if name == 'port':
            # Council's departure command needs rank 2 and permission to sail.
            # Override these two return values only in this viewer session.
            g.hook(0xb4f34, lambda game: game.set_reg('v0', 2))
            g.hook(0xb4f48, lambda game: game.set_reg('v0', 1))
        for step in ('+' + rest).split():
            if step.startswith('+'):
                g.shot(step[1:] + '.png')
                if step[1:] in ('hub', 'missions', 'party', 'battle', 'select', 'turn3'):
                    g.save_state(str(out / (step[1:] + '.ppst')))
                print(name, step, flush=True)
            elif step == 't':
                warp.dismiss(g)
            elif step.startswith('w'):
                g.run(int(step[1:]))
            elif step.startswith('x'):
                for _ in range(int(step[1:])):
                    g.tap('circle', 60)
            else:
                g.tap(step)
    finally:
        g.close()
        (out / 'loads.txt').write_text('\n'.join(log), encoding='utf8')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('names', nargs='*')
    ap.add_argument('--route', help='override one named route')
    ap.add_argument('--jobs', type=int, default=3)
    ap.add_argument('--out', help='output folder under work/qa instead of marker')
    args = ap.parse_args()
    if args.out:
        BASE = ROOT / 'work/qa' / args.out
    names = args.names or list(ROUTES)
    if args.route and len(names) != 1:
        ap.error('provide one name for --route')
    with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
        list(pool.map(run, [(n, args.route or (ROUTES | BRANCHES)[n]) for n in names]))
        if not args.names:
            list(pool.map(run, BRANCHES.items()))
