# Fonts

Record the licence of every font or glyph sheet before including it in a release.

| File | Source (URL, version) | Licence | Redistributable in a patch | Used for | Changes made |
|---|---|---|---|---|---|
| jpn0.pgf | Emulator flash0, PPSSPP headless qa-4 | System resource | Excluded | Measure the game's existing proportional renderer | None |
| fonts/LiberationSerif-Bold.ttf | https://github.com/liberationfonts/liberation-fonts (liberation-fonts-ttf 2.1.5) | SIL OFL 1.1 (`fonts/LICENSE-Liberation.txt`) | Yes (as rendered graphics) | Graphics: mincho lettering (banners, place names, cards) | None |
| fonts/LiberationSans-Regular.ttf, -Bold.ttf | same release | SIL OFL 1.1 | Yes | Graphics: gothic menu labels | None |
| fonts/LiberationSansNarrow-Regular.ttf, -Bold.ttf | https://github.com/liberationfonts/liberation-sans-narrow (1.07.6) | GPL v2 with font exception (`fonts/LICENSE-LiberationNarrow.txt`) | Yes | Graphics: narrow labels and plates | None |
| fonts/Anton-Regular.ttf | https://github.com/google/fonts/tree/main/ofl/anton (2.116, fetched 2026-12-29) | SIL OFL 1.1 (`fonts/LICENSE-Anton.txt`) | Yes | Graphics: heavy headings like the game's own English banners | None |

The marker build needs no inserted font. `tools/widths.py` reads character advances from the installed
emulator. `docs/widths.tsv` holds conservative whole-pixel estimates at the dialogue size. The in-game
digit ruler measures 108 pixels per ten digits and the narrow-letter test about 158 pixels for 44 i's.
The rendering test is in `work/qa/marker/story/glyphs.png`. The ASCII range draws, but the event parser
swallows square brackets and their contents as commands. Keep brackets for tags only. Check the real
hardware font before assuming exact agreement with the emulator.
