"""mkrooms.py: every room's collision grid, from the USA sweep (event 99) and the new-game sweep, into ~/fusion-play/rooms.pkl: {(area, room): (w, h, col bytes, beh list, clip list)}"""
import glob, os, pickle, struct, collections
H = os.path.expanduser('~/'); rom = open(H + 'fusion-usa/rom.gba', 'rb').read(); out = {}; pairs = collections.Counter()
for tag, dr in (('mid', 'sweep'), ('new', 'sweep_early')):
    for f in sorted(glob.glob(H + f'fusion-usa/{dr}/*.bin')):
        d = open(f, 'rb').read(); a, r = (int(x) for x in os.path.basename(f)[:-4].split('_')); iw, ew = d[:0x8000], d[0x8000:0x48000]
        u16 = lambda b, o: struct.unpack_from('<H', b, o)[0]; u32 = lambda b, o: struct.unpack_from('<I', b, o)[0]
        ptr, w, h = u32(iw, 0x9C), u16(iw, 0xA0), u16(iw, 0xA2); pc, pb = u32(iw, 0x4DE0), u32(iw, 0x4DE4)
        def tab(p, n): p0 = p >> 24; o = p & 0xFFFFFF; return rom[o:o + n] if p0 == 8 else iw[o & 0x7FFF:(o & 0x7FFF) + n] if p0 == 3 else ew[o & 0x3FFFF:(o & 0x3FFFF) + n]
        col, beh = tab(pc, 0x1000), tab(pb, 0x2000); c = struct.unpack('<%dH' % (w * h), ew[ptr & 0x3FFFF:(ptr & 0x3FFFF) + w * h * 2])
        g = bytes(col[v & 0x3FF] if v < 0x8000 else col[0x400 + (v & 0x3FF)] for v in c); q = [u16(beh, (v if v < 0x400 else 0x400 + (v & 0x3FF)) * 2) for v in c]
        real = (iw[0x2C], iw[0x2D])
        if real != (a, r): print('warped to', (tag, a, r), 'is', real)
        if (tag,) + real not in out or real == (a, r): out[(tag,) + real] = (w, h, g, q, c)
        for v, x, y in zip(c, g, q): pairs[(x, y)] += v >= 0x400 and 1 or 1
pickle.dump(out, open(H + 'fusion-play/rooms.pkl', 'wb')); print(len(out), 'rooms')
by = collections.defaultdict(list)
for (x, y), n in sorted(pairs.items()): by[x].append((hex(y), n))
for x in by: print('collision', x, by[x])
print(sorted(set(v for r in out.values() for v in r[4] if v >= 0x400))[:60])
