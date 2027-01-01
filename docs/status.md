# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Published 2027-01-01:** v1.0 on GitHub (repo now public, D19):
  <https://github.com/mtlgames/kyoukai-senjou-no-horizon-portable-en/releases/tag/v1.0>. Uploaded zip SHA-1
  `875a8dbf2e03d65396ba0d43c95f9c2b2f0bf1ac`, downloaded again and compared.
  - Disk cleaned afterwards with the skill's `clean.py`: `build/`, the emulator and xdelta3 in `tools/`, and most of
    `work/` are gone. Kept: `rom/`, `release/`, `work/states`, `work/tl`, `work/review` and the QA records. Before the next
    release, fetch the tools again (`fetch_emu.py`, versions in `AGENTS.md`).
  - After v1.0: `build.prepare()` makes `work/EBOOT.ELF` and `work/unpacked` from the dump when missing (a clean clone
    could not build before). A clean clone gives the v1.0 ISO byte for byte in 7 minutes and passes `tools/check.py`.
- **Phase:** 9. Release passed 2027-01-01 (v1.0 built and verified).
  - Final release ISO: `build/horizon-portable_en.iso` (`1,520,422,912` bytes, SHA-1 `7a50d6462dcf5a5f09d218f12337ecb402a2393a`; deterministic rebuild).
  - Release artifacts (local, gitignored): `release/HorizonPortable_EN_v1.0.xdelta` (21.7 MB; re-applied to clean original and byte-compared; `patchaudit.py` ok: 0.0 MB verbatim original data, signed `~PSP` `EBOOT.BIN`, 33.2 MB carried per D18) and `release/HorizonPortable_EN_v1.0.zip` (`HorizonPortable_EN_v1.0.xdelta` + filled `README.txt`).
  - `python -X utf8 tools/release.py --version 1.0 --force` exited 0 across all gates: `build`, `tests` (all 14 `tools/check.py` checks), `smoke` (2.6 s, 2,424 frames), `jp_left` (`disccheck.py`, 3,775 members, 0 problems), `qa_gate` (2,951/2,951 visual QA sheets ok + 62/62 story chapters ok; 0 scenes in `qa_gate.py scope`), `page_shots` (4 screenshots committed in `docs/screenshots/`), `textcover` (`34,026/35,538` shown, `1,512` waived, 0 failing), `boxes` (0 problems), `polish` (0 unticked in `docs/polish.md` and `docs/bugs.md`), `readme` (0 placeholders), `debug_off`, `patch`, `re-apply`, `audit`, `zip`.
  - Agent playtesting (6 playtester subagents across Chapters 1-8, all 5 tutorial battles, all Hub facilities with stress save, post-game `EV_R000`, school calendar `EV_A100`, port mission `EV_A110`, character event `EV_C001`, plus Save/Load check) found 3 real issues and 1 PPSSPP savestate artifact, all resolved and ticked in `docs/bugs.md`:
    - Battle `SKILL` list popup (`0x1d63d8`) overflow over rank stars/MP fixed in `tools/enginepatch.py` (`76 px` squeeze) and verified on Adele (`fight_d.png`) and Oriotorai's 3-star `All-Purpose Defense` (`fight_d2.png`).
    - Alchemy Room tutorial (`EV_T000_04.bin.json`) orphaned `+` wrap fixed (`Attack Spread+,` / `Attack Count Spread+,`) and verified in `work/qa/tour/EV_T000_04/sheet_00.png`.
    - Alchemy Enhancement heading (`EBOOT.ELF:309D54`) improved from `"Orb in Synthesis"` to `"Attached Orbs"` and verified in `work/qa/menus/alc_b.png`.
    - Final story review (`claude:claude-sonnet-5-6`) on `61_notices_and_tutorials_ev_p_ev_t` caught and fixed 52 `EV_P026/034/042/050_*_01` weapon-production notices (`得手の多いもの` -> `"many are adept with these"`), re-toured and verified 52/52 ok in visual QA.
    - `EV_R000_00` blank boxes after line 1 confirmed as a PPSSPP cross-process savestate font artifact (all 70 pages, 83/83 strings render cleanly in cold-boot single-process run).
  - Visual QA: all 2,951 contact sheets across 1,680 event scenes (including all branches, 0 unshown event strings), all stress-filled menu routes (`tools/debug/menus.py`, incl. gameover, daily finances, tutorial victory condition, gallery, options, slots, battle SKILL popup), and all 36 string sweeps (`tools/debug/sweep.py`) have current `ok` verdicts (`qa_gate.py check`: 2,951/2,951 ok, 0 stale, 0 polish lines unticked; `qa_gate.py scope`: 0 scenes to re-tour; unaffected sheets waived for build `7a50d646` after re-touring and `claude:claude-sonnet-5-6` re-reviewing every affected screen).
  - Story gate: all 62 story chapters pass `qa_gate.py check work/qa/story/manifest.tsv work/qa/story/verdicts --polish docs/polish.md` (`62/62` ok) and `tools/batches.py check` passes (`0 unsettled`).
  - Choice/centred boxes: `inkbox.py` passed on `hub_a.png` (all 8 buttons, 0-1 px diff), `system_a.png` (all 6 buttons, 0-1 px diff), and `retire_a.png` (`No` 0 px diff, popup body within 4 px).
  - Graphics: all 204 rows in `gfx/rows.tsv` (155 redrawn, 49 kept per `docs/re/graphics.md` / D5 / D9 / D10 / D17) pass `tools/gfx.py check` and were verified in-game, including the QWERTY keyboard on `ev16_203_02.png`, `gameover.psb`, Tori's `NO` sign and merchant's `LEDGER` portraits, and the English ending credits (`DATA10.DAT`).
  - Page screenshots committed in `docs/screenshots/`: `01-title.png`, `02-dialogue.png`, `03-battle.png`, `04-menu.png`.
  - **Next:** User playtest / real hardware check; bug reports from GitHub issues.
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
  - Real PSP / PS Vita (Adrenaline) hardware check: tested in PPSSPP only (`README.md` notes this).
  - Release patch `MAX_CARRY_MB = 36` (D18): `HorizonPortable_EN_v1.0.xdelta` (21.7 MB) carries 33.2 MB of translation-only content (0.0 MB verbatim original data, signed `~PSP` `EBOOT.BIN`), driven by D3 English credits (`DATA10.DAT`, 9.6 MB), D5/D10 redrawn CGs/BGs (`DATA05.DAT`, 10.3 MB), UI/portraits (`DATA04/03/06.DAT`, 4.6 MB), signed `EBOOT.BIN` (4.4 MB), and 35,538 translated strings (`DATA02/07.DAT`, 4.4 MB). Compressing modified PACK entries could shrink the patch further if desired.
  - Keyboard input in the windowed emulator (`tools/ppsspp/`) is unverified, because testing it takes over the screen.
    Press Space (Start) on the title once.
  - Title wording: the project uses "Horizon in the Middle of Nowhere" (D9); the game's own logo says "on".
  - In-picture lettering: everything legible is redrawn in English, shop signs, the England seal and the prayer ribbons
    included (D10). Kept: illegible scribbles (GGU_185_a, BG22_098), the partial strokes at the edge of BG09_108, and the
    game's logo (D5, D9). `gfx/rows.tsv` lists every kept picture with its reason.
