# PACK archives and EBOOT

## EBOOT (verified)

`PSP_GAME/SYSDIR/EBOOT.BIN` is `~PSP`; `pyeboot.decrypt(src, dst)` (both are paths) gives the plain ELF
(`work/EBOOT.ELF`, 4,616,393 B). `BOOT.BIN` is zeros. Text/rodata: file offset = vaddr + 0xC0.

## PACK (verified: every entry of DATA01-07 unpacks to its declared size; `tools/pack.py`)

`DATA01.DAT` to `DATA08.DAT`, and `.pak` entries inside them. Loader: EBOOT vaddr 0x173130-0x1757B8.

| Offset | Field |
|---|---|
| 0 | `PACK` |
| 4 | u32 key length L |
| 8 | key (L bytes), XORed cyclically from the start of each masked region |
| 8+L | u32 x9: table offset, table size, name offset, name size, data base, data size, flags (bit 0: table and names masked), entry count, entry size (0x14) |

Entry: u32 name offset (into the name table), data offset (from data base), packed size, unpacked size, flags.
Names are `DIR>file` or `file`, NUL-terminated cp932.

Entry flags: low nibble = compression, 0x10 = data XORed with the key (no entry on this disc uses it).

- 0: stored.
- 1: LZSS (decompressor 0x17EF54). u32 item count N, ceil(N/8) flag bytes (LSB first, 1 = literal), then the items.
  A match is u16 LE: offset `>>4` into a 4096-byte window (write position starts at 1), length `(w&15)+2`;
  offset 0 ends.
- 2: Gage byte-pair encoding (decompressor 0x17D9F0). u32 input length, then blocks: pair table, u16 **LE** size, data.

**Rebuild:** unchanged entries keep their bytes; an edited entry can be stored raw (flags 0), so no compressor is
needed (the loader dispatches on the nibble; unverified in-game until phase 3/5).

## Disc layout

`DATA09.DAT`, `DATA10.DAT` are PMF movies (`PSMF`). Fonts: no font file in the packs; EBOOT imports `sceLibFont`
(`libfont.prx`), so text is most likely drawn with the firmware PGF fonts (guess: confirm in phase 5).
Free space: none needed in place. PACK offsets are table-based and `iso9660.patch` moves a grown file to the image end.
