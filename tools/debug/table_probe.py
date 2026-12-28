"""Which battle tables reached memory? Run after marker_tour.py fight."""
from collections import defaultdict

import warp
from marker_tour import BASE, OUTPUT


def main():
    g = warp.Game(str(OUTPUT), str(BASE / 'tables'), state=str(BASE / 'fight/battle.ppst'))
    try:
        g.run(120)
        g.shot('entry.png')
        g.run(360)
        g.shot('message.png')
        ram = b''.join(g.mem(a, 0x100000) for a in range(0x08800000, 0x0a000000, 0x100000))
        files = defaultdict(list)
        for line in (BASE / 'text.tsv').read_text(encoding='utf8').splitlines():
            key, group, _, value, _ = line.split('\t')
            if group == 'battle' and key.startswith('DATA03'):
                files[key.split(':')[0]].append(value.encode('ascii') + b'\0')
        for name, samples in files.items():
            hits = [s[:3].decode() for s in samples[:8] if s in ram]
            print(name, hits)
    finally:
        g.close()


if __name__ == '__main__':
    main()
