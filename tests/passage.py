# passage.py: every door in the game, taken for real, every frame of the way through it in the 3D view (0.33; tests/scene3d/PassageTest.java).
#   python3 tests/passage.py [EVERY] [NANOSECONDS] [SAVE]     one door in EVERY (1: all 891, about 2 minutes); time a frame for the room ahead (a phone: try 300000)
# No frame may be flat, the tube has to be where the 2D picture has it, and the room built ahead has to be what a new renderer builds.
# Build tests/scene3d first. The frames are game art: they're in memory (/dev/shm) only as long as they're looked at.
import multiprocessing as mp, os, shutil, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fu, warp
CP = os.environ.get('SCENE_OUT') or os.path.expanduser('~/.cache/fusion-dual-build/scene3d')
EVERY = int(sys.argv[1]) if len(sys.argv) > 1 else 1; NS = sys.argv[2] if len(sys.argv) > 2 else '5000000'; SAVE = sys.argv[3] if len(sys.argv) > 3 else 'mid'
STATE = {'new': 'ng.st', 'mid': 'play.st', 'full': 'play.st'}[SAVE]; FRAMES = 135; TMP = '/dev/shm/passage%d' % os.getpid()
def pk(a, v): return [f'poke {a:x} {v & 255:x}', f'poke {a + 1:x} {v >> 8 & 255:x}']
J = None
def one(job):
    global J
    if J is None: J = subprocess.Popen(['java', '-Xmx500m', '-cp', CP, 'com.jack.fusiondual.PassageTest', fu.HOME + '/rom.gba', NS], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    tmp, a, d = job; i, ty, src, x0, x1, y0, y1 = d[:7]; D = f'{tmp}/{a}_{i:03d}'; os.makedirs(D)
    via = warp.door_for(a, src) if (ty & 15) == warp.AREA_CONNECTION else i
    L = [f'load {STATE}'] + warp.warp_lines(a, src, door=via, wait=150) + pk(0x3001310, 999) + pk(0x300125A, x0 * 64 + 32) + pk(0x300125C, (y1 + 1) * 64 - 1)
    for t in range(FRAMES): L += ['run 1', f'dump {D}/{t:03d}.bin', f'shot {D}/{t:03d}.ppm']
    try:
        fu.run(SAVE, L, timeout=200, quiet=True); J.stdin.write(D + '\n'); J.stdin.flush(); r = J.stdout.readline().rstrip('\n').split('|')
    finally: shutil.rmtree(D, ignore_errors=True)
    return (a, i, ty, r)
if __name__ == '__main__':
    t0 = time.time(); fu.wd(SAVE); jobs = [(TMP, a, d) for a in range(7) for d in warp.table(a)][::EVERY]
    try:
        with mp.Pool(int(os.environ.get('WORKERS', 4))) as p: R = list(p.imap_unordered(one, jobs, 4))
    finally: shutil.rmtree(TMP, ignore_errors=True)
    dead = [r[:2] for r in R if len(r[3]) < 10]; R = [r for r in R if len(r[3]) >= 10]
    flat = [r for r in R if r[3][1]]; way = [r for r in R if int(r[3][2])]; off = [r for r in R if int(r[3][3])]; wrong = [r for r in R if int(r[3][5])]
    print(f'{len(R)} doors, {len(way)} with a way in between, {sum(int(r[3][2]) for r in R)} frames of it; {time.time() - t0:.0f} s' + (f'  NOT RUN {dead[:5]}' if dead else ''))
    print('flat frames at', len(flat), 'doors', [(r[0], r[1], '%02X' % r[2], r[3][1][:60]) for r in flat[:8]])
    print('tube off the 2D picture at', len(off), 'doors', [(r[0], r[1], int(r[3][3]), int(r[3][4])) for r in sorted(off, key=lambda r: -int(r[3][3]))[:8]])
    print('room ahead not a new one\'s at', len(wrong), 'doors of', sum(int(r[3][6]) > 0 for r in R), [(r[0], r[1], int(r[3][5]), int(r[3][6]), r[3][9]) for r in wrong[:8]])
    A = sorted(float(r[3][7]) for r in way if float(r[3][7])); N = sorted(float(r[3][8]) for r in way if float(r[3][7]))
    if A: q = lambda v: ' '.join(f'{v[min(len(v) - 1, int(len(v) * k))]:.1f}' for k in (.5, .9, .99, 1)); print(f'the room\'s first frame, ms (half, 90%, 99%, worst): built ahead {q(A)}, a new one {q(N)}')
    sys.exit(1 if dead or flat or off or wrong else 0)