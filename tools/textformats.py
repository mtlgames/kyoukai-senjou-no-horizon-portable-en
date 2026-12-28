"""Original string boundaries and references. All offsets are file offsets."""
import re
import struct
from collections import defaultdict
from dataclasses import dataclass, field


@dataclass
class Field:
    start: int
    end: int  # exclusive, without the terminator
    box: str
    ptr: list = field(default_factory=list)
    status: str = 'todo'
    capacity: int | None = None  # payload bytes, fixed slots only
    encoding: str = 'cp932'


def u32(b, pos):
    return struct.unpack_from('<I', b, pos)[0]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def fixed(b, pos, size, box, status='todo'):
    end = b.index(0, pos, pos + size)
    require(not any(b[end:pos + size]), f'nonzero padding at {end:#x}')
    return Field(pos, end, box, status=status, capacity=size - 1)


def pool(b, start, end, refs, box, *, orphan=False):
    """Compare an independent walk of the pool to every pointer, including aliases."""
    missing = set(refs)
    for m in re.compile(rb'[^\0]+').finditer(b, start, end):
        pos = m.start()
        require(pos % 4 == 0 and m.end() < end, f'bad pool boundary {pos:#x}')
        missing.discard(pos)
        require(pos in refs or orphan, f'unreferenced {box} string at {pos:#x}')
        yield Field(pos, m.end(), box, refs.get(pos, []),
                    'todo' if pos in refs else 'unreferenced')
    require(not missing, f'invalid or interior {box} pointers: {sorted(missing)[:5]}')


def script(b):
    code, size, _, footer = struct.unpack_from('<4I', b, 8)
    start, end = code + size, footer or len(b)
    require(code == 32 and start <= end <= len(b), 'bad SCPT header')
    refs = defaultdict(list)
    for i in range(code, start - 4, 5):
        if b[i] == 6:
            refs[u32(b, i + 1)].append(i + 1)
    require(not any(b[start - size % 5:start]), 'nonzero instruction padding')
    for item in pool(b, start, end, refs, 'script'):
        raw = b[item.start:item.end]
        if raw.isascii() and re.fullmatch(rb'[\w.-]+', raw):
            item.status = 'data'
        yield item


# count field, record size field, string-pointer columns, group
RECORDS = {
    b'SKIL': (8, 12, range(0x90, 0xac, 4), 'skill'),
    b'WEPN': (8, 12, (0x18, 0x1c, 0x4c, 0x50, 0x54), 'weapon'),
    b'CCRT': (4, 8, (0, 4, 8, 12), 'character-id'),
    b'MLST': (4, 8, (0x30, 0x34, 0x38, 0x3c, 0x70), 'mission'),
}


def records(b):
    count, size, offsets, box = RECORDS[b[:4]]
    stride = u32(b, size) & 0xffff
    start = 16 + u32(b, count) * stride
    refs = defaultdict(list)
    end = len(b)
    if box == 'weapon':
        # +20/+24 point into the binary arrays AFTER the string pool.
        end = min(u32(b, i + 0x24) for i in range(16, start, stride))
    require(b[start:start + 4] == bytes(4), 'missing empty string')
    for i in range(16, start, stride):
        for offset in offsets:
            target = u32(b, i + offset)
            if target != start:
                refs[target].append(i + offset)
    yield from pool(b, start, end, refs, box, orphan=box == 'skill')


def rows(b, count, width, reversed_pair=False):
    """Require contiguous row arrays, including short and empty rows."""
    cursor = 16 + count * 8
    for i in range(count):
        pos, n = struct.unpack_from('<II', b, 16 + 8 * i)
        if reversed_pair:
            pos, n = n, pos
        require(pos == cursor, f'row {i} at {pos:#x}, expected {cursor:#x}')
        cursor += n * width
        yield pos, n


