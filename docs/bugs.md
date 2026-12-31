# Bugs

Tick `- [x] (fixed in <build>)` once re-checked from the cited state.

## 2027-01-01 playtest - horizon-portable_en.iso sha1 162a14ffce98
Evidence: `work/playtest/s1_prologue-bugs/NNNN.png|.sheetK.png|.<state>`, presses in `log.tsv`.

- [x] (fixed in 7a50d6462dcf) step 0024-0025 - text - Battle SKILL list popup - long skill names spill out of the SKILL column and overlap the yellow RANK star icons (and on Oriotorai's list, cross through the MP value and hit the scrollbar) - "Spell Defense", "Physical Defense", "All-Purpose Defense" -- added `(0x1d63d8, None): (76, '')` to `tools/enginepatch.py` and verified `fight_d.png` (Adele) and `fight_d2.png` (Oriotorai 3-star `All-Purpose Defense`) fit cleanly before the rank stars

## 2027-01-01 playtest - horizon-portable_en.iso sha1 162a14ffce98
Evidence: `work/playtest/s2_menus-bugs/NNNN.png|.sheetK.png|.<state>`, presses in `log.tsv`.

- [x] (fixed in 7a50d6462dcf) step 0031 - wording - Alchemy Room first-visit tutorial (`0031.sheet1.png`) - Orphaned `+` wrapped to the start of line 2 before a comma - `- Support: AC Boost, Attack Spread / +, Attack Count Spread +, etc. These / improve weapon and armor performance.` -- updated `EV_T000_04.bin.json` to `Attack Spread+,` / `Attack Count Spread+,` and verified in `work/qa/tour/EV_T000_04/sheet_00.png` (`p012`)
- [x] (fixed in 7a50d6462dcf) step 0032 - wording - Alchemy Room -> Alchemy Enhancement (`0032.sheet2.png`, `0033.sheet1.png`) - Info-box heading for orbs attached to a piece of gear reads slightly stiff/unclear (singular `Orb` + `in Synthesis`) - `Orb in Synthesis` -- changed `EBOOT.ELF:309D54` to `Attached Orbs` and verified centered in `work/qa/menus/alc_b.png`

## 2027-01-01 playtest - horizon-portable_en.iso sha1 162a14ffce98
Evidence: `work/playtest/s6a_r000-bugs/NNNN.png|.sheetK.png|.<state>`, presses in `log.tsv`.

- [x] (waived: PPSSPP cross-process savestate font-cache artifact, not a game bug) step 0002-0011 - blocker - s6a_r000 / EV_R000_00 dialogue - Completely blank speaker name box and blank dialogue text box on every page after the first line (30+ consecutive pages across Musashi/Masazumi and Innocentius/Masazumi; sprites still lip-flap, scene transitions at step 0003, and the advance triangle still appears, so dialogue is advancing with no text rendered) - "(empty name box and empty dialogue box)" -- verified all 70 pages (83/83 strings) of `EV_R000_00` render cleanly in a cold-boot single-process run on `7a50d6462dcf` (`work/qa/tour/EV_R000_00/sheet_00..04.png`)
