"""esc.py K ...: the escape timer's bytes through these pieces of the tape: every change of its status, and a line every 300 frames while it runs"""
import os, struct, sys
import flat; from flat import AT, O, order, rows, t
from fp import Game, L
od = order(); k = int(sys.argv[1]); f = AT[k]; end = AT[k + 1] if k + 1 < len(AT) else 10 ** 9; p = rows[k][1]; left = 0; h = 0; last = None; n = 0
g = Game(os.path.expanduser('~/fusion-usa/rom.gba'), os.path.expanduser('~/fusion-play/sv/esc%d' % os.getpid()))
if k: g.load(O + '%d.st' % od[k - 1])
while f < end and (left or p + 3 <= len(t)):
    if left == 0:
        h, c = struct.unpack_from('<HB', t, p); p += 3
        if h & 0x8000:
            for _ in range(c): a, v = struct.unpack_from('<IB', t, p); p += 5; L.gba_poke(a, v)
            left = 1
        else: left = c
    L.fp_run(h & 0xFFF, 1); left -= 1; f += 1
    b = [L.gba_peek(0x30008D7 + i) for i in range(8)]
    if b[0] != last or (b[0] and f % 300 == 0):
        print('f%d ev %d %d:%d mode %d/%d status %d counter %d digits %s' % (f, L.gba_peek(0x3000B87), g.area, g.room, g.mode, g.sub, b[0], b[1], ' '.join(map(str, b[2:]))), flush=True); last = b[0]
        if b[0] and n < 3: n += 1; g.shot(os.environ.get('DUO', 'duo') + '/esc%d.png' % f)