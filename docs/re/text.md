# Text

Encoding is cp932 (Shift-JIS) except `systext.csv` and the SFO title (UTF-8). Line break is byte 0x0A
in scripts; `.map` text holds a literal backslash-n (verified by decoding, not in-game).

## Reproducing the extraction

Run `python -X utf8 tools/extract.py dump` to create missing JSON files in `script/`. It never overwrites an
existing file. Use `--lang vi --directory work/vi` for a separate language, for example. Run
`python -X utf8 tools/extract.py check` for the full phase gate. Both require the original ISO in `rom.sha1`
and its original plain `work/EBOOT.ELF` (see [pack.md](pack.md), SHA-256 pinned in `tools/elftext.py`).
The check reads members directly from the verified disc. It doesn't rely on `work/unpacked/`.

The 3,233 documents have 63,977 rows. The ID is the source path and hexadecimal file offset. The `sources`
list includes every byte-identical copy with the same name in that archive. Apply edits to all of them.
Only the 456 nested EV_P scripts, some tables and other exact duplicates share documents. The loose and
nested `message.tbl` differ and have separate IDs. Two scripts (`dummy.bin`, `TEST_T.bin`) have empty pools.
No deduplication by Japanese line. The check compares every source list, ID, Japanese field and reference
against a fresh extraction. It allows translations, notes and box measurements to change.

- `ptr` contains decimal file offsets of u32 references, with the exceptions below. Empty means inline,
  fixed or no direct reference found. `max` initially gives observed fixed capacity in bytes excluding NUL.
  A null value says nothing about available screen space.
- `todo` is a candidate for display. `review` protects uncertain fields (especially parameter values and
  designer comments). `data` marks identifiers, headers, layout labels and comments. `unreferenced` is
  reserved for skill pool entries without a matching record field. Test these roles during the marker pass.
  Some EBOOT strings match CSVB lookup keys. Don't blindly translate or mark every EBOOT candidate.
  The code compares 38 of them (strcmp is 0x20BF30) with text that stays Japanese: the names a `[..]` tag may ask for
  (0x5F78), officer posts (0x3343C), styles (0x33630), the rank of a drop (0x591AC, for enemy, land and place drops) and a
  battle layout element (0x1D1FB8). `elfstrings.KEYS` keeps the Japanese at those references while tables that show the same
  string get the English.
- `[モブ夫]` and `[モブ子]` show nothing in the original either: 0x5F78 gets only the first letter (seen in PPSSPP,
  EV_P008_154_00). The English of those lines does without the name.
- The table codec in `tools/tbl.py` uses CP932 with FB A7 for 誾 and FA 52 for Ⅸ. Python's default encoder
  normalizes these to EE 8B and 87 5C. UTF-8 has a separate table. Whitespace and control tags are preserved.
  All 152,988 parsed fields roundtrip (2,546,971 payload bytes, zero hex escapes). This includes empty slots
  and ASCII IDs and numbers omitted from non-script JSON.

## Scripts: `DATA02` `*.bin` with magic `SCPT` (verified)

1,758 files: `EV_*` (1,680), `SPT_*` (46), a few samples/tests.

Header u32x8: `SCPT`, 0, code start (0x20), code size, footer entry count, footer offset (0 = none), 0, 0.
Then code, then the string pool (from code start + size to footer offset or EOF), strings 4-byte aligned.

Code is 5-byte instructions: opcode u8, operand u32. **Opcode 0x06 pushes a string by absolute file offset.**
All 41,060 op-06 operands point at string starts and all 29,822 pool strings are referenced, so the pool can be
rewritten and the operands repointed. The footer holds no string offsets (guess from its values; prove with the
phase-4 roundtrip and a marker build).

19,946 candidate text rows and 9,876 identifiers. Order in a dialogue: voice id, speaker
name, line (lines carry 「」). ASCII codes seen inside text: `\n`, `[q:0]`, `[q:3]` (format tags; EBOOT also has
`[d:%s]` `[c:%s]` `[k:%s]` `[t:%s]` `[s:%s]`; meaning not decoded yet).

