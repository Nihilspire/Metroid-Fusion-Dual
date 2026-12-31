"""join.py OUT: the pieces of a whole run (0.tape .. 110.tape) as one: OUT/play.tape for the app, OUT/steps.json (where each step happened),
and the proof: played back from power-on in a fresh core, the game's memory is the same at the end of every piece.
play.tape (little endian): 'FPT1', frames u32, pieces u32, then a (first frame u32, offset of its frames u32, MD5 of the game's memory at its end) row for each piece, then the frames: runs of
u16 (bit 15: pokes follow; bits 0-11 the pad, libretro's bits as in Gba.java) + u8 count of frames the pad stays with no pokes, or, with pokes, u8 number of pokes and u32 address, u8 value each."""
import glob, hashlib, json, os, pickle, struct, sys
from fp import *
O = os.path.expanduser('~/fusion-play/%s/' % sys.argv[1]); P = {}
for f in glob.glob(O + '*.tape'):
    if os.path.basename(f)[:-5].isdigit(): P[int(os.path.basename(f)[:-5])] = pickle.load(open(f, 'rb'))
order = []; k = 110
while k >= 0: order.insert(0, k); k = P[k]['start']
print(len(order), 'pieces', order[0], 'to', order[-1], sum(len(P[k]['tape']) for k in order), 'frames')
def memhash(g): return hashlib.md5(g.mem(0x3000000, 0x7F00) + g.mem(0x2000000, 0x40000)).hexdigest()
g = Game(os.path.expanduser('~/fusion-usa/rom.gba'), os.path.expanduser('~/fusion-play/sv/join%d' % os.getpid())); steps = []; ev = -1; bad = 0; rows = []; out = bytearray(); hashes = []
for k in order:
    rows.append((g.frame, len(out))); run = None
    for b, pokes in P[k]['tape']:
        for a, v in pokes: L.gba_poke(a, v)
        L.fp_run(b, 1); g.frame += 1
        if pokes:
            if run: out += struct.pack('<HB', *run); run = None
            n = list(pokes)
            while len(n) > 255: raise SystemExit('too many pokes')
            out += struct.pack('<HB', b | 0x8000, len(n)) + b''.join(struct.pack('<IB', a, v & 255) for a, v in n)
        elif run and run[0] == b and run[1] < 255: run = (b, run[1] + 1)
        else:
            if run: out += struct.pack('<HB', *run)
            run = (b, 1)
        if g.mode == 1 or g.mode == 3 or g.mode == 4:
            e = g.event
            if e > ev: steps.append([e, g.area, g.room, g.u8(0x3000031), g.u8(0x3000032), g.x, g.y, g.frame]); ev = e
    if run: out += struct.pack('<HB', *run)
    want = P[k]['where'].split(' ', 1)[1]; got = g.where().split(' ', 1)[1]; hashes.append(memhash(g))
    st = O + f'{k}.st'
    if want != got: bad += 1; print('piece', k, 'differs: wanted', want, 'got', got)
json.dump(steps, open(O + 'steps.json', 'w')); json.dump(hashes, open(O + 'hashes.json', 'w'))
open(O + 'play.tape', 'wb').write(b'FPT1' + struct.pack('<II', g.frame, len(rows)) + b''.join(struct.pack('<II', f, o + 12 + 24 * len(rows)) + bytes.fromhex(h) for (f, o), h in zip(rows, hashes)) + bytes(out))
print('differing pieces:', bad, '| frames', g.frame, '| tape', os.path.getsize(O + 'play.tape'), 'bytes | steps', len(steps))