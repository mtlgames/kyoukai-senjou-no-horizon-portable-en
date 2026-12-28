# Reverse-engineering notes

One file per subsystem (text engine, pointers, compression, font, graphics). Mark every finding with how far it is
proven, so a later session doesn't build on a guess:

- **verified** - and how: a decoded known string, a corrupt-and-boot test, a breakpoint hit on the drawing path, a
  passing roundtrip test. Name the test or savestate.
- **guess** - and why it seems likely (byte pattern, another game, an earlier patch's notes). Promote it to verified
  before code depends on it.

Addresses are for the dump in `rom.sha1` unless a note says otherwise.

| File | Covers | State |
|---|---|---|
| pack.md | PACK archives, EBOOT, disc layout | byte-identical rebuild and enlarged archives booted |
| markers.md | ID image, insertion, stock font, window evidence | PPSSPP cold boots and field checks |
| text.md | script and table formats, EBOOT references, coverage | extraction and byte roundtrips verified, display roles provisional |
| debug.md | script loading, save format, screens, debug tool | verified |
| graphics.md | graphics-text survey | draft |