def csb(b, name):
    refs = defaultdict(list)
    columns = {}
    for row, (pos, n) in enumerate(rows(b, u32(b, 8), 4)):
        for col in range(n):
            p = pos + 4 * col
            target = u32(b, p)
            if target:
                refs[target].append(p)
                columns[target] = (row, col)
    for item in pool(b, pos + 4 * n, len(b), refs, 'csb'):
        row, col = columns[item.start]
        item.box = f'{name}.{col}'
        # Headers and parameter keys can be used for lookup. Protect them
        # until marker testing establishes which additional columns display.
        if not row:
            item.status = 'data'
        elif col not in DISPLAY.get(name, ()):
            item.status = 'review'
        yield item


DISPLAY = {'enemy': (2,), 'item': (3, 13), 'item_supplies': (2, 7), 'param_enemy': (2,)}


def strtbl(b):
    require(u32(b, 8) == len(b), 'bad STRTBL size')
    table = list(rows(b, u32(b, 12), 8, True))
    cursor = table[-1][0] + 8 * table[-1][1]
    for pos, n in table:
        for p in range(pos, pos + 8 * n, 8):
            size, start = struct.unpack_from('<II', b, p)
            require(start == cursor and b.index(0, start) + 1 == start + size,
                    f'STRTBL gap or length mismatch at {p:#x}')
            cursor += size
            yield Field(start, cursor - 1, 'battle', [p + 4])
    require(cursor == len(b), 'incomplete STRTBL')


def metadata(b):
    for off in range(20, 20 + 16 * u32(b, 16), 16):
        key, fmt, size, space, rel = struct.unpack_from('<HHIII', b, off)
        k = u32(b, 8) + key
        if b[k:b.index(0, k)] == b'TITLE':
            title = fixed(b, u32(b, 12) + rel, space, 'title')
            require(fmt == 0x204 and title.end - title.start + 1 == size, 'bad SFO title')
            title.encoding = 'utf-8'
            title.ptr = [off + 12]
            yield title
            return
    raise ValueError('no SFO title')


def fields(name, b):
    stem, ext = name.rsplit('.', 1)
    if name == 'PARAM.SFO':
        yield from metadata(b)
    elif b.startswith(b'SCPT'):
        yield from script(b)
    elif b[:4] in RECORDS:
        yield from records(b)
    elif b.startswith(b'CSVB'):
        yield from csb(b, stem)
    elif b.startswith(b'STRTBL10'):
        yield from strtbl(b)
    elif ext == 'map':
        yield fixed(b, 0x20, 64, 'map-title')
        yield fixed(b, 0x60, 512, 'map-briefing')
    elif ext == 'lt':
        require(len(b) == 4 + 304 * u32(b, 0), 'bad layer count')
        for i in range(8, len(b), 304):
            yield fixed(b, i, 128, 'layer', 'data')
    elif ext == 'tfl':
        require(len(b) == 4 + 140 * u32(b, 0), 'bad effect count')
        for i in range(24, len(b), 140):
            yield fixed(b, i, 64, 'effect', 'review')
    elif b.startswith(b'TBVD'):
        count = u32(b, 4)
        i = 12 + 12 * count
        for _ in range(count):
            end = b.index(0, i)
            yield Field(i, end, 'animation-comment', status='data')
            i = end + 1
        require(i == len(b), 'unparsed animation tail')
    elif name == 'systext.csv':
        for m in re.finditer(rb'[^\r\n]+', b):
            line = re.fullmatch(rb'SYSTEXT_\w+,\t*"([^"]*)"', m[0])
            require(line, f'bad SYSTEXT at {m.start()}')
            yield Field(m.start() + line.start(1), m.start() + line.end(1),
                        'system', encoding='utf-8')
    elif ext in ('lst', 'csv'):
        for m in re.finditer(rb'[^\r\n]+', b):
            if m[0].isascii():
                continue
            sep = b',' if name == 'chara.lst' else b'//'
            pos = m.start() + m[0].index(sep) + len(sep)
            require(b[m.start():pos].isascii(), 'Japanese before separator')
            yield Field(pos, m.end(), 'character' if sep == b',' else 'comment',
                        status='review' if sep == b',' else 'data')
    else:
        raise ValueError(f'unrecognized format {name}')
