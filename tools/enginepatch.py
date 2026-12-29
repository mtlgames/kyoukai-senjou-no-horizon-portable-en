"""EBOOT code patch: squeeze English that is wider than its cell, and centre it by its real width.

`apply(elf)` edits the pinned plain ELF in place. Addresses are module addresses (file offset - 0xC0).
All code is position independent (branches, `bal`, registers), so the relocation table is untouched.
Notes and the list of call sites: docs/re/textdraw.md.

    python -X utf8 tools/enginepatch.py     assemble the patch and print its parts
"""
import struct

BASE = 0xC0
DRAW = 0x18ec68          # draw(obj, str, float pos[2], colour, float spacing[2], float size[2])
COUNT = 0x1a6ddc         # int count(str): characters, used only as `left = centre - count * size / 2`
CAVE = (0x1894f4, 0x189ad0)     # unreferenced functions without a relocation inside
MIN_SCALE = 0.42       # translators are held to about 0.55; this only stops overflow in the worst cells
MIN_SCALE_BITS = struct.unpack('<I', struct.pack('<f', MIN_SCALE))[0]
WIDGET = 0x17934         # DRAW call of the shared list widget: keyed by the widget's caller instead
ITEMS = 0x079dd8         # widget call of the character screens' list: items on tab 1, skills on tab 2
CARD = 88                # skill names there end at the turn column

# (call site of DRAW, x of the string or None for any) -> (cell width in px, alignment '', 'c' or 'r')
SITES = {
    # list widget (keys are its callers); names are docs/boxes.tsv groups
    (0x0edeec, 30): (112, ''),        # command
    (0x0edeec, 84): (134, ''),        # inventory: shop weapon list
    (0x0b0aac, 30): (112, ''),        # command: student council
    (0x01d09c, 48): (104, ''),        # name: shop crew tab
    (0x0b0aac, 374): (72, ''),        # label: crew assignment bonus
    (0x079dd8, 45): (176, ''),        # item list; the skill tab gets CARD
    (0x079dd8, 244): (80, ''),        # item-action
    (0x02a678, 189): (228, ''),       # equipment-heading
    (0x02a678, 155): (40, ''),        # weapon-type
    (0x020dfc, 24): (408, ''),        # detail: skill description, two rows, no wrap (tltext.boxes_of)
    (0x020dfc, 113): (216, ''),       # skill: detail heading
    (0x020dfc, 154): (96, ''),        # skill-use
    (0x020dfc, 290): (58, ''),        # skill-value
    (0x020dfc, 406): (58, ''),
    (0x017ad0, 4): (170, ''),         # prompt
    (0x017ad0, 12): (456, ''),        # slot-help: council footer
    (0x017ad0, 10): (150, ''),        # frame name over the crew assignment
    (0x017ad0, 304): (144, ''),       # ship-type
    (0x017ad0, 314): (140, ''),       # frame, and the name above it
    # direct calls
    (0x05e4e8, None): (170, ''),      # prompt
    (0x16dfe8, None): (170, ''),      # prompt: system
    (0x1422bc, None): (170, ''),      # prompt: outside
    (0x05e3f8, None): (82, 'c'),      # hub
    (0x07e9e0, None): (216, ''),      # item detail heading
    (0x081384, None): (216, ''),      # skill detail heading
    (0x081834, None): (112, ''),      # personal
    (0x0841e8, None): (140, ''),      # profile name plate
    (0x084434, None): (54, ''),       # style
    (0x084684, None): (54, ''),
    (0x0e5ee0, None): (72, 'c'),      # option
    (0x0e5fd4, None): (72, 'c'),
    (0x0e60c8, None): (72, 'c'),
    (0x0e9e48, None): (118, 'c'),     # slot
    (0x13e568, None): (150, ''),      # party
    (0x13e688, None): (440, ''),      # party-line, position included
    (0x13aee8, None): (112, 'c'),     # party menu: Change Members ...
    (0x1421c8, None): (112, 'c'),     # outside
    (0x1645a0, None): (212, ''),      # mission: title bar
    (0x165120, None): (212, ''),      # mission: list
    (0x164be8, None): (390, ''),      # mission-summary
    (0x1649d8, None): (40, ''),       # mission-label
    (0x164e1c, None): (132, ''),      # mission-status
    (0x165208, None): (138, ''),      # mission-prompt
    (0x16df00, None): (82, 'c'),      # system
    (0x0eb91c, None): (170, ''),      # label, material, quantity
    (0x065734, None): (154, ''),      # label: heading of the enhancement orb popup
}
ALIGN = {'': 0, 'c': 0x8000, 'r': 0x4000}


