# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 9. Release: ready to start. Phase 8 passed 2027-01-01.
  - Current English ISO: `build/horizon-portable_en.iso` (built from `script/`, `gfx/out/`, and `enginepatch.py`; passes `tools/check.py`, `tools/batches.py check`, `tools/disccheck.py`, and smoke test `emu.py --smoke`).
  - Visual QA: all 2,951 contact sheets across 1,680 event scenes (including all branches, 0 unshown event strings), all stress-filled menu routes (`tools/debug/menus.py`, incl. gameover, daily finances, tutorial victory condition, gallery, options, slots), and all 36 string sweeps (`tools/debug/sweep.py`) have current `ok` verdicts (`qa_gate.py check`: 2,951/2,951 ok, 0 stale, 0 polish lines unticked; `qa_gate.py scope`: 0 scenes to re-tour).
  - Text coverage: `textcover.py work/qa/cover build/strings.tsv --waive docs/text_unshown.tsv` passes (`34,026/35,538` shown, `1,512` waived, `0` failing).
  - Story gate: all 62 story chapters pass `qa_gate.py check work/qa/story/manifest.tsv work/qa/story/verdicts --polish docs/polish.md` (`62/62` ok).
  - Choice/centred boxes: `inkbox.py` passed on `hub_a.png` (all 8 buttons, 0-1 px diff), `system_a.png` (all 6 buttons, 0-1 px diff), and `retire_a.png` (`No` 0 px diff, popup body within 4 px).
  - Graphics: all 204 rows in `gfx/rows.tsv` (155 redrawn, 49 kept per `docs/re/graphics.md` / D5 / D9 / D10 / D17) pass `tools/gfx.py check` and were verified in-game, including the QWERTY keyboard on `ev16_203_02.png`, `gameover.psb`, Tori's `NO` sign and merchant's `LEDGER` portraits, and the English ending credits (`DATA10.DAT`).
  - **Next (Phase 9):** write `tools/release.py` (from `$SKILL/assets/release.py`), fill `docs/playtester-brief.md` and run agent playtesters across every chapter on the release candidate (filing/fixing reports in `docs/bugs.md`), capture and commit the 4 project-page screenshots in `docs/screenshots/`, update `README.md` with base ROM hashes and PPSSPP-only testing note, and verify `tools/release.py --version 1.0` exits 0 (do not run `gh release create` or change repo visibility).
  - Note: two runs of one build can differ slightly in pixels on moving backgrounds; always run `tour.py --sheets` before `qa_gate.py scope` after any rebuild.
  - Emulators crawl when other projects compile: check the load before calling a job hung.
- **Phase 7 rework 2 (2026-12-30)** after harness review 3 (5 Important), each settled:
  - Skill panel cells are known by the list widget's cell number and centred by real width; the game's own font shrinking
    there is switched off (`enginepatch.SHRINK`). "Combat, Gathering" and "Enemy Party" fit in PPSSPP.
  - Rows are always the measured ones; a long Japanese text grants none. Windows measured with each caller's own
    arguments (`tltext.WINDOW`, `docs/boxes.tsv`, `docs/re/textdraw.md`): the gate popup is 312 px wide, not 430.
  - Player-named characters count as six full-width letters, and titles, rank, skill and ailment values come from what the
    code passes.
  - `docs/jp-kept.tsv` lists every string left in Japanese with the places that point at it and a reason.
  - `tools/membercheck.py` checks members without using the inserter, and every ISO write is logged and compared.
- **Found on the way:** Japanese that code writes as constants (battle style names, tutorial party names, the warehouse as
  an owner, three of the Musashi's lines, clinic ailments). `tools/inlinetext.py` replaces it and `jpcheck.py` watches it.
- **For phase 8:** see on screen what was only read from the code: the synthesis popup's material lists (squeezed to
  154 px), the clinic ("KO, right?", "Petrification, right?"), the Musashi's three lines and the warehouse label. About 900
  battle lines break for the widest actor name, so check how they read with short names. `1CXB` reward label call site
  unidentified.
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
  slot, crew name tab, command, ship-type, the card's skill tab, frame and skill headings. The battle status panel's effect list is squeezed to 70 px and
  seen in PPSSPP ("Negotiation Attack+" ends before the star). Save screens are drawn by the PSP firmware. Item detail
  heading, profile plate and label/material/quantity use guessed alignment or limits. Untested on real hardware.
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
