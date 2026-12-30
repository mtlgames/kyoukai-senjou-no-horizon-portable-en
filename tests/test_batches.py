"""Batch keys, wrapping, stored form and the text rules. No disc needed: entries are built by hand."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import batches
import scenes
import tltext

import struct


def entry(raw, boxes=('dialogue',), literal=False, size=None):
    e = dict(id='0001', raw=raw, boxes=list(boxes), literal=literal, max=size, box='+'.join(boxes), speaker='')
    e['jp'] = tltext.shown(raw, literal)
    return e


def test_dialogue_is_wrapped_and_keeps_its_feed():
    e = entry('「おはよう。\n\u3000今日も良い天気だ」\n')
    assert e['jp'] == '「おはよう。\\n今日も良い天気だ」'
    text = tltext.store(e, '"Good morning. ' + 'It is a fine day again. ' * 3 + 'Right?"')
    assert text.endswith('Right?"\n') and text.count('\n') == 2  # two lines and the final feed
    assert all(tltext.pixels(x, True) <= 356 for x in text.split('\n'))


def test_literal_breaks_and_leading_blanks():
    e = entry('\u3000残り停泊日数 %d日', ('save',), True)
    assert tltext.store(e, 'Days left in port: %d') == '  Days left in port: %d'
    e = entry('一行目\\n二行目', ('briefing',), True)
    assert tltext.store(e, 'Line one\\nLine two') == 'Line one\\nLine two'
    e = entry('\u3000\n\u3000\u3000午前８時\n', ('narration',))
    assert tltext.store(e, '8:00 AM') == '\u3000\n' + '\u3000' * 11 + '8:00 AM\n'     # a caption is centred again


def test_arguments_are_measured_from_their_own_values():
    e = entry('武蔵（倉庫）の%sを強化しますか？', ('notice',), True)
    assert any('lines' in p for p in tltext.width_problems(e, 'Do you want to enhance the %s in Musashi (Warehouse)?'))
    assert tltext.width_problems(e, 'Upgrade %s\\nin Musashi (Warehouse)?') == []
    assert tltext.pixels(tltext.widest('gear')) >= tltext.pixels('Long-Range Morningstar Cannon')


def test_squeezed_strings_stay_ascii_and_the_longest_heading_fits():
    e = entry('%s【%s】', ('equipment-heading',), True)
    assert batches.needs_english(dict(e, en=''))
    assert any('full-width' in p for p in tltext.width_problems(e, '%s【%s】'))
    assert tltext.width_problems(e, '%s [%s]') == []
    assert tltext.store(entry('題\u3000', ('inventory',), True), 'Title') == 'Title'


def test_stored_rows_are_counted_whatever_the_japanese_length():
    e = dict(entry('特' * 70, ('detail',), True), file='DATA02.DAT/skill.dat.json')
    e['stored'] = {'one\\ntwo\\nthree'}
    assert tltext.stored_problems(e)


def test_long_japanese_grants_no_rows():
    e = entry('\\n'.join('一二三'), ('footer',), True)
    assert tltext.limits(e)[1] == 2 and tltext.width_problems(e, 'one\\ntwo\\nthree')
    assert tltext.limits(dict(e, id='1C51'))[1] == 3      # the council's footer has its own window


def test_popup_in_the_gate_frame_is_narrower():
    e = entry('「\\n」', ('notice',), True)
    assert tltext.limits(e)[0] == 430 and tltext.limits(dict(e, id='1D9Q'))[0] == 312


def test_player_names_count_at_their_longest():
    for name in ('[モブ夫]', '[モブ子]'):
        assert tltext.pixels(name, True) == tltext.pixels('M' * 8, True)
    e = entry('「[モブ夫]様」')
    assert tltext.width_problems(e, '"[モブ夫]-sama' + 'a' * 300 + '"')


def test_limits():
    long = '"' + 'word ' * 40 + 'end"'
    assert any('lines, box has 3' in p for p in tltext.width_problems(entry('「あ」'), long))
    assert any('bytes' in p for p in tltext.width_problems(entry('題', ('mission',), True, 5), 'Title here'))
    assert tltext.pixels('[q:0]a', True) == tltext.pixels('a')


def rules(jp, en, terms=(), boxes=('dialogue',)):
    return batches.problems(entry(jp, boxes), en, list(terms))


def test_rules():
    name = (['浅間'], ['Asama'], ['Azama'])
    assert rules('「浅間さん」', '"Asama-san."', [name]) == []
    assert any('honorific' in p for p in rules('「浅間さん」', '"Asama."', [name]))
    assert any('glossary:' in p for p in rules('「浅間」', '"Her."', [name]))
    assert any('Avoid' in p for p in rules('「浅間」', '"Asama. Azama."', [name]))
    assert any('quotes' in p for p in rules('「あ」', 'Ah.'))
    assert any('printf' in p for p in rules('%sの攻撃', 'The attack', boxes=('battle',)))
    assert any('bracket' in p for p in rules('「あ」', '"Ah [sigh]."'))
    assert any('Japanese' in p for p in rules('「あ」', '"あ"'))
    assert batches.punctuation('「……！？」') == '"...!?"' and batches.punctuation('「あ」') is None


def test_one_name_one_wording():
    def named(i, jp, en, box='mission'):
        return entry(jp, (box,)) | dict(id=i, en=en)
    pool = [named('0001', '究極ボス', 'Ultimate Boss'), named('0002', '究極ﾎﾞｽ', 'Ultimate'), named('0003', '究極ボス', 'Boss', 'dialogue')]
    assert len(batches.two_names({e['id']: e for e in pool})) == 1  # half-width kana match; dialogue is free
    assert not batches.two_names({e['id']: e for e in pool[::2]})


def test_scene_order():
    pool = 32 + 40
    code = b''.join(struct.pack('<BIBI', 6, pool + a, 25, call) for a, call in ((0, 38), (8, 0), (4, 38), (12, 0)))
    b = struct.pack('<4s7I', b'SCPT', 0, 32, len(code), 0, 0, 0, 0) + code + bytes(16)
    rows = {pool + a: f'row{a}' for a in (0, 4, 8, 12)}
    assert scenes.order(b, rows) == [('row0', 'row8'), ('row4', 'row12')]


def test_keys_are_unique():
    keys = [tltext.key(i) for i in (1, 35, 36, 63977)]
    assert keys == ['0001', '000Z', '0010', '1DD5'] and len(set(keys)) == 4
