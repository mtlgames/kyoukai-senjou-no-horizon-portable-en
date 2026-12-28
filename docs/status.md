# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 2. Debug tool, not started (phase 1 done 2026-12-28). No build yet.
- **Done:** repo wired; headless PPSSPP boots the original to the title menu (`tools/routes/boot.txt`). Recon:
  `docs/re/` (PACK, EBOOT, script format, graphics survey). Tools: `tools/pack.py` (unpack all DATA01-08),
  `tools/psb.py` (UI textures), `tools/gim2png.py`. `work/unpacked/`, `work/gim/`, `work/gimset/` are rebuildable.
- **Next:** phase 2: warp to any scene. Leads: scripts are `SCRIPT>EV_%s.bin` / `SPT_%s.bin` (EBOOT vaddr ~0x308980),
  so hooking the script name load could play any event; EBOOT still holds debug lists (`debug_*.lst`).
- **Scale for phase 6:** 29,822 script strings (15,283 unique, about 504k Japanese characters) plus about 33k
  characters in EBOOT and the data tables.
- **Open bugs:** none.
- **Waiting on the user:** nothing blocking. Non-blocking:
  - Keyboard input in the windowed emulator (`tools/ppsspp/`) is unverified, because testing it takes over the screen.
    Press Space (Start) on the title once.
  - Title wording: the project uses "Horizon in the Middle of Nowhere" (D9); the game's own logo says "on".
  - In-picture lettering: messages get redrawn, shop signs stay Japanese (D10).
