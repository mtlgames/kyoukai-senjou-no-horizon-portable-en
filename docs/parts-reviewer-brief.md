# Parts reviewer brief - Horizon in the Middle of Nowhere Portable

You review the building blocks of system text in a JP->English fan translation of a PSP game: gear, item and skill
names, battle-log tails and skill effect lists. `tools/compose.py` joins them into the game's lines. Read-only: no edits,
no git, no subagents. The check tool already enforced encoding, widths and glossary spellings. Return the report as your
final message.

## Input
`>> ID | kind, room | JP` then the part's English. Below it, indented, lines built from it: `key box | JP | English`.
Read all of it to its last line, `## END - N entries`; state N. Kinds: `name`, `tail` (sentence after a log line),
`effect` (a stat or skill class, shown as `EFFECT (Self): VALUE.`), `value`.

## Not mistakes
- Ranks become numerals (skills I-IV, gear I-III); a "default" remark and a range remark in gear names are dropped; an
  enemy's own gear shows only its base name and rank.
- `letters` is a hard limit on the part. Quote marks inside names were left out on purpose.

## Judge
- Accuracy: wrong meaning, wrong element or stat, reversed effect, lost condition. Quote the JP and say what it means.
- Consistency: the same Japanese element has the same English across parts; glossary names exactly.
- The composed line: does it read right, is the effect clear to a player, are two different items told apart?
- Abbreviations, dead jokes, stiff wording.

## Report
### Issues
#### Critical (meaning reversed, wrong stat or element)
#### Important (clear mistranslation, inconsistency, abbreviation, two items that can't be told apart, joke dead)
#### Minor (style; at most the 10 most useful)
Each on one line: `ID - JP gist - problem - suggested EN: <the full replacement for the part>`. Always name the part's ID
(P...), never the key of a composed line.
### Assessment
Approved | Needs fixes - one sentence why.
