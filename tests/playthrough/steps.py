"""steps.py FROM TO [reg]: plays the story's steps one by one. Each starts from the state the last one left (ev/N.st) and keeps its own piece of the tape (ev/N.tape)."""
import pickle, time
from story import *
BALL = (0x0B, 0x0C, 0x0D, 0x0E, 0x0F, 0x10); CHARGED = (0x78,); SP = {}; HURT = (0x11, 0x12); HELD = (0x3C, 0x40); LOOK = int(os.environ.get('LOOK', 300))
def step(*evs):
    def f(fn):
        for e in evs: SP[e] = fn
        return fn
    return f
class Player(Story):
    def missiles(self): return self.g.u8(0x300131B) & 15
    def shoot(self, d='', n=1, missile=None):
        """n shots; d: held buttons (an aim). Missiles while she has them"""
        g = self.g; m = 'W' if (self.missiles() if missile is None else missile) else ''
        if m and g.u16(0x3001314) < 5: g.poke16(0x3001314, 200)
        for _ in range(n): g.run(d + m + 'B', 3); g.run(d + m, 5)
    def boss(self, ids):
        if callable(ids): r = [s for s in ids(self.sprites()) if s['hp']]; return max(r, key=lambda s: s['hp']) if r else None
        r = [s for s in self.sprites() if s['id'] in ids and s['hp']]; return max(r, key=lambda s: s['hp']) if r else None
    def fight(self, ids, n=6000, done=None, weak=True, dist=4, dy=0, ways=(0, 1, 2, 3, 4)):
        """shoots at the sprites ids until done() or none is left; weak: the first hit leaves it at one hit's worth"""
        g = self.g; hp = {}; t0 = g.frame; seen = False; turn = 0; dry = 0
        while g.frame - t0 < n:
            if done and done(): return True
            if g.mode != 1: g.run('A', 4); g.run('', 6); continue
            if g.pose in HELD: g.run('B', 4); g.run('', 4); continue                                 # swallowed by Zazabi, carried by Yakuza: firing gets her out
            if g.pose in HURT:                                                                       # thrown back: until she's on her feet
                for _ in range(50):
                    g.run('', 1)
                    if g.pose not in HURT: break
                else: g.poke8(POSE, 0)
            b = self.boss(ids)
            if not b:
                if seen and not done: return True
                g.run('', 4); continue
            if not seen: seen = True; self.say('fight', '%02X' % b['id'], 'hp', b['hp'], 'at', b['x'] >> 6, b['y'] >> 6)
            if g.pose in BALL:                                                                       # out of the ball
                for _ in range(4):
                    g.run('U', 3); g.run('', 6)
                    if g.pose not in BALL: break
            k = b['i']
            if weak and k in hp and b['hp'] < hp[k] and b['hp'] > 2: g.poke16(0x3000140 + k * 0x38 + 0x14, 1); self.say('hit', '%02X' % b['id'], hp[k], '->', b['hp'])
            if hp.get(k, 1e9) > b['hp']: dry = 0
            hp[k] = b['hp']; dry += 1; way = ways[dry // 14 % len(ways)]                                           # nothing hit for a while: from another side
            turn += 1; w, h, G = self.grid(); bx, by = b['x'] >> 6, (b['y'] - 8 >> 6) + dy + (0, -1, 0, 1, -2, 0, -1, 1, 2)[turn // 3 % 9]; R = self.arena(w, h, G); cx, cy = self.at(); best = None
            if way in (3, 4):                                                                        # from below (up) or from above (down, in the air)
                v = 1 if way == 3 else -1; c = [(abs(q - dist - (v > 0)), bx + o, by + v * q) for q in range(2, dist + 4) for o in (0, -1, 1) if (bx + o, by + v * q) in R]
                if c:
                    _, x, y = min(c); m = 'W' if self.missiles() else ''
                    if m and g.u16(0x3001314) < 5: g.poke16(0x3001314, 200)
                    for f in range(10): self.near(b['x'], y * 64 + 60); g.run(('U' if v > 0 else 'D') + m + ('B' if f in (4, 5, 6) else ''), 1)
                    continue
            for s in ((1, -1), (1,), (-1,))[way if way < 3 else 0]:
                for q in range(1, dist + 3):
                    x = bx + s * q
                    if (x, by) in R and all((x - s * j, by) in R or j >= q - 1 for j in range(q)): v = abs(q - dist) * 3 + abs(x - cx) + abs(by - cy); best = min(best, (v, x, by, s)) if best else (v, x, by, s)
            if best: _, x, y, s = best
            else: _, x, y = min((abs(x - bx) + 3 * abs(y - by) + (8 if abs(x - bx) < 2 else 0), x, y) for x, y in R); s = 1 if x > bx else -1
            d = 'L' if s > 0 else 'R'; g.poke16(DIR, 0x20 if s > 0 else 0x10); m = 'W' if self.missiles() else ''
            if m and g.u16(0x3001314) < 5: g.poke16(0x3001314, 200)
            for f in range(8):
                self.near(x * 64 + 32, y * 64 + 60); g.run((d if f < 2 else '') + m + ('B' if f in (2, 3, 4) else ''), 1)
        return False
    def charge(self, ids, n=3000, done=None, dist=5):
        """the same with charged shots: away from it while the beam charges, then level with it, and let go"""
        g = self.g; t0 = g.frame; hp = {}; self.say('charged shots at', ids if not callable(ids) else '')
        while g.frame - t0 < n:
            b = self.boss(ids)
            if (done and done()) or not b: return True
            for f in range(84):
                b = self.boss(ids)
                if not b or g.mode != 1: break
                if hp.get(b['i'], 0) > b['hp'] > 2: g.poke16(0x3000140 + b['i'] * 0x38 + 0x14, 1); self.say('hit', '%02X' % b['id'], hp[b['i']], '->', b['hp'])
                hp[b['i']] = b['hp']; R = self.arena(*self.grid()); q = dist + 3 if f < 60 else dist
                if f % 6 == 0:
                    want = b['y'] + 72; bx = b['x'] / 64
                    x, y = min(R, key=lambda c: abs(abs(c[0] + .5 - bx) - q) * 3 + abs(c[1] * 64 + 60 - want) / 64 * (1 if f < 60 else 3) + (abs(c[0] - g.x / 64) + abs(c[1] - g.y / 64)) * .4); s = 1 if x > bx else -1
                ty = y * 64 + 60 if abs(y * 64 + 60 - want) > 64 else want
                self.near(x * 64 + 32, min(ty, y * 64 + 60), 40); g.poke16(DIR, 0x20 if s > 0 else 0x10); g.run('B', 1)
            g.run('', 14)
        return False
    def sax(self, n=9000, done=None, spin=(68, 69, 70, 71), dist=5):
        """the SA-X: the beam stays charged and is let go only when she isn't in her Screw Attack"""
        g = self.g; t0 = g.frame; held = 0; last = None; ps = {}
        while g.frame - t0 < n:
            if done and done(): return True
            b = self.boss([0xC0])
            if not b: return True
            if g.mode != 1: g.run('A', 3); g.run('', 5); held = 0; continue
            if last is not None and b['hp'] < last: self.say('hit SA-X', last, '->', b['hp'], 'pose', b['pose']); (g.poke16(0x3000140 + b['i'] * 0x38 + 0x14, 1) if b['hp'] > 2 else None)
            last = min(b['hp'], 1) if last is not None and b['hp'] < last else b['hp']
            if g.pose in (0x30, 0x31): g.run('L' if g.frame & 4 else 'R', 2); held = 0; continue                       # frozen: shake free
            ps[b['pose']] = ps.get(b['pose'], 0) + 1; R = self.arena(*self.grid()); bx = b['x'] / 64; safe = b['pose'] not in spin; by = b['y'] if safe else 29 * 64; q = dist if safe else dist + 2
            if safe and held < 70: by -= 200                                                                             # over its line of fire until the beam is ready
            x, y = min(R, key=lambda c: abs(abs(c[0] + .5 - bx) - q) * 3 + abs(c[1] * 64 + 60 - by) / 64 * 3 + (abs(c[0] - g.x / 64) + abs(c[1] - g.y / 64)) * .4); s = 1 if x > bx else -1
            self.near(x * 64 + 32, y * 64 + 60, 40); g.poke16(DIR, 0x20 if s > 0 else 0x10)
            if held > 75 and safe and g.frame - t0 > LOOK and abs(g.y - by) < 64 and abs(g.x - b['x']) < 64 * 8: g.run('L' if s > 0 else 'R', 1); g.run('', 5); held = 0
            else: g.run('B', 1); held += 1
        self.say('SA-X poses', ps); return False
    def omega(self, n=5000, done=None):
        """the Omega Metroid: only its chest, under the jaw, and only the charged beam: from the floor, aimed up at a slant"""
        g = self.g; t0 = g.frame; held = 0; last = None
        while g.frame - t0 < n:
            if done and done(): return True
            b = self.boss([0xC3])
            if not b: return True
            if g.mode != 1: g.run('A', 3); held = 0; continue
            if last is not None and b['hp'] < last: self.say('hit the Omega Metroid', last, '->', b['hp']); (g.poke16(0x3000140 + b['i'] * 0x38 + 0x14, 1) if b['hp'] > 2 else None)
            last = min(b['hp'], 1) if last is not None and b['hp'] < last else b['hp']
            near = held > 70 and g.frame - t0 > LOOK; tx = max(5 * 64, b['x'] - 96 - (190 if near else 400)); self.near(tx, 11 * 64 - 1, 24); g.poke16(DIR, 0x10)
            if near and abs(g.x - tx) < 24 and g.pose not in HURT + (0x3F,): g.run('Q', 8); held = 0; g.run('', 6)
            else: g.run('BQ' if near else 'B', 1); held += 1
        return False
    def arena(self, w, h, G):
        """the open cells she can be in without going through anything, from where the fight began"""
        k = (self.g.area, self.g.room); G = [30 if v == 4 else v for v in G]
        if getattr(self, 'ar', None) and self.ar[0] == k and self.ar[1]: return self.ar[2]
        c = self.at(); q = [min(((abs(x - c[0]) + abs(y - c[1]), (x, y)) for y in range(1, h) for x in range(w) if not G[y * w + x] and not G[(y - 1) * w + x]))[1]]; R = set(q)
        while q:
            x, y = q.pop()
            for a, b in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if (a, b) not in R and 0 <= a < w and 1 <= b < h and not G[b * w + a] and not G[(b - 1) * w + a]: R.add((a, b)); q.append((a, b))
        self.ar = (k, True, R); return R
    def near(self, x, y, s=24):
        """a frame's worth towards a point, in a straight line"""
        X0, Y0 = self.g.x, self.g.y; self.put(X0 + max(-s, min(s, x - X0)), Y0 + max(-s, min(s, y - Y0)))
    def absorb(self, ids=(0x0E,), done=None, n=3000):
        """the Core-X: shot open, then touched"""
        g = self.g; t0 = g.frame
        while g.frame - t0 < n:
            if done and done(): return True
            if g.mode != 1 or not self.playing(): g.run('A', 3); g.run('', 5); continue
            s = [s for s in self.sprites() if s['id'] in ids]
            if not s: g.run('', 4); continue
            s = s[0]
            if s['hp'] and self.fight(ids, 200, lambda: not self.boss(ids)): continue
            self.near(s['x'], s['y'] + 40); g.run('', 1)
        return False
    def boss_room(self, e, room, ids, core, start=None, n=14000, done=None, dist=4, dy=0, ways=(0, 1, 2, 3, 4), look=LOOK):
        """a whole boss: in, until it wakes, the fight, its Core-X's shell (secondary sprite 1B), the core touched"""
        g = self.g; self.travel(room); done = done or (lambda: g.event >= e)
        if start: self.goto(start)
        self.ar = getattr(self, 'ar', None); self.ar = self.ar if self.ar and self.ar[0] == room else None; t0 = g.frame; said = 0; looked = 0
        while g.frame - t0 < n:
            if done(): return True
            if not self.playing(): self.wait(self.playing, 4000); continue
            S = self.sprites(); C = [s for s in S if s['id'] in core]; shell = [s for s in S if C and s['hp'] and s['id'] not in core and (s['x'], s['y']) == (C[0]['x'], C[0]['y'])]; b = self.boss(ids)
            if b and not looked:                                                                    # a look at it first: five seconds of its own moves, for the pictures
                looked = 1; self.say('a look at', '%02X' % b['id'])
                for _ in range(look):
                    if done() or not self.playing(): break
                    g.run('', 1)
                self.stand(); continue
            if b: self.fight(ids, 400, lambda: done() or not self.boss(ids), dist=dist, dy=dy, ways=ways)
            elif shell and any(s['id'] in core and s['pose'] not in (2, 24, 26) for s in S): q = [shell[0]['id']]; (self.charge if q[0] in CHARGED else self.fight)(q, 300, lambda: done() or not self.boss(q), dist=5 if q[0] in CHARGED else 3)
            else:
                c = [s for s in S if s['id'] in core and s['pose'] not in (1, 2, 24, 26)]
                if c and not said: said = 1; self.say('the core', '%02X' % c[0]['id'], 'pose', c[0]['pose'])
                if c and g.pose not in HELD: self.near(c[0]['x'], c[0]['y'] + 60)
                g.run('B' if g.pose in HELD and g.frame % 10 < 5 else '', 1)
        return False
    # ---- the usual steps
    def nav(self, room, e):
        g = self.g
        if not self.travel(room): return False
        for _ in range(6):
            if abs(g.x - 9 * 64 - 32) < 96: g.run('R', 20); self.goto((13, 8)); g.run('', 60)          # off it first, if she's on it from the last talk
            self.pad(0x19); g.run('U', 10); g.run('', 30)
            for k in range(700):
                if self.playing() and k > 30: break
                g.run('A', 3); g.run('', 5)
            self.settle(400, 30)
            if g.event >= e: return True
        return False
    def use(self, room, sid, e, n=1500):
        """a console or a data pad: stand on it, press up"""
        g = self.g
        if not self.travel(room): return False
        for _ in range(4):
            self.pad(sid); g.run('U', 10)
            for k in range(n // 8):
                if g.event >= e and self.playing(): break
                g.run('A' if g.mode != 1 else '', 3); g.run('', 5)
            if g.event >= e: self.settle(600, 30); return True
        return False
    def reach(self, room, e):
        """a room the game waits for"""
        g = self.g; self.travel(room); r = O.events[e]
        if r[2] != 255 and g.event < e:                        # a part of the room only
            w, h, G = self.grid(); x0, y0, x1, y1 = r[2:6]; mx, my = (x0 + x1) // 2, (y0 + y1) // 2
            c = sorted((abs(x - mx) + abs(y - my), (x, y)) for x in range(x0, min(w, x1 + 1)) for y in range(max(1, y0), min(h, y1 + 1)) if not G[y * w + x] and not G[(y - 1) * w + x])
            if not c:                                          # a crawl space: as a ball
                c = sorted((abs(x - mx) + abs(y - my), (x, y)) for x in range(x0, min(w, x1 + 1)) for y in range(max(1, y0), min(h, y1 + 1)) if not G[y * w + x])
                for _ in range(4):
                    if g.pose in BALL: break
                    g.run('D', 4); g.run('', 8)
            if c: self.goto(c[0][1], lambda: g.event >= e or not self.playing()); self.wait(self.playing, 4000)
        for _ in range(60):
            if g.event >= e: return True
            g.run('', 10)
        return g.event >= e
    def do(self, e):
        r = O.events[e]
        if e in SP: return SP[e](self, e)
        if 0 < r[7] <= 12: return self.nav(O.NAV[r[7]] if r[7] < 12 else self.near_nav(), e)
        if r[0] != 255 and r[1] != 255: return self.reach((r[0], r[1] - 1), e)
        self.say('no plan for event', e); return False
    def near_nav(self): q = [(self.route(k)[0], k) for k in O.NAV if self.route(k)]; return min(q)[1]
@step(2)
def f(p, e): p.travel((0, 71)); p.goto((20, 9)); return p.fight([0x76], 3000, lambda: p.g.event >= e)
@step(7)
def f(p, e): return p.use((0, 39), 0x1E, e)
@step(10)
def f(p, e):
    return p.boss_room(e, (0, 38), [0x3A], [0x3F], (44, 25))
@step(15)
def f(p, e):
    p.travel((1, 40)); p.goto((10, 28)); p.ar = None; p.fight([0x52], 900); return p.boss_room(e, (1, 40), [0x29], [0x56])
STAB = {(1, 9): 0x30, (1, 13): 0x2E, (1, 4): 0x2C, (1, 32): 0x2D, (1, 15): 0x2F}
@step(16)
def f(p, e):
    for r, i in STAB.items():
        p.travel(r); p.ar = None; g = p.g
        for t in range(3):
            S = [s for s in p.sprites() if s['id'] == i and s['hp']]
            if not S: break
            p.goto((22, 12) if r == (1, 9) else (max(2, (S[0]['x'] >> 6) - 3), S[0]['y'] >> 6) if r != (1, 4) else (18, 17)); g.run('', 40); p.fight([0x2B], 1500, lambda: g.event >= e or not p.boss([0x2B]), dist=3)
        p.say('stabilizer', r, 'done' if not S else 'NOT DONE'); g.run('', 60); p.settle(600)
    return p.g.event >= e
@step(25)
def f(p, e): p.travel((2, 18)); p.goto((12, 10)); p.ar = None; p.fight([0x44], 1500); return p.boss_room(e, (2, 18), [0x4B], [0x44], ways=(3,), look=0)
@step(29)
def f(p, e): p.travel((4, 42)); p.goto((32, 10)); return p.boss_room(e, (4, 42), [0xA6], [0x45], n=16000)
@step(40)
def f(p, e):
    def heart(S): m = [s for s in S if s['id'] == 0x62]; return [s for s in S if m and s['id'] == 0x31 and (s['x'], s['y']) == (m[0]['x'], m[0]['y'])]
    return p.boss_room(e, (3, 23), heart, [0x7F], (18, 20), n=9000, ways=(4, 0))
@step(48)
def f(p, e): r = p.reach((6, 27), e); [p.g.run('', 1) for _ in range(900) if p.playing()]; return r
@step(50)
def f(p, e):
    p.travel((6, 25)); w, h, G = p.grid(); g = p.g
    for _ in range(1500):
        if g.event >= e: break
        g.run('', 1)
    return g.event >= e
@step(51)
def f(p, e): p.travel((6, 13)); p.goto((20, 15)); p.g.run('', 100); p.ar = None; return p.boss_room(e, (6, 13), [0xFF], [0x46], n=20000)
@step(60)
def f(p, e): p.travel((3, 25)); p.goto((13, 19)); p.ar = None; p.fight([0x53], 900); return p.boss_room(e, (3, 25), [0x55], [0x57])
@step(73)
def f(p, e): p.travel((0, 86)); p.goto((9, 25)); p.ar = None; p.g.run('', 100); return p.boss_room(e, (0, 86), [0x51], [0x47], ways=(3,), dist=3, look=0)
@step(78)
def f(p, e): p.travel((2, 22)); p.goto((10, 16)); p.ar = None; p.g.run('', 100); p.fight([0x54], 4000); p.g.run('', 100); return p.boss_room(e, (2, 22), [0x57], [0x58])
@step(81)
def f(p, e):
    p.travel((5, 20)); p.goto((10, 17)); p.ar = None; p.g.run('', 420); orb = [None]
    def target(S):
        for s in S:
            if s['id'] == 0x80 and s['hp'] > 1: orb[0] = s['i']
        o = [s for s in S if s['id'] == 0x80 and s['i'] == orb[0] and s['hp']]; return o or [s for s in S if s['id'] == 0xCE]
    return p.boss_room(e, (5, 20), target, [0x48], n=20000, ways=(0, 3, 1, 2))
@step(91)
def f(p, e):
    def heart(S): m = [s for s in S if s['id'] == 0x55 and any(q['id'] == 0x6C for q in S)]; return [s for s in S if m and s['id'] == 0x6C and (s['x'], s['y']) == (m[0]['x'], m[0]['y'])]
    p.travel((6, 16)); p.goto((16, 17)); p.ar = None; p.fight(heart, 6000, ways=(4, 0, 3)); p.g.run('', 300); eye = [None]
    def target(S):
        for s in S:
            if s['id'] == 0x59 and s['hp'] > 1: eye[0] = s['i']
        return [s for s in S if s['id'] == 0x59 and s['i'] == eye[0]]
    return p.boss_room(e, (6, 16), target, [0x59])
@step(93)
def f(p, e):
    g = p.g; p.travel((0, 80)); g.run('', 250); p.travel((0, 79))
    for _ in range(3000):
        if g.event >= e: break
        g.run('', 1)
    return g.event >= e
@step(94)
def f(p, e): p.travel((0, 77)); p.wait(p.playing, 4000); return p.g.event >= e
@step(96)
def f(p, e):
    g = p.g; p.travel((1, 27)); p.goto((12, 20)); p.ar = None; p.goto((6, 20)); g.run('', 90); p.goto((12, 20)); p.arena(*p.grid())
    for _ in range(900):
        if p.boss([0xCB]) and p.boss([0xCB])['pose'] not in (24, 26): break
        g.run('', 1)
    return p.boss_room(e, (1, 27), [0xCB], [0x49])
@step(102)
def f(p, e):
    g = p.g; done = lambda: g.event >= e; p.travel((0, 85)); t0 = g.frame
    p.goto((5, 10)); g.run('', 80); p.goto((9, 10)); p.ar = None; p.sax(9000, done); g.run('', 300); p.stand()          # the way she's drawn in: by the upper left door
    while g.frame - t0 < 30000 and not done():
        S = p.sprites(); m = [s for s in S if s['id'] == 0xC1]
        if p.boss([0xC1]): p.charge([0xC1], 900, lambda: done() or not p.boss([0xC1]), dist=6)
        elif m: p.goto((max(9, min(24, (m[0]['x'] >> 6) + (-3 if m[0]['x'] > 16 * 64 else 3))), max(8, (m[0]['y'] >> 6) - 1))); g.run('', 60)
        elif p.boss([0x76]): p.fight([0x76], 900, lambda: done() or not p.boss([0x76]), dist=3)
        elif any(s['id'] == 0xC2 and s['pose'] not in (1, 2, 24, 26) for s in S): c = [s for s in S if s['id'] == 0xC2][0]; p.near(c['x'], c['y'] + 60); g.run('', 1)
        else: g.run('', 10)
    p.wait(p.playing, 4000); return done()
@step(105)
def f(p, e): p.travel((0, 63)); return p.g.event >= e
@step(106)
def f(p, e):
    """the docking bay: to the cast-off skin and back; then it's the game's scene until the SA-X has done its part"""
    g = p.g; p.goto((21, 10)); p.goto((29, 10)); g.run('', 40); p.goto((19, 10)); p.boost = False                       # the scene wants her at 1 energy
    for _ in range(4000):
        if g.event >= e: break
        g.run('', 1)
    return g.event >= e
@step(107)
def f(p, e):
    g = p.g
    for _ in range(3000):
        c = [s for s in p.sprites() if s['id'] == 0x4D]
        if g.event >= e: break
        if c and g.pose != 0x3F: p.near(c[0]['x'], c[0]['y'] + 60)
        g.run('', 1)
    p.boost = True; return g.event >= e
@step(108)
def f(p, e): return p.omega(4000, lambda: p.g.event >= e)
@step(109)
def f(p, e):
    g = p.g
    for k in range(1800):
        if g.event >= e: break
        if g.mode == 1 and g.pose != 0x20 and abs(g.x - 1596) > 8 and any(s['id'] == 0xC4 for s in p.sprites()): p.near(1596, 11 * 64 - 1, 8)      # under the ship's hatch
        g.run('', 1)
    return g.event >= e
PADS = {19: ((2, 26), 0x1C), 32: ((4, 33), 0x65), 22: ((2, 8), 0x1E), 35: ((3, 4), 0x1C), 38: ((3, 21), 0x1E), 55: ((5, 10), 0x1C), 61: ((3, 25), 0x66), 63: ((0, 69), 0x68), 74: ((0, 54), 0x67), 103: ((0, 82), 0x69), 66: ((5, 5), 0x1E), 58: ((5, 5), 0x1E), 82: ((4, 26), 0x1C), 86: ((4, 4), 0x1E)}
@step(*PADS)
def f(p, e): return p.use(*PADS[e], e)
if __name__ == '__main__':
    a, z = int(sys.argv[1]), int(sys.argv[2]); reg = sys.argv[3] if len(sys.argv) > 3 else 'usa'; D = os.path.expanduser(f'~/fusion-play/ev_{reg}/'); os.makedirs(D, exist_ok=True)
    p = Player(reg, os.path.expanduser('~/fusion-play/sv/') + (os.environ.get('OUT') or 'usa')); g = p.g; t = time.time()
    if os.environ.get('FILM'): from film import Film; F = Film(g, int(os.environ['FILM'])); import atexit; atexit.register(lambda: F.save(SHOTS + 'fight.png'))
    st = D + f'{a - 1}.st'; I = D; D = os.path.expanduser('~/fusion-play/%s/' % os.environ['OUT']) if os.environ.get('OUT') else D; os.makedirs(D, exist_ok=True)
    if a == 1: st = os.path.expanduser(f'~/fusion-play/{reg}_new/play.st')
    if a: g.load(st); g.frame = pickle.load(open(I + f'{a - 1}.tape', 'rb'))['end'] if a > 1 else 0
    else:                                                                                                                # from power-on: the title, a new game, its opening
        g.run('', 200)
        for i in range(400):
            if g.mode == 1 and g.sub == 2: break
            g.tap('A' if i % 2 or g.mode != 0 else 'T', 6, 60)
        g.run('', 200); g.save(D + '0.st'); pickle.dump(dict(start=-1, tape=g.tape, end=g.frame, where=g.where(), log=p.log), open(D + '0.tape', 'wb')); a = 1
    g.tape = []; p.ev0 = g.event; e = a; last = a - 1
    while e <= min(z, 109):
        if g.event >= e: p.say('event', e, 'already past')
        elif O.events[e][8] == 2 and e not in SP: p.say('event', e, 'is optional'); e += 1; continue
        else:
            f0 = g.frame; ok = p.do(e); p.settle(600) if e < 105 else None
            if not ok or g.event < e: p.say('STUCK at step', e, g.where()); p.show('stuck'); g.save(D + 'stuck.st'); print(['%02X/%d@%d,%d p%d' % (s['id'], s['hp'], s['x'] >> 6, s['y'] >> 6, s['pose']) for s in p.sprites()]); print('%.0f s' % (time.time() - t)); sys.exit(1)
        e2 = g.event; g.save(D + f'{e2}.st'); pickle.dump(dict(start=last, tape=g.tape, end=g.frame, where=g.where(), log=p.log), open(D + f'{e2}.tape', 'wb')); g.tape = []; last = e2; p.log = []; p.block.clear(); e = max(e, e2) + 1
    if z >= 110:                                                                                                         # the ending: the talk, the credits, the last picture, back to the title
        t1 = g.frame
        while g.mode != 11 and g.frame - t1 < 12000: g.run('A' if g.mode == 9 else '', 4); g.run('', 6)
        t1 = g.frame; g.run('', 11500); p.show('last')
        while g.mode == 11 and g.frame - t1 < 16000: g.run('A', 4); g.run('', 26)
        p.say('after the credits', g.where()); g.run('', 900); g.save(D + '110.st'); pickle.dump(dict(start=109, tape=g.tape, end=g.frame, where=g.where(), log=p.log), open(D + '110.tape', 'wb'))
    print('at', g.where(), '%.0f s' % (time.time() - t)); p.show('end')