def _assemble(source, at):
    """One instruction per line; `name:` labels; `@b ADDR` / `@bal ADDR` leave the block; {name} is an address."""
    from keystone import KS_ARCH_MIPS, KS_MODE_LITTLE_ENDIAN, KS_MODE_MIPS32, Ks
    lines = [x.split('#')[0].strip() for x in source.splitlines()]
    lines = [x for x in lines if x]
    labels, n = {}, 0
    for x in lines:
        if x.endswith(':'):
            labels[x[:-1]] = at + 4 * n
        else:
            n += 1
    out, pc = ['.set noreorder'], at
    for x in lines:
        if not x.endswith(':'):
            x = x.format(**{k + '_hi': v >> 16 for k, v in labels.items()},
                         **{k + '_lo': v & 0xffff for k, v in labels.items()})
            if x.startswith('@'):
                kind, target = x[1:].split()
                word = {'b': 0x10000000, 'bal': 0x04110000}[kind]
                x = f'.word {word | (int(target, 0) - pc - 4 >> 2 & 0xffff):#x}'
            pc += 4
        out.append(x)
    code, _ = Ks(KS_ARCH_MIPS, KS_MODE_MIPS32 + KS_MODE_LITTLE_ENDIAN).asm('\n'.join(out), at, as_bytes=True)
    if len(code) != 4 * n:
        raise ValueError(f'assembled {len(code)} bytes for {n} instructions')
    return code, labels


