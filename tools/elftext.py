"""Original PSP ELF string references (see docs/re/text.md)."""
import hashlib
import re
import struct
from collections import defaultdict

from textformats import Field, fixed, require, u32

ELF_SHA256 = 'c30102a2b6a9d4847f98354078ae53dffa102d61d33bf4a5f2823042985cc789'


def references(b):
    """Segment 0 targets of R_MIPS_32 and HI16/LO16 relocations.

    A high half can serve several low halves. Keep both locations as
    evidence for insertion, not writable u32 offsets like SCPT operands.
    """
    refs = defaultdict(list)
    words = set()
    high = None
    for off, info in struct.iter_unpack('<II', b[0x392c20:0x392c20 + 0xd4498]):
        at = (0x390680 if info & 0xff00 else 0xc0) + off
        if info in (2, 0x102):
            words.add(at)
            refs[0xc0 + u32(b, at)].append(at)
        elif info == 5:
            high = at
        elif info == 6 and high is not None:
            addr = (u32(b, high) & 0xffff) << 16
            addr += struct.unpack_from('<h', b, at)[0]
            refs[0xc0 + addr].append([high, at])
    return refs, words


# Numeric arrays and floating point constants that also parse as short CP932.
NUMERIC = {0x305e38, 0x30658c, 0x308c74, 0x30b62c, 0x314198, 0x314f84,
           0x3413ac, 0x343d14, 0x344660}


def executable(b):
    require(hashlib.sha256(b).hexdigest() == ELF_SHA256, 'wrong original work/EBOOT.ELF')
    refs, words = references(b)
    for pos in sorted(refs):
        if not 0x304c00 <= pos < 0x355134 or pos in words or pos in NUMERIC:
            continue
        end = b.index(0, pos)
        raw = b[pos:end]
        if raw.isascii():
            continue
        try:
            jp = raw.decode('cp932')
        except UnicodeDecodeError:
            continue
        if re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\xa0\ue000-\uf8ff]', jp):
            continue
        require(not any(i in refs for i in range(pos + 1, end)),
                f'interior EBOOT reference at {pos:#x}')
        yield Field(pos, end, 'executable', refs[pos])
    for i in range(16):
        yield fixed(b, 0x35ff30 + 168 * i, 120, 'frame')
