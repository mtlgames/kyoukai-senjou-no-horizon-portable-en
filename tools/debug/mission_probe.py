"""Measure the mission window with the client filled and the four live substitutions.

Use after marker_tour.py route2. Changes only the running copy of the marker build.
"""
import re
import struct

import warp
from psp_game import BASE
from marker_tour import BASE as QA, OUTPUT


def main():
    out = QA / 'fields'
    out.mkdir(exist_ok=True)
    g = warp.Game(str(OUTPUT), str(out), state=str(QA / 'route2/party.ppst'))
    try:
        for offset, ident, text in [(0x352088, b'RE0', b'RE0\nReq\nJob'),
                                    (0x35209c, b'RE1', b':\n:\n:'),
                                    (0x352190, b'RE6', b'%s RE6 %s\n%s\n%s')]:
            addr = BASE + offset - 0xc0
            assert g.mem(addr, 3) == ident, 'requires marker build'
            assert len(text) <= len(g.cstr(addr))
            g.write(addr, text + b'\0')
        # The first job in April has an empty client. Exercise the real
        # 0x34 field by redirecting just that pointer to a named client.
        low = 0x08800000
        ram = b''.join(g.mem(a, 0x100000) for a in range(low, 0x0a000000, 0x100000))
        patched = 0
        for m in re.finditer(b'MM0002A\0', ram):
            at = m.start()
            fields = struct.unpack_from('<4I', ram, at + 0x30)
            origin = at - 0x3a80
            base = origin if fields[0] < low else -low
            if ram[base+fields[0]:base+fields[0]+3] != b'OB3':
                continue
            first = ram.find(b'O26 Quick', origin)
            if first < 0 or first - origin > 0x50000:
                raise ValueError('client missing')
            print('client', hex(first+low), flush=True)
            g.write(low + at + 0x34, struct.pack('<I', first - base))
            patched += 1
        assert patched == 1, 'expected one active MM0002A'
        g.tap('down')
        g.tap('circle', 240)
        warp.dismiss(g)
        g.run(120)
        g.shot('mission.png')
    finally:
        g.close()


if __name__ == '__main__':
    main()
