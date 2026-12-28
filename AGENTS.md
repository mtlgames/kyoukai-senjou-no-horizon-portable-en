# Horizon in the Middle of Nowhere Portable (境界線上のホライゾン PORTABLE, PSP, ULJS-00543) English translation

Skill: translate-retro-game; `python tools/skill.py` prints its folder. Read its SKILL.md before ROM, text or QA work. `"$(python tools/skill.py)"` works in bash and PowerShell; never paste a `plugins/cache/<hash>` path.

## Commands (run from repo root)
- Clone setup: `git config core.hooksPath tools/hooks`
- Build:    `python -X utf8 tools/build.py`  -> `build/horizon-portable_en.iso` (checks `rom.sha1` first). Use `--identity` for a full unedited rebuild and byte comparison.
- Markers: `python -X utf8 tools/marker.py build` / `check` (phase 5 measurements and tours in `docs/re/markers.md`).
- Check:    `python -X utf8 tools/check.py`  (tests + lint; the pre-commit hook runs this)
- Smoke:    `python -X utf8 tools/skill.py emu.py build/horizon-portable_en.iso --out work/qa/smoke --route tools/routes/boot.txt --smoke --timeout 3600`
- Release:  `python -X utf8 tools/release.py --version X.Y` (patch + verify; never publish without the user; written in phase 9)
- Clean:    `python -X utf8 tools/skill.py clean.py` (published projects: lists rebuildable/downloadable files; `--yes` deletes)

- Debug: `python -X utf8 tools/debug/warp.py one <scene|EV_name>` / `regen` / `view FILE:OFF..` (notes: `docs/re/debug.md`)

## Paths
- Original: `rom/Kyoukai Senjou no Horizon Portable.iso` (gitignored; SHA-1 in `rom.sha1`, checked by `tools/check_rom.py`).
- Emulator: headless PPSSPP QA fork `qa-4`, one install per machine in `%LOCALAPPDATA%/translate-retro-game/ppsspp-headless/` (`fetch_emu.py ppsspp-headless`); windowed PPSSPP v2.0.2 in `tools/ppsspp/` (URL in its `SOURCE.txt`). `tools/xdelta3/` v3.1.0. No Lua on PSP: debug tools are Python over `psp.py`'s WebSocket.
- Text: `script/`. Glossary: `glossary.md`. RE notes index: `docs/re/README.md`. Fonts and their licences: `docs/fonts.md`. Savestates: `work/states/`. Proof shots: `work/qa/shots/`; `docs/screenshots/` holds only the 4 project-page images.

## Rulings
- Edit source files (.py .lua .asm .tbl .json) only with the file-edit tool; scripts here read and analyse, never `.replace()` and write back.
- Subagents: use the plugin's agent types (translator, reviewer, visual-qa, playtester, graphics) as `translate-retro-game:<type>` (Claude Code), `.codex/agents/` (Codex) or `.opencode/agents/` (opencode), never general-purpose.
- The user's decisions, with the options and reasons: `docs/decisions.md`. Read it before asking the user anything; add each new ruling there the same session.
- Player bug reports: GitHub issues (`gh issue list --label bug`). Copy the attached save into `work/states/`, reproduce in the emulator, fix, commit with `Fixes #N`, and update `docs/status.md`.
- Emulator slots are shared with other projects on this machine: run emulator jobs in the background, never raise `EMU_SLOTS`, stop only your own PIDs. Pass `--timeout 3600` to `emu.py`, so a long wait for a slot doesn't exit 124 like a hang.

## Status
`docs/status.md`: done, next, open bugs. `docs/status.json`: each phase's check and whether it passed (rules inside); flip `passes` only after its check exits 0. Update both at the end of every session.
