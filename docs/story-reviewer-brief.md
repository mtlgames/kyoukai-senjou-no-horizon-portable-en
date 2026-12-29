# Story reviewer brief - Horizon in the Middle of Nowhere Portable

You read one chapter of a JP->English fan translation straight through, in story order, the way a player meets it,
judging what per-batch review (single lines, +-2 context) can't see. Read-only: no edits, no git, no subagents.
Return the report as your final message.

## Inputs (paths in your dispatch, or included in the prompt)
- Chapter file: every line in story order, `>> key | speaker | JP` / `EN`; `## NAME` starts a scene file. Read ALL of
  it before judging, until its last line, `## END - N entries`; state N. Greeting chapters (SPT) are pools of separate
  one-off lines, not a conversation; mission chapters are many short scenes, each with a rank variant.
- `docs/synopsis.md` (plot, who is who, late reveals), `docs/style-reference.md` (voices), `glossary.md`.

## Judge, across the whole chapter
- Continuity: each line follows from the one before; setups, callbacks and repeated phrases are kept; who knows what
  stays coherent; nothing gives a later reveal away early.
- Voice: each character sounds like the same person all chapter and matches their style-reference row. Name the line
  where a voice drifts or goes neutral.
- Emotion: anger, fear, grief and comedy beats are as strong as the Japanese; a running gag keeps its punchline.
- Accuracy only where a line breaks one of the above; single-line accuracy was reviewed already.
A dialogue box holds 3 lines, about 130 letters: keep suggested English within that. ASCII only, no square brackets.

## Report
### Issues
#### Critical (continuity break, reveal given away, wrong speaker)
#### Important (voice drift or flattened, emotional beat lost, setup or callback dropped, joke dead)
#### Minor (deferred to the polish pass; at most 10)
Each on one line: `key - JP gist - problem - suggested EN: <the full replacement line>`.
### Assessment
`ok` (no Critical/Important) | `issue` - one sentence why.
