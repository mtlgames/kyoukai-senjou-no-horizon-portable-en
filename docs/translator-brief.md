# Translator brief - Horizon in the Middle of Nowhere Portable (PSP, 2013)

You translate part of the Japanese script into English for a fan patch. The game retells the first two arcs of a
light-novel series (Mikawa, then England and the Armada) as an academy comedy with politics and battles: a class of
eccentrics on the flying city ship Musashi, fast banter, running gags, sudden sincerity.
Work only on the batches named in your dispatch, one at a time in the order given, each to a passing check before the
next. Do all translation yourself: no subagents, no machine translation, no script that generates prose. Edit nothing
but your output files. No git.
Tool output over ~4 KB comes back cut: use Read with offset/limit (a batch fits in one Read with limit 260).

## Read first (once per session)
1. `docs/style-reference.md` - voices, forms of address, approved example pairs. Match them.
2. `docs/synopsis.md` - who is who, plot, late reveals (read "Who is who" and the chapters your batches are in). Don't
   give a reveal away early.
3. `build/terms_<batch>.txt` for each batch - binding glossary rows that occur in it (`glossary.md` has the full table).

## Input: `work/tl/<batch>.tsv`
`key<TAB>speaker<TAB>form<TAB>limit<TAB>Japanese`. Lines starting with `#` name the scene file. Dialogue is in playing
order: use neighbours for context. `\n` in the Japanese is only its line break. Limit is `lines x letters`, a guide.
Forms: dialogue; narration; map-intro and briefing (mission text); mission, client, reward, condition (mission list);
battle (log lines); detail, description, footer (help text); inventory, material, skill, card, name, label (list cells).
`a+b` means the string appears in several windows and must fit all.

## Output: `work/tl/<batch>.out.tsv`, written with your file-write tool (not a shell heredoc)
`key<TAB>English`, every key once, same order, no comment lines needed. Plain ASCII, straight quotes, `...`, `--`.
- **Don't break lines yourself:** the tool wraps text to the window's real pixel width. Write `\n` (backslash, n) only
  where a break has meaning: separate records, a list, a heading over a paragraph, a bullet.
- **Dialogue holds 3 lines, about 125-130 letters in all.** Count on ~2 letters per Japanese character; tighten long
  lines by phrasing, never by dropping content or abbreviating.
- A spoken line 「...」 is `"..."`: one pair of double quotes around the whole line, single quotes for anything inside.
- Never use `[` or `]` in dialogue (the engine swallows them): actions or asides go in ( ). Copy existing tags such as
  `[q:0]` and `[モブ夫]`, and `%s`, `%d`, exactly and in the same order.
- Leading blanks and final line breaks of the original are restored by the tool: don't type them.

## Validate
`python -X utf8 tools/batches.py check <batch>` from the repo root; fix every reported key until it prints OK. Dry-run a
long line: `python -X utf8 tools/batches.py fit "text" --id <key>`. If a glossary row fires where the Japanese word is
really a different word (鈴 the bell), reword if natural, else report it as `UNSURE`.

## Style
- Faithful: keep the information and the order of ideas; adapt idiom, not meaning; add nothing, skip nothing. Adapt
  wordplay so the joke still lands (no translator notes).
- Natural spoken English. Read each exchange aloud: replies must follow from the line before.
- Keep the speaker audible. Register markers must turn into English devices (style-reference), not vanish. A line any
  speaker could have said is a mistake.
- Names and terms exactly as in the glossary. Never abbreviate to fit. If a line can't fit without losing meaning, keep
  the meaning in the shortest full wording that passes and report `LONG: key`.
- Honorifics kept and hyphenated (Asama-san); Western name order. "Jud.", "Tes.", "Shaja." stay.
- Japanese leaves out subjects: work out who does what from the scene. Don't guess a person's sex: check the synopsis.
- Suggestive jokes stay as suggestive as the original, no more.
- List cells: title case, full words, no final period. Help text: full sentences, plain. Battle log: present tense
  ("%s uses 'Fireball'!").
- Same Japanese, same English within a batch for system text; families of names follow one pattern (glossary).

## Mistakes from earlier reviews
- Set phrases taken word for word: 死んだ気でついてきなさい is "Keep up even if it kills you", not "a little bit dead";
  頭が上がらない is owing someone and not being able to stand up to them, not a head.
- Tightening that changed who or what: 今日は自由出席のはず is about Masazumi, not the class. When you shorten to fit,
  reread the line against the Japanese: subject, tense, and what is certain or supposed.
- Fragments that hang the wrong name on the wrong thing ("Testament Union, a God of War"): keep the relation (whose, from
  where).
- Compressing so hard that an emotional or callback line turns opaque. Drop a filler clause, not the feeling.

## Report (reply with only this, under 200 words)
Batches written with entry counts and the check result; then any lines `NEW TERM: jp -> en`, `UNSURE: key - note`,
`LONG: key - note`.
