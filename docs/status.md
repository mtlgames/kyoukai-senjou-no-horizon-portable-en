# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 8. QA in the emulator: not started. Phase 7 passed 2026-12-29 (check green, smoke boot passed; the party
  menu overflow is fixed, `tools/debug/drawsites.py` finds the draw call of any screen's text).
- **Phase 7 rework 2026-12-29** after a failed harness review (5 Important, 1 minor, all fixed): `%s` widths come from
  their real value sets (`tltext.ARGS`), stored rows are checked as stored, squeezed strings must be ASCII, the skill
  info panel is two rows and squeezed (new site, seen in PPSSPP, as was the `[Low]` heading), and `tools/check.py` now
  builds a temporary ISO and runs `disccheck.py --fresh` (every byte accounted; Japanese left pinned in
  `docs/jp-kept.tsv`; refresh with `tools/jpcheck.py ISO PLAIN_ELF --write`, then give new rows a reason).
- **For phase 8:** skill-use / skill-value cells are centred by the caller, so the squeeze patch misses them
  ("Combat, Gatheri" clipped; `docs/re/textdraw.md`). About 900 battle lines now break for the widest actor name, so
  check how they read with short names. `1CXB` reward label call site unidentified. The `%s` value classes of titles,
  dates and the achievement log are assumptions.
- **Phase 6 passed again 2026-12-29** after a second failed harness review; its five Important findings are settled.
  `tools/batches.py check` now also fails on a batch without a report, on an unruled Critical or Important finding
  (`tools/review.py gate`; rulings in `docs/review-rulings.tsv`), on one Japanese name with two English wordings in the
  same kind of window, and on a battle plate that differs from its skill's name without saying so. The story chapters have
  a codex `ok` on their current text (changed ones read with `review.py story --final`). `gfx.py check` also fails on a
  battle plate sheet older than `gfx/plates.tsv`. `docs/polish.md` is fully ticked; a note kept as it was says why.
- **Credits:** the ending movie is redrawn in English (`gfx/credits.tsv`, `tools/gfx_credits.py`, `docs/re/graphics.md`) and
  plays to the end in PPSSPP. Names marked `?` were read from the kanji alone (D15).
- **Text how-to:** `tools/batches.py` (check, fix, lint, pairs, chapters; text format in `tools/tltext.py`: 4-letter keys,
  identical strings share one entry, the tool wraps by pixel width). A fix is a `key<TAB>English` file for
  `batches.py fix FILE --since none`. Afterwards run `batches.py chapters` and `qa_gate.py init` on the story manifest,
  because a changed chapter loses its verdict. A review note about a *speaker label* must go to the label's own key, never
  to the line's (02MF was overwritten that way once). Briefs in `docs/*-brief.md`, voices in `docs/style-reference.md`.
- **English build:** `tools/build.py` makes `build/horizon-portable_en.iso` with text, graphics, moved EBOOT strings and the
  squeeze patch. The ISO in `build/` has the final text: disc check 0 problems; two scenes played on it in PPSSPP, where the
  "Bandit Shrine Maiden" speaker plate and the prayer ribbons of ev25_130_02 look right (2026-12-29). Hub, system, council,
  shop and inventory screens looked right on an earlier build, except that "Commander" sits tight against its frame on the
  character screen. Not seen in the game yet: the "Enhancement Orb Attribute:" heading (squeeze site `0x65734`, position
  read from the code), the ribbons of GGU_053_a, the reworded battle plates, the small job-code strip in ICset.
- **Squeeze patch** (`tools/enginepatch.py`, `docs/re/textdraw.md`): seen working in PPSSPP on the English build in the hub,
  system, outside, party name, mission label, style, personal and item-action lists. Not seen yet: mission titles, options,
  slot, crew name tab, command, ship-type, frame and skill headings. Not covered: `card`; save screens are drawn by the PSP
  firmware. skill-use, skill-value, weapon-type, item detail heading, profile plate and label/material/quantity use guessed
  alignment or limits. Untested on real hardware.
- **Phase 8 tools:** `tools/debug/tour.py` plays event scripts page by page and makes text-box sheets (about 1,680 scripts,
  10,000 pages; resumable; default is every script with English). `EV_T000_*` (tutorials) can hang when swapped in at the
  title: use `tools/debug/marker_tour.py tutorial`. The GPU renderer (`--graphics=directx11`) draws nothing; keep the
  default. `docs/visual-qa-brief.md` and `docs/playtester-brief.md` are the skill's templates, copied but not filled in yet.
  Menu shots in `work/qa/menus/` are from an older build and nobody has reviewed them.
- **Ship slot help** (1C56-1C5S) states the commander-skill rule and lists full skill names, squeezed to 0.55 by the engine
  patch. Check in phase 8 that it is readable. About 40 item, skill and unlock descriptions are shortened to fit.
- **Debug tool:** `tools/debug/warp.py` (187/187, notes `docs/re/debug.md`). Gaps for phase 8: game over and credits not
  reached.
- **Earlier phases:** marker build, extraction and identity build passed (`docs/re/markers.md`, `docs/re/text.md`,
  `docs/boxes.tsv`). `tools/marker.py build` overwrites the English ISO, so rebuild afterwards. Original SHA-1
  `8fd1531be117b55d1873127eaa96dd9019fff2e0`.
- **Waiting on the user:** nothing blocking. Non-blocking:
  - Keyboard input in the windowed emulator (`tools/ppsspp/`) is unverified, because testing it takes over the screen.
    Press Space (Start) on the title once.
  - Title wording: the project uses "Horizon in the Middle of Nowhere" (D9); the game's own logo says "on".
  - In-picture lettering: everything legible is redrawn in English, shop signs, the England seal and the prayer ribbons
    included (D10). Kept: illegible scribbles (GGU_185_a, BG22_098), the partial strokes at the edge of BG09_108, and the
    game's logo (D5, D9). `gfx/rows.tsv` lists every kept picture with its reason.
