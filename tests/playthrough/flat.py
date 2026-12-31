"""flat.py: for every picture taken on the Duo (duo/shots/<ms>.a.png) the frame it was taken on, from duo/play.log's clock, and the GBA's own picture of that frame from
the same tape on the PC, into ~/fusion-play/flat/<ms>.png; what is what goes in duo/shots.json: [ms, frame, piece, mode, sub, area, room, event]. Pieces side by side."""
import bisect, glob, json, os, pickle, re, struct, sys
from multiprocessing import Pool
D = os.environ.get('DUO', 'duo') + '/'; O = os.path.expanduser('~/fusion-play/run2/'); F = os.path.expanduser('~/fusion-play/flat/'); os.makedirs(F, exist_ok=True)
t = open(D + 'play.tape', 'rb').read(); frames, n = struct.unpack_from('<II', t, 4); rows = [struct.unpack_from('<II', t, 12 + 24 * i) for i in range(n)]; AT = [r[0] for r in rows] + [frames]
def order():
    P = {}
    for f in glob.glob(O + '*.tape'):
        b = os.path.basename(f)[:-5]
        if b.isdigit(): P[int(b)] = pickle.load(open(f, 'rb'))['start']
    o = [110]
    while P[o[0]] >= 0: o.insert(0, P[o[0]])
    return o
def piece(job):
    i, want, st = job; from fp import Game, L
    g = Game(os.path.expanduser('~/fusion-usa/rom.gba'), os.path.expanduser('~/fusion-play/sv/flat%d' % os.getpid()))
    if i: g.load(st)
    p = rows[i][1]; f = AT[i]; end = max(want); out = []
    while f < end:
        h, c = struct.unpack_from('<HB', t, p); p += 3; k = 1
        if h & 0x8000:
            for _ in range(c): a, v = struct.unpack_from('<IB', t, p); p += 5; L.gba_poke(a, v)
        else: k = c
        for _ in range(k):
            L.fp_run(h & 0xFFF, 1); f += 1
            for ms in want.get(f, ()): g.shot(F + '%d.png' % ms); out.append([ms, f, i, g.mode, g.sub, g.area, g.room, g.event])
    return out
if __name__ == '__main__':
    T, N = [], []
    for l in open(D + 'play.log', encoding='utf-8', errors='replace'):
        m = re.match(r'(\d+) f(\d+) NOW', l)
        if m: T.append(int(m[1])); N.append(int(m[2]))
    old = json.load(open(D + 'shots.json')) if os.path.exists(D + 'shots.json') else []; have = {s[0] for s in old}; jobs = {}
    for f in sorted(glob.glob(D + 'shots/*.a.png')):
        ms = int(os.path.basename(f)[:-6]); i = bisect.bisect(T, ms) - 1
        if ms in have or i < 0 or i + 1 >= len(T) or T[i + 1] - T[i] > 5000: continue
        fr = N[i] + round((ms + 120 - T[i]) * (N[i + 1] - N[i]) / (T[i + 1] - T[i]))
        fr = max(1, min(fr, frames)); k = bisect.bisect_left(AT, fr) - 1; jobs.setdefault(max(k, 0), {}).setdefault(fr, []).append(ms)
    od = order(); J = [(i, w, O + '%d.st' % od[i - 1] if i else None) for i, w in sorted(jobs.items())]
    with Pool(6, maxtasksperchild=1) as pool: r = pool.map(piece, J, chunksize=1)
    a = sorted(old + [x for y in r for x in y]); json.dump(a, open(D + 'shots.json', 'w')); print(len(a) - len(old), 'new,', len(a), 'in all; rooms', len({(s[5], s[6]) for s in a if s[3] == 1}))