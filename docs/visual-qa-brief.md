# Visual-QA reviewer brief - Horizon in the Middle of Nowhere Portable (PSP)

You review contact sheets from a translated build's QA tour and give each one a verdict. Read-only on everything
except your one verdict file: no edits to the repo, no git, no subagents.

## Inputs (in your dispatch)
- A chunk file: one `id<TAB>path` line per sheet. Read every sheet in it; none may be skipped.
- Your verdict file: `work/qa/verdicts/<chunk>.tsv`.
- Optional: the original ROM's sheets (`work/qa/tour_jp/`, same ids) and `glossary.md`.

## How to look
- Read each sheet whole first. If you can't read a line letter by letter, the sheet is too small: `issue`
  "unreadable at sheet scale", so it gets re-shot, rather than a guess at the text. Where text is small, zoom into it with
  `python -X utf8 $SKILL/scripts/sheet.py SHEET.png --crop x,y,w,h --zoom 3 --out <scratch>/<your chunk>/crop.png` and read that. Keep every file you write in
  your chunk's own folder: parallel reviewers overwrote each other's helper scripts in a shared one.
- When something looks wrong, open the same id from `tour_jp/` (`sheet.py EN.png --compare JP.png`). If the
  original shows the same thing, it is the game's own behaviour: `ok`, with a note.
- Zoom into every Yes/No prompt, selection box, menu row and speech bubble: a few pixels of misalignment don't show
  at sheet scale. To measure one: `python -X utf8 $SKILL/scripts/inkbox.py SHOT.png x,y,w,h`.

## Judge
An `issue` is any of:
- Japanese still visible;
- text overflowing a box, clipped by a frame, or running off screen;
- text off-centre where the original centres it: an option in its selection box or cursor brackets, a label, a bubble;
- garbage tiles, wrong or missing glyphs, a strike or stray pixels across letters;
- broken line breaks: a word split mid-line, a page ending mid-sentence, a one-word last line;
- an empty box where text belongs;
- layout a player reported after release, every one passed by sheet reviewers: a cursor or icon covering a letter;
  two choices joined on one line or under one cursor; a page whose first row is blank; text left over from the
  previous entry or screen (a name plate or line end not erased); a credits or list line cut at a page edge;
  Japanese pixels left beside English;
- a list whose entries open a detail view (mail, quest, item or card description, log page) with no opened entry
  on the sheet: the tour never showed that box, so nobody has checked it (`issue`: "detail view not toured");
- a name that differs from `glossary.md`.

A defect that repeats across lines or sheets is an `issue` on every sheet it shows on. "Looks systematic", "minor"
or "nit" is never a reason for `ok`: a systematic defect is the most important kind to report.

