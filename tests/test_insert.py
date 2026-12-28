"""Insertion must move every reference without touching type or command fields."""
import struct
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import insert
import marker
from textformats import u32


def test_script():
    # Two operands alias the first field, then an ASCII speaker, then a footer.
    code = b''.join(struct.pack('<BIBI', 6, addr, 25, cmd)
                    for addr, cmd in ((64, 0), (64, 0), (68, 38))) + bytes(2)
    pool = b'one\0P-01s\0\0\0'
    b = struct.pack('<4s7I', b'SCPT', 0, 32, 32, 1, 76, 0, 0) + code + pool + b'tail'
    result = insert.replace_fields('toy.bin', b, {64: b'long line', 68: b'Bob'})
    assert result[64:] == b'long line\0\0\0Bob\0tail'
    assert [u32(result, x) for x in (20, 33, 43, 53)] == [80, 64, 64, 76]
    assert marker.groups({'id': 'toy:44', 'box': 'script', 'ptr': [53]}, b) == ['speaker']


def test_table():
    table = struct.pack('<8s8I', b'STRTBL10', 44, 1, 2, 24, 2, 40, 2, 42) + b'A\0B\0'
    result = insert.replace_fields('message.tbl', table, {40: b'Hi %s'})
    assert struct.unpack_from('<8I', result, 8) == (48, 1, 2, 24, 6, 40, 2, 46)
    assert result[40:] == b'Hi %s\0B\0'


def test_fixed_boundaries():
    b = bytes(32) + b'A' + bytes(63) + b'B' + bytes(511) + b'event'
    assert insert.replace_fields('a.map', b, {32: b'a'*63})[95:] == b[95:]
    with pytest.raises(ValueError, match='too long'):
        insert.replace_fields('a.map', b, {32: b'a'*64})


def test_csv():
    b = b'SYSTEXT_ERR,\t"abc"\r\nSYSTEXT_DONE,"123"\r\n'
    assert insert.replace_fields('systext.csv', b, {14: b'Hello'}) == (
        b'SYSTEXT_ERR,\t"Hello"\r\nSYSTEXT_DONE,"123"\r\n')
    with pytest.raises(ValueError, match='CSV'):
        insert.replace_fields('systext.csv', b, {14: b'"'})


def test_variable_width_and_centering():
    widths = marker.widths()
    assert len(widths) == 95
    assert marker.fits('i' * 7, (82, 1, 0), widths)
    assert not marker.fits('i' * 7, (82, 1, 6), widths)
    assert marker.fits('123\n456', (33, 2, 0), widths)
    assert not marker.fits('123\n456', (33, 1, 0), widths)
    assert not marker.fits('WWW', (33, 1, 0), widths)
