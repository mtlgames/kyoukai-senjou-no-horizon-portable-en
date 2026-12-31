# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 8. QA in the emulator: in progress. Phase 7 passed again 2026-12-30 (its whole check exits 0).
  - All 1,680 event scenes are toured and reviewed. A rebuild needs only the scenes whose text changed: run
    `tour.py --sheets` first (it renews `build/text.tsv`), then `qa_gate.py scope`. Two runs of one build differ in pixels
    (the backgrounds move), so a changed sheet hash alone means nothing.
  - `tools/debug/menus.py` plays the menus, now also a mission's System menu, its results, the next morning and the end of a
    skill carry-over. `tools/debug/sweep.py` feeds every other string to the screen that draws it; `talk0..3` are the 5,600
    greetings and `intro` the 502 mission briefings (both take `--resume`).
  - **Left, in this order** (2026-12-31):
    1. New sweep routes for the last 69 strings of the executable: `page range leader status port spell` ran through and
       their text fits. `cells party carry` had wrong routes, corrected; run them again if `work/qa/sweeps/<name>/shown.txt`
       is missing (same for `kind system`). Fix what they show first: any code, font or graphics change makes every sheet
       stale.
    2. Build (the ISO in `build/` is older than the portraits), then on that one build `tour.py`, `menus.py`, every `sweep.py` name (`talk0..3` in four processes), then
       `sweep.py --cover`, `textcover.py work/qa/cover build/strings.tsv --waive docs/text_unshown.tsv`, `qa_gate.py init`
       with `--build`, codex verdicts (`vqa.py`), and the gate.
    3. The old open issues in `work/qa/verdicts` about names (K.P.A.Italia, Lord Wadatsumi, Stored Rice, Spell Array) are
       from sweeps older than the fix or than the glossary row. The game's own look, same in Japanese: portraits over the
       ship names of the council room, the highlight over "SOUND-VOICE", letters that touch the row frames of the gallery.
  - Sheets made before 2026-12-31 09:00 can hold empty message boxes (17 scene pages, every fifth greeting): the test for
    text on the page took a corner of the frame for a letter. Fixed in `tour.py` (`ROWS`) and `sweep.py` (`play_talk`).
  - Portraits (DATA06) were never surveyed: two signs in Japanese, redrawn (`tools/gfx_portraits.py`), not yet seen in the
    game: `tour.py EV_A004_00_3_00` shows the seal on Tori's sign.
  - The infirmary was cut from the original (its hub description is empty), so its words never show. The game takes a
    mission's title from `mission.dat`; the copies in the `.map` files are never drawn, their briefings are.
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