# The draw function takes glyph quads and advances from size.x, so narrowing size.x is the whole job.
# s0 load base then string pointer, s1 cell limit, s2 line width, s3 widest line. Widths are PGF 26.6
# units of the font's native cell, so a space (half a cell) is 32 * cell.
# shortcut: letter spacing is ignored when measuring, every known caller passes (0, 0).
HOOK = """
    addiu $sp, $sp, -0x50
    sw $ra, 0x10($sp)
    sw $a0, 0x14($sp)
    sw $a1, 0x18($sp)
    sw $a2, 0x1c($sp)
    sw $a3, 0x20($sp)
    sw $t0, 0x24($sp)
    sw $t1, 0x28($sp)
    sw $s0, 0x34($sp)
    sw $s1, 0x38($sp)
    sw $s2, 0x3c($sp)
    sw $s3, 0x40($sp)
    bal here
    nop
here:
    lui $t9, {here_hi}
    ori $t9, $t9, {here_lo}
    subu $s0, $ra, $t9
    lw $t8, 0x10($sp)
    subu $t8, $t8, $s0
    addiu $t8, $t8, -8
    lui $t6, {widget_hi}
    ori $t6, $t6, {widget_lo}
    bne $t8, $t6, search
    nop
    lw $t8, 0xb8($sp)      # the widget saved its caller at 0x68 of its frame
    subu $t8, $t8, $s0
    addiu $t8, $t8, -8
search:
    lui $t7, {table_hi}
    ori $t7, $t7, {table_lo}
    addu $t7, $t7, $s0
find:
    lw $t6, 0($t7)
    beqz $t6, out
    nop
    bne $t6, $t8, find
    addiu $t7, $t7, 8
    lhu $t5, -4($t7)
    ori $t4, $zero, 0xffff
    beq $t5, $t4, match
    nop
    beqz $a2, out
    nop
    lwc1 $f0, 0($a2)
    trunc.w.s $f0, $f0
    mfc1 $t4, $f0
    bne $t4, $t5, find
    nop
match:
    lhu $s1, -2($t7)
    lui $t6, {items_hi}
    ori $t6, $t6, {items_lo}
    bne $t8, $t6, limit     # items and skills share a list: its object holds the open tab
    nop
    lw $t6, 0xdd4($sp)      # the list's caller keeps the object at 0xd14 of its frame
    lw $t6, 0xd8($t6)
    ori $t5, $zero, 2
    bne $t6, $t5, limit
    nop
    ori $s1, $zero, {card}
limit:
    beqz $a1, out
    nop
    beqz $t1, out
    nop
    lw $t6, 0($t1)
    blez $t6, out          # native size (negative x): leave it
    move $t7, $a1
ascii:
    lbu $t6, 0($t7)
    beqz $t6, font
    sltiu $t5, $t6, 0x80
    bnez $t5, ascii
    addiu $t7, $t7, 1
    b out                  # any Japanese byte: leave the string alone
    nop
font:
    lw $t6, 0x38($a0)
    lh $t5, 0x40($t6)
    lw $t9, 0x44($t6)
    jalr $t9
    addu $a0, $a0, $t5
    lw $t6, 0($v0)
    ori $t5, $zero, 1
    bne $t6, $t5, out      # monospaced mode
    nop
    lw $t6, 0x3c($v0)
    sw $t6, 0x44($sp)
    lw $s0, 0x18($sp)
    move $s2, $zero
    move $s3, $zero
next:
    lbu $a1, 0($s0)
    beqz $a1, measured
    addiu $s0, $s0, 1
    ori $t5, $zero, 10
    beq $a1, $t5, newline
    ori $t5, $zero, 0x5c
    bne $a1, $t5, plain
    ori $t6, $zero, 0x6e
    lbu $t5, 0($s0)
    bne $t5, $t6, plain
    nop
    addiu $s0, $s0, 1
newline:
    slt $t5, $s3, $s2
    movn $s3, $s2, $t5
    b next
    move $s2, $zero
plain:
    ori $t5, $zero, 0x20
    bne $a1, $t5, glyph
    nop
    lw $t5, 0x44($sp)
    sll $t5, $t5, 5
    b next
    addu $s2, $s2, $t5
glyph:
    lw $a0, 0x14($sp)
    lw $t6, 0x38($a0)
    lh $t5, 0x80($t6)
    lw $t9, 0x84($t6)
    jalr $t9
    addu $a0, $a0, $t5
    bltz $v0, next
    move $a1, $v0
    lw $a0, 0x14($sp)
    lw $t6, 0x38($a0)
    lh $t5, 0x90($t6)
    lw $t9, 0x94($t6)
    jalr $t9
    addu $a0, $a0, $t5
    beqz $v0, next
    nop
    lw $t5, 0x30($v0)
    b next
    addu $s2, $s2, $t5
measured:
    slt $t5, $s3, $s2
    movn $s3, $s2, $t5
    lw $t1, 0x28($sp)
    mtc1 $s3, $f0
    lwc1 $f1, 0($t1)
    cvt.s.w $f0, $f0
    mul.s $f0, $f0, $f1    # width * 64 * cell
    lw $t6, 0x44($sp)
    andi $t5, $s1, 0x3fff
    mult $t5, $t6
    mflo $t6
    sll $t6, $t6, 6
    mtc1 $t6, $f2
    nop
    cvt.s.w $f2, $f2       # limit * 64 * cell
    c.lt.s $f2, $f0
    nop
    bc1f out
    nop
    div.s $f2, $f2, $f0
    lui $t5, {min_hi}
    ori $t5, $t5, {min_lo}
    mtc1 $t5, $f3
    nop
    c.lt.s $f2, $f3
    nop
    bc1f scale
    nop
    mov.s $f2, $f3
scale:
    mul.s $f1, $f1, $f2
    swc1 $f1, 0x2c($sp)
    lw $t6, 4($t1)
    sw $t6, 0x30($sp)
    addiu $t6, $sp, 0x2c
    sw $t6, 0x28($sp)
    andi $t5, $s1, 0xc000
    beqz $t5, out          # left aligned: the position stands
    nop
    lui $t6, 0x3f80        # the caller placed the full width: move right by what was saved
    mtc1 $t6, $f3
    lw $t6, 0x44($sp)
    sll $t6, $t6, 6
    mtc1 $t6, $f4
    sub.s $f3, $f3, $f2    # 1 - k
    cvt.s.w $f4, $f4
    mul.s $f3, $f3, $f0
    andi $t5, $s1, 0x8000
    beqz $t5, shift
    div.s $f3, $f3, $f4
    lui $t6, 0x3f00        # centred: half of it
    mtc1 $t6, $f4
    nop
    mul.s $f3, $f3, $f4
shift:
    lw $t6, 0x1c($sp)
    lwc1 $f4, 0($t6)
    lw $t5, 4($t6)
    add.s $f4, $f4, $f3
    sw $t5, 0x4c($sp)
    swc1 $f4, 0x48($sp)
    addiu $t6, $sp, 0x48
    sw $t6, 0x1c($sp)
out:
    lw $a0, 0x14($sp)
    lw $a1, 0x18($sp)
    lw $a2, 0x1c($sp)
    lw $a3, 0x20($sp)
    lw $t0, 0x24($sp)
    lw $t1, 0x28($sp)
    lw $s0, 0x34($sp)
    lw $s1, 0x38($sp)
    lw $s2, 0x3c($sp)
    lw $s3, 0x40($sp)
    bal cont               # call the original: the narrowed size lives in this frame
    nop
    lw $ra, 0x10($sp)
    jr $ra
    addiu $sp, $sp, 0x50
cont:
    addiu $sp, $sp, -0x150      # the two replaced instructions of DRAW
    @b {resume}
    sw $s0, 0x11c($sp)
"""

