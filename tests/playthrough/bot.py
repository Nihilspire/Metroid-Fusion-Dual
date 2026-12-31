"""bot.py: plays Metroid Fusion by its own rules on the PC, for the scripted playthrough. Samus is moved along a path through each room (her place is written each
frame, so she flies), real doors and pads are used, and the game itself decides what happens. Everything is kept on the tape (fp.Game)."""
import heapq, os, struct, sys
sys.dont_write_bytecode = True
from fp import Game, L, bits
W = {'usa': os.path.expanduser('~/fusion-usa'), 'eu': os.path.expanduser('~/fusion-work')}
SHOTS = './'
class Bot:
    def __init__(self, reg, d, verbose=1):
        self.rom = open(W[reg] + '/rom.gba', 'rb').read(); sh = -0x65C if reg == 'usa' else 0
        self.DOORS = [o + sh for o in (0x3c068c, 0x3c1034, 0x3c15a4, 0x3c1c88, 0x3c26a8, 0x3c20cc, 0x3c2c3c)]
        self.g = Game(W[reg] + '/rom.gba', d); self.v = verbose; self.doors = {}
        for a in range(7):
            o = self.DOORS[a]; i = 0
            while self.rom[o + i * 12]:
                t, src, x0, x1, y0, y1, dst, ex, ey = struct.unpack_from('<BBBBBBBbb', self.rom, o + i * 12); self.doors[(a, i)] = dict(a=a, i=i, t=t & 15, f=t >> 4, src=src, x0=x0, x1=x1, y0=y0, y1=y1, dst=dst); i += 1
        o = self.rom.find(bytes([0, 0x43, 1, 0, 0x44, 2, 0, 0x7F, 2])); self.conn = {}
        while self.rom[o] != 0xFF: self.conn[(self.rom[o], self.rom[o + 1])] = self.rom[o + 2]; o += 3
        g = self.g; self.boost = True; g.hook = self.each; self.last = None; self.log = []
    def say(self, *a):
        s = ' '.join(str(x) for x in a); self.log.append((self.g.frame, s))
        if self.v: print(f'[{self.g.frame}] {s}', flush=True)
    def each(self, g):
        if g.mode == 1 and g.frame % 4 == 0 and self.boost:             # as the app's INFINITE ENERGY code
            m = g.u16(0x3001312)
            if 70 <= g.event < 110 and 0 < m < 1099: m = 1099; g.poke16(0x3001312, m)      # and ten tanks for the last third
            if g.u16(0x3001310) and g.u16(0x3001310) < m: g.poke16(0x3001310, m)
        k = (g.mode, g.area, g.room, g.event)
        if k != self.last: self.last = k; self.say(f'mode {g.mode}.{g.sub} room {g.area}:{g.room} event {g.event}')
    # ---- the room
    def clip(self):
        g = self.g; w, h = g.u16(0x30000A0), g.u16(0x30000A2); ptr = g.u32(0x300009C); d = g.mem(ptr, w * h * 2); return w, h, struct.unpack('<%dH' % (w * h), d)
    def solid(self):
        g = self.g; w, h, c = self.clip(); pc, pb = g.u32(0x3004DE0), g.u32(0x3004DE4); col = g.mem(pc, 0x400) if pc >> 24 != 8 else self.rom[pc & 0xFFFFFF:(pc & 0xFFFFFF) + 0x400]
        beh = struct.unpack('<1024H', self.rom[pb & 0xFFFFFF:(pb & 0xFFFFFF) + 0x800] if pb >> 24 == 8 else g.mem(pb, 0x800))
        return w, h, c, col, beh
    def sprites(self):
        g = self.g; d = g.mem(0x3000140, 24 * 0x38); r = []
        for i in range(24):
            s = d[i * 0x38:(i + 1) * 0x38]; st, y, x = struct.unpack_from('<HHH', s)
            if st & 1: r.append(dict(i=i, st=st, x=x, y=y, id=s[0x1D], pose=s[0x24], hp=struct.unpack_from('<H', s, 0x14)[0], slot=s[0x1E], w=s[0x2C:0x38].hex()))
        return r
    def show(self, name): self.g.shot(SHOTS + name + '.png')
