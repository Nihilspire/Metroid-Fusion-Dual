"""pos.py FROM TO [STEP]: Samus's place, the camera (BG1's scroll and the game's own), her sprites on screen, each frame; and the pokes the tape makes there"""
import os, struct, sys
import flat; from flat import AT, O, order, rows, t
from fp import Game, L
A, B = int(sys.argv[1]), int(sys.argv[2]); ST = int(sys.argv[3]) if len(sys.argv) > 3 else 1
od = order(); k = max(i for i in range(len(AT)) if AT[i] <= A); f = AT[k]; p = rows[k][1]; left = 0; h = 0; pk = []
g = Game(os.path.expanduser('~/fusion-usa/rom.gba'), os.path.expanduser('~/fusion-play/sv/pos%d' % os.getpid()))
if k: g.load(O + '%d.st' % od[k - 1])
u16 = lambda a: L.gba_peek(a) | L.gba_peek(a + 1) << 8
while f < B:
    if left == 0:
        h, c = struct.unpack_from('<HB', t, p); p += 3; pk = []
        if h & 0x8000:
            for _ in range(c): a, v = struct.unpack_from('<IB', t, p); p += 5; L.gba_poke(a, v); pk.append((a, v))
            left = 1
        else: left = c
    L.fp_run(h & 0xFFF, 1); left -= 1; f += 1
    if f >= A and (f - A) % ST == 0:
        x, y = u16(0x3001244 + 0x16), u16(0x3001244 + 0x18); o = []
        for i in range(128):
            a0, a1 = u16(0x7000000 + i * 8), u16(0x7000002 + i * 8)
            if a0 & 0x300 != 0x200 and (a0 & 0xFF) < 160 and (a1 & 0x1FF) < 240: o.append((a1 & 0x1FF, a0 & 0xFF, u16(0x7000004 + i * 8) & 0x3FF))
        print('f%d %d:%d mode %d/%d samus %d,%d px  bg1 %d,%d  pokes %s  oam %s' % (f, g.area, g.room, g.mode, g.sub, x >> 2, y >> 2, u16(0x3001228 + 0), u16(0x3001228 + 2), ' '.join('%x=%02x' % q for q in pk), [q for q in o if q[2] < 0x80][:5]), flush=True)
    if left == 0: pk = []