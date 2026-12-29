"""Read SCPT event scripts in playing order: which speaker says which line.

    python -X utf8 tools/scenes.py EV_A050_00_0_00 [...]    print scenes (JP, and English once translated)

Op 06 pushes a string, op 19h calls a function: 26h names the speaker, 0 shows a line (docs/re/text.md).
"""
import json
import sys
from functools import lru_cache
from pathlib import Path

from textformats import u32
from textscan import original

ROOT = Path(__file__).resolve().parents[1]
LINE, SPEAKER = 0, 0x26


@lru_cache
def binaries():
    return dict(original((2,), lambda s: s.endswith('.bin')))


def order(b, by_offset):
    """[(speaker row or None, line row)] in code order. A line shown without a speaker call keeps the last one."""
    out, speaker = [], None
    for i in range(32, 32 + u32(b, 12) - 9, 5):
        if b[i] != 6 or b[i + 5] != 25:
            continue
        row, call = by_offset.get(u32(b, i + 1)), u32(b, i + 6)
        if row is None:  # the empty string: a call that clears the name plate
            speaker = None if call == SPEAKER else speaker
        elif call == SPEAKER:
            speaker = row
        elif call == LINE:
            out.append((speaker, row))
    return out


def scene(doc):
    """order() for one script/DATA02.DAT document."""
    return order(binaries()[doc['sources'][0]], {int(r['id'].rsplit(':', 1)[1], 16): r for r in doc['strings']})


def main(names):
    for name in names:
        for f in sorted((ROOT / 'script/DATA02.DAT').glob(name + '*.bin.json')):
            print('#', f.name[:-9])
            for who, row in scene(json.loads(f.read_text(encoding='utf8'))):
                print((who['jp'] if who else '-') + '\t' + row['jp'].rstrip('\n').replace('\n', '/')
                      + ('\t' + row['en'].rstrip('\n').replace('\n', '/') if row['en'] else ''))


if __name__ == '__main__':
    main(sys.argv[1:])
