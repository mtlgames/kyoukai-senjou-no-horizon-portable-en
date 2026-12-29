# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 7. Insert, fit, check: not taken up again after the phase 6 rework of 2026-12-29. Fix the open bug below, then
  run the check in `docs/status.json`.
- **Phase 6 passed again 2026-12-29** after a second failed harness review; its five Important findings are settled.
  `tools/batches.py check` now also fails on a batch without a report, on an unruled Critical or Important finding
  (`tools/review.py gate`; rulings in `docs/review-rulings.tsv`), on one Japanese name with two English wordings in the
  same kind of window, and on a battle plate that differs from its skill's name without saying so. The story chapters have
  a codex `ok` on their current text (changed ones read with `review.py story --final`), except chapter 06: codex's last
  read wants "provisional" in 045T, which does not fit with the rest of the line. The agent overruled it; the reason is in
  the verdict file. `docs/polish.md` is fully ticked; a note kept as it was says why.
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
- **Open bug (phase 7):** in Party Formation > the party's menu, "Change Members" and "Change Turn Order" run past their
  buttons: the squeeze patch does not cover that menu's draw call.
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
