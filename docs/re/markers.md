# Measuring text on the PSP

Run from the root. Keep one image until all shots for that pass are done.

1. `python -X utf8 tools/marker.py build` checks the base dump, reads the original script commands and
   generates a disposable ISO at the normal build path. The signed EBOOT is checked by decrypting it back
   and comparing every byte. This needs the pinned original plain ELF in work, as for extraction.
2. `python -X utf8 tools/skill.py emu.py build/horizon-portable_en.iso --out work/qa/marker/smoke --route tools/routes/boot.txt --smoke --timeout 3600`
3. `python -X utf8 tools/debug/marker_tour.py` runs the marker routes on that image. Pass route names
   for a subset. For another path use a new name and `--route "HUB +hub square w90 +system"`.
   The part before the first + follows the warp route syntax. Each + writes a shot. Afterwards use buttons,
   wN for a delay, xN for repeated confirm and t for tutorial dismissal. Check the actual frames. On this
   disc the first confirm after a tutorial can end up on the prior screen.
4. Run `python -X utf8 tools/debug/mission_probe.py` and `python -X utf8 tools/debug/table_probe.py`
   after the tour. They use states created in that tour. The former exercises the actual mission formatter
   and the latter records the battle win condition and checks which tables reached RAM.
5. `python -X utf8 tools/marker.py plan` regenerates the index only. Look up the **last** tab field of
   work/qa/marker/text.tsv (three base-36 characters) to go from a shot back to a script row. The first
   four fields are ID, window group, JP, marker. `#2` means another use of the same string. The game
   strips bracket tags, so the tags around the ID in a conventional marker would hide the ID itself.
   Keep literal tags and printf arguments in the real translation. The sample markers only test rendering.
6. `python -X utf8 tools/marker.py check` is the phase gate. The images and generated index are local QA
   artifacts. Recreate them before running the gate in another checkout.

## Where to edit

Use the catalogue in tools/marker.py when preparing translation batches. It overlays the extraction flags
without rewriting the original JSON. An extracted byte capacity and the on-screen limit are independent.
When a string has several uses, enforce all the limits. For SCPT, the call following a string operand
identifies a line (0), speaker (0x26), debug trace (0x18) or resource reference. This catches ASCII names
such as P-01s. Keep resource IDs, CSVB header keys and parameter values, audio identifiers, developer
notes and unreferenced skill fragments intact. Do not translate every string of the executable in order.
The two instances of the savedata identifier are particularly important to preserve.

Insertion handles all copies named by a document. The marker writer reconstructs aligned pools, updates
SCPT footer offsets, WEPN binary offsets and STRTBL lengths, then walks the result again to check all
fields. SFO and MAP slots are fixed. The system CSV is quoted UTF-8 with literal backslash escapes.
Only PSP_GAME/PARAM.SFO is the game's title. The other PARAM.SFO on this disc is outside the game.
PACK reuses compressed streams for untouched members, including entire unedited subtrees. Edited leaves
and parents are stored raw. The marker image is a test artifact only.

## Interpreting the measurements

Use `marker.catalogue()` and `marker.measurements()` for batching. The last two columns of docs/boxes.tsv
are maximum lines and an additional character cap for centered or fixed cells (zero disables it).
Use `marker.fits` on visible lines with variables expanded. Review variable-heavy lines individually,
including joined fragments. The stock font is proportional, but several windows place the left edge as
if each letter took a full cell. The stress image deliberately includes spill and duplicate separators.
The pixel figures are conservative working budgets. The check reports overlong stress groups and checks
the presence of measurements and proof shots. It does not approve translated text.

- Dialogue clips neither horizontally nor vertically. Store LF, at most three lines, and leave room on
  the final line for the arrow. The test line 2PQ passes the entire ASCII range to the parser. A bracketed
  sequence disappears. Preserve engine tags verbatim and avoid square brackets as punctuation.
- The inventory and weapon shop use WEPN +18 and +1C. The skill list uses SKIL +94 with +90 in the
  lower panel and +98 for info. The vertical names in fight/b2 are images (see graphics.md).
- MLST +30 appears in both list and title. The loader converts file offsets to pointers. The first
  mission has an empty client. The field probe redirected +34 on MM0002A to O26 and restored three
  line-separated labels, punctuation and the four placeholders of RE6. Compare fields/mission to
  route2/missions. Keep the two LF in RE6. The separate map briefing P9Y appears before the mission.
- MIX in tables/entry is the nested message_a.tbl. In the tutorial battle RAM held the first eight
  IDs (or all if shorter) of the nested message, a, b, e, f and m tables and none of the differing loose
  counterparts. The g table has identical copies. Translate both variants for other routes.
- The port viewer sets the two results checked at 0xb4f34 and 0xb4f48 in the running emulator only.
  This reaches destinations even though the initial date cannot depart. QG8 is the text item. The map
  place tags are a separate graphics job.
- RF1 in fight/b1 is an EBOOT format with the name QXJ. A battle skill uses E7R and E7T from SKIL.
  Save and reload in the emulator showed RDT, RDS and the assembled status lines. The XMB title is
  metadata outside gameplay. Observe its SFO capacity separately.
- A shot documents a representative of the group. Some executable strings have no confirmed caller yet,
  especially late-game unlock criteria, log text, joined labels and alerts. The catalogue assigns fallback
  label and detail budgets for batching. Revisit these in fit and visual QA. No proof here of every call
  site, on-device typography, a complete playthrough, or graphics translation.
