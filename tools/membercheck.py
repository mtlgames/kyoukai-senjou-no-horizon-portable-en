"""Is a built text member the original with exactly its translated strings changed? Used by tools/disccheck.py.

This file must not import insert.py, elfstrings.py or textformats.py: it holds its own list of what a build may write
in each format (pointer columns, string pool, size and offset fields after the pool), so a mistake in the inserter or in
its field list shows up here. Every other byte has to be the original one.
"""
import re
import struct


def word(b, at):
    return struct.unpack_from('<I', b, at)[0]


def cstr(b, at):
    return b[at:b.index(0, at)]


# magic: (offset of the record count, offset of the record size, string pointer columns)
RECORDS = {b'SKIL': (8, 12, (0x90, 0x94, 0x98, 0x9c, 0xa0, 0xa4, 0xa8)),
           b'WEPN': (8, 12, (0x18, 0x1c, 0x4c, 0x50, 0x54)),
           b'CCRT': (4, 8, (0, 4, 8, 12)),
           b'MLST': (4, 8, (0x30, 0x34, 0x38, 0x3c, 0x70))}


def layout(b):
    """(string pointers, pool start, pool end, offsets into what follows the pool) of a member with a string pool."""
    magic = b[:4]
    if magic == b'SCPT':
        code, size, footer = word(b, 8), word(b, 12), word(b, 20)
        start = code + size
        return [at + 1 for at in range(code, start - 4, 5) if b[at] == 6], start, footer or len(b), [20] if footer else []
    if magic in RECORDS:
        count, size, columns = RECORDS[magic]
        stride = word(b, size) & 0xffff
        starts = range(16, 16 + word(b, count) * stride, stride)
        after = [r + c for r in starts for c in (0x20, 0x24) if word(b, r + c)] if magic == b'WEPN' else []
        pool = 16 + word(b, count) * stride
        return [r + c for r in starts for c in columns], pool, min((word(b, p) for p in after), default=len(b)), after
    if magic == b'CSVB' or b.startswith(b'STRTBL10'):
        table = magic != b'CSVB'
        count = word(b, 12 if table else 8)
        rows = [struct.unpack_from('<II', b, 16 + 8 * i)[::-1 if table else 1] for i in range(count)]
        step = 8 if table else 4
        cells = [pos + step * i + step - 4 for pos, n in rows for i in range(n)]
        return cells, max(pos + step * n for pos, n in rows), len(b), []
    return None


def pooled(old, new, edits, parts):
    pointers, start, end, after = parts
    table = old.startswith(b'STRTBL10')
    grown = len(new) - len(old)
    free, bad = set(), []

    def writable(at):
        free.update(range(at, at + 4))

    for at in pointers:
        was, now = word(old, at), word(new, at)
        if not was or was == start and not table:   # no string, or the shared empty one
            if now != was:
                bad.append(f'{at:#x}: pointer to nothing changed')
            continue
        writable(at)
        if not (start <= was < end and start <= now < end + grown) or old[was - 1] and was != start:
            bad.append(f'{at:#x}: pointer {was:#x} -> {now:#x} leaves the string pool')
            continue
        want = edits.get(was, cstr(old, was))
        if cstr(new, now) != want or now != start and new[now - 1]:
            bad.append(f'{at:#x}: points at {cstr(new, now)[:40]!r}, expected {want[:40]!r}')
        if table:
            writable(at - 4)
            if word(new, at - 4) != len(want) + 1:
                bad.append(f'{at - 4:#x}: length {word(new, at - 4)} of {want[:40]!r}')
    for at in after:
        writable(at)
        if word(new, at) != word(old, at) + grown:
            bad.append(f'{at:#x}: offset past the strings is {word(new, at):#x}')
    if table:
        writable(8)
        if word(new, 8) != len(new):
            bad.append('0x8: wrong file size')
    bad += [f'{i:#x}: changed outside the string pointers' for i in range(start) if old[i] != new[i] and i not in free]
    if old[end:] != new[end + grown:]:
        bad.append(f'{end:#x}: changed after the string pool')
    # The pool holds the same strings in the same order, unused ones included, with nothing but zeros between them.
    have = [(m.start() + start, m[0]) for m in re.finditer(rb'[^\0]+', old[start:end])]
    want = [edits.get(at, s) for at, s in have]
    if re.findall(rb'[^\0]+', new[start:end + grown]) != [s for s in want if s]:
        bad.append(f'{start:#x}: the string pool holds something else')
    bad += [f'{at:#x}: edit is not at a string' for at in edits.keys() - {at for at, _ in have}]
    return bad


def slots(name, old):
    """Strings in fixed places: {start: (size of the slot, or None when the text moves what follows)}."""
    if name.endswith('.map'):
        return {0x20: 64, 0x60: 512}
    if name == 'systext.csv':
        return {m.start(1): None for m in re.finditer(rb'(?m)^SYSTEXT_\w+,\t*"([^"\r\n]*)"', old)}
    if name == 'PARAM.SFO':
        for at in range(20, 20 + 16 * word(old, 16), 16):
            key, _, _, room, data = struct.unpack_from('<HHIII', old, at)
            if cstr(old, word(old, 8) + key) == b'TITLE':
                return {word(old, 12) + data: room}
    raise ValueError(f'{name}: no text may change in this format')


