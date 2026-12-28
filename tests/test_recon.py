"""Phase-1 claims of docs/re/, proven on the dump: PACK unpacks, and script string operands resolve."""
import os
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import pack  # noqa: E402
from skill import SKILL  # noqa: E402

sys.path.append(os.path.join(SKILL, 'scripts'))
import iso9660  # noqa: E402

ISO = ROOT / 'rom' / 'Kyoukai Senjou no Horizon Portable.iso'


def data02():
    with open(ISO, 'rb') as f:
        lba, size = next((l, n) for p, l, n, _ in iso9660.listing(f) if p.endswith('/DATA02.DAT'))
        f.seek(lba * 2048)
        return f.read(size)


def test_scripts_unpack_and_every_string_operand_resolves():
    blob = data02()
    scripts = strings = 0
    for entry in pack.parse(blob)[2]:
        data = pack.extract(blob, entry)  # asserts the declared size
        if data[:4] != b'SCPT':
            continue
        _, _, code, code_size, _, footer = struct.unpack_from('<6I', data)
        end, pool_end = code + code_size, footer or len(data)
        refs = {struct.unpack_from('<I', data, i + 1)[0] for i in range(code, end - 4, 5) if data[i] == 6}
        starts, at = set(), end
        for s in data[end:pool_end].split(b'\0'):
            if s:
                s.decode('cp932')
                starts.add(at)
            at += len(s) + 1
        assert refs == starts, entry[0]
        scripts += 1
        strings += len(starts)
    assert (scripts, strings) == (1758, 29822)
