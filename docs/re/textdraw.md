# Text drawing and the squeeze patch

Addresses are module addresses (RAM = 0x08804000 + address, ELF file offset = address + 0xC0).

**Status: proven in PPSSPP on the signed English build** (`tools/build.py` path, cold boot): the patch is in
RAM and squeezes the sites marked "English" below; dialogue and speaker plate draw as before. Not tested on
real hardware.

## Space width

- **Dialogue: 4.6 px** (measured on screen: `|`, `| 10 spaces |`, `| 20 spaces |` put the second bar at
  x 60, 106, 152, so 46 px per 10 spaces). `docs/widths.tsv` says 5, which is safe for wrapping. Narration
  was not measured separately.
- **Menu draw (`0x18ec68`): half the drawn size, 7 px at 14** (code at `0x18eef0`; the hook uses the same
  rule). Count menu spaces as 7, not 5.

## Draw path

- `0x18ec68` `draw(obj, str, float pos[2], colour, float spacing[2], float size[2])`: menus, lists, footers,
  mission and battle text. `size.x` sets glyph quad width and advance (`size.x / cell`, cell = 19),
  independent of `size.y`, so narrowing `size.x` squeezes a string and nothing else. Advance = `glyph+0x30`
  (26.6). It draws left to right from `pos` and never clips. A glyph not preloaded by `0x19ec28` is skipped.
- `0x17868` is a shared widget that calls `draw` at `0x17934` for most lists. The patch tells them apart by
  the widget's caller (saved at `0x68($sp)`) and `pos.x`.
- Dialogue and narration use other classes (vtables at `0x38e040`: `0x191440`, `0x18fe4c`, `0x192b6c`,
  `0x195178`). Not patched.
- Font object: vtable at `obj+0x38`; `+0x40` returns the font (`+0` proportional flag, `+0x3c` cell),
  `+0x80` glyph index, `+0x90` glyph info.
- Centred text is placed by the caller as `centre - count * size / 2`, `count` from `0x1a6ddc` (characters).

## Patch (tools/enginepatch.py, applied by tools/build.py)

- Hook on `0x18ec68`: for a site in `SITES` and an all-ASCII string wider than its cell,
  `size.x *= max(0.42, cell / width)` (widest line). Centred sites also move right by half of what was saved.
- `0x1a6ddc` returns `round(width / full cell)`, so centred lists use the real width; the hook corrects what the rounding leaves.
- Code in `0x1894f4..0x189ad0`, the `SITES` table in `0x2505e0..0x250d44` (unreferenced functions, no relocation inside).
  Position independent.
- The alchemy room's gear list and orb list are one call (`0x60ed4`, x 70). Their object (`0x24c` of the caller's frame) has the
  tab at +0xd8: 2 = orbs. There only 64 px are free before the icons, so the hook ends the list's own copy of the name before
  " Enhancement Orb".

## Boxes

Longest natural width (size 14, space 7) that the patch fits: `box * 14 / size / scale`. Translators: use
scale 0.55; mission titles, item and skill names and styles may go to the floor, 0.42, beyond which text overflows.

"English" = squeezed on the signed English build. "marker" = squeezed or checked with the patch poked into
the marker image. "site" = draw call identified, squeeze not seen there. "guess" = limit or alignment assumed.

