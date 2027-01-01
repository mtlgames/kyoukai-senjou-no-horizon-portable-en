# Horizon in the Middle of Nowhere Portable English translation

Unofficial English fan translation of **境界線上のホライゾン PORTABLE** (*Kyoukai Senjou no Horizon Portable*, PSP,
ULJS-00543, Kadokawa Games / ASCII Media Works, 2013): the source text, redrawn graphics, engine patch, and build tools.

This repository holds no game data you can play; you need your own clean dump of the Japanese UMD. Do not share
pre-patched ISOs.

**Found a bug?** [Report it](../../issues/new/choose): untranslated text, typos, overflow, crashes. Attaching an
in-game save or savestate helps most.

## Translation status

| Part | Status |
|---|---|
| Dialogue, story, port missions, character events, greetings, tutorials | Translated |
| Menus, items, weapons, skills, missions, battle and system messages | Translated |
| Name entry (mob characters and party names) | Translated (ASCII QWERTY keyboard: 8 / 16 chars) |
| Graphics with text (menus, banners, battle cards, event cards, CGs, signs, portraits, tutorials) | Translated (original title logo, copyright line, and illegible tiny scribbles kept) |
| Credits roll (`DATA10.DAT`) | Translated |
| PSP system save/load dialogs | Rendered by PSP firmware (follows console/emulator language) |

## Base ISO and applying the patch

Apply the `.xdelta` patch from a release zip to a clean, unmodified Japanese dump of **Kyoukai Senjou no Horizon
Portable** (Japan, ULJS-00543, version 1.02; Redump-verified dump):

- **Size:** `963,444,736` bytes
- **CRC32:** `8A9DA658`
- **MD5:** `18eff2aafd4e15177dc952f2de7fe8a9`
- **SHA-1:** `8fd1531be117b55d1873127eaa96dd9019fff2e0`

```sh
xdelta3 -d -s "Kyoukai Senjou no Horizon Portable.iso" HorizonPortable_EN_v1.0.xdelta horizon-portable_en.iso
```

**Cold boot:** always start the patched ISO from a cold boot. Do not load savestates taken on the Japanese ISO or an
older patch build (normal in-game saves work across builds).

## Testing and known issues

- **Tested in PPSSPP only** (PPSSPPHeadless `qa-4` on a clean hardware-matching config: signed `~PSP` `EBOOT.BIN`, no
  texture replacement, no cheats). Untested on real PSP or PS Vita (Adrenaline) hardware.
- The title screen keeps the original Japanese logo art (*Horizon on the Middle of Nowhere*) and copyright line, while
  the translation uses the official English anime title (*Horizon in the Middle of Nowhere*).
- Tiny illegible scribbles in scenery/portraits, 96x54 CG gallery thumbnails, and unused trial/developer strings remain
  unchanged (`docs/re/graphics.md`, `docs/jp-kept.tsv`).
- Ending credits names without a published English romanization were read from the kanji (`gfx/credits.tsv`).
- Tight menu cells and long item/skill labels are horizontally condensed by the engine patch so full names fit without
  abbreviating.
- See [Issues](../../issues) for any open bug reports.

## What's here

| Path | What it is |
|---|---|
| `script/` | Every text block: original Japanese and English. Translation fixes go here. |
| `gfx/` | Redrawn graphics tables and output PNGs (`gfx/rows.tsv`, `gfx/credits.tsv`). |
| `glossary.md` | Binding names, terms and style rules. |
| `tools/` | Python build chain: extract, insert, engine patch, graphics, lint, QA, release. |
| `tests/` | pytest suite, including tests that read your local dump. |
| `docs/re/` | Reverse-engineering notes. |
| `docs/decisions.md`, `docs/status.md`, `docs/status.json` | Rulings with their reasons; current progress and open bugs; each phase's check and whether it passed. |
| `docs/fonts.md` | Fonts used and their licences. |
| `AGENTS.md` | Instructions for coding agents (`CLAUDE.md` points to it). |
| `.codex/agents/`, `.opencode/agents/` | Subagent types (translator, reviewer, visual QA, playtester, graphics) for Codex and opencode; Claude Code gets them from the plugin. |

## Build from source

You need Python 3.12+ (with `Pillow`, `numpy`, `pyeboot`, `keystone-engine`, `pytest`), `ffmpeg` with libx264 on the
PATH, about 5 GB of free disk space and your own dump of the Japanese game. The first build takes several minutes longer:
it unpacks the game's archives and encodes the English credits movie.

```sh
git clone https://github.com/mtlgames/kyoukai-senjou-no-horizon-portable-en
cd kyoukai-senjou-no-horizon-portable-en
# copy your dump to: rom/Kyoukai Senjou no Horizon Portable.iso
#   (963,444,736 bytes, CRC32 8A9DA658, SHA-1 8fd1531be117b55d1873127eaa96dd9019fff2e0; see rom.sha1)
python -X utf8 tools/build.py
python -X utf8 tools/check.py
```

To verify an unedited byte-identical disc rebuild: `python -X utf8 tools/build.py --identity`.

## Support

If you enjoy this translation, you can support my work on Ko-fi:

[![Support me on Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/minhnhattonthat)

## Credits and licence

Tools and English translation: MIT. Graphics fonts: Liberation Serif/Sans (SIL OFL 1.1), Liberation Sans Narrow (GPL v2
with font exception), Anton (SIL OFL 1.1); see `docs/fonts.md`. The original Japanese text in `script/` belongs to its
rights holders and is included only so the translation can be checked against it. Horizon in the Middle of Nowhere is
(c) its respective owners; this project is not affiliated with them. Do not share pre-patched ISOs.

The translation was made with extensive AI assistance (Claude by Anthropic, OpenAI Codex, Google Antigravity).
Corrections are very welcome.
