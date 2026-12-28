"""Fast boundary failures for the hook. The disc gate is tools/extract.py check."""
import copy
import struct
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import extract  # noqa: E402
import textformats as fmt  # noqa: E402


def test_game_spellings_controls_and_whitespace():
    table = extract.codec('cp932')
    raw = b' \xfb\xa7\xfa\x52\n[q:3]' + '……　'.encode('cp932')
    assert extract.decode(table, raw, 'cp932') == ' 誾Ⅸ\n[q:3]……　'
    assert extract.decode(table, b'\xee\x8b', 'cp932') == '[EE][8B]'
    assert extract.decode(table, b'\x81', 'cp932') == '[81]'


def test_scpt_aliases_and_interior_pointer():
    header = struct.pack('<4s7I', b'SCPT', 0, 32, 12, 0, 0, 0, 0)
    code = struct.pack('<BIBIxx', 6, 44, 6, 44)
    b = bytearray(header + code + '……'.encode('cp932') + bytes(4))
    entry, = fmt.script(b)
    assert (entry.start, entry.end, entry.ptr) == (44, 48, [33, 38])
    struct.pack_into('<I', b, 38, 46)
    with pytest.raises(ValueError, match='interior'):
        list(fmt.script(b))


def test_coverage_without_pointers_and_fixed_slot_tail():
    b = b'\0' + 'トーリ'.encode('cp932') + bytes(3)
    with pytest.raises(ValueError, match='uncovered'):
        extract.coverage('test.map', b, [])
    with pytest.raises(ValueError, match='padding'):
        fmt.fixed(b, 0, len(b), 'test')


def test_battle_indices_are_byte_lengths_including_nul():
    b = bytearray(struct.pack('<8sIIIIII', b'STRTBL10', 35, 1, 1, 24, 3, 32)
                  + '！'.encode('cp932') + b'\0')
    entry, = fmt.strtbl(b)
    assert (entry.start, entry.end, entry.ptr) == (32, 34, [28])
    struct.pack_into('<I', b, 24, 2)
    with pytest.raises(ValueError, match='length mismatch'):
        list(fmt.strtbl(b))


def test_check_protects_originals_and_allows_translation():
    src = {'sources': ['x', 'copy/x'],
           'strings': [{'id': 'x:000020', 'ptr': [15], 'jp': '… ', 'en': ''}]}
    doc = copy.deepcopy(src)
    doc['strings'][0]['en'] = '... '
    extract.verify(doc, src, 'en')
    doc['strings'][0]['jp'] = '…'
    with pytest.raises(ValueError, match='jp changed'):
        extract.verify(doc, src, 'en')
    doc['strings'].clear()
    with pytest.raises(ValueError, match='number of strings'):
        extract.verify(doc, src, 'en')
