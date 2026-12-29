"""English for the Japanese that EBOOT code writes as constants (lui/addiu/sw), which no string dump shows.

`patches()` is part of enginepatch.patches(); `japanese(elf)` lists what is left (tools/jpcheck.py). Addresses are
module addresses. Nothing here needs a relocation: words are written with lui/ori/sw, tables are read relative to ra.
Notes: docs/re/textdraw.md.

    python -X utf8 tools/inlinetext.py [ELF]     Japanese built by code in ELF (default: the original)
"""
import re
import struct
import sys

BASE = 0xC0
CODE_END = 0x304b00
DEAD = (0x5469c, 0x547e8)    # unreferenced function without a relocation inside, in `bal` range of the party names;
                             # its last 96 bytes hold enginepatch.WIDTHS_AT
STYLES = ['Student', 'Entertainer', 'Monster', 'White Mage', 'Black Mage', 'Monster', 'Monster', 'Shrine Maiden',
          'Alchemist', 'Knight', 'Monster', 'Brawler', 'Samurai', 'Ninja', 'Engineer', 'Teacher']


def put(text, base, at=0, reg='$a1'):
    """Instructions that write TEXT and its NUL at AT(BASE)."""
    raw = text.encode('ascii')
    out = []
    for i in range(0, len(raw), 4):
        w = int.from_bytes(raw[i:i + 4], 'little')
        out += [f'lui {reg}, {w >> 16:#x}', f'ori {reg}, {reg}, {w & 0xffff:#x}'] if w >> 16 else \
            [f'ori {reg}, $zero, {w:#x}']
        out.append(f'sw {reg}, {at + i}({base})')
    return out + [f'sb $zero, {at + len(raw)}({base})'] * (len(raw) % 4 == 0)


def styles(resume, index, tail):
    """Replaces a switch over the style: copies string number INDEX / 4 to $s4 and goes to RESUME (delay slot TAIL).
    `copy` takes the index in $a0 and serves the teacher case too."""
    words = b''.join(s.encode() + b'\0' for s in STYLES)
    words += bytes(-len(words) % 4)
    code = f'''
        bal copy
        {index}
        @b {resume:#x}
        {tail}
    copy:
        move $v1, $ra
        bal here
        move $a2, $s4
    here:
        addiu $a1, $ra, 60    # the strings
    next:
        beqz $a0, put
        nop
    skip:
        lbu $v0, 0($a1)
        bnez $v0, skip
        addiu $a1, $a1, 1
        b next
        addiu $a0, $a0, -4
    put:
        lbu $v0, 0($a1)
        addiu $a1, $a1, 1
        sb $v0, 0($a2)
        bnez $v0, put
        addiu $a2, $a2, 1
        jr $v1
        nop
    '''
    return code.splitlines() + [f'.word {w:#x}' for (w,) in struct.iter_unpack('<I', words)]


PARTIES = {   # name written into the buffer at $a0: (first instruction replaced, last one, delay slot of the jal after it)
    "Adele's Vanguard": (0x4cea0, 0x4cec8, 0x4ced0),       # アデーレ一番槍
    'Combat Team': (0x4d0cc, 0x4d0e4, 0x4d0ec),            # チーム戦闘系
    'Shrine Snipers': (0x4d268, 0x4d288, 0x4d290),         # チーム狙撃巫女
    'Zwei Fraulein': (0x4d444, 0x4d448, 0x4d450),          # 双嬢
    'Just Oriotorai': (0x4d618, 0x4d64c, 0x4d654),         # オリオトライお一人様
}