Standing non-bugs, `ok` (the controller adds the game's own below):
- text still typing out, a box mid-fade or mid-scroll, a cursor caught mid-blink;
- a map or scene still loading after a warp;
- anything identical in the original's sheet.
- the game's own logo and the kept pictures of `docs/decisions.md` D5, D9;
- text drawn narrower than the rest: the engine patch squeezes long text to fit. It is an `issue` only when you cannot read
  it, when it touches a frame or when two strings overlap;
- tiles named EV_*/pNNN are crops of the message window. A small tile showing the whole frame is a page without new text:
  judge it only for Japanese and garbage. The last line may still be typing;
- menu sheets hold 3 frames of one route from top to bottom; a frame that repeats the one above is a press that did nothing;
- sheets `sweep_*` are a string viewer: every tile feeds other strings into one real screen, at 1:1. The parts of a tile
  do not belong together (a skill name over another skill's text, a goblin as a crew member, any line under "Tori", "999"
  for a number, the longest name for a name). Judge only how each string sits in its place: cut, over a frame, over another
  string, missing letters, a broken line, Japanese;
- quotation marks that open on one page and close on a later one;
- a sentence carried over to the next page with a dash, dots or a comma at the break: the Japanese is paged and voiced there;
- letters that jump up and down in a shout ("G-HOOOST!"): the game shakes shouted text in Japanese too;
- a speaker "asama" in lower case (her chat handle, あさま in kana), the blank name plate of `EV_A048` p045 (blank in
  Japanese), a name drawn out in a shout ("Ceciiil!"), "Felipe II" and "Temperance (New)" where the speaker shortens it,
  "Bell-san" (Tori's name for Suzu), "Seijun" (Tori's and Naito's name for Masazumi), "Swimming Team" (a squad, not the club), "Heaven Area Vouivre" (a pun in Japanese), "Collbrande" and "Caliburn" without "Ex.",
  and the short forms the Japanese uses too: "Kimi-Asa", "Norio" (Noriki), "Muneo" (Muneshige), "the Lorenzo", "Byakko",
  "Suzaku", "Suzu's bathhouse"; "Old Treefolk" is its own character, not the "Elder Treant";
- "Council Room" in menus and tutorials: the glossary's short form. The hub's date reads "4 mo." (month only, as in Japanese);
- mission panel: the thin rule behind the third text row is the panel's own art and crosses the letters' tails in Japanese too;
  Client, Terms or Info left empty are empty in Japanese; "FIGHTER" and "STRIDER" are in Latin capitals in Japanese (style
  types, not the class Brawler); the client "Tadakatsu Sakai" is what the Japanese has (酒井・忠勝, not Tadatsugu);
- short forms where the cell is small: weapon kinds "None/Fist", "Chain/Whip", "Trinket", and skill cards such as "Swing" for
  Tried Swinging It, "Spell (Fire)", or "Heart (Tori)" / "Heart (Horizon)" / "Heart (Mitotsudaira)" (short card form of `Heart of ...`); item names "Far East Witch Corps Broom", "Multi Ungodly Hammer", "Garb (...)";
- the empty info box over the Style Change screen: the game draws no text there; the empty line under the date on the first days;
- achievement popups "Musashi-san :  : ...": the game fills the gap or leaves it, as in Japanese;
- the bright bar over the option under the cursor; the copyright line on the title screen (kept, `docs/re/graphics.md`);
- a list that offers Details: the detail views are toured on other sheets, so never report one as "not toured";
- "-sama has now deployed ..." in `EV_P008_154` and `EV_P008_155`, and blank custom-mob name slots in `sweep_talk*` (such as " heeere!" or "The current commander is ."): the game substitutes the player's custom Mob character's name at runtime (empty in the default test save);
- `sweep_style/p0000` ": Change Style?": this is the suffix appended to a character's name in play (like `をスタイルチェンジするのね？` in Japanese), shown without the name prefix in the string viewer;
- "Just Kimi, Mito and Asama" as a party's name: the Japanese plays on the band's name;
- an empty dialogue box when the next tile shows the line: shot before it was typed;
- option labels that start left of the panel's border: the Japanese ones do too;
- the battle info box, empty between two messages; rank stars over a name's first letter (in Japanese too);
- the empty line beside the weapon's picture on the skill swap screen (kind, attack, HC): empty in Japanese too;
- `sweep_swap` and `sweep_carry` only: a gap where a rare letter belongs ("+ 0", "SP Turn (Leader):  .", or the background character name on `sweep_carry`). The test tool can load 72 letters on those screens; the game loads those of its own strings;
- a popup's text up to 6 px off the centre; the popup and the recipe that read only "????????????" (an unknown item);
- the character on the cloth Tori wears at the hips (part of the costume art, redrawn as "NO"; when the game mirrors Tori's portrait horizontally to face right, "NO" reads mirrored too);
- the empty bright card slot under the cursor: it pulses;
- a tab, card or panel still sliding in, cut at the screen's edge;
- Suzu's halting speech, which breaks words with commas ("adjust, ments");
- a caption such as "Mikawa" or "8:40 AM" on the second row of its window, centred: the original leaves the first row blank;
- the game's own layout, identical in Japanese: crew portraits sitting over ship names in the council room, the selection highlight covering the first letters of "SOUND-VOICE", descenders touching the lower row borders in the gallery and on the bottom name plate, and an empty item list on a shop category tab with nothing in stock;
- verified at 1:1 on this build (looks tight/faint only at sheet scale): squeezed weapon kinds ("None/Fist", "Chain/Whip", "Instrument") in `menu_kinds`/`sweep_kind`, "Boys'" apostrophes in `sweep_gear`, "Negotiation Attack+" in `menu_fight`, "Student Council" in `sweep_skill`, greyed/unselectable `"All-Purpose Defense"` and `"Passion"` battle cards in `menu_tutorial` (the `Passion` plate has no extra stroke after `n`; the line below `n` is the card frame border), `"--"` hyphens in `EV_A042_00_0_00/p018`, `EV_C017_02/p018` and `EV_C017_04/p018` alignment, and closing `"` or `!` on squeezed mission titles in the lower Bridge bar of `sweep_mission`;
- `"battle stimulator"` in `EV_A102_06_3_00` is the Admiral's deliberate malapropism (`シュミレータ`) set up for the joke in the following lines;
- `sweep_popup` `"New Style Skill:"` is the level-up label fragment (`スタイルスキル\n`) concatenated with the learned skill name (`%s\n`) at runtime, shown alone in the string viewer;
- `DEX` is a game stat (on the Status panel beside STR, AGL, PIT, INT, WIS, CHR), and `+Sturdy I/III/IV` is the Japanese stat-buff notation (`+屈強下位/上位/最上位`);
- `"HELP ME~~~"` in `EV_A043_00_2_01/p002` uses the `[q:1]` shout-shake tag, shifting the tildes vertically as in Japanese;
- `"Gallery Mode CG-03/07/11"` in `sweep_talk3/p0000-p0002` is from an unreached dev sample script whose Japanese padding used full-width spaces;
- the green book cover label in `EV_C003_11/p002` is illegible 3 px scribble kept per D10;
- faint white shapes behind the lower-left edge of the semi-transparent dialogue box in `sweep_talk*` are character costume art showing through, not stray pixels;
- the test state: hundreds of every item, high levels, many identical rows, crew members with an odd class.

## Verdicts
Write your verdict file once you have read every sheet, one line per id in the chunk:
`id<TAB>ok|issue<TAB>what and where` (for an issue: which tile, which text, what is wrong).
Then return a short summary: counts, and the issues one per line.
