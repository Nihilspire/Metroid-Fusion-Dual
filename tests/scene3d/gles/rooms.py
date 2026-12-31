#!/usr/bin/env python3
"""The 3D view's effects over every room, on the app's own renderer (0.23). Run build.sh first; the dumps are tests/sweep.py's in $FUSION_WORK/sweep.

  rooms.py effects ES PART PARTS     each room plain, with all five effects from five cameras, and with each alone in TILT: GL errors, refusals, and how
                                     far the brightness moves from the plain picture. ES 3, 2 (older drivers) or 1 (no derivatives). PART of PARTS from 0
  rooms.py carried PART PARTS        one renderer carried through the rooms in a shuffled order, and one that lost everything half way, against a new one
                                     in each room: the pictures must be the same to the bit
  rooms.py flat ES PART PARTS       2D's effects (0.26) on every room of tests/wide.py's pics in $FUSION_WORK/two: with none on, and with clean edges alone at an
                                     even size, the picture must be the game's to the bit; with all five the energy, map and messages must be
  rooms.py play CAM dump ...         a recording, frame by frame in one renderer: how much each picture changes from the last with each effect. A step
                                     the plain one doesn't have is a flicker

Half the rooms take about 25 s with ten at a time (N=10, each up to 600 MB: 20 at once, beside other work, stopped WSL). No pictures are kept."""
import glob, os, random, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
W = os.environ.get('FUSION_WORK') or os.path.expanduser('~/fusion-work'); O = os.environ.get('GLES_OUT') or os.path.expanduser('~/.cache/fusion-dual-build/gles')
N = int(os.environ.get('N', 10)); CAMS = 'tilt diorama low far hero'.split(); ONE = 'light liquid shadow air clean'.split()