def sites():
    """[(first address, last address, instructions)]; the rest of a span becomes nops."""
    out, writers = [], []
    for name, (first, last, delay) in PARTIES.items():
        out += [(first, last, [f'@bal {DEAD[0] + 4 * len(writers):#x}', 'nop']), (delay, delay, ['nop'])]
        writers += put(name, '$a0') + ['jr $ra', 'nop']
    out.append((DEAD[0], DEAD[1] - 4, writers))
    out += [
        (0x885b0, 0x885d4, put('Warehouse', '$s0', reg='$a0')),                                       # 武蔵（倉庫）
        # 「皆様の活躍で称号はコンプリートされました。お見事です。──以上」
        (0xad4f8, 0xad5c8, ['addiu $a0, $sp, 0x2b6c'] +
         put('"Thanks to you, every title is yours.\nSplendid. --That is all."', '$a0')),
        # 「一部のミッションはクリアされた経験によって強化されます。ここではそれを戻します。――以上」「戻しました。――以上」
        (0xad5d4, 0xad754, ['addiu $a0, $sp, 0x2b6c'] +
         put('"Some missions grow harder the more you\nclear them. Here I can reset that.\n--That is all."', '$a0') +
         put('"Reset. --That is all."', '$a0', 0x2c2c - 0x2b6c)),
        (0xd768c, 0xd7698, put('Hero', '$s2', reg='$a0')),                                            # 勇者
        (0x1d2550, 0x1d2670, styles(0x1d2698, 'nop', 'lw $a0, 0x22d0($s7)')),
        (0x1d2678, 0x1d2690, put('Monster', '$s4')),                                                  # モンスター
        (0x1d26a0, 0x1d26b4, put('Enemy', '$s4')),                                                    # エネミー
        (0x1d26d0, 0x1d26dc, ['ori $a0, $zero, 60', '@bal 0x1d2560', 'nop']),                         # 教師
        (0x1db118, 0x1db21c, styles(0x1db240, 'move $a0, $s1', 'nop')),
        (0x1db224, 0x1db23c, put('Monster', '$s4')),
        (0x1db244, 0x1db258, ['nop'] + put('Enemy', '$s4')),                                          # delay slot first
        (0x1db268, 0x1db274, ['ori $a0, $zero, 60', '@bal 0x1db128', 'nop']),
    ]
    # The two branches end in the same seven instructions: the shorter one now joins the other's copy of them.
    for first, dest in ((0xdccd0, '$s5'), (0xdd730, '$t2')):
        *body, last = put('Petrification', dest, reg='$a0')                                           # 石化
        out += [(first, first + 0x2c, body + [f'@b {first + 0x48:#x}', last]),
                (first + 0x30, first + 0x44, put('KO', dest, reg='$a0'))]                             # 戦闘不能
    return out


# SHA-256 of the original code in all spans, joined: proves we overwrite what was analysed.
SHA256 = '7b618d14d76bcf3f4edbd4a399aa23ff572ae8327312a427b378bbca6bba9141'


def patches():
    """[(module address, None, new bytes)]"""
    from enginepatch import _assemble
    out = []
    for first, last, code in sites():
        blob = _assemble('\n'.join(code), first)[0]
        room = last + 4 - first
        if len(blob) > room:
            raise ValueError(f'{first:#x}: {len(blob)} bytes of code for {room}')
        out.append((first, None, blob + bytes(room - len(blob))))
    return out


STORE = {43: 4, 41: 2, 40: 1}
SCRATCH = (*range(1, 16), 24, 25)     # registers a call may change


def constants(elf):
    """(address of the first store, bytes) of every run of constant stores to one base register, joined by offset."""
    words = struct.unpack_from(f'<{CODE_END // 4}I', elf, BASE)
    reg, runs, done = {}, {}, []
    for i, w in enumerate(words):
        at, op, rs, rt, im = 4 * i, w >> 26, w >> 21 & 31, w >> 16 & 31, w & 0xffff
        signed = im - 0x10000 if im & 0x8000 else im
        new = None
        if op == 15:
            reg[rt], new = im << 16, rt
        elif op in (8, 9, 13):
            value = reg.get(rs) if rs else 0
            reg[rt] = None if value is None else (value | im if op == 13 else value + signed) & 0xffffffff
            new = rt
        elif op in STORE and (rt == 0 or reg.get(rt) is not None):
            run = runs.get(rs)
            if not run or at - run[1] >= 80 or signed in run[2]:
                if run:
                    done.append(run)
                run = runs[rs] = [at, at, {}]
            run[1] = at
            for k, c in enumerate(struct.pack('<I', reg[rt] if rt else 0)[:STORE[op]]):
                run[2][signed + k] = c
        elif op == 3:
            for r in SCRATCH:
                reg.pop(r, None)
        elif op == 0 and w or 32 <= op < 40:
            new = w >> 11 & 31 if op == 0 else rt
            reg.pop(new, None)
        if new and new in runs:
            done.append(runs.pop(new))
    for first, _, mem in done + list(runs.values()):
        text, last = bytearray(), None
        for o in sorted(mem):
            if last is not None and o != last + 1:
                yield first, bytes(text)
                text = bytearray()
            text.append(mem[o])
            last = o
        yield first, bytes(text)


def japanese(elf):
    """[(address, text)]: runs of two or more Japanese characters; shorter ones are numbers by chance."""
    out = []
    for at, raw in constants(elf):
        for part in raw.split(b'\0'):
            text = part.decode('cp932', 'replace')
            if re.search('[ぁ-んァ-ヶ一-龠]{2}', text) and '\ufffd' not in text:
                out.append((at, text))
    return sorted(set(out))


if __name__ == '__main__':
    from pathlib import Path
    name = sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / 'work/EBOOT.ELF'
    for at, text in japanese(Path(name).read_bytes()):
        print(f'{at:#x} {text!r}')
