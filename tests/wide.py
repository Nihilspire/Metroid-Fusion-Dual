#!/usr/bin/env python3
"""WIDE for the 2D picture (native/fusionwide.c, 0.26), in the desktop driver.

  wide.py rooms [W=284]        every room from two saves: six frames each, the middle 240 columns against mGBA's own picture to the bit (only what
                               the GBA draws: wcheck), then how many of the block map's cells are what VRAM shows, and the sprites the wide list lost
  wide.py play [W=284]         made-up walks in 40 rooms, 240 frames each, the same check on every frame, doors and all
  wide.py doors [W=284]        Samus put on every door from two saves (as doors.py): the same check every third frame, from the door through the load to the next room
  wide.py look [W=284]         GBA LCD COLORS and FRAME BLEND: the same walks with each, wide and not; the middle below the HUD must be the same
  wide.py speed                milliseconds a frame at 0 (WIDE off), 240, 284, 356 and 400, on this PC
  wide.py off                  the same walks with WIDE on and off: memory, registers, VRAM and mGBA's own picture must be the same
  wide.py pics OUT W           for 2D's effects (scene3d/gles/rooms.py flat, FlatTest): every room from two saves, its memory (.bin) and picture (.pic)
  wide.py film OUT W           the same for twelve walks, 60 frames in a row each
  wide.py shots OUT W room ... pictures (game art: keep them on this PC). A room is save_area_room, as mid_0_10

Ten processes at a time, about a minute each."""
import os, random, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fu, warp
N = int(os.environ.get('N', 10)); MOVES = ['R', 'R', 'RA', 'L', 'LA', 'B', 'RB', 'D', 'U', '', 'LB', 'RW']
SAVES = (('mid', 'play.st'), ('new', 'ng.st'))

def drive(save, lines, tag):
    """fu.run with a script file and a save folder of its own, so many can go at once."""
    d = fu.wd(save); fn = f'{d}/_w{os.getpid()}_{tag}.txt'; sv = f'{d}/sv_{os.getpid()}_{tag}'; os.makedirs(sv, exist_ok=True)
    if os.path.exists(d + '/sv/game.sav'): open(sv + '/game.sav', 'wb').write(open(d + '/sv/game.sav', 'rb').read())
    open(fn, 'w').write('\n'.join(lines) + '\n')
    r = subprocess.run([fu.DRIVE, fu.HOME + '/rom.gba', fn, sv], cwd=d, capture_output=True, text=True, timeout=900)
    os.remove(fn); subprocess.run(['rm', '-rf', sv])
    if r.returncode: print('drive failed', tag, r.returncode, r.stderr[-300:])
    return r.stdout
def rooms(): return [(a, r) for a in range(7) for r in range(warp.COUNTS[a])]
def split(L): return [L[i::N] for i in range(N)]
def parse(out):
    R = []
    for l in out.splitlines():
        m = re.match(r'wcheck (\S+) w (\d+) why (\d+) bad (\d+) at (-?\d+),(-?\d+) blocks (-?\d+) (-?\d+) (-?\d+) sprites (\d+) lost (\d+) far (\d+)', l)
        if m: R.append((m[1],) + tuple(int(x) for x in m.groups()[1:]))
    return R
def report(R, what):
    wide = [r for r in R if r[2] == 0]; bad = [r for r in wide if r[3]]
    print(f'{what}: {len(R)} frames, wide {len(wide)}, not a room {len(R) - len(wide)}; middle differs in {len(bad)}', sorted(bad, key=lambda r: -r[3])[:12])
    for n in range(3):
        q = [r[6 + n] for r in wide if r[6 + n] >= 0]
        if q: print(f'  BG{n} blocks: {len(q)} frames, cells unlike VRAM: none in {sum(x == 0 for x in q)}, over 2% in {sum(x > 20 for x in q)}', [r[0] for r in wide if r[6 + n] > 20][:12])
    no = [r for r in R if r[2] != 0]
    print('  sprites lost', sum(r[10] for r in wide), '| not wide, by reason', {k: sum(r[2] == k for r in no) for k in sorted(set(r[2] for r in no))}, [r[0] for r in no][:12])
    return bad
