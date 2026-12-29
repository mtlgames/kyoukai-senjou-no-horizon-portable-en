# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 7. Insert, fit, check: nearly done. Run its check in `docs/status.json` and flip `passes` if it exits 0. Its
  parts each passed on 2026-12-29, but the whole command has not been run in one go: `tools/check.py` got its lint step
  after its last full run.
- **Phase 6 passed 2026-12-29:** `python -X utf8 tools/batches.py check` exited 0 (26,233 entries, 0 problems, 62 story
  chapters, graphics rows). Story chapters went through five codex rounds. 19 chapters carry a `fixed` verdict: the last
  round's fixes and minor lines were merged and compared old against new in English, not reviewed again.
- **Text how-to:** `tools/batches.py` (check, fix, lint, pairs, chapters; text format in `tools/tltext.py`: 4-letter keys,
  identical strings share one entry, the tool wraps by pixel width). A fix is a `key<TAB>English` file for
  `batches.py fix FILE --since none`. Afterwards run `batches.py chapters` and `qa_gate.py init` on the story manifest,
  because a changed chapter loses its verdict. A review note about a *speaker label* must go to the label's own key, never
  to the line's (02MF was overwritten that way once). Briefs in `docs/*-brief.md`, voices in `docs/style-reference.md`.
- **English build:** `tools/build.py` makes `build/horizon-portable_en.iso` with text, graphics, moved EBOOT strings and the
  squeeze patch. `tools/disccheck.py`: 3,714 members changed, 0 problems, on the final text. The last smoke run was on an
  earlier English build; run it again on this one.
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
- **Ship slot help** (1C56-1C5S) and about 40 item, skill and unlock descriptions were shortened to fit 2 or 3 lines. Ship
  skills there use short names (Bank, Trade, Food). Check in phase 8 that players can match them to the full skill names.
- **Debug tool:** `tools/debug/warp.py` (187/187, notes `docs/re/debug.md`). Gaps for phase 8: game over and credits not
  reached.
- **Earlier phases:** marker build, extraction and identity build passed (`docs/re/markers.md`, `docs/re/text.md`,
  `docs/boxes.tsv`). `tools/marker.py build` overwrites the English ISO, so rebuild afterwards. Original SHA-1
  `8fd1531be117b55d1873127eaa96dd9019fff2e0`.
- **Waiting on the user:** nothing blocking. Non-blocking:
  - Keyboard input in the windowed emulator (`tools/ppsspp/`) is unverified, because testing it takes over the screen.
    Press Space (Start) on the title once.
  - Title wording: the project uses "Horizon in the Middle of Nowhere" (D9); the game's own logo says "on".
  - In-picture lettering: messages get redrawn, shop signs stay Japanese (D10).
