# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 4. Extract, not started.
- **Identity build:** Phase 3 passed on 2026-12-29. `python -X utf8 tools/build.py --identity` rebuilt DATA01-08
  including nested PACKs and compared the whole ISO byte for byte (508.4 s). `build/horizon-portable_en.iso`
  is still Japanese, SHA-1 `8fd1531be117b55d1873127eaa96dd9019fff2e0`. PPSSPP cold boot reached NEW GAME / LOAD
  in 2,424 frames (10.8 s, `work/qa/smoke/final.png`). Resized archives still need a phase 5 in-game test.
- **Debug tool:** `tools/debug/warp.py` (187/187, notes `docs/re/debug.md`). Gaps for phase 8: game over and credits not
  reached; script rows cover the first script of each group only.
- **Done:** repo wired; headless PPSSPP boots the original to the title menu (`tools/routes/boot.txt`). Recon:
  `docs/re/` (PACK, EBOOT, script format, graphics survey). Tools: `tools/pack.py` (unpack all DATA01-08),
  `tools/psb.py` (UI textures), `tools/gim2png.py`. `work/unpacked/`, `work/gim/`, `work/gimset/` are rebuildable.
- **Next:** Set the phase 4 check in `docs/status.json`. Extract the strings in `docs/re/text.md`, prove
  decode/encode roundtrips and check coverage against the original dump, including EBOOT and non-script tables.
- **Scale for phase 6:** 29,822 script strings (15,283 unique, about 504k Japanese characters) plus about 33k
  characters in EBOOT and the data tables.
- **Open bugs:** none.
- **Waiting on the user:** nothing blocking. Non-blocking:
  - Keyboard input in the windowed emulator (`tools/ppsspp/`) is unverified, because testing it takes over the screen.
    Press Space (Start) on the title once.
  - Title wording: the project uses "Horizon in the Middle of Nowhere" (D9); the game's own logo says "on".
  - In-picture lettering: messages get redrawn, shop signs stay Japanese (D10).