def do_rooms(W):
    J = [(s, st, p) for s, st in SAVES for p in split(rooms())]
    def one(j):
        s, st, p = j; L = []
        for a, r in p:
            w = warp.warp_lines(a, r, wait=130)
            if not w: continue
            L += ['wide 0', f'load {st}'] + w + [f'wide {W}', 'run 2']
            for i, m in enumerate(('R', 'R', 'RA', 'LB', 'L', '')): L += [f'run 7 {m}', f'wcheck {s}_{a}_{r:02d}_{i}']
        return parse(drive(s, L, f'{s}{p[0][0]}{p[0][1]}'))
    with ThreadPoolExecutor(N) as ex: R = [x for q in ex.map(one, J) for x in q]
    return report(R, 'rooms')
def walks():
    random.seed(7); L = rooms(); random.shuffle(L); return [(a, r) + SAVES[i % 2] for i, (a, r) in enumerate(L[:40])]
def moves(a, r, n=20): random.seed(a * 100 + r); return [random.choice(MOVES) for i in range(n)]
def do_play(W):
    def one(j):
        a, r, s, st = j; w = warp.warp_lines(a, r, wait=130)
        if not w: return []
        L = [f'load {st}'] + w + [f'wide {W}', 'run 2']
        for i, m in enumerate(moves(a, r)): L += [f'run 0 {m}'] + [f'wcheck {s}_{a}_{r:02d}_{i * 12 + k}' for k in range(12)]
        return parse(drive(s, L, f'{a}_{r}'))
    with ThreadPoolExecutor(N) as ex: R = [x for q in ex.map(one, walks()) for x in q]
    return report(R, 'play')
def do_doors(W):
    D = [(a, d) for a in range(7) for d in warp.table(a)]; pk = lambda a, v: [f'poke {a:x} {v & 255:x}', f'poke {a + 1:x} {v >> 8 & 255:x}']
    def one(j):
        s, st, p = j; L = []
        for a, d in p:
            i, ty, src, x0, x1, y0, y1 = d[:7]; w = warp.warp_lines(a, src, door=warp.door_for(a, src) if (ty & 15) == warp.AREA_CONNECTION else i, wait=120)
            L += ['wide 0', f'load {st}'] + w + pk(0x3001310, 999) + pk(0x300125A, x0 * 64 + 32) + pk(0x300125C, (y1 + 1) * 64 - 1) + [f'wide {W}']
            for k in range(56): L += ['run 3', f'wcheck {s}_{a}_{i:03d}_{k * 3:03d}']
        return parse(drive(s, L, f'd{s}{p[0][0]}{p[0][1][0]}'))
    with ThreadPoolExecutor(N) as ex: R = [x for q in ex.map(one, [(s, st, p) for s, st in SAVES for p in split(D) if p]) for x in q]
    print(len(D), 'doors from two saves'); return report(R, 'doors')
def do_look(W):
    def one(j):
        a, r, s, st = j; w = warp.warp_lines(a, r, wait=130)
        if not w: return []
        o = []
        for cc, bl in ((0, 0), (1, 0), (0, 1), (1, 1)):
            q = []
            for X in (0, W):
                L = [f'load {st}'] + w + [f'wide {X}', f'look {cc} {bl}', 'run 6'] + [x for m in moves(a, r) for k in range(3) for x in (f'run 1 {m}', 'midhash x')]
                q.append(drive(s, L, f'l{a}_{r}_{cc}{bl}{X}').splitlines())
            x, y = ([l for l in z if l.startswith('midhash')] for z in q); o.append((cc, bl, len(x), sum(p != t for p, t in zip(x, y)), len(set(x))))
        return [(s, a, r) + k for k in o]
    with ThreadPoolExecutor(N) as ex: R = [x for q in ex.map(one, walks()) for x in q]
    for k in ((0, 0), (1, 0), (0, 1), (1, 1)): z = [x for x in R if x[3:5] == k]; print('colors', k[0], 'blend', k[1], 'frames', sum(x[5] for x in z), 'different', sum(x[6] for x in z), [x[:3] + x[6:7] for x in z if x[6]][:8])
    plain = {x[:3]: x[6] for x in R if x[3:5] == (0, 0)}                    # the GBA's limit on sprites a line, which WIDE hasn't, shows with neither on too
    return [x for x in R if x[6] > plain[x[:3]] * (3 if x[4] else 1)]
