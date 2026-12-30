"""Place replacement strings in the plain EBOOT, sharing the space of the strings they replace.

Word references may point anywhere, and so may a lui/addiu pair that stands alone. A lui that serves several low
halves keeps its value, so such a string stays where the same high half is right both as linked and as loaded at
0x08804000 (the loader works a high half out from the next low half of the relocation table, whatever its register).
See docs/re/text.md.
"""
import bisect
import struct

import elftext
from textformats import require

BASE = 0xc0                  # file offset - module address
LOAD = 0x08804000
FRAMES = 0x35ff30            # fixed 120-byte fields from here on
# Strings the code compares with data that stays Japanese: [name] tags, officer posts, styles, ranks of drops, a layout
# element. The code keeps the Japanese; a table that shows the same string gets the English.
KEYS = {
    0x30520c, 0x30521c, 0x305238, 0x305240, 0x305250, 0x30526c,
    0x306b34, 0x306b3c, 0x306b44, 0x306b50, 0x306b60, 0x306b6c, 0x306b7c, 0x306b88, 0x306b98, 0x306bac, 0x306bc0,
    0x306bd4, 0x306be8, 0x306bfc, 0x306c10, 0x306c18, 0x306c24,
    0x306c30, 0x306c38, 0x306c40, 0x306c4c, 0x306c58, 0x306c60, 0x306c6c, 0x306c74, 0x306c7c, 0x306c80, 0x306c88,
    0x3093c8, 0x3093d0, 0x3093d8, 0x353ea8}


def pairs(b):
    """{string offset: [(low half offset, its lui or None when that must keep its value)]}.

    A low half belongs to the last lui of its base register: the relocation table interleaves pairs.
    """
    high, users, found = {}, {}, []
    before = [(0, 0)] * 2    # the two relocations before this one, as (kind, offset)
    for off, info in struct.iter_unpack('<II', b[0x392c20:0x392c20 + 0xd4498]):
        at = (0x390680 if info & 0xff00 else BASE) + off
        kind = info & 0xff
        if kind == 5:
            high[struct.unpack_from('<I', b, at)[0] >> 16 & 31] = at
        elif kind == 6:
            lui = high.get(struct.unpack_from('<I', b, at)[0] >> 21 & 31)
            users.setdefault(lui, []).append(at)
            if info == 6 and lui is not None:
                found.append((at, lui, before[1] == (5, lui) and before[0][0] != 5))
        before = [before[1], (kind, at)]
    out = {}
    for at, lui, alone in found:
        target = BASE + (struct.unpack_from('<H', b, lui)[0] << 16) + struct.unpack_from('<h', b, at)[0]
        out.setdefault(target, []).append((at, lui if alone and users[lui] == [at] else None))
    return out


def halves(off):
    """The high halves of a string offset, as linked and as loaded."""
    return (off - BASE + 0x8000) >> 16, (off - BASE + LOAD + 0x8000) >> 16


def place(b, edits):
    """b with {original string offset: new bytes} written and every reference moved along."""
    out = bytearray(b)
    refs, _ = elftext.references(b)
    lows = pairs(b)
    free, moving = [], []
    for off, raw in sorted(edits.items()):
        require(b'\0' not in raw, 'embedded NUL')
        end = b.index(0, off)
        stop = off + 120 if off >= FRAMES else (end + 4) & ~3
        require(not any(b[end:stop]), f'bad EBOOT slot {off:#x}')
        if off >= FRAMES:
            require(len(raw) < stop - off, f'frame name {off:#x} does not fit')
            out[off:stop] = raw.ljust(stop - off, b'\0')
            continue
        words = [r for r in refs[off] if isinstance(r, int)]
        code = lows.get(off, [])
        require(words or code, f'no reference to {off:#x}')
        if off in KEYS:
            if words:
                moving.append((True, -len(raw), off, raw, words, []))
            continue
        moving.append((all(lui for _, lui in code), -len(raw), off, raw, words, code))
        if free and free[-1][1] == off:
            free[-1][1] = stop
        else:
            free.append([off, stop])
        out[off:stop] = bytes(stop - off)
    # Cut at the points where a high half changes, so a whole range has one answer.
    cuts = sorted({c + BASE for h in range(0x30, 0x38) for c in ((h << 16) - 0x8000, (h << 16) + 0x4000)})
    ranges = []
    for a, z in free:
        for c in cuts[bisect.bisect(cuts, a):bisect.bisect_left(cuts, z)]:
            ranges.append([a, c])
            a = c
        ranges.append([a, z])
    tails = {}               # every suffix already placed -> offsets
    for anywhere, _, off, raw, words, code in sorted(moving):
        new = next((x for x in tails.get(raw, ()) if anywhere or halves(x) == halves(off)), None)
        if new is None:
            fit = [r for r in ranges if r[1] - r[0] > len(raw) and (anywhere or halves(r[0]) == halves(off))]
            require(fit, f'no room for EBOOT string {off:#x} ({len(raw)} bytes)')
            slot = min(fit, key=lambda r: r[1] - r[0])
            new = slot[0]
            slot[0] += len(raw) + 1
            out[new:new + len(raw)] = raw
            for i in range(len(raw) + 1):
                tails.setdefault(raw[i:], []).append(new + i)
        for at in words:
            struct.pack_into('<I', out, at, new - BASE)
        for at, lui in code:
            struct.pack_into('<H', out, at, new - BASE & 0xffff)
            if lui:
                struct.pack_into('<H', out, lui, halves(new)[0])
    # Read every string back through its references.
    seen = {at: t for t, ats in pairs(out).items() for at, _ in ats}
    seen |= {at: t for t, ats in elftext.references(out)[0].items() for at in ats if isinstance(at, int)}
    for _, _, off, raw, words, code in moving:
        for at in words + [at for at, _ in code]:
            t = seen[at]
            require(out[t:out.index(0, t)] == raw, f'lost EBOOT string {off:#x}')
    print(f'EBOOT: {len(moving)} strings placed, {sum(z - a for a, z in ranges)} bytes left')
    return out