# Returns round(width / full-width cell), so the 14 callers keep their `count * size / 2` arithmetic.
# Japanese strings count as before. Rounding leaves the centre at most size / 4 pixels off.
COUNTER = """
    beqz $a0, done
    move $v0, $zero
    move $t9, $ra
    bal here2
    nop
here2:
    lui $t0, {here2_hi}
    ori $t0, $t0, {here2_lo}
    subu $t0, $ra, $t0
    move $ra, $t9
    lui $t1, {widths_hi}
    ori $t1, $t1, {widths_lo}
    addu $t1, $t1, $t0
char:
    lbu $t2, 0($a0)
    beqz $t2, round
    addiu $a0, $a0, 1
    addiu $t3, $t2, -0x20
    sltiu $t4, $t3, 0x5f
    bnez $t4, latin
    xori $t5, $t2, 0x20
    addiu $t3, $t5, -0xa1
    sltiu $t3, $t3, 0x3c        # Shift-JIS lead byte
    addu $a0, $a0, $t3
    b char
    addiu $v0, $v0, 76         # one full-width character
latin:
    addu $t3, $t1, $t3
    lbu $t3, 0($t3)
    b char
    addu $v0, $v0, $t3
round:
    addiu $v0, $v0, 38
    ori $t2, $zero, 76
    divu $zero, $v0, $t2
    mflo $v0
done:
    jr $ra
    nop
"""


def widths():
    """ASCII 0x20..0x7e advances in quarter pixels of the font's 19 px cell (jpn0.pgf; a space is half a cell).

    docs/widths.tsv rounds every letter up, which put centred text about 6 px left."""
    return bytes((
        38, 26, 43, 52, 44, 60, 54, 35, 27, 27, 44, 54, 26, 44, 26, 39, 56, 56, 56, 56, 56, 56, 56, 56, 56, 56,
        26, 26, 54, 54, 54, 43, 60, 63, 56, 60, 64, 55, 55, 63, 60, 24, 53, 59, 53, 72, 65, 67, 56, 67, 59, 55,
        56, 59, 60, 71, 63, 59, 56, 27, 43, 27, 39, 42, 36, 47, 50, 52, 48, 50, 35, 48, 47, 17, 25, 49, 22, 72,
        48, 52, 49, 48, 32, 48, 36, 45, 49, 67, 49, 49, 46, 27, 27, 27, 49))


def patches():
    """[(module address, original bytes or None for the cave, new bytes)]"""
    sites = b''.join(struct.pack('<I2H', site, 0xffff if x is None else x, limit | ALIGN[align])
                     for (site, x), (limit, align) in SITES.items()) + bytes(4)

    def build(hook_at, counter_at, table, wid):
        fill = {'{table_hi}': str(table >> 16), '{table_lo}': str(table & 0xffff),
                '{widget_hi}': str(WIDGET >> 16), '{widget_lo}': str(WIDGET & 0xffff),
                '{items_hi}': str(ITEMS >> 16), '{items_lo}': str(ITEMS & 0xffff), '{card}': str(CARD),
                '{min_hi}': str(MIN_SCALE_BITS >> 16), '{min_lo}': str(MIN_SCALE_BITS & 0xffff),
                '{widths_hi}': str(wid >> 16), '{widths_lo}': str(wid & 0xffff)}
        texts = []
        for text in (HOOK.replace('{resume}', hex(DRAW + 8)), COUNTER):
            for k, v in fill.items():
                text = text.replace(k, v)
            texts.append(text)
        return _assemble(texts[0], hook_at)[0], _assemble(texts[1], counter_at)[0]

    # Sizes do not depend on the constants, so one dry run fixes the layout.
    hook, counter = build(CAVE[0], CAVE[0], 0, 0)
    counter_at = CAVE[0] + len(hook)
    table = counter_at + len(counter)
    wid = table + len(sites)
    hook, counter = build(CAVE[0], counter_at, table, wid)
    blob = hook + counter + sites + widths()
    if CAVE[0] + len(blob) > CAVE[1]:
        raise ValueError('patch outgrew the cave')

    def jump(at, to):
        return struct.pack('<2I', 0x10000000 | (to - at - 4 >> 2 & 0xffff), 0)

    return [(CAVE[0], None, blob),
            (DRAW, struct.pack('<2I', 0x27bdfeb0, 0xafb0011c), jump(DRAW, CAVE[0])),
            (COUNT, struct.pack('<2I', 0x27bdfff0, 0xafb00000), jump(COUNT, counter_at))]


# SHA-256 of the cave as dumped: proves we overwrite the functions that were analysed.
CAVE_SHA256 = '7a742a0b505b8c6e37379192871ba44770375b3b1950263275585e94deeb7d2e'


def apply(elf: bytearray) -> None:
    import hashlib
    for at, old, new in patches():
        off = at + BASE
        if old is None:
            found = hashlib.sha256(elf[CAVE[0] + BASE:CAVE[1] + BASE]).hexdigest()
            if found != CAVE_SHA256:
                raise ValueError('cave does not hold the original code')
        elif elf[off:off + len(old)] != old:
            raise ValueError(f'unexpected code at {at:#x}')
    for at, _, new in patches():
        elf[at + BASE:at + BASE + len(new)] = new


if __name__ == '__main__':
    for at, _, new in patches():
        print(f'{at:#x} {len(new)} bytes')
