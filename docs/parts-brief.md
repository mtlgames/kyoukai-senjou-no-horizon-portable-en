# Parts brief - building blocks of system text

You translate pieces from which `tools/compose.py` builds ~5,000 lines: gear and skill names, battle log lines and
skill effect lists of the PSP game "Horizon in the Middle of Nowhere Portable". Work only on the batches named in your
dispatch. No subagents, no git, no script that generates prose; write only `work/tl/<batch>.out.tsv` with your
file-write tool. Tool output over ~4 KB comes back cut: use Read with offset/limit.

Read first: `glossary.md` (in parts; advisory tables included: weapon, skill, stat, family, enemy, spell terms).

Input `work/tl/<batch>.tsv`: `JP<TAB>kind<TAB>letters<TAB>an original line it occurs in`.
Output `work/tl/<batch>.out.tsv`: `JP<TAB>English`, same rows, same order, JP copied exactly.

Kinds:
- `name`: a gear, item or skill name, or a qualifier in a name. Title Case, ASCII, no final period. `letters` is the
  room left in the narrowest list (blank: about 24). Prefer the shortest natural full wording that fits: "Shide Bokuto",
  "Fire Orb", "Kelpie Soul". Never abbreviate; when no full wording fits, use the best short name and report it.
  Rank words (ベース, 上位, 最上位 ...) are added by the tool as numerals. A qualifier after the rank goes in
  brackets: `X II (Black Belt, Persuasion)`, so translate it as a word that reads there. ※霊 is "Ghost".
  Skill names are often jokes or phrases in a character's voice (本気狙い, 皆で行こう): keep them lively and short.
  Inside a name, quote with nothing or `'...'` turned into plain words: composed log lines already read
  `%s uses 'NAME'!`, so avoid quote marks: 聖術「炎の消える魔球」 -> "Holy Spell: Vanishing Fireball".
- `tail`: a sentence after a log line, plain present tense, at most 48 letters: "Restores 2% PHP at the end of each turn".
- `effect`: a stat or skill class in an effect list, composed as `EFFECT (Self): VALUE.`: "Maximum Attack",
  "Inflict Poison", "Poison Resistance", "Physical Attack".
- `value`: a value there: "Unlimited", "Fire".
Same Japanese element, same English across all rows (ナイフ is always Knife; series words such as 極東, 専用服, 水着 follow
the glossary's family rows). Names of people as in the glossary.

Check: `python -X utf8 tools/compose.py check <batch> [<batch> ..]` composes every line whose parts are known and lists
problems (width, glossary). Fix all it reports where a full wording exists.

Report (under 150 words): batches and row counts, remaining `LONG: jp - note`, `UNSURE: jp - note`, `NEW TERM: jp -> en`.
