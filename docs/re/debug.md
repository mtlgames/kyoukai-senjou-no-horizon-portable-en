# Debug tool, save format, script loading

Tool: `tools/debug/warp.py` (`one`, `regen`, `view`, `savecheck`, `list-scripts`), scene list `tools/debug/scenes.tsv`.

## Script loading (verified: every warp uses it)

- `sprintf` at EBOOT vaddr 0x17b958; `SCRIPT>%s.bin` (ra 0x15b7f0) builds every event script's path. Writing another
  name into `a2` there plays that script. Load base 0x08804000.
- The chapter table (vaddr ~0x35A670, `SCRIPT>EV_%s.bin` / `SCRIPT>SPT_%s.bin` at 0x4FF00-0x501B0) picks each day's
  names; not needed for warps.
- A loaded script sits raw in RAM (header `SCPT`, seen at 0x9114f00). Its op-06 operand is added to the script's base
  mod 2^32, so it can point anywhere: the string viewer points it at the PSP scratchpad (verified in the box).

- A swapped event draws its first screen several seconds after the load (white LOADING until then): the `e` route step
  waits for it. "Script is in RAM" alone does not prove the scene is on screen, so read the proof shots.
- `EV_G*` (morning greetings) and `EV_T000_00` hang on LOADING if swapped in at the title. Swap the hub's own
  greeting (`greet:NAME`).
- `regen` waits for shared emulator slots; a full run takes about an hour, unchanged rows are skipped after.
- `SPT_*` are pools of greeting lines picked at run time, not scenes: see their strings with `view`.

## Saves (verified: an edited save loads)

Make plain saves with `tools/debug/plain-saves.ini` (`EncryptSave = False`). Folder `ULJS00543KYP0000`, `GAMEDATA.DAT`
(1,528,320 B): `KYPG`, u32 date 0x20130214, header size 0x20, size 0x1751E0, **CRC32 of 0x20..end at 0x10**. Money
u32 at 0x58 and 0x70 (PARAM.SFO's detail text repeats it). `tools/debug/save.py` edits and reseals.

## Screens

- Title: circle confirms (Japanese console config). NEW GAME asks to skip the tutorial (up, circle = skip).
- After the skip: hub (本日の活動): 校外, 所持品, 購買, 錬金室 | 食堂, 生徒会室, 教室, 何もしない; square = system
  (キャラ情報, セーブ, オプション, ロード). Each first visit plays a tutorial script `EV_T000_0x`.
- Script name groups: `A000`-`A110` story days, `G001`-`G020` + `SPT_G` morning greetings, `C001`-`C020` character
  events, `P000`-`P057` and `R000`-`R018` 武蔵's achievement notices (mission counts, sales, ranking),
  `T000` tutorials.

## Not reachable yet

- Game over (`MENU>gameover.psb`, vaddr 0x4d834): called only by the mission-end handler (0x4c9b4) after a lost
  battle. Calling it from elsewhere crashes. Graphic only. Lead for phase 8: mission state machine 0x4ab98 (jump
  table 0x308440, state from 0x127fc8; state 0 = mission end), game over when 0x12841c and 0x128364 both return 0.
  Not tried to completion: the battle must end first (card selection does not advance on circle alone).
- Staff credits: the ending movie `DATA10.DAT` (`docs/re/graphics.md`, Credits). No route reaches it in
  the game; to watch it, put it in the opening's slot (same section).
- Menus that need progress (alchemy without an alchemist only shows its message; classroom is evening only).