def placed(name, old, new, edits):
    places = slots(name, old)
    if extra := edits.keys() - places.keys():
        return [f'{at:#x}: edit is not at a string' for at in extra]
    bad, a, b = [], 0, 0          # positions in old and new
    for at, room in sorted(places.items()):
        if at not in edits:
            continue
        stop = at + room if room else old.index(b'"', at)
        want = edits[at].ljust(room, b'\0') if room else edits[at]
        if room and len(edits[at]) >= room:
            bad.append(f'{at:#x}: text fills its slot')
        head, start = old[a:at], b + at - a
        if name == 'PARAM.SFO':   # the text's length field, 8 before its offset
            entry = next(i for i in range(20, at, 16) if word(old, 12) + word(old, i + 12) == at)
            head = head[:entry + 4] + struct.pack('<I', len(edits[at]) + 1) + head[entry + 8:]
        if new[b:start] != head:
            bad.append(f'{a:#x}..{at:#x}: changed outside the text')
        if new[start:start + len(want)] != want:
            bad.append(f'{at:#x}: not the expected text')
        a, b = stop, start + len(want)
    if new[b:] != old[a:]:
        bad.append(f'{a:#x}: changed after the last text')
    return bad


def problems(name, old, new, edits):
    """What is wrong with `new`, built from `old` with {offset in old: text} edits. NAME is the member's file name."""
    parts = layout(old)
    return pooled(old, new, edits, parts) if parts else placed(name, old, new, edits)


# --- the executable ---------------------------------------------------------------------------------------------------
MODULE = 0xc0                       # file offset - module address
DATA_SEGMENT = 0x390680             # file offset of the second segment, whose relocations have 1 in the second byte
RELOCATIONS = 0x392c20, 0xd4498     # offset, size
FRAMES = {0x35ff30 + 168 * i: 120 for i in range(16)}
# (first, last) of the strings that code compares with Japanese data: name tags, posts and styles, drop ranks, a layout name.
COMPARED = (0x30520c, 0x30526c), (0x306b34, 0x306c88), (0x3093c8, 0x3093d8), (0x353ea8, 0x353ea8)


def targets(b):
    """{offset of a word or low half: file offset it points at}, and {low half: its lui}, from the relocations.

    A low half goes with the last lui of its register in the table. Some pairs are listed backwards: then the lui is the
    next entry and sits a few instructions before the low half."""
    out, uppers, upper = {}, {}, {}
    start, size = RELOCATIONS
    table = list(struct.iter_unpack('<II', b[start:start + size])) + [(0, 0)]
    for (off, info), (off2, info2) in zip(table, table[1:]):
        kind, where, based = info & 0xff, info >> 8 & 0xff, info >> 16
        at = off + (DATA_SEGMENT if where else MODULE)
        if kind == 2 and not based:
            out[at] = MODULE + word(b, at)
        elif kind == 5:
            upper[word(b, at) >> 16 & 31] = at
        elif kind == 6 and not based:
            register = word(b, at) >> 21 & 31
            lui = upper.get(register)
            if info2 == 5 and 0 < off - off2 <= 32 and word(b, off2 + MODULE) >> 16 & 31 == register:
                lui = off2 + MODULE
            if lui is not None:
                low = struct.unpack_from('<h', b, at)[0]
                out[at], uppers[at] = MODULE + (word(b, lui) << 16 & 0xffffffff) + low, lui
    return out, uppers


def executable(old, new, edits, code):
    """As problems(), for the plain EBOOT. CODE: [(file offset, original bytes, new bytes)] of the engine patch."""
    if len(old) != len(new):
        return ['size changed']
    bad, free = [], bytearray(len(old))

    def writable(a, z):
        free[a:z] = b'\1' * (z - a)

    pool = bytearray(len(old))      # where moved strings may land: the slots of the strings being replaced
    used = bytearray(len(old))
    keys = {at for at in edits if any(a <= at <= z for a, z in COMPARED)}
    for at in edits:
        end = old.index(0, at)
        if at in keys:
            if new[at:end + 1] != old[at:end + 1]:
                bad.append(f'{at:#x}: a compared string changed')
        elif at in FRAMES:
            writable(at, at + FRAMES[at])
            if new[at:at + FRAMES[at]] != edits[at].ljust(FRAMES[at], b'\0'):
                bad.append(f'{at:#x}: not the expected frame name')
        else:
            stop = (end + 4) & ~3
            writable(at, stop)
            pool[at:stop] = b'\1' * (stop - at)
    before, uppers = targets(old)
    after, _ = targets(new)
    for at, was in before.items():
        now = after[at]
        if was not in edits or was in FRAMES or was in keys and at in uppers:
            if now != was:
                bad.append(f'{at:#x}: pointer {was:#x} -> {now:#x} is not a translated string')
            elif was < len(pool) and pool[was]:
                bad.append(f'{at:#x}: points into the replaced string at {was:#x}')
            continue
        writable(at, at + (2 if at in uppers else 4))
        if at in uppers:
            writable(uppers[at], uppers[at] + 2)
        if cstr(new, now) != edits[was]:
            bad.append(f'{at:#x}: points at {cstr(new, now)[:40]!r}, expected {edits[was][:40]!r}')
        elif not all(pool[now:now + len(edits[was]) + 1]):
            bad.append(f'{at:#x}: string at {now:#x} lies outside the replaced strings')
        else:
            used[now:now + len(edits[was])] = b'\1' * len(edits[was])
    bad += [f'{i:#x}: left over between the new strings' for i, p in enumerate(pool) if p and new[i] and not used[i]]
    for at, was, now in code:
        if old[at:at + len(was)] != was or new[at:at + len(now)] != now:
            bad.append(f'{at:#x}: not the expected patch')
        writable(at, at + len(now))
    bad += [f'{i:#x}: changed outside every string, reference and patch'
            for i, (a, b) in enumerate(zip(old, new)) if a != b and not free[i]]
    return bad
