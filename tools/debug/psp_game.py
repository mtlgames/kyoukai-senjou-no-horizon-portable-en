"""Shared PPSSPP helpers for the debug tool: boot the game, stop on code hooks, mash through screens.

Addresses are EBOOT vaddrs (load base 0x08804000, checked at boot). PPSSPP driver: the skill's psp.py.
"""
import os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.join(ROOT, 'tools'))
from skill import SKILL  # noqa: E402
sys.path.append(os.path.join(SKILL, 'scripts'))
import psp  # noqa: E402

BASE = 0x08804000
SPRINTF = 0x17b958          # (dst, fmt, arg...)


class Game(psp.Run):
    def __init__(self, iso, out, **kw):
        super().__init__(psp.find_emu(None), iso, out, **kw)
        self.ws.s.settimeout(600)
        self.hooks = {}      # ram address -> fn(game)
        self.f = 0
        assert self.cstr(BASE + 0x308978) == 'SCRIPT>EV_%s.bin', 'EBOOT not at the expected base'

    def hook(self, vaddr, fn):
        self.ws.call('cpu.breakpoint.add', address=BASE + vaddr, enabled=True)
        self.hooks[BASE + vaddr] = fn

    def unhook(self, vaddr):
        self.ws.call('cpu.breakpoint.remove', address=BASE + vaddr)
        self.hooks.pop(BASE + vaddr, None)

    def reg(self, name): return self.ws.call('cpu.getReg', name=name)['uintValue']
    def set_reg(self, name, v): self.ws.call('cpu.setReg', name=name, value=v)
    def write(self, addr, data):
        import base64
        self.ws.call('memory.write', address=addr, base64=base64.b64encode(data).decode())

    def cstr(self, addr, n=64):
        try:
            return self.mem(addr, n).split(b'\0')[0].decode('cp932', 'replace')
        except RuntimeError:       # not a pointer (a %d argument)
            return ''

    def mem(self, addr, size): return self.ws.mem(addr, size)

    def run(self, frames, keys=()):
        """Advance FRAMES frames holding KEYS, serving hooks on the way."""
        self.press(set(keys))
        self.f += frames
        target = self.base + round(self.f * psp.FRAME_US)
        while True:
            st = self.ws.call('cpu.status')
            if st['stepping']:
                pc = st['pc']
                if pc in self.hooks and st.get('_hooked') is None and pc != getattr(self, '_done', None):
                    self.hooks[pc](self)
                    self._done = pc       # resuming from a breakpoint does not re-hit it
                    continue
                if st['us'] >= target - 100: return
                self._done = None
                self.ws.call('cpu.runUntilTime', us=target)
            self.wait_stop(target)

    def tap(self, key, after=30):
        self.run(6, [key]); self.run(after)

    def boot_to_menu(self):
        """tools/routes/boot.txt: ends on the title menu (NEW GAME / LOAD)."""
        with open(os.path.join(ROOT, 'tools', 'routes', 'boot.txt')) as fh:
            for n, keys in psp.parse_route(fh.read()):
                self.run(n, keys)
