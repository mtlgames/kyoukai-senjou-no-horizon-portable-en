"""Debug tool: the save editor's checksum and money fields, and a sane scene list."""
import struct
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools" / "debug"))
import save  # noqa: E402


def test_save_edit(tmp_path):
    d = bytearray(b"KYPG" + bytes(0x100))
    save.seal(d)
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "GAMEDATA.DAT").write_bytes(bytes(d))
    save.edit(tmp_path / "src", tmp_path / "out", money=777, sets=[(0x40, 5)])
    out = (tmp_path / "out" / "GAMEDATA.DAT").read_bytes()
    assert struct.unpack_from("<I", out, 0x58)[0] == struct.unpack_from("<I", out, 0x70)[0] == 777
    assert struct.unpack_from("<I", out, 0x40)[0] == 5
    assert struct.unpack_from("<I", out, 0x10)[0] == zlib.crc32(out[0x20:])


def test_scene_list():
    text = (ROOT / "tools" / "debug" / "scenes.tsv").read_text(encoding="utf-8")
    rows = [l.split("\t") for l in text.splitlines() if l and not l.startswith("#")]
    assert all(len(r) == 3 for r in rows)
    assert len({r[0] for r in rows}) == len(rows)
