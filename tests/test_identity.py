"""Quick regressions for the hook. The full-disc test is tools/build.py --identity."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import build  # noqa: E402
import iso9660  # noqa: E402
import pack  # noqa: E402


def data01():
    with build.ISO.open('rb') as disc:
        _, lba, size, _ = next(row for row in iso9660.listing(disc) if row[0].endswith('/DATA01.DAT'))
        disc.seek(lba * 2048)
        return disc.read(size)


def test_nested_identity():
    blob = data01()
    assert pack.rebuild(blob) == blob
    assert pack.rebuild(blob, lambda path, data: data) == blob


def test_grow_nested_entry():
    blob = data01()
    replacement = bytes(range(256)) * 16

    def edit(path, data):
        return replacement if path == ('external.pak', 'gin.gim') else data

    rebuilt = pack.rebuild(blob, edit)
    old = pack.parse(blob)[2]
    _, fields, new = pack.parse(rebuilt)
    assert fields[4] + fields[5] == len(rebuilt)
    assert [e[0] for e in new] == [e[0] for e in old]
    assert new[0][4] == 0
    nested = pack.extract(rebuilt, new[0])
    leaf, = pack.parse(nested)[2]
    assert leaf[4] == 0
    assert pack.extract(nested, leaf) == replacement
    assert new[1][1] > old[1][1]
    for before, after in zip(old[1:], new[1:]):
        assert after[1] % 2048 == 0
        assert before[2:] == after[2:]
        assert pack.extract(rebuilt, after) == pack.extract(blob, before)


@pytest.mark.parametrize('other', [b'abcX', b'abc', b'abcde'])
def test_identity_rejects_byte_or_length_change(tmp_path, other):
    src, dst = tmp_path / 'src', tmp_path / 'dst'
    src.write_bytes(b'abcd')
    dst.write_bytes(other)
    with pytest.raises(ValueError, match='ISO mismatch'):
        build.verify_identity(src, dst)
