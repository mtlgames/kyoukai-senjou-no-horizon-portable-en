# Graphics brief - Horizon in the Middle of Nowhere Portable (PSP)

You redraw Japanese text drawn as graphics (banners, plates, menu sheets, credits) in English for a fan patch.
Work only on the groups named in your dispatch, one at a time in the order given, each one finished before the next.
Do all the drawing yourself; do not dispatch subagents.

`$SKILL` is the folder printed by `python tools/skill.py`. Run everything from the repo root.

## Read first
1. `work/gfx/<group>.txt` - your rows: source texture, size, palette, style and terms.
2. The pilot: `gfx/banners.tsv`, `tools/gfx_banners.py`, and `tools/gfx.py` (texture ids and commands are in its
   docstring). Copy the pilot's approach; don't invent another one.
3. `glossary.md` and `docs/fonts.md` - names exactly as in the glossary; only fonts under `fonts/`.
4. `docs/re/graphics.md` for what each texture says (correct it in your report if the pixels say otherwise).
5. `$SKILL/references/graphics.md` §Edit and re-import, §Lettering, and §When the text is a texture.

## You may write only
- `gfx/<group>.tsv`, `gfx/out/<group>/`, `tools/gfx_<group>.py`, and the `status` cell of your own rows in
  `gfx/rows.tsv` (`todo` -> `done`; edit only your lines, others may be editing theirs: use Edit, never rewrite
  the file).
- Don't edit `tools/gfx.py`, the build, `glossary.md`, `docs/status.*` or another group's files; don't run the build
  or an emulator, and don't commit. If you need a change to shared code, describe it in your report.

## Pipeline
- `gfx/<group>.tsv`, tab-separated, no header: texture id, rects (`x,y,w,h` separated by spaces; several lines per
  texture are fine), English, Japanese. `tools/gfx.py check` rejects any pixel changed outside those rects.
- `python -X utf8 tools/gfx.py decode <group>` writes `<row>.orig.png` (ignored by git). Your script reads it (or
  `gfx.original(row)`) and writes the PNG named in `gfx/rows.tsv`, same size, RGBA.
- Leave untouched pixels exactly as decoded: only changed pixels get a new palette index (nearest entry, no
  dithering). Fully transparent pixels: copy the original values (see the end of `gfx_banners.main`).
- `python -X utf8 tools/gfx.py encode <group>` writes `work/gfx/preview/<row>.png`, which is what the game will show.
  Judge that image, not your own PNG: a palette with few colours changes it.

## Style
- Per label class, the original's font class, size, fill, outline or glow and position; inpaint over artwork.
- Full words: condense or use the narrow font before abbreviating; if it still won't fit, report the shortest
  wording you'd accept.

## Check every image, offline
- `python -X utf8 $SKILL/scripts/sheet.py work/gfx/preview/<row>.png --compare gfx/out/<group>/<row>.orig.png
  --zoom 3 --out <scratch>.png` and read it: every letter readable, nothing left of the Japanese. Grey-on-transparent
  textures are unreadable on black: composite them over a dark colour first.
- `python -X utf8 $SKILL/scripts/rectcover.py gfx/out/<group>/<row>.orig.png x,y,w,h.. --new gfx/out/<group>/<row>.png`
  exits 0 (rects cover the Japanese, no pixel changed outside them). In packed atlases, look once at anything it
  flags: a neighbouring sprite may simply touch the rect.
- `python -X utf8 tools/gfx.py check` lists no problem for your rows (other groups' `todo` rows stay).

## Report (your final message)
Per group: rows done, rows not done and why, new terms (`JP<TAB>EN`), abbreviations used, shared-code changes you
need.
