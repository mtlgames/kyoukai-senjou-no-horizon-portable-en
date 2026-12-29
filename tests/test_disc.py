"""The disc gate's byte accounting and its list of Japanese left. No disc needed."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import disccheck
import jpcheck

OLD = bytes(0x9000)


def test_one_stray_byte_fails():
    writes = [(0x100, b'new', 'a'), (0x9000, b'tail', 'b')]
    new = bytearray(OLD) + b'tail'
    new[0x100:0x103] = b'new'
    assert disccheck.stray(OLD, new, writes) == []
    new[0x8028] = 0x21   # the volume identifier's first blank
    assert disccheck.stray(OLD, new, writes) == ['0x8028: changed outside every expected write']
    new[0x8028] = 0
    assert disccheck.stray(OLD, new + b'x', writes)
    assert disccheck.stray(OLD, new, writes[:1])


def test_japanese_left_must_be_listed_with_a_reason():
    found = {('a.csb', 'a.1'): ['小', 'ﾒﾓ']}
    pin = jpcheck.pin(found['a.csb', 'a.1'])
    assert jpcheck.problems(found, {('a.csb', 'a.1'): (*pin, 'internal')}) == []
    assert 'not in' in jpcheck.problems(found, {})[0]
    assert 'no reason' in jpcheck.problems(found, {('a.csb', 'a.1'): (*pin, '')})[0]
    assert 'changed' in jpcheck.problems({('a.csb', 'a.1'): ['小']}, {('a.csb', 'a.1'): (*pin, 'x')})[0]
