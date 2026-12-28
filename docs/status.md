# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 3. Identity build, not started (phase 2 done 2026-12-29: `warp.py regen` 187/187). No build yet.
- **Debug tool:** `tools/debug/warp.py` (notes `docs/re/debug.md`). Gaps for phase 8: game over and credits not
  reached; script rows cover the first script of each group only.
- **Done:** repo wired; headless PPSSPP boots the original to the title menu (`tools/routes/boot.txt`). Recon:
  `docs/re/` (PACK, EBOOT, script format, graphics survey). Tools: `tools/pack.py` (unpack all DATA01-08),
  `tools/psb.py` (UI textures), `tools/gim2png.py`. `work/unpacked/`, `work/gim/`, `work/gimset/` are rebuildable.
- **Next:** phase 3: identity build (unpack/repack DATA01-08 and the ISO byte-identical, `tools/build.py`); set the
  phase 3 check in `docs/status.json`.
- **Scale for phase 6:** 29,822 script strings (15,283 unique, about 504k Japanese characters) plus about 33k
  characters in EBOOT and the data tables.
- **Open bugs:** none.
- **Waiting on the user:** nothing blocking. Non-blocking:
  - Keyboard input in the windowed emulator (`tools/ppsspp/`) is unverified, because testing it takes over the screen.
    Press Space (Start) on the title once.
  - Title wording: the project uses "Horizon in the Middle of Nowhere" (D9); the game's own logo says "on".
  - In-picture lettering: messages get redrawn, shop signs stay Japanese (D10).
