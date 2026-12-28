# PACK archives and EBOOT

## EBOOT (verified)

`PSP_GAME/SYSDIR/EBOOT.BIN` is `~PSP`; `pyeboot.decrypt(src, dst)` (both are paths) gives the plain ELF
(`work/EBOOT.ELF`, 4,616,393 B). `BOOT.BIN` is zeros. Text/rodata: file offset = vaddr + 0xC0.

## PACK (verified by `tools/build.py --identity` for DATA01-08 and their nested archives)

`DATA01.DAT` to `DATA08.DAT`, and `.pak` entries inside them. Loader: EBOOT vaddr 0x173130-0x1757B8.

| Offset | Field |
|---|---|
| 0 | `PACK` |
| 4 | u32 key length L |
| 8 | key (L bytes), XORed cyclically from the start of each masked region |
| 8+L | u32 x9: table offset, table size, name offset, name size, data base, data size, flags (bit 0: table and names masked), entry count, entry size (0x14) |
| 44+L | u32 alignment of data base and each member, in bytes |

Entry: u32 name offset (into the name table), data offset (from data base), packed size, unpacked size, flags.
Names are `DIR>file` or `file`, NUL-terminated cp932. Pad each terminated name to a multiple of four bytes.
The table starts at 48+L and the names follow it immediately. Zero-pad from the end of the names to the data
base, and after every member including the last. Outer alignment is 2048 bytes. Read the field again for
nested packs (e.g. 64 bytes in `DATA01.DAT/external.pak`).

Entry flags: low nibble = compression, 0x10 = data XORed with the key (no entry on this disc uses it).

- 0: stored.
- 1: LZSS (decompressor 0x17EF54). u32 item count N, ceil(N/8) flag bytes (LSB first, 1 = literal), then the items.
  A match is u16 LE: offset `>>4` into a 4096-byte window (write position starts at 1), length `(w&15)+2`;
  offset 0 ends.
- 2: Gage byte-pair encoding (decompressor 0x17D9F0). u32 input length, then blocks: pair table, u16 **LE** size, data.

## Rebuild

`python -X utf8 tools/build.py --identity` reads DATA01-08 directly from the verified ISO. `pack.rebuild`
decodes every member, recursively rebuilds any PACK, and compares each rebuilt archive before returning it to
its parent. It writes the headers, names, entry records and padding from scratch. Unchanged compressed entries
reuse the original compression stream. `tools/iso9660.py` (vendored from the skill) replaces one DAT at a time
in a temporary image. The build compares every byte of that image to the dump before replacing the build output.

For edits, pass `rebuild_disc` a callback taking a tuple of names and the decoded leaf bytes. Return the original
bytes to leave the file alone. A changed member and its changed parents are stored raw (compression nibble 0).
`tests/test_identity.py` grows `DATA01.DAT/external.pak/gin.gim` and checks the result and following members
through the unpacker. The phase 5 marker build loaded relocated DATA02, DATA03 and DATA07 in PPSSPP.
See [markers.md](markers.md). The selective rebuild copies non-selected entries as stored.

## Disc layout

`DATA09.DAT`, `DATA10.DAT` are PMF movies (`PSMF`). Fonts: no font file in the packs; EBOOT imports `sceLibFont`
(`libfont.prx`), so text is most likely drawn with the firmware PGF fonts (guess: confirm in phase 5).
Free space: none needed in place. PACK offsets are table-based and `iso9660.patch` moves a grown file to the image end.
