Horizon in the Middle of Nowhere Portable (PSP) - English Fan Translation v{VERSION}
================================================================================

Unofficial English fan translation of Kyoukai Senjou no Horizon Portable
(境界線上のホライゾン PORTABLE, ULJS-00543, Kadokawa Games / ASCII Media Works, 2013).

This archive contains ONLY an xdelta3 patch and this README. No game data or
pre-patched ISO is included; you must supply your own clean dump of the
Japanese UMD.


Translation status
------------------
- Dialogue, story, port missions, character events, greetings, tutorials: Translated
- Menus, items, weapons, armor, skills, missions, battle & system messages: Translated
- Name entry (mob characters & party names): Translated (ASCII QWERTY keyboard)
- Graphics with text (menus, banners, battle skill cards, event cards, CGs,
  scenery signs, portraits, tutorials): Translated (original title logo and
  illegible tiny scribbles kept)
- Ending credits roll (DATA10.DAT): Translated
- PSP system save/load dialogs: Rendered by the PSP firmware (follows console
  or emulator language setting)


Required base ISO (clean, unmodified Japanese dump, ULJS-00543 v1.02)
---------------------------------------------------------------------
Original: {BASE}
Patched:  {PATCHED}


How to apply
------------
Use xdelta3 (or Delta Patcher) against your clean Japanese ISO:

    xdelta3 -d -s "Kyoukai Senjou no Horizon Portable.iso" HorizonPortable_EN_v{VERSION}.xdelta horizon-portable_en.iso

Start the patched ISO from a cold boot. Do not load savestates created on the
Japanese ISO or an earlier version of the patch; normal in-game saves work.


Testing & compatibility
-----------------------
- Tested in PPSSPP only (PPSSPPHeadless qa-4, clean hardware-matching config:
  signed ~PSP EBOOT, no texture packs, no cheats). Untested on real PSP or
  PS Vita (Adrenaline) hardware.


Known issues & notes
--------------------
- Title screen keeps the original Japanese logo art ("Horizon on the Middle of
  Nowhere") and copyright line; the translation uses the official English anime
  title ("Horizon in the Middle of Nowhere").
- Tiny illegible scribbles in scenery/portraits, 96x54 CG gallery thumbnails,
  and unused developer/trial-version test data stay as in the original.
- Ending credits names without a published English romanization were read from
  the kanji.
- Tight menu cells and long skill/item names are horizontally condensed by the
  engine patch so full names fit without abbreviating.
- Player-created mob character names (up to 8 chars) and party names (up to 16
  chars) use a plain ASCII keyboard.


Credits & licence
-----------------
Source repository: https://github.com/mtlgames/kyoukai-senjou-no-horizon-portable-en
Tools and English translation: MIT Licence.
Graphics fonts: Liberation Serif/Sans (SIL OFL 1.1), Liberation Sans Narrow
(GPL v2 with font exception), Anton (SIL OFL 1.1).

This translation was made with extensive AI assistance (Claude by Anthropic,
OpenAI Codex, Google Antigravity). Corrections and bug reports are welcome at
the repository's Issues page.

Horizon in the Middle of Nowhere is (c) its respective owners. This project is
unofficial and not affiliated with them. Do not share pre-patched ISOs.
