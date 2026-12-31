"""objs.py: every room's sprite lists, from the ROM: objs[(area, room)] = [(from event, [(id, x, y, props)])] x3; and events."""
import collections, os, struct, sys
rom = open(os.path.expanduser('~/fusion-usa/rom.gba'), 'rb').read(); u32 = lambda o: struct.unpack_from('<I', rom, o)[0] & 0x1FFFFFF
ROOMS, SETS, EV = 0x79C0F0 - 0x834, 0x79B60C - 0x834, 0x5760BC - 0x65C; COUNTS = [87, 54, 61, 39, 48, 52, 41]
objs = {}
for a in range(7):
    base = u32(ROOMS + a * 4)
    for r in range(COUNTS[a]):
        o = base + r * 60; e = rom[o:o + 60]; L = []
        for k, (ev, q, s) in enumerate(((0, 32, 36), (e[37], 40, 44), (e[45], 48, 52))):
            p = u32(o + q)
            if (k and not ev) or p < 0x1000: continue
            ss = u32(SETS + min(e[s], 129) * 4); l = []
            for i in range(24):
                y, x, sl = rom[p + i * 3:p + i * 3 + 3]
                if y == 0xFF: break
                n = sl & 0x7F; l.append((rom[ss + ((n - 1) % 16) * 2] if n > 0x10 else n - 1, x, y, sl))
            L.append((ev, l))
        objs[(a, r)] = L
events = [rom[EV + i * 12:EV + i * 12 + 12] for i in range(110)]
NAV = [(0, 0), (0, 16), (0, 9), (0, 32), (1, 2), (5, 2), (2, 2), (4, 2), (3, 2), (6, 2), (0, 56), (0, 66)]
if __name__ == '__main__':
    by = collections.defaultdict(set)
    for k, L in objs.items():
        for ev, l in L:
            for s in l: by[s[0]].add((k, ev))
    for i in sorted(by): z = sorted(by[i]); print('%02X' % i, len(z), ' '.join('%d:%d%s' % (k[0], k[1], '@%d' % e if e else '') for k, e in z[:16]))
