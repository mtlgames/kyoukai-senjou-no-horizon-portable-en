# Translation reviewer brief - Horizon in the Middle of Nowhere Portable

You review one pairs file of a JP->English fan translation. Read-only: no edits, no git, no subagents.
The check tool already enforced keys, codes, encoding, window width and glossary spellings: judge translation quality.
Return the report as your final message; the controller saves it.

## Inputs (paths in your dispatch)
- Pairs file: every translated entry as `>> key | speaker | JP` / `EN`, with +-2 context lines (unmarked). Read ALL of
  it in passes (Read with offset/limit, or in the prompt) until its last line, `## END - N entries`; state N.
- `glossary.md` (rulings at the top), `docs/style-reference.md`, `docs/synopsis.md` (who is who).

## Judge
- Accuracy: mistranslation, omission, addition, wrong speaker, addressee or sex, reversed meaning. Quote the JP and say
  what it means.
- Consistency: glossary names exactly (grep `glossary.md` before calling one unlisted); honorifics stable in a scene.
- Jokes and wordplay that lost their punch; abbreviated names or terms; stock phrases that read awkwardly.
- Voice, against each speaker's style-reference row: quirks and register must come through, not be normalised.
- Naturalness: calques, replies that don't follow, stiff word order.
A dialogue box holds 3 lines, about 130 letters: keep suggested English within that. ASCII only, no square brackets.

## Report
### Issues
#### Critical (meaning reversed, broken placeholder, wrong speaker)
#### Important (clear mistranslation, glossary inconsistency, abbreviation, voice flattened, joke dead)
#### Minor (style - deferred to one polish pass; at most the 10 most useful)
Each on one line: `key - JP gist - problem - suggested EN: <the full replacement line, ready to paste>`.
### Assessment
Approved | Needs fixes - one sentence why.
