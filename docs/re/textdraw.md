# Text drawing and the squeeze patch

Addresses are module addresses (RAM = 0x08804000 + address, ELF file offset = address + 0xC0).

**Status (interim): squeezing is feasible, but the patch has not yet run in the emulator.** Every "effective
limit" below is the design value. Treat all of them as unverified until this line changes. The 0.6 floor is
a design choice; legibility has not been tested on screen.

## Draw path

- `0x18ec68` `draw(obj, str, float pos[2], colour, float spacing[2], float size[2])`: the string draw for
  menus, lists, footers, mission and battle text. `size.x` sets both glyph quad width and advance
  (`size.x / cell`), independent of `size.y`, so narrowing `size.x` squeezes a string with no other change.
  Proportional: advance = PGF advance (26.6) at `glyph+0x30`. A space advances half the size
  (**7 px at size 14, not the 5 in docs/widths.tsv**). It draws left to right from `pos` and never clips.
- `0x17868` is a shared widget that calls `draw` at `0x17934` for most lists (command, weapon, skill, item
  popup). Those are told apart by `pos.x` and the widget's own caller.
- Dialogue and narration use other classes (vtables at `0x38e040`, functions `0x191440`, `0x18fe4c`,
  `0x192b6c`, `0x195178`). The patch does not touch them.
- Font object: vtable at `obj+0x38`; `+0x40` returns the font (`+0` proportional flag, `+0x3c` cell width),
  `+0x80` glyph index of a character, `+0x90` glyph info.
- Centred lists take `left = centre - count * size / 2`, with `count` from `0x1a6ddc` (characters, so English
  is placed as if each letter were 14 px). 14 call sites.

## Patch (tools/enginepatch.py, not yet in the build)

- Hook on `0x18ec68`: for a call site in `SITES` and an all-ASCII string wider than its cell,
  `size.x *= max(0.6, cell / width)` (widest line of a multi-line string).
- `0x1a6ddc` returns `round(width at size 14 / 14)`, so centred lists use the real width.
- Code sits in `0x1894f4..0x189ad0` (unreferenced functions, no relocation entry inside). Position
  independent, relocation table unchanged.
- Nothing calls `apply()` yet: `tools/insert.py` must call it on the ELF before signing.

## Limits for translators

`natural` = string width at size 14 (docs/widths.tsv, space = 7). Longest natural width that fits after
squeezing = box / 0.6 * 14 / drawn size. Without the patch it is box * 14 / size. A box only gets the larger
figure if its row says the call site is known **and** the status line above says proven.

| box | px | size | call site (pos.x) | natural max at 0.6 |
|---|---|---|---|---|
| mission (list) | 202 | 12 | 165120 (77) | 393 |
| mission (title bar) | 202 | 14 | 1645a0 (104) | **336, use this for titles** |
| mission-status | 132 | 12 | 164e1c (328) | 256 |
| mission-prompt | 138 | 14 | 165208 (334) | 230 |
| mission-summary (+client, reward, condition: one string) | 390 | 14 | 164be8 (72) | 650, per line |
| mission-label | 40 | 14 | 1649d8 (16) | 66 |
| name (crew tab) | 104 | 14 | 17934 (48) | 173 |
| inventory | 134 | 14 | 17934 (84) | 223 |
| command | 112 | 14 | 17934 (30) | 186 |
| card | 80 | 14 | 17934 (45), shares pos with the item list | 133 |
| skill | 216 | 14 | 81384 (39), 17934 (113) | 360 |
| skill-use (centred) | 96 | 14 | 17934 (154) | 160 |
| skill-value (right aligned) | 58 | 14 | 17934 (290, 406) | 96 |
| weapon-type (right aligned) | 40 | 14 | 17934 (155) | 66 |
| equipment-heading | 228 | 14 | 17934 (189) | 380 |
| item-action | 80 | 14 | 17934 (244) | 133 |
| prompt | 170 | 14 | 5e4e8 (4) | 283 |
| style | 50 | 14 | 84434 (308), 84684 (379) | 83 |
| personal | 112 | 14 | 81834 | 186 |
| hub (centred) | 82 | 14 | 5e3f8 | 136 |
| system (centred) | 82 | 14 | 16df00 | 136 |
| option (centred) | 72 | 14 | e5ee0, e5fd4, e60c8 | 120 |
| label, material, quantity | 118 to 170 | 14 | eb91c (300) | box / 0.6 |
| battle | 408 | 14 | 1db8b0 (44) | 680 |
| dialogue, narration | 356 | - | not patched | unchanged |
| speaker, ship-type, frame, reward (alone), client (alone), rank, outside, party, position, party-line, location, slot, save, save-place, save-slot, notice, map-intro, briefing, weapon list outside the shop | | | **call site not found: unverified, assume no squeeze** | box only |
| footer, description, detail | 408 to 450 | 14 | 5e574, 17934 (12), multi-line, fits already | box only |
