# Text

Encoding is cp932 (Shift-JIS) NUL-terminated strings everywhere except `systext.csv` (UTF-8). Line break is byte 0x0A
in scripts; `.map` text holds a literal backslash-n (verified by decoding, not in-game).

## Scripts: `DATA02` `*.bin` with magic `SCPT` (verified)

1,758 files: `EV_*` (1,680), `SPT_*` (46), a few samples/tests.

Header u32x8: `SCPT`, 0, code start (0x20), code size, footer entry count, footer offset (0 = none), 0, 0.
Then code, then the string pool (from code start + size to footer offset or EOF), strings 4-byte aligned.

Code is 5-byte instructions: opcode u8, operand u32. **Opcode 0x06 pushes a string by absolute file offset.**
All 41,060 op-06 operands point at string starts and all 29,822 pool strings are referenced, so the pool can be
rewritten and the operands repointed. The footer holds no string offsets (guess from its values; prove with the
phase-4 roundtrip and a marker build).

15,283 unique Japanese strings, about 504k characters unique (526k with repeats). Order in a dialogue: voice id, speaker
name, line (lines carry 「」). ASCII codes seen inside text: `\n`, `[q:0]`, `[q:3]` (format tags; EBOOT also has
`[d:%s]` `[c:%s]` `[k:%s]` `[t:%s]` `[s:%s]`; meaning not decoded yet).

## Other text containers (formats seen; pointer layout is a guess until phase 4)

| File | Magic | Content |
|---|---|---|
| DATA02 `skill.dat` | `SKIL` | skill names, descriptions (u32 offsets) |
| DATA02 `weapon.dat` | `WEPN` | weapon records (u32 offsets) |
| DATA02 `param_chara.dat` | `CCRT` | character names (offset table) |
| DATA02 `*.csb` | `CSVB` | compiled CSV: parameters, enemy/item names (offset, length pairs) |
| DATA02 `systext.csv` | - | UTF-8 `ID,"text"`: save-data dialogs |
| DATA03 `*.tbl` | `STRTBL10` | battle messages with `%s`; header u32 size, count, then (n, offset) pairs |
| DATA03 `chara.lst` | - | CSV text |
| DATA03 `effect.tfl` | - | effect names (likely debug) |
| DATA03 `*.tbv`, `*.lt` | - | comments and layer names, not displayed (guess) |
| DATA07 `*.map` (1,406) | - | mission titles and briefings |
| DATA07 `mission.dat` | `MLST` | mission list |
| EBOOT | - | about 1,500 Japanese strings, 33k characters, 0x306000-0x355200 (menus, skills, achievements, help) |

DATA04-06 `.bin`: no Japanese runs found.
