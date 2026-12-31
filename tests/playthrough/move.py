"""move.py: getting about. Mover(Bot): paths in a room, doors, the way from room to room."""
import heapq, os, pickle
from bot import *
PASS = {0, 2, 3, 4, 5, 6, 7, 10, 11, 12}
X, Y, POSE, DIR = 0x300125A, 0x300125C, 0x3001245, 0x3001256
class Mover(Bot):
    speed = 16                                    # sub-pixels a frame (64 a block): 4 pixels
    def __init__(self, *a, **k):
        super().__init__(*a, **k); self.rooms = pickle.load(open(os.path.expanduser('~/fusion-play/rooms.pkl'), 'rb')); self.bad = {}; self.legcache = {}; self.seen = {}
    # ---- grids
    def cost_grid(self, w, h, col, clip):
        """what it costs her to be in a cell: air 0, a hatch, a tank or a breakable block a little, rock a lot"""
        return [30 if v < 0x8000 and c not in PASS else 4 if v >= 0x8000 else 0 for c, v in zip(col, clip)]
    def grid(self): w, h, c, col, beh = self.solid(); cc = [col[v] if v < 0x400 else 0 for v in c]; return w, h, self.cost_grid(w, h, cc, c)
    @staticmethod
    def path(w, h, g, start, goals, best=None):
        """cells for her feet; the cell above counts too (she's two tall)"""
        goals = set(goals); D = {start: 0}; P = {}; q = [(0, start)]
        while q:
            d, u = heapq.heappop(q)
            if d > D[u]: continue
            if u in goals:
                r = [u]
                while u in P: u = P[u]; r.append(u)
                return d, r[::-1]
            x, y = u
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
                a, b = x + dx, y + dy
                if not (0 <= a < w and 1 <= b < h): continue
                c = g[b * w + a]; k = g[(b - 1) * w + a]
                if dx and dy and (g[y * w + a] or g[b * w + x] or g[(y - 1) * w + a] or g[(b - 1) * w + x]): continue
                n = d + (1.4 if dx and dy else 1) + c + min(k, 6)
                if n < D.get((a, b), 1e9): D[(a, b)] = n; P[(a, b)] = u; heapq.heappush(q, (n, (a, b)))
        return None
    def at(self): return self.g.x >> 6, self.g.y >> 6
    def put(self, x, y):
        g = self.g; g.poke16(X, x); g.poke16(Y, y); g.poke16(0x3001260, 0)       # and no fall speed
    def fly(self, cells, until=None, pad='', speed=None):
        """along the cells, her feet at each one's floor; stops when until() says so. True: got there"""
        g = self.g; s = speed or self.speed; x, y = g.x, g.y
        for i, (cx, cy) in enumerate(cells):
            tx, ty = cx * 64 + 32, cy * 64 + 60
            while (x, y) != (tx, ty):
                x += max(-s, min(s, tx - x)); y += max(-s, min(s, ty - y)); self.put(x, y)
                g.run(pad or ('R' if tx > x else 'L' if tx < x else ''), 1)
                if until and until(): return False
        return True
    def playing(self): return self.g.mode == 1 and self.g.sub == 2
    def wait(self, until, n=1500):
        """n frames at most, until it's so; a scene, a talk or a screen gets A pressed"""
        g = self.g; f = g.frame
        while g.frame - f < n:
            if until(): return True
            if g.mode in (1, 9, 11): g.run('', 1)
            else: g.run('A', 3).run('', 5)
        return until()
    def settle(self, n=400, extra=0):
        """until she's in play and still"""
        g = self.g; k = 0
        self.wait(self.playing, max(n, 4000))
        for t in range(150):                                # held in a pad's pose (a download, a message): until she can walk again
            if g.pose not in (0x17, 0x36, 0x39, 0x3D, 0x3E): break
            g.run('L' if t % 3 == 0 else 'A' if t % 3 == 1 else '', 4); g.run('', 8); self.wait(self.playing, 4000)
        for t in range(1500):                               # an ability just won: the world stands still for the jingle
            if g.pose not in (0x11, 0x12): break
            g.run('', 1)
        g.run('', extra); return self.playing()
    def goto(self, cell, until=None, **k):
        w, h, g = self.grid(); c = self.at(); p = self.path(w, h, g, (min(max(c[0], 0), w - 1), min(max(c[1], 1), h - 1)), [cell])
        return self.fly(p[1], until, **k) if p else None
    # ---- doors
    def door_cells(self, d): return [(x, d['y1']) for x in range(d['x0'], d['x1'] + 1)]
    def hatch_side(self, d, w): return 1 if d['x0'] > w / 2 else -1
    def stand(self):
        """up from a ball, where there's room over her head"""
        g = self.g; w, h, G = self.grid(); x, y = self.at()
        if g.pose in (0x0B, 0x0C, 0x0D, 0x0E, 0x0F, 0x10) and 0 < y < h and 0 <= x < w and G[(y - 1) * w + x] < 4:
            for _ in range(5):
                g.run('U', 3); g.run('', 7)
                if g.pose < 7: break
    def take(self, a, i, shots=6):
        """through door i of this room. Returns where it led, or None"""
        self.stand(); g = self.g; d = self.doors[(a, i)]; w, h, G = self.grid(); here = (g.area, g.room, g.u8(0x300002E))
        def gone(): return g.mode != 1 or g.sub != 2 or (g.area, g.room) != here[:2]
        A = [s for s in self.sprites() if s['id'] == 0xA1]
        if A and (d['t'] == 1 or abs((A[0]['x'] >> 6) - self.cells_mid(d)) <= 1): return self.ride(d, A[0])
        if d['t'] == 1: return self.lift(d)
        # which side the room is on: the side of the door with more air
        x0, y1 = d['x0'], d['y1']; side = 0
        for s in (1, -1):
            n = sum(1 for k in range(1, 6) for y in range(d['y0'], y1 + 1) if 0 <= x0 + s * k < w and G[y * w + x0 + s * k] < 30)
            if side == 0 or n > side[0]: side = (n, s)
        inn = side[1]; stand = (x0 + inn * 4, y1)
        if not (0 <= stand[0] < w): stand = (x0 + inn * 2, y1)
        wide = d['x1'] > d['x0'] and d['y0'] == d['y1']                            # a door in a floor or a ceiling
        if wide: stand = ((d['x0'] + d['x1']) // 2, y1 - 3 if y1 > h // 2 else y1 + 4)
        r = self.goto(stand, gone)
        if r is False: return self.arrived(here)
        self.stand(); self.camera(stand)
        if not wide and any(G[y1 * w + x0 + inn * k] == 4 for k in range(1, 4)):
            g.poke16(DIR, 0x20 if inn > 0 else 0x10); k = 'L' if inn > 0 else 'R'
            for n in range(shots):
                if all(self.grid()[2][y1 * w + x0 + inn * j] != 4 for j in range(1, 4)): break
                self.hold(stand); g.run(k, 1); self.hold(stand); g.run('B', 4); [self.hold(stand) or g.run('', 1) for _ in range(14)]
        if not wide:                                        # on her own feet for the last steps, so the picture is where the game wants it
            f0 = g.y; g.run('', 24); k = 'R' if inn < 0 else 'L'; last = None; still = 0
            if abs(g.y - f0) > 40: self.hold(stand); self.camera(stand)
            else:
                self.camera(None)
                for _ in range(90):
                    if gone(): break
                    g.run(k, 1); still = still + 1 if g.x == last else 0; last = g.x
                    if still > 8: break
        if not gone(): r = self.goto((x0 if not wide else (d['x0'] + d['x1']) // 2, y1), gone, speed=10)
        for _ in range(20):
            if gone(): break
            g.run('', 1)
        return self.arrived(here)
    def camera(self, cell, n=1200):
        """stays there until the picture has stopped moving"""
        g = self.g; last = None; still = 0
        for _ in range(n):
            if cell: self.hold(cell)
            g.run('', 1); c = g.mem(0x3001228, 4); still = still + 1 if c == last else 0; last = c
            if still > 5: break
    def hold(self, cell): self.put(cell[0] * 64 + 32, cell[1] * 64 + 60)
    def arrived(self, here):
        g = self.g
        self.wait(self.playing, 4000)
        now = (g.area, g.room, g.u8(0x300002E)); return now if now != here else None
    @staticmethod
    def cells_mid(d): return (d['x0'] + d['x1']) // 2
    def ride(self, d, s):
        """a lift: onto its platform, up or down, and off when it has stopped"""
        g = self.g; here = (g.area, g.room, g.u8(0x300002E)); cell = (s['x'] >> 6, (s['y'] - 8) >> 6); self.goto(cell); g.poke16(X, s['x']); g.run('', 30)
        k = 'U' if d['y0'] < cell[1] else 'D'
        for t in range(6):
            g.run(k, 12); g.run('', 20)
            if not self.playing() or (g.area, g.room) != here[:2] or abs(g.y - s['y']) > 40: break
            k = 'UD'[(t // 2) % 2]
        if not self.wait(lambda: (g.area, g.room) != here[:2] and self.playing(), 9000): return None
        y = None; still = 0
        for _ in range(1500):                       # she's carried on to the platform's place
            g.run('', 1); still = still + 1 if (g.y == y and self.playing()) else 0; y = g.y
            if still > 25: break
        return (g.area, g.room, g.u8(0x300002E))
    def lift(self, d):
        g = self.g; here = (g.area, g.room, g.u8(0x300002E)); self.goto((d['x0'], d['y1'])); g.run('', 30)
        for k in 'UD':
            for _ in range(8): g.run(k, 10); g.run('', 5)
            if not self.playing(): break
            if (g.area, g.room) != here[:2]: break
        self.wait(lambda: (g.area, g.room) != here[:2] and self.playing(), 9000)
        now = (g.area, g.room, g.u8(0x300002E)); return now if now[:2] != here[:2] else None
