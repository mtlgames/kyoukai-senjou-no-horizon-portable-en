"""The disc gate's byte accounting and its list of Japanese left. No disc needed."""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import disccheck
import insert
import jpcheck
import membercheck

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
    row = ('a.csb', 'p10', 'a.1', '小')
    why = {'internal': 'never drawn'}
    assert jpcheck.problems({row}, {row: 'internal'}, why) == []
    assert 'not in' in jpcheck.problems({row}, {}, why)[0]
    assert 'no reason' in jpcheck.problems({row}, {row: ''}, why)[0]
    assert 'no longer' in jpcheck.problems(set(), {row: 'internal'}, why)[0]


def skills():
    """A skill.dat with one record, two strings with pointers and an unused Japanese one."""
    start = 16 + 0xb0
    b = bytearray(struct.pack('<4s3I', b'SKIL', 0, 1, 0xb0) + bytes(0x90) + struct.pack('<7I', *[start] * 7) + bytes(8))
    for n, text in enumerate(('斬る', 'help', '諸共・下位')):
        if n < 2:
            struct.pack_into('<I', b, 16 + 0x90 + 4 * n, len(b))
        else:
            unused = len(b)
        raw = text.encode('cp932')
        b += raw + bytes(4 - len(raw) % 4)
    first = start + 4
    return bytes(b), first, unused


def test_a_pointer_to_an_unused_string_fails():
    b, first, unused = skills()
    built = bytearray(insert.replace_fields('skill.dat', b, {first: b'Slash away'}))
    rows = set(jpcheck.member_rows('skill.dat', bytes(built)))
    assert rows == {('skill.dat', 'u2', 'skill', '諸共・下位')}
    struct.pack_into('<I', built, 0xa0, unused + len(built) - len(b))
    assert set(jpcheck.member_rows('skill.dat', bytes(built))) == {('skill.dat', 'pa0', 'skill', '諸共・下位')}


def test_member_check_sees_what_the_inserter_must_not_touch():
    b, first, unused = skills()
    edits = {first: b'Slash away'}
    built = insert.replace_fields('skill.dat', b, edits)
    assert membercheck.problems('skill.dat', b, built, edits) == []
    assert membercheck.problems('skill.dat', b, built, {first: b'Slash'})
    for at in (0x14, 0xa0, 0xa4, first + 2, len(built) - 6):   # record byte, two pointers, two strings
        bad = bytearray(built)
        bad[at] ^= 1
        assert membercheck.problems('skill.dat', b, bytes(bad), edits), hex(at)
    assert membercheck.problems('skill.dat', b, built + b'x', edits)


def test_member_check_of_the_other_formats():
    code = b''.join(struct.pack('<BIBI', 6, addr, 25, cmd) for addr, cmd in ((64, 0), (64, 0), (68, 38))) + bytes(2)
    script = struct.pack('<4s7I', b'SCPT', 0, 32, 32, 1, 76, 0, 0) + code + b'one\0P-01s\0\0\0' + b'tail'
    table = struct.pack('<8s8I', b'STRTBL10', 44, 1, 2, 24, 2, 40, 2, 42) + b'A\0B\0'
    place = bytes(32) + b'A' + bytes(63) + b'B' + bytes(511) + b'event'
    system = b'SYSTEXT_ERR,\t"abc"\r\nSYSTEXT_DONE,"123"\r\n'
    for name, b, edits, touch in (
            ('toy.bin', script, {64: b'long line', 68: b'Bob'}, (20, 32, 37, 43, 64, 80)),
            ('message.tbl', table, {40: b'Hi %s'}, (8, 12, 24, 36, 41)),
            ('a.map', place, {32: b'Port'}, (0, 34, 50, 96, 100, 610)),
            ('systext.csv', system, {14: b'Hello'}, (3, 15, 25, 35))):
        built = insert.replace_fields(name, b, edits)
        assert membercheck.problems(name, b, built, edits) == []
        for at in touch:
            bad = bytearray(built)
            bad[at] ^= 1
            assert membercheck.problems(name, b, bytes(bad), edits), (name, at)