| box | SITES limit | size | draw key | evidence |
|---|---|---|---|---|
| mission (title bar, list) | 212 (measured budget in boxes.tsv: 202; free room 215 / 218) | 14 / 12 | `0x1645a0`, `0x165120` | English (label). **Titles: natural max at 0.55 = 385 (title bar, size 14), 450 (list, size 12)** |
| skill description, info panel: two rows, **no auto-wrap**, a third row lands on the border (tested with injected strings) | 408 | 14 | `0x20dfc`, x 24 | SITE_DETAIL |
| mission-summary (client, reward, condition: one string) | 390 | 14 | `0x164be8` | marker |
| mission-label | 40 | 14 | `0x1649d8` | English |
| mission-status | 132 | 12 | `0x164e1c` | site |
| mission-prompt | 138 | 14 | `0x165208` | site |
| hub (centred) | 82 | 14 | `0x5e3f8` | English |
| system (centred) | 82 | 14 | `0x16df00` | English |
| option (centred) | 72 | 14 | `0xe5ee0`, `0xe5fd4`, `0xe60c8` | site |
| outside (centred) | 112 | 14 | `0x1421c8` | English |
| slot (centred) | 118 | 14 | `0xe9e48` | site |
| party | 150 | 14 | `0x13e568` | English |
| party menu (centred): Change Members, Change Turn Order | 112 | 14 | `0x13aee8` | English |
| party-line, position included | 440 | 14 | `0x13e688` | marker |
| inventory (shop weapon list) | 134 | 12 | `0xedeec`, x 84 | marker |
| name (shop crew tab) | 104 | 10 | `0x1d09c`, x 48 | site |
| name plate on profile screens | 140 | 14 | `0x841e8` | guess |
| command | 112 | 14 | `0xedeec` x 30, `0xb0aac` x 30 | site |
| item list on character screens | 176 | 14 | `0x79dd8`, any other x (45 at rest, less while it slides in) | SITE_ITEMS |
| card (skill list, the same call) | 88: the patch reads the open tab from the list object (`0xd14` of the caller's frame, tab at +0xd8, 2 = skills) | 14 | `0x79dd8`, x 45 | SITE_ITEMS |
| item-action | 80 | 14 | `0x79dd8`, x 244 | English |
| equipment-heading (228 to the frame's corner, 222 clears it) | 222 | 14 | `0x2a678`, x 189 | seen |
| gallery outfits: style (centred by the caller), element | 50, 26 | 12 | `0xd3904`, `0xd3e5c` | seen |
| Style Change: cost line | 298 | 14 | `0xa2674`, x 64 | seen |
| weapon-type (centred by the caller) | 40 | 12 | `0x2a678`, cell 1 | seen |
| skill (detail heading) | 216 | 14 | `0x20dfc` x 113, `0x81384` | site |
| item detail heading | 216 | 14 | `0x7e9e0` | guess (limit) |
| skill-use (centred by the caller) | 96 | 12 | `0x20dfc`, cells 1, 3, 6 | seen |
| skill-value (centred by the caller) | 58 | 12 | `0x20dfc`, cells 2, 4, 5, 7, 8 | seen |
| prompt | 170 | 14 | `0x5e4e8`, `0x16dfe8`, `0x1422bc`, `0x17ad0` x 4 | site |
| style | 48 | 14 | `0x84434`, `0x84684` | seen |
| personal | 112 | 14 | `0x81834` | English |
| slot-help (council footer, 3 lines) | 456 | 14 | `0x17ad0`, x 12 | SITE_CREW |
| crew assignment bonus label | 62 | 14 | `0xb0aac`, x 374 | seen |
| frame list | 136 | 12 | `0xb0aac`, x 24; name under it 164, `0x17ad0`, x 40 | seen |
| cafeteria: command, name | 112, 80 | 14, 12 | `0xbf26c`, x 30, x 62 | seen |
| alchemy room: command, recipe, gear, alchemist | 112, 188, 146, 80 | 14, 12 | `0x60ed4`, x 30, 51, 70, 71 | seen |
| alchemy room: orb popup heading (centred), abilities; recipe heading | 80, 102; 210 | 12 | `0x65100`, `0x65ba8`; `0x17ad0`, x 48 | seen |
| inventory (shop, selling) | 150 | 12 | `0xedeec`, x 56 | seen |
| prompt at the top right (alchemist, donation) | 164 | 14 | `0x17ad0`, x 308 | seen |
| frame name over the crew assignment | 142 | 14 | `0x17ad0`, x 10 | SITE_CREW |
| ship-type | 144 | 10 | `0x17ad0`, x 304 | site |
| frame (and the name above it) | 136 | 12 | `0x17ad0`, x 314 | site |
| label, material, quantity | 170 | 14 | `0xeb91c` | guess (limit) |
| label: 強化玉の属性 over the attribute tags of the orb popup (function `0x64be8`; popup x + 4, tags end at x + 158) | 154 | 12 | `0x65734` | read from the code |
| save, save-place, save-slot | not patchable: the firmware's save dialog draws them | | | - |
| battle unit names, battle message box | not patched | | `0x1d788c`, `0x1db8b0` | - |
| speaker, narration, dialogue | not patched | | dialogue classes | unchanged |
| rank, reward/client alone, location, map-intro, briefing, notice | no site found | | | box only |
| footer, description, condition | multi-line, fit already | | | box only |

The card limit is picked from the open tab; the skill tab itself has not been seen squeezed in game (phase 8).

The skill-use, skill-value and weapon-type cells are centred by the caller (left = centre - bytes * 3 px), so their x
moves with the text. The patch knows them by the list widget's cell number (`0x38` of the widget's frame), undoes that
centring and centres by real width.

The skill panel also shrinks its font by byte count before drawing (`12 - (6 * bytes - 64) / 6 - 1`, from 18 bytes in the
wide cells and 11 in the narrow ones; 19 letters came out 3 px high). `enginepatch.SHRINK` switches those eight tests off.

In battle, the style beside the portrait (`0x1db484`, size 10, centred on x 452), the style on the status panel
(`0x1d2924`, size 8) and the effect names listed there (`0x1d588c`, x 28, size 12, 70 px to the rank star) are squeezed too.

## The shared popup (`0x1586c`)

`open(popup, a1 = mode, a2 = text, a3 = tall, t0, t1)`; `0x159a4` adds the Yes and No buttons, `0x159b4` another page.
14 px a row. Seen in PPSSPP with each caller's own arguments (`work/qa/p7/popup`, `work/qa/p7/gate`).

| Mode | Frame | Text | Rows |
|---|---|---|---|
| 1, a3 = 0 | black band | centred on y 141 | 3 |
| 1, a3 = 1 | black band | centred on y 141; with buttons on y 166 | 5; with buttons 2 |
| 0 | gate, inside x 80..400 | from y 94; with buttons from y 144 | 11; with buttons 7 |

Mode 0 callers: `0x510a8`, `0x51208`, `0xa3af4`, `0xa3c14`, `0xab788`, `0xb50fc`, `0xc6250`, `0xde868`, `0xde8e8`,
`0xde96c`. Their entries are listed in `tltext.WINDOW` (boxes `gate`, `gate-ask`). The text window `0x16f68` at x 12, y 228
(`0xb47b0`, `0xad7e8`) has three rows (box `council-help`).

## Text written by code

Some Japanese is no string at all: the code stores it word by word (`lui`/`addiu`/`sw`): the tutorial's party names, the
warehouse as an owner, three of the Musashi's lines, `勇者`, the two ailments at the clinic, and two switches over the style
name (`0x1d2550`, `0x1db118`, battle screens). `tools/inlinetext.py` finds them in the EBOOT and holds their English;
`tools/jpcheck.py` fails if any is left.
