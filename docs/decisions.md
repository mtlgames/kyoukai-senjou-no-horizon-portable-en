# Decisions

The user's rulings on scope, style and trade-offs, newest last. Read before asking the user anything; if a later
decision replaces one, mark the old one "replaced by D<n>" instead of deleting it. Binding term spellings live in
`glossary.md`; this file holds the why.

D1-D8 are the owner's standing answers from the harness prompt (one-shot run, 2026-12-28).

| # | Date | Question | Options offered | Decision and reason |
|---|---|---|---|---|
| D1 | 2026-12-28 | Honorifics and name order | keep (-san), drop; JP or Western order | Keep honorifics; Western order (given name first). |
| D2 | 2026-12-28 | Source for names | official English, earlier patch, Hepburn | Official English names where they exist, else an earlier fan patch, else Hepburn without macrons. The anime has an official English release, *Horizon in the Middle of Nowhere*: look there first. One web search on 2026-12-28 found no earlier patch for this game. |
| D3 | 2026-12-28 | Credits | stay Japanese, translate | English. |
| D4 | 2026-12-28 | Abbreviations | engine work first (default), abbreviate | Skill default: full names and terms, engine work first. |
| D5 | 2026-12-28 | Graphics text left in Japanese | none (default), list | Translate all of it (titles, menus, banners, cards). Keep the Japanese logo only if it has no official English version. |
| D6 | 2026-12-28 | Specs and plans | need approval, pre-approved | Pre-approved; every checkpoint too. Never `gh release create`, never change the repo's visibility: the run ends at a built and verified release zip. |
| D7 | 2026-12-28 | Existing saves or savestates | - | None provided; build the debug tool. |
| D8 | 2026-12-28 | Review agent (no subagents) | claude, codex, opencode, antigravity | codex, through the skill's `scripts/review_agent.py`. |
| D9 | 2026-12-28 | English title (agent default, not asked) | "in the Middle of Nowhere" (anime release), "on the Middle of Nowhere" (the game's own logo) | "Horizon in the Middle of Nowhere", following D2. The logo art, which already carries the "on" subtitle, stays as it is unless the owner says otherwise. |
| D10 | 2026-12-28 | Lettering inside CGs and backgrounds (agent default, not asked) | redraw all, redraw messages only, keep all | Redraw all that can be read, signs and seals too (changed 2026-12-29 after the phase 6 review: D5 says to translate all of it). The prayer ribbons too (second review). Illegible scribbles and the partial strokes at the edge of BG09_108 stay. |
| D11 | 2026-12-29 | Spelling where sources differ (agent default) | Anime News Network cast lists, Wikipedia, MyAnimeList | The English cast lists of both seasons on Anime News Network, as the official release's credits: Tori, Tenzo, Naito, Ulquiaga, Sanyo, Mishina. Its evident slips (Innocentuis, Ben Johnson, Walsingsham, Augezvarer) take the Wikipedia form. ASCII only: Tres Espana, Valdes. |
| D12 | 2026-12-29 | Ranks 下位 中位 上位 最上位 (agent default) | words everywhere, numerals everywhere, mixed | Low, Middle, High, Top in prose and on their own; numerals at the end of gear and skill names (skills I-IV, gear I-III), because "Shide Bokuto Top" reads badly and a word would double the width of a list cell. |
| D13 | 2026-12-29 | 王賜剣 (agent default) | Ex. Collbrande, Ex. Caliburn | Ex. Caliburn: the script itself reads the name as EXカリバー・カリバーン. |
| D14 | 2026-12-29 | 07J2 and 07J3 play a second time in EV_A104_02_3_01 (agent default) | cut them, keep them | Keep. The Japanese game repeats them too and the scene has no branch, so they do play; cutting lines is not translation. `docs/story-notes.tsv` tells reviewers. |
| D15 | 2026-12-29 | Credits: names without a published romanization (agent default) | leave in Japanese, read from the kanji | Read from the kanji by the commonest reading and marked `?` in `gfx/credits.tsv`. |
| D16 | 2026-12-31 | Keyboard for player-made names (agent default) | as in Japan (kana, kanji, full-width letters; 6 and 11 long), plain letters and digits | Plain letters and digits, 8 long for the two mob characters and 16 for a party. The original opened on hiragana and had no plain letters. |
| D17 | 2026-12-31 | Lettering on dialogue portraits (agent default, follows D5 and D10) | redraw all, redraw what reads, keep | Redraw what reads: the 禁 seal on Tori's sign says NO, the merchant's 大福帳 says LEDGER. A crest cut in half by the picture's edge, an armband scribble 5 px high and ornamental sleeve lettering stay. |
| D18 | 2027-01-01 | Release patch `MAX_CARRY_MB` in `tools/release.py` (agent default, follows D3, D5, D6, D10, D17) | keep 16 MB default (cannot fit D3 credits + D5/D10 CGs + signed EBOOT), raise to 36 MB | Raise `MAX_CARRY_MB` to 36 MB. `patchaudit.py` confirms 0.0 MB of verbatim original data and a properly signed `~PSP` `EBOOT.BIN`. The 33.2 MB carried (21.7 MB xdelta3 file) is translation-created content mandated by earlier rulings: 82 redrawn CGs/BGs/headers in `DATA05.DAT` (10.3 MB, D5/D10), re-encoded English ending credits in `DATA10.DAT` (9.6 MB, D3), re-signed `~PSP` `EBOOT.BIN` (4.4 MB, required for PSP), redrawn UI/battle/portrait graphics in `DATA04/03/06.DAT` (4.6 MB, D5/D17), and 35,538 translated strings in `DATA02/07.DAT` (4.4 MB). |
| D19 | 2027-01-01 | Publish v1.0 | - | The owner said "publish then clean up": GitHub release v1.0 made and the repo set to public, which ends D6's ban for v1.0. Later releases still need the owner's word. |