def do_speed():
    for a, r in ((3, 11), (1, 38), (0, 0), (6, 24)):
        o = []
        for X in (0, 240, 284, 356, 400):
            t = []
            for n in (300, 3300): z = time.time(); drive('new', ['load ng.st'] + warp.warp_lines(a, r, wait=130) + [f'wide {X}', f'run {n} R'], f's{X}'); t.append(time.time() - z)
            o.append(f'{X}: {(t[1] - t[0]) / 3:.2f}')
        print(f'{a}_{r:02d} ms a frame', ', '.join(o))
def do_off():
    def one(j):
        a, r, s, st = j; w = warp.warp_lines(a, r, wait=130); o = []
        if not w: return None
        for W in (0, 284, 356):
            L = [f'load {st}', f'wide {W}'] + w
            for m in moves(a, r): L += [f'run 12 {m}', 'nativehash x']
            o.append(drive(s, L, f'{a}_{r}_{W}'))
        return (s, a, r, o[0] == o[1] == o[2], o[0].count('nativehash'))
    with ThreadPoolExecutor(N) as ex: R = [x for x in ex.map(one, walks()) if x]
    bad = [x for x in R if not x[3]]; print('off:', len(R), 'walks,', sum(x[4] for x in R), 'looks each at 0, 284 and 356; different', len(bad), bad[:6]); return bad
def pics(out, W, film):
    os.makedirs(out, exist_ok=True)
    def one(j):
        s, st, p = j; L = []
        for a, r in p:
            w = warp.warp_lines(a, r, wait=130)
            if not w: continue
            n = f'{out}/{s}_{a}_{r:02d}'; L += ['wide 0', f'load {st}'] + w + [f'wide {W}']
            if film:
                for i, m in enumerate(moves(a, r, 6)): L += [f'run 0 {m}'] + [x for k in range(10) for x in ('run 1 ' + m, f'dump {n}_{i * 10 + k:02d}.bin', f'dump2 {n}_{i * 10 + k:02d}.pic')]
            else: L += ['run 24 R', 'run 4 B', f'dump {n}.bin', f'dump2 {n}.pic']
        drive(s, L, f'{s}{p[0][0]}{p[0][1]}')
    J = [(s, st, [(a, r)]) for a, r, s, st in walks()[:12]] if film else [(s, st, p) for s, st in SAVES for p in split(rooms())]
    with ThreadPoolExecutor(N) as ex: list(ex.map(one, J))
    print(len([x for x in os.listdir(out) if x.endswith('.pic')]), 'pictures')
def shots(out, W, names):
    os.makedirs(out, exist_ok=True)
    def one(n):
        s, a, r = n.split('_')[:3]; st = dict(SAVES)[s]
        drive(s, [f'load {st}'] + warp.warp_lines(int(a), int(r), wait=130) + [f'wide {W}', 'run 12 R', f'shot {out}/{n}_{W}.ppm'], n)
    with ThreadPoolExecutor(N) as ex: list(ex.map(one, names))
if __name__ == '__main__':
    t = time.time(); a = sys.argv[1:]
    if not a: sys.exit(__doc__)
    for s, _ in SAVES: fu.wd(s)
    if a[0] == 'shots': shots(os.path.abspath(a[1]), a[2], a[3:]); sys.exit()
    if a[0] in ('pics', 'film'): pics(os.path.abspath(a[1]), a[2], a[0] == 'film'); sys.exit()
    if a[0] == 'speed': do_speed(); sys.exit()
    W = int(a[1]) if len(a) > 1 else 284; bad = do_rooms(W) if a[0] == 'rooms' else do_play(W) if a[0] == 'play' else do_doors(W) if a[0] == 'doors' else do_look(W) if a[0] == 'look' else do_off()
    print('RESULT', 'FAIL' if bad else 'PASS', round(time.time() - t), 's'); sys.exit(1 if bad else 0)
