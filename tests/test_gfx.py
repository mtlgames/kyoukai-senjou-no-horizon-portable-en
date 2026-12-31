"""Graphics roundtrip: one texture of each stored format the survey uses."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import gfx  # noqa: E402

pytestmark = pytest.mark.skipif(not (gfx.UNPACKED / 'DATA04').is_dir(), reason='work/unpacked missing')

FORMATS = {
    'PSB CI4': 'DATA04/top_BN.psb:TBN_01',
    'PSB CI8': 'DATA04/gameover.psb:gameover_01',
    'GIM idx4': 'DATA04/mission.pak.d/room_01.gim',
    'GIM idx8': 'DATA05/ev14_311.gim',
    'GIM low-nibble mask': 'DATA03/ssn_01.gim:lo',
    'BCO 4-bit': 'DATA04/ssn_01.bco',
    'TEM body': 'DATA06/Tn001_20a.tem',
    'TEM body behind a wrapper of 4 mod 256 bytes': 'DATA06/Tn009_00b.tem',
}


@pytest.mark.parametrize('tid', FORMATS.values(), ids=FORMATS.keys())
def test_roundtrip(tid):
    t = gfx.load(tid)
    rgba = t.rgba()
    assert t.encode(rgba) == t.data
    # an edit changes that pixel and no other, and writing it back restores the file
    colour = bytes(next(c for c in (t.pal or [(5, 6, 7, 255)]) if c[3] >= 128 and bytes(c) != rgba[:4]))
    out = t.encode(colour + rgba[4:])
    shown = gfx.load(tid, out).rgba()
    assert len(out) == len(t.data) and shown[4:] == rgba[4:] and shown[:4] == colour
    assert sum(a != b for a, b in zip(out, t.data)) <= 4


def test_member_path():
    assert gfx.member_path('DATA04/eventcard.pak.d/a__b.psb') == 'DATA04.DAT/eventcard.pak/a>b.psb'
