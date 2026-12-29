# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 6. Translate, in progress.
- **Phase 6 how-to:** `tools/batches.py` (split, check, merge, fix, pairs, chapters; text format in `tools/tltext.py`: 4-letter
  keys, identical strings share one entry, the tool wraps by pixel width). `tools/compose.py` builds gear and skill names,
  battle log lines and effect lists from `script/parts.tsv`. `tools/review.py` runs codex reviews and turns reports into fix
  files. `tools/scenes.py NAME` prints a scene with speakers. Batches: b001-b003 names, b004-b100 dialogue in story order,
  b101-b131 system text, p001-p009 parts. Briefs in `docs/*-brief.md`, voices in `docs/style-reference.md`.
  To resume: `ls work/tl/b*.out.tsv` against `b???.tsv` shows untranslated batches, `work/review/*.report.md` reviewed ones.
- **Width overflow:** about 1,040 composed list names and some speaker plates are wider than their cell in full words. An
  engine change (squeeze wide list text) is being built: `docs/re/textdraw.md`, `tools/enginepatch.py`.
- **Marker build:** Phase 5 passed 2026-12-29. `python -X utf8 tools/marker.py check` exited 0.
  35,553 IDs, 50 measured groups, boxes.py 0 problems. See `docs/re/markers.md`, `docs/boxes.tsv`,
  `docs/fonts.md`. The disposable `build/horizon-portable_en.iso` (SHA-1
  `16db6f3964defbbcc5d0ed14d15a730659458a62`, build 14.5 s) passed PPSSPP cold smoke, 2,424 frames
  in 262.6 s, and loaded the enlarged archives, signed EBOOT, menus, mission, battle and save data.
  Proof frames and states live in `work/qa/marker/`. The ISO deliberately stresses overflow. It is
  unsuitable for play. `tools/build.py` still makes the identity image. Use `tools/marker.py build`
  to restore the marker image, and adapt `tools/insert.py` for English insertion later.
- **Extraction:** Phase 4 passed on 2026-12-29. `python -X utf8 tools/extract.py check` verified 152,988
  fields (2,546,971 payload bytes) against the original ISO and pinned plain `work/EBOOT.ELF`.
  63,977 rows in `script/`, 3,233 JSON documents, zero hex escapes. See `docs/re/text.md` for the
  formats, aliases and status flags. The full unmasked member scan is in `work/textscan.tsv`.
- **Identity build:** Phase 3 passed on 2026-12-29. `python -X utf8 tools/build.py --identity` rebuilt DATA01-08
  including nested PACKs and compared the whole ISO byte for byte (508.4 s). Original SHA-1
  `8fd1531be117b55d1873127eaa96dd9019fff2e0`.
- **Debug tool:** `tools/debug/warp.py` (187/187, notes `docs/re/debug.md`). Gaps for phase 8: game over and credits not
  reached; script rows cover the first script of each group only.
- **Done:** repo wired; headless PPSSPP boots the original to the title menu (`tools/routes/boot.txt`). Recon:
  `docs/re/` (PACK, EBOOT, script format, graphics survey). Tools: `tools/pack.py` (unpack all DATA01-08),
  `tools/psb.py` (UI textures), `tools/gim2png.py`. `work/unpacked/`, `work/gim/`, `work/gimset/` are rebuildable.
- **Next:** Set the phase 6 check in `docs/status.json`. Prepare batches from `marker.catalogue()`,
  including ASCII speakers and every layout per ID. Keep script tags and printf arguments. Pre-wrap for
  the stock proportional font and enforce centered cell counts too. Use the skill's translation,
  graphics and review instructions. The battle plates need the low nibble masks from `tools/plate_scan.py`.
- **Initial classification:** 34,076 todo, 16,225 review, 10,958 data, 2,718 unreferenced. These are source
  rows, including repetitions. Visibility, fields selected by code and text drawn as graphics still need QA.
- **Open fit and QA work:** Stress IDs intentionally clip in centered lists and overlap in composite
  fields. Keep RE6 and party line breaks, check expansions, and plan EBOOT relocation where needed.
  The gate covers the catalogued groups. Some late-game EBOOT uses have provisional label/detail
  assignments. Check them in context. Track the remaining confirmation and gender icons in the survey.
- **Waiting on the user:** nothing blocking. Non-blocking:
  - Keyboard input in the windowed emulator (`tools/ppsspp/`) is unverified, because testing it takes over the screen.
    Press Space (Start) on the title once.
  - Title wording: the project uses "Horizon in the Middle of Nowhere" (D9); the game's own logo says "on".
  - In-picture lettering: messages get redrawn, shop signs stay Japanese (D10).
