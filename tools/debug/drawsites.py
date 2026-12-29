"""Which code draws the text on a screen: load a state, press keys, log every draw call of one frame.

    python -X utf8 tools/debug/drawsites.py STATE OUT [STEP ...]     steps as in marker_tour.py (+name, wN, key)

STATE is a .ppst below work/qa, or a place of warp.py for a cold boot (HUB, script:...).
Logs `call-site slot x y size string`; for the shared list widget the call site is the widget's caller and the slot is
the widget's own cell number (-1 elsewhere). x and size are the caller's, before the squeeze patch.
"""
import struct
import sys

import warp
from psp_game import BASE
from build import OUTPUT, ROOT
from enginepatch import DRAW, WIDGET


def main(state, out, *steps):
    out = ROOT / 'work/qa' / out
    out.mkdir(exist_ok=True, parents=True)
    if state.endswith('.ppst'):
        g = warp.Game(str(OUTPUT), str(out), state=str(ROOT / 'work/qa' / state))
    else:
        g = warp.play(state, str(out), str(OUTPUT))[0]
    seen = {}

    def log(game):
        site, slot = game.reg('ra') - BASE - 8, -1
        if site == WIDGET:
            sp = game.reg('sp')
            site = struct.unpack('<I', game.mem(sp + 0x68, 4))[0] - BASE - 8
            slot = struct.unpack('<I', game.mem(sp + 0x38, 4))[0]
        x, y = struct.unpack('<2f', game.mem(game.reg('a2'), 8))
        size = struct.unpack('<f', game.mem(game.reg('t1'), 4))[0]
        seen[hex(site), slot, x, y, size, game.cstr(game.reg('a1'), 80)] = None

    try:
        for step in steps:
            if step.startswith('+'):
                g.shot(step[1:] + '.png')
                g.save_state(str(out / (step[1:] + '.ppst')))
                g.hook(DRAW, log)
                g.run(3)
                g.unhook(DRAW)
                print('--', step[1:], flush=True)
                for k in seen:
                    print(*k, sep='\t', flush=True)
                seen.clear()
            elif step.startswith('w'):
                g.run(int(step[1:]))
            elif step == 't':
                warp.dismiss(g)
            else:
                g.tap(step)
    finally:
        g.close()


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main(*sys.argv[1:])