def shots(jobs, es='3', n=N, size=(480, 320)):
    """One line of Shot's per job, in order."""
    per = max(1, -(-len(jobs) // n)); parts = [jobs[i:i + per] for i in range(0, len(jobs), per)]
    def run(part):
        with tempfile.NamedTemporaryFile('w', suffix='.jobs') as f:
            f.write('\n'.join(part) + '\n'); f.flush()
            r = subprocess.run(['java', '-Xmx500m', '-Dgles.lib=' + O + '/libgles.so', '-cp', O + '/cls', 'com.jack.fusiondual.Shot', W + '/rom.gba', str(size[0]), str(size[1]), es, '@' + f.name],
                               capture_output=True, text=True, env=dict(os.environ, LP_NUM_THREADS='1'))
        l = [x for x in r.stdout.splitlines() if ' crc ' in x]
        if len(l) != len(part): sys.exit('only %d of %d pictures: %s' % (len(l), len(part), r.stderr[-600:]))
        return l
    with ThreadPoolExecutor(n) as ex: return [x for p in ex.map(run, parts) for x in p]
def num(l, k): w = l.split(); return float(w[w.index(k) + 1])
bad = lambda R: [x for x in R if ' err 0' not in x or 'REFUSED' in x or ' flat' in x]

def effects(es, part, parts):
    D = sorted(glob.glob(W + '/sweep/*.bin'))[part::parts]; plan = [(c, e) for c in CAMS for e in ['none', 'all'] + (ONE if c == 'tilt' else [])]
    R = shots([f'{d}|-|{c}|{e}|1.0|keep' for d in D for c, e in plan], es); by = {k: R[i::len(plan)] for i, k in enumerate(plan)}
    for c, e in plan:
        if e == 'none': continue
        q = sorted((num(y, 'mean') / max(num(x, 'mean'), 1), x.split()[0][:-4]) for x, y in zip(by[c, 'none'], by[c, e]) if num(x, 'mean') > 4)
        print(f'{e:7s} {c:8s} brightness x {q[0][0]:.2f} to {q[-1][0]:.2f}, middle {q[len(q) // 2][0]:.2f}; lowest', [f'{r[1]} {r[0]:.2f}' for r in q[:3]], 'highest', [f'{r[1]} {r[0]:.2f}' for r in q[-3:]])
    return len(R), bad(R)
def flat(es, part, parts):
    import numpy as np, struct, zlib; from PIL import Image
    D = sorted(glob.glob(W + '/two/*.pic'))[part::parts]; w = struct.unpack('<i', open(D[0], 'rb').read(4))[0]; sets = ['none', 'clean', 'all'] + ONE[:4]; wrong = []
    with tempfile.TemporaryDirectory() as T:
        name = lambda d, e: f'{T}/{os.path.basename(d)[:-4]}_{e}.png' if e == 'all' else '-'
        R = shots([f'{d[:-4]}.bin|{name(d, e)}|flat|{e}|1.0|keep' for d in D for e in sets], es, size=(w * 2, 320)); by = {e: R[i::len(sets)] for i, e in enumerate(sets)}; hud = 0
        for i, d in enumerate(D):
            b = open(d, 'rb').read(); w, cw = struct.unpack('<ii', b[:8]); c = np.frombuffer(b, '<u2', w * 160, 8).reshape(160, w).astype(np.uint32)
            five = lambda x, m: x << 3 | x >> 2 if m == 31 else x << 2 | x >> 4
            rgb = np.stack([five(c >> 11, 31), five(c >> 5 & 63, 63), five(c & 31, 31), np.full_like(c, 255)], 2).astype(np.uint8).repeat(2, 0).repeat(2, 1); want = '%08x' % zlib.crc32(rgb[::-1].tobytes())
            for e in ('none', 'clean'):
                if by[e][i].split()[-1] != want: wrong.append(f'{os.path.basename(d)} {e} not the game\'s picture')
            if cw:
                flat = (np.frombuffer(b, np.uint8, w * 160, 8 + w * 320).reshape(160, w) == 255).repeat(2, 0).repeat(2, 1); im = np.asarray(Image.open(name(d, 'all')).convert('RGB')); hud += int(flat.sum())
                if (im[flat] != rgb[..., :3][flat]).any(): wrong.append(f'{os.path.basename(d)} energy or map changed')
    for e in sets[2:]:
        q = sorted((num(y, 'mean') / max(num(x, 'mean'), 1), x.split()[0][:-4]) for x, y in zip(by['none'], by[e]) if num(x, 'mean') > 4)
        print(f'{e:7s} brightness x {q[0][0]:.2f} to {q[-1][0]:.2f}, middle {q[len(q) // 2][0]:.2f}; lowest', [f'{r[1]} {r[0]:.2f}' for r in q[:3]], 'highest', [f'{r[1]} {r[0]:.2f}' for r in q[-3:]])
    print('energy, map and message pixels looked at', hud)
    return len(R), wrong + [x for x in R if ' err 0' not in x or 'REFUSED' in x]
def carried(part, parts):
    D = sorted(glob.glob(W + '/sweep/*.bin') + glob.glob(W + '/elev/*.bin')); random.seed(5); random.shuffle(D); D = D[part::parts]; out = []
    for what, J, more in (('carried', [(d, c) for c in ('tilt', 'hero') for d in D], 'keep'), ('all lost, sent again', [(d, 'tilt') for d in D[:60]], 'again')):
        a, b = (shots([f'{d}|-|{c}|all|1.0|{m}' for d, c in J], size=(360, 240)) for m in (more, ''))
        diff = [x.split()[0][:-4] + ' ' + x.split()[1] for x, y in zip(a, b) if x.split()[-1] != y.split()[-1]]; print(what, len(a), 'pictures, different from a new renderer', len(diff), diff[:10]); out += diff + bad(a + b)
    return len(D), out
def play(cam, dumps):
    import numpy as np; from PIL import Image
    with tempfile.TemporaryDirectory() as T:
        sets = ['none', 'all'] + ONE; n = len(dumps)
        R = shots([f'{f}|{T}/{e}{i}.png|{cam}|{e}|{i / 30:.3f}|{"keep,step" if i else ""}' for e in sets for i, f in enumerate(dumps)], n=len(sets)); base = None
        for e in sets:
            im = [np.asarray(Image.open(f'{T}/{e}{i}.png').convert('RGB')).astype(np.int16) for i in range(n)]; d = np.array([np.abs(a - b).mean() for a, b in zip(im, im[1:])])
            if base is None: base = d
            print(f'{e:7s} change a frame {d.mean():.2f}; over plain {(d - base).mean():+.2f}, most {(d - base).max():+.2f} at frame {(d - base).argmax() + 1}')
    if cam == 'flat': return len(R), [x for x in R if ' err 0' not in x or 'REFUSED' in x]
    return len(R), bad(R[n * 0 + 2:])                                    # a new renderer's first frames are the flat picture

t = time.time(); a = sys.argv[1:]
if not a: sys.exit(__doc__)
n, wrong = effects(a[1], int(a[2]), int(a[3])) if a[0] == 'effects' else flat(a[1], int(a[2]), int(a[3])) if a[0] == 'flat' else carried(int(a[1]), int(a[2])) if a[0] == 'carried' else play(a[1], a[2:])
print('RESULT', 'PASS' if not wrong else 'FAIL %s' % wrong[:5], n, round(time.time() - t), 's'); sys.exit(1 if wrong else 0)
