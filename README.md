# Horizon in the Middle of Nowhere Portable English translation

Unofficial English fan translation of **境界線上のホライゾン PORTABLE** (*Kyoukai Senjou no Horizon Portable*, PSP,
Kadokawa Games, 2013): the source text and tools that build the patch.

**Work in progress: there is no patch to download yet.** This repository holds no game data you can play; you need your
own dump of the Japanese game.

**Found a bug?** [Report it](../../issues/new/choose): untranslated text, typos, overflow, crashes. Attaching a savestate
helps most.

## Translation status

| Part | Status |
|---|---|
| Dialogue / story | Not started |
| Menus, items, skills, system messages | Not started |
| Title screen, logos, graphics with text | Not started |
| Credits roll | Not started |

Known issues: see [Issues](../../issues).

## What's here

| Path | What it is |
|---|---|
| `script/` | Every text block: original Japanese and English. Translation fixes go here. |
| `glossary.md` | Binding names, terms and style rules. |
| `tools/` | Python build chain: extract, insert, lint, release. |
| `tests/` | pytest suite, including tests that read your local dump. |
| `docs/re/` | Reverse-engineering notes. |
| `docs/decisions.md`, `docs/status.md`, `docs/status.json` | Rulings with their reasons; current progress and open bugs; each phase's check and whether it passed. |
| `docs/fonts.md` | Fonts used and their licences. |
| `AGENTS.md` | Instructions for coding agents (`CLAUDE.md` points to it). |
| `.codex/agents/`, `.opencode/agents/` | Subagent types (translator, reviewer, visual QA, playtester, graphics) for Codex and opencode; Claude Code gets them from the plugin. |

## Verify the disc rebuild

The current build reconstructs the original Japanese game. It compares the entire output with your dump
before saving it as `build/horizon-portable_en.iso`. English text will come in a later phase.

You need Python 3.12+ and your own dump of the Japanese game (ULJS-00543, version 1.02). The quick tests use pytest.

```sh
git clone https://github.com/mtlgames/kyoukai-senjou-no-horizon-portable-en
cd kyoukai-senjou-no-horizon-portable-en
# copy your dump to: rom/Kyoukai Senjou no Horizon Portable.iso
#   (963,444,736 bytes, SHA-1 8fd1531be117b55d1873127eaa96dd9019fff2e0; the build refuses any other dump, see rom.sha1)
python -X utf8 tools/build.py --identity
python -X utf8 tools/check.py
```

## Support

If you enjoy this translation, you can support my work on Ko-fi:

[![Support me on Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/minhnhattonthat)

## Licence

Tools and English translation: MIT. The original Japanese text in `script/` belongs to its rights holders and is
included only so the translation can be checked against it. Horizon in the Middle of Nowhere is (c) its respective
owners; this project is not affiliated with them. Do not share patched ISOs.

The translation was made with extensive AI assistance (Claude by Anthropic). Corrections are very welcome.