## Other containers (byte layout checked by tools/extract.py check)

| File | Magic | Content |
|---|---|---|
| DATA02 `skill.dat` | `SKIL` | stride 0xB8, u32 pointers at +0x90 through +0xA8. Walk the entire pool from 0x16828, including 2,718 Japanese strings with no record pointer |
| DATA02 `weapon.dat` | `WEPN` | stride 0x70, pointers +0x18, 1C, 4C, 50, 54. Pool 0x141910..0x14A190 exclusive. +20 and +24 refer to binary data after the pool |
| DATA02 `param_chara.dat` | `CCRT` | four pointers per 16-byte record, all ASCII IDs |
| DATA02 `*.csb` | `CSVB` | compiled CSV. Row count at 8, then pairs (offset, actual column count) at 0x10. Each cell is a u32 file pointer or zero. Row 0 holds keys |
| DATA02 `systext.csv` | - | 11 quoted UTF-8 dialogs including title, preserve tabs and CRLF |
| DATA03 `*.tbl` | `STRTBL10` | u32 size and row count at 8, then (count, offset) pairs to arrays of (length incl. NUL, byte offset). Update both on insertion. No alignment between payloads |
| DATA03 `chara.lst` | - | text after first comma, includes developer notes |
| DATA03 `effect.tfl` | - | count, then 140-byte records, 64-byte field at +20 decimal |
| DATA03 `*.tbv`, `*.lt` | - | TBVD comments after 12 + 12 × count bytes. Layer labels at +4 in 304-byte records after count |
| DATA07 `*.map` (1,406) | - | titles at 0x20 (64 bytes), briefings at 0x60 (512 bytes), followed by event IDs |
| DATA07 `mission.dat` | `MLST` | stride 0x88, pointers +0x30, 34, 38, 3C, 70 |
| PSP_GAME/PARAM.SFO | PSF | UTF-8 TITLE. Pointer relative to data section, update length including NUL |

SKIL and WEPN store count at 8 and u16 stride at 12. CCRT and MLST use 4 and 8. Records begin at
0x10, followed immediately by an aligned pool beginning with an empty string. All offsets above are hex
unless written in decimal for counts or sizes. The pool walker compares every start to the references,
including aliases. All op-06 operands resolve, with no interior targets.

## EBOOT and independent coverage

2,446 non-ASCII candidates from 0x304C00..0x355134, plus 16 frame names at 0x35FF30 with stride 168.
The frame table has 120 bytes before the first observed numeric fields. Check capacity in-game before
expanding. The ELF relocation table at 0x392C20 supplies segment-zero word references and pairs of HI16
and LO16 instruction offsets (nested lists in `ptr`). A high half can be shared. Confirm these references
before moving strings. No detected relocation points inside a candidate. Exclude relocated pointer words
and the nine short numeric constants in `elftext.NUMERIC` that decode as characters.

**Insertion** (`tools/elfstrings.py`): 851 of the 2,006 English strings are longer than their slots, so all of them
share the space the Japanese ones leave, unaligned, longest first, with common endings stored once. The relocation
table interleaves lui/addiu pairs: pair a low half with the last lui of its base register, not with the last HI16
entry (that gives three false references). A lui with several low halves keeps its value, and its strings stay in
range of it.

The gate checks unmasked CP932 runs of two or more kana and selected character names against extracted
boundaries in the text containers and the two ELF regions. UTF-8 uses quoted fields and typed metadata.
`python -X utf8 tools/textscan.py > work/textscan.tsv` also scanned every leaf of DATA01-08 for four-kana
runs and names. It found the DATA04 `_Name.csv` comment. Repeated kana-like patterns in pixel and texture
data are not evidence of string pools. Later ELF hits include numeric arrays and the character map around
0x37BD00. Neither scan proves runtime visibility or rules out isolated glyphs generated by code, images,
movies or unrecognized encodings. Phase 5 needs marker tests, phase 8 needs the graphics survey and tours.
