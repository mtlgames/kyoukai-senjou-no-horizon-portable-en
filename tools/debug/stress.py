"""Stress state: change the running game so that its lists are full (docs/re/debug.md, Game state).

    import stress; stress.fill(g)      g = a warp.Game at the hub, or any screen that draws menu text

Everything lives in one object S: money, inventory (1024 records of 0x228 bytes, count in bits 8-14 of the second word),
and an array of 65,536 numbered variables (materials, shop unlocks, mission results, story flags).
"""
import struct
from pathlib import Path

import elfmap
from psp_game import BASE, ROOT

ROOT_DATA = Path(ROOT) / 'work/unpacked/DATA02'

DRAW = 0x18ec68            # menu text draw: runs every frame on the game's main thread
STATE = 0x127c3c           # () -> S
MAKE = 0x54c28             # (handle, std::string *id) -> handle; handle[0] = a new item record
MONEY = 0x38, 0x50
ITEMS, CAPACITY, SIZE = 0x8102c, 0x10b02c, 0x228
LEVEL = 4                  # warehouse level: 3 = 1024 slots
CREW = 0x200, 29, 0x1ad0   # first record, how many, size: level u16 at +0x34, job u8 at +0x36
VARS = 0x1351cc
SHOP = 0x1770, 0x4b03      # equipment on sale
MATERIALS = 0x55f0, 289
ID_TABLE = 0x370ef0        # pointers to the material ids


def call(g, function, *args):
    """Call a game function while stopped in a hook; returns v0."""
    regs = g.ws.call('cpu.getAllRegs')['categories'][0]
    saved = dict(zip(regs['registerNames'], regs['uintValues']))
    back, sp = BASE + DRAW, saved['sp'] - 0x400
    for name, value in dict(zip(('a0', 'a1', 'a2', 'a3'), args), sp=sp, ra=back, pc=BASE + function).items():
        g.set_reg(name, value)
    limit = g.ws.call('cpu.status')['us'] + 3e6
    while True:
        g.ws.events.clear()
        g.ws.call('cpu.runUntilTime', us=limit)
        g.ws.wait('cpu.stepping')
        now = g.ws.call('cpu.status')
        if now['pc'] == back and g.reg('sp') == sp:
            break
        assert now['us'] < limit - 100, f'{function:#x} did not return'
    regs = g.ws.call('cpu.getAllRegs')['categories'][0]
    now = dict(zip(regs['registerNames'], regs['uintValues']))
    result = now['v0']
    for name, value in saved.items():
        if name not in ('zero', 'hi', 'lo') and now[name] != value:   # each one is a round trip: `fill` makes 700 calls
            g.set_reg(name, value)
    return result


def in_game(g, work):
    """Run WORK() stopped on the game's main thread."""
    done = []

    def hook(g):
        if not done:
            done.append(None)
            done[0] = work()
            done.append(True)

    g.hook(DRAW, hook)
    for _ in range(120):
        g.run(1)
        if len(done) == 2:
            break
    g.unhook(DRAW)
    assert len(done) == 2, 'no menu text is being drawn'
    return done[0]


def state(g):
    return in_game(g, lambda: call(g, STATE))


def u32(g, address):
    return struct.unpack('<I', g.mem(address, 4))[0]


def set_vars(g, s, first, values):
    g.write(s + VARS + first * 4, struct.pack(f'<{len(values)}i', *values))


def equipment():
    """One id per distinct name in weapon.dat: the last, so the highest rank."""
    data = (ROOT_DATA / 'weapon.dat').read_bytes()
    count, stride = struct.unpack_from('<IH', data, 8)
    last = {}
    for at in range(16, 16 + count * stride, stride):
        name = struct.unpack_from('<I', data, at + 0x18)[0]
        last[data[name:data.index(b'\0', name)]] = data[at:data.index(b'\0', at)]
    return list(last.values())


def items():
    """Ids of item.csb that are kept as records like equipment (orbs, manuals, frames), not as a material count."""
    data = (ROOT_DATA / 'item.csb').read_bytes()
    counted = {elfmap.text(elfmap.word(ID_TABLE + n * 4)).encode() for n in range(MATERIALS[1])}
    out = []
    for n in range(1, struct.unpack_from('<I', data, 8)[0]):
        cells = struct.unpack_from('<I', data, 16 + n * 8)[0]
        at = struct.unpack_from('<I', data, cells + 2 * 4)[0]
        ident = data[at:data.index(b'\0', at)] if at else b''
        if ident and ident not in counted:
            out.append(ident)
    return out


def record(g, ident):
    """The game's own record for equipment IDENT."""
    from warp import SCRATCH
    text, string, handle = SCRATCH + 0x3e00, SCRATCH + 0x3e40, SCRATCH + 0x3e60
    g.write(text, ident + b'\0')
    g.write(string, struct.pack('<3I', text, text + len(ident), text + len(ident) + 1))
    call(g, MAKE, handle, string)
    return g.mem(u32(g, handle), SIZE)


def crew(g, level=99, jobs=None):
    """Every crew member at LEVEL, with JOBS (0 = student, 8 = alchemist) handed round in turn."""
    s = state(g)
    for n in range(CREW[1]):
        at = s + CREW[0] + n * CREW[2]
        g.write(at + 0x34, struct.pack('<H', level))
        if jobs:
            g.write(at + 0x36, bytes([jobs[n % len(jobs)]]))
    return s


def strong(g):
    """A crew that wins: HP, MP and the seven stats, both the base values (+0x48) and the current ones (+0xa8)."""
    s = state(g)
    for n in range(CREW[1]):
        at = s + CREW[0] + n * CREW[2]
        g.write(at + 0x48, struct.pack('<2I', 9999, 999))
        g.write(at + 0xa8, struct.pack('<4I', 9999, 9999, 999, 999))
        for stats in 0x58, 0xb8:
            g.write(at + stats, struct.pack('<7I', *[99] * 7))        # the status page has room for two digits


def fill(g,money=99999999, amount=99, idents=None):
    """Every shop open, every material and one of every piece of equipment, AMOUNT each, and MONEY."""
    s = state(g)
    records = in_game(g, lambda: [record(g, i) for i in idents or equipment() + items()])
    blob = bytearray()
    for r in records:
        r = bytearray(r)
        flags = struct.unpack_from('<I', r, 4)[0]
        struct.pack_into('<I', r, 4, flags & ~0x7f00 | amount << 8)
        blob += r
    g.write(s + ITEMS, bytes(blob))
    g.write(s + LEVEL, struct.pack('<I', 3))
    g.write(s + CAPACITY, struct.pack('<I', 1024))
    for at in MONEY:
        g.write(s + at, struct.pack('<I', money))
    set_vars(g, s, MATERIALS[0], [amount] * MATERIALS[1])
    set_vars(g, s, SHOP[0], [1] * (SHOP[1] - SHOP[0]))
    return s
