# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 1. Research and recon, not started (phase 0 done 2026-12-28). No build yet.
- **Done:** repo wired (hooks, `rom.sha1`, instructions, decisions); headless PPSSPP boots the original to the title menu
  (`tools/routes/boot.txt`).
- **Next:** phase 1. Leads, none proven yet: the game data is `PSP_GAME/USRDIR/DATA01.DAT` to `DATA10.DAT` (845 MB in all;
  the first three checked start with `PACK`, a u32, then bytes that look masked); `BOOT.BIN` starts with zeros, so decrypt
  `EBOOT.BIN` (`~PSP`). The boot notice, loading ticker and title copyright line are Japanese: rows for the graphics survey
  unless they turn out to be font text.
- **Open bugs:** none.
- **Waiting on the user:** nothing blocking. Non-blocking:
  - Keyboard input in the windowed emulator (`tools/ppsspp/`) is unverified, because testing it takes over the screen.
    Press Space (Start) on the title once.
  - Title wording: the project uses "Horizon in the Middle of Nowhere" (D9); the game's own logo says "on".
