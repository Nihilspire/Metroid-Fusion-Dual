"""story.py: the way from room to room over the ROM's own doors, and the story's steps in order."""
from move import *
import objs as O
NOWAY = {(0, 0), (0, 10), (0, 12), (0, 196), (2, 50), (2, 102), (3, 59), (4, 98), (5, 84)}      # door rows with no way onto them (RAM-MAP.md)
class Story(Mover):
    def __init__(self, *a, **k):
        super().__init__(*a, **k); self.byroom = {}; self.block = {}; self.visited = {}; self.changes = []
        for (a, i), d in self.doors.items():
            if (a, i) not in NOWAY: self.byroom.setdefault((a, d['src']), []).append(i)
        self.ev0 = 0; self.moved = {}; o = self.rom.find(bytes((2, 19, 22, 69)))                   # doors that lead elsewhere from some step on
        while self.rom[o - 4] < 7 and self.rom[o - 2] < 110 and (self.rom[o - 4], self.rom[o - 3]) in self.doors and self.rom[o - 2]: o -= 4
        while self.rom[o] < 7 and self.rom[o + 2]: self.moved.setdefault((self.rom[o], self.rom[o + 1]), []).append((self.rom[o + 2], self.rom[o + 3])); o += 4
    def each(self, g):
        super().each(g)
        if g.mode == 1:
            k = (g.area, g.room)
            if k not in self.visited: self.visited[k] = g.frame
        if g.event != self.ev0: self.changes.append((g.frame, self.ev0, g.event, g.area, g.room)); self.say(f'*** event {self.ev0} -> {g.event} in {g.area}:{g.room}'); self.ev0 = g.event
    def far(self, a, i):
        """door i's other side: (area, door)"""
        d = self.doors[(a, i)]; n = [(e, t) for e, t in self.moved.get((a, i), ()) if e <= self.g.event]
        return (self.conn.get((a, i), a) if d['t'] == 1 else a, max(n)[1] if n else d['dst'])
    def cells_of(self, a, i): d = self.doors[(a, i)]; return ((d['x0'] + d['x1']) // 2 if d['y0'] == d['y1'] else d['x0'], d['y1'])
    def leg(self, k, a, b):
        """what it costs from cell a to cell b in room k"""
        q = (k, a, b)
        if q not in self.legcache:
            R = self.rooms.get(('new',) + k) or self.rooms.get(('mid',) + k)
            if not R: self.legcache[q] = 60
            else:
                w, h, col, beh, clip = R; g = self.cost_grid(w, h, col, clip); f = lambda c: (min(max(c[0], 0), w - 1), min(max(c[1], 1), h - 1)); p = self.path(w, h, g, f(a), [f(b)]); self.legcache[q] = p[0] if p else 900
        return self.legcache[q]
    def route(self, target):
        """doors to take from here to room target=(area, room)"""
        g = self.g; here = (g.area, g.room); q = [(0, 0, here, self.at(), [])]; done = set(); n = 0
        while q:
            c, _, k, at, way = heapq.heappop(q)
            if k == target: return c, way
            if (k, at) in done: continue
            done.add((k, at))
            for i in self.byroom.get(k, []):
                a = k[0]; fa, fd = self.far(a, i); D = self.doors.get((fa, fd))
                if not D: continue
                n += 1; heapq.heappush(q, (c + self.leg(k, at, self.cells_of(a, i)) + 15 + self.block.get((a, i), 0) + (60 if self.doors[(a, i)]['t'] == 1 else 0), n, (fa, D['src']), self.cells_of(fa, fd), way + [(a, i)]))
        return None
    def travel(self, target, tries=60):
        g = self.g
        for t in range(tries):
            if not self.playing() and not self.settle(900): return False
            if (g.area, g.room) == target: return True
            r = self.route(target)
            if not r: self.say('no way to', target); return False
            a, i = r[1][0]; ev = g.event; got = self.take(a, i)
            if not got: self.block[(a, i)] = self.block.get((a, i), 0) + 400; self.say(f'door {a}/{i} (type {self.doors[(a, i)]["t"]}) of {g.area}:{g.room} would not go; mode {g.mode}.{g.sub}')
            elif g.event != ev: self.block.clear()
        return False
    # ---- people and pads
    def pad(self, sid):
        """onto the sprite sid and stand there"""
        s = [s for s in self.sprites() if s['id'] == sid]
        if not s: self.say('no sprite %02X here' % sid, ['%02X' % x['id'] for x in self.sprites()]); return None
        s = s[0]; cell = (s['x'] >> 6, (s['y'] - 4) >> 6); r = self.goto(cell); self.g.poke16(X, s['x']); self.g.run('', 40); return s
    def talk(self, n=4000):
        """through whatever talk or screen is up, back to play"""
        g = self.g; k = 0
        while k < n:
            if self.playing() and g.u8(0x300004A) == 0 and k > 200: break
            g.run('A', 3); g.run('', 5); k += 8
        return self.playing()
