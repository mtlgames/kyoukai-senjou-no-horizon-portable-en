# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 5. Engine spike and marker build, not started.
- **Extraction:** Phase 4 passed on 2026-12-29. `python -X utf8 tools/extract.py check` verified 152,988
  fields (2,546,971 payload bytes) against the original ISO and pinned plain `work/EBOOT.ELF`.
  63,977 rows in `script/`, 3,233 JSON documents, zero hex escapes. See `docs/re/text.md` for the
  formats, aliases and status flags. The full unmasked member scan is in `work/textscan.tsv`.
- **Identity build:** Phase 3 passed on 2026-12-29. `python -X utf8 tools/build.py --identity` rebuilt DATA01-08
  including nested PACKs and compared the whole ISO byte for byte (508.4 s). `build/horizon-portable_en.iso`
  is still Japanese, SHA-1 `8fd1531be117b55d1873127eaa96dd9019fff2e0`. PPSSPP cold boot reached NEW GAME / LOAD
  in 2,424 frames (10.8 s, `work/qa/smoke/final.png`). Resized archives still need a phase 5 in-game test.
- **Debug tool:** `tools/debug/warp.py` (187/187, notes `docs/re/debug.md`). Gaps for phase 8: game over and credits not
  reached; script rows cover the first script of each group only.
- **Done:** repo wired; headless PPSSPP boots the original to the title menu (`tools/routes/boot.txt`). Recon:
  `docs/re/` (PACK, EBOOT, script format, graphics survey). Tools: `tools/pack.py` (unpack all DATA01-08),
  `tools/psb.py` (UI textures), `tools/gim2png.py`. `work/unpacked/`, `work/gim/`, `work/gimset/` are rebuildable.
- **Next:** Set the phase 5 width check in `docs/status.json`. Identify the font and measure each group in-game.
  Build and cold boot markers, including resized PACKs. Preserve lookup keys (especially matching CSVB headers
  and EBOOT strings), test which table copies load, and split speakers, dialogue and other boxes before batching.
- **Initial classification:** 34,076 todo, 16,225 review, 10,958 data, 2,718 unreferenced. These are source
  rows, including repetitions. Visibility, fields selected by code and text drawn as graphics still need QA.
- **Open bugs:** none.
- **Waiting on the user:** nothing blocking. Non-blocking:
  - Keyboard input in the windowed emulator (`tools/ppsspp/`) is unverified, because testing it takes over the screen.
    Press Space (Start) on the title once.
  - Title wording: the project uses "Horizon in the Middle of Nowhere" (D9); the game's own logo says "on".
  - In-picture lettering: messages get redrawn, shop signs stay Japanese (D10).
