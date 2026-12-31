# doors.py: every door in the game taken for real, with one Scene3D carried through it, and the 3D view straight on against the 2D picture afterwards.
#   python3 tests/doors.py drive <new|mid|full>      warp beside each door, put Samus on its blocks so the game takes it, keep the frames ($FUSION_WORK/doors_<save>)
#   python3 tests/doors.py retry <new|mid|full>      other ways onto the doors that didn't go through (updates drive.json, how.json)
#   python3 tests/doors.py compare <new|mid|full>    render and compare (WORKERS=3), writes result.json there (TAG=x writes result_x.json and keeps the frames for another pass)
#   python3 tests/doors.py report [saves...]
# new is event 0, mid event 99 and full event 100: what game the saves hold, whatever their names say.
# What a door leaves behind is what tests/sweep.py can't see: it warps, and starts a new Scene3D for each room (0.3's wall of letters came from a door).
# Build tests/scene3d first. Pictures hold game art: they stay on the desktop.
import base64, glob, json, multiprocessing as mp, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image
import fu, warp, sweep
HERE = os.path.dirname(os.path.abspath(__file__))
STATES = {'new': 'ng.st', 'mid': 'play.st', 'full': 'play.st'}
AREA, MODE = 0x300002C, 0x3000BDE    # gCurrentArea, gCurrentRoom, gLastDoorUsed; gMainGameMode, gSubGameMode1
SAMUS = 0x3001244
SX, SY = SAMUS + 0x16, SAMUS + 0x18  # her feet, 64 to a block
ENERGY = 0x3001310   # gEquipment.currentEnergy
FADE = 0x3004E58     # gColorFading
IN_GAME, PLAYING, LOADING = 1, 2, 3  # gMainGameMode, then gSubGameMode1
HOLD_FROM = 18       # the doors she bounces off have no hatch: they reload the room 14 frames in and give her control at 26. A hatch takes 40 and 100.
AT = [6, 20, 38, 44, 60, 80, 110, 140, 190, 260]     # frames after Samus is put on the door; 40 to load the room, then 60 to 75 of fading in
SHOTS = {'mid': 80, 'arrive': 140, 'settled': 260}
TAG = os.environ.get('TAG')
def out(save): return f'{fu.HOME}/doors_{save}'
def views(save): return ['mid', 'arrive', 'settled'] if save == 'new' else ['settled']   # the frames in between only need one pass
def result_file(save, tag=None):
    tag = tag or TAG
    return f'{out(save)}/result_{tag}.json' if tag else f'{out(save)}/result.json'

def pk(a, v): return [f'poke {a:x} {v & 255:x}', f'poke {a + 1:x} {(v >> 8) & 255:x}']
PEEK = [f'peek {AREA:x} 3', f'peek {MODE:x} 4']
def doors_all():
    for a in range(7):
        for d in warp.table(a): yield a, d

def door_lines(save, a, d, y=None, via=None, hold=None, force=False):
    """via: the door she's warped in beside. y: her feet on the door, in sub-pixels. hold: (x, y) to keep her at from HOLD_FROM on: an elevator's far end is
    another elevator door, and without the ride's pose she bounces between the two for ever.
    force: writes what ConnectionCheckEnterDoor writes for a door with no hatch, for the few she can't be put on: the same room load, not Samus touching it."""
    i, ty, src, x0, x1, y0, y1 = d[:7]
    D = f'{out(save)}/{a}_{i:03d}'
    os.makedirs(D, exist_ok=True)
    # beside the door itself, unless it's an elevator, which would take her straight off
    if via is None: via = warp.door_for(a, src) if (ty & 15) == warp.AREA_CONNECTION else i
    L = [f'echo DOOR {a} {i}', f'load {STATES[save]}'] + warp.warp_lines(a, src, door=via, wait=120)
    L += PEEK + [f'dump {D}/f0.bin']
    L += pk(ENERGY, 999)   # lava and acid on the far side have 260 frames: she must live to be compared
    if force:
        L += [f'poke {FADE:x} 6'] + [f'poke {FADE + n:x} 0' for n in range(1, 8)] + [f'poke {AREA + 2:x} {d[7]:x}', f'poke {MODE + 2:x} {LOADING}']   # COLOR_FADING_BLACK_KEEP_HUD, SUB_GAME_MODE_LOADING_ROOM
    else:
        L += pk(SX, x0 * 64 + 32) + pk(SY, ((y1 + 1) * 64 - 1) if y is None else y)
    t = 0
    for at in AT:
        if hold:
            while t < at:
                if t >= HOLD_FROM: L += pk(SX, hold[0]) + pk(SY, hold[1])
                L.append('run 1'); t += 1
        else: L.append(f'run {at - t}')
        L += PEEK + [f'dump {D}/f{at}.bin']
        t = at
        if at in SHOTS.values(): L.append(f'shot {D}/f{at}.ppm')
    return L

def attempts(a, d, tr, prev={}):
    """Other ways onto a door the plain way didn't get through. prev: the way that took it, if it did."""
    i, ty, src, x0, x1, y0, y1 = d[:7]
    v = verdict(a, d, tr)
    if v == 'cutscene': return []
    if v == 'bounced':
        # taken the same way as before, and kept off the door she'd land on. Up and down doors drop her right on the far one, and not only elevators
        to = area_to(a, d)
        if d[7] >= len(warp.table(to)): return []
        e = warp.table(to)[d[7]]
        hx = (e[3] + e[4]) * 32 + 32
        hy = ((e[5] - 6) if e[5] >= 15 else (e[5] + 7)) * 64
        return [dict(prev, hold=(hx, hy))]
    others = [x[0] for x in warp.table(a) if x[2] == src and x[0] != i and (x[1] & 15) != warp.AREA_CONNECTION]
    head, under, mid = y0 * 64 + 32 + 0x80, (y1 + 1) * 64 + 63, y0 * 64 + 32
    A = [dict(y=y) for y in (None, head, under, mid)]
    if v == 'bad start': A = [dict(via=o, **x) for o in others[:3] for x in A]
    return A + ([dict(force=True)] if (ty & 15) != warp.AREA_CONNECTION else [])

def retry(save):
    O = out(save)
    tr = json.load(open(O + '/drive.json'))
    doors = {f'{a}_{d[0]:03d}': (a, d) for a, d in doors_all()}
    how = json.load(open(O + '/how.json')) if os.path.exists(O + '/how.json') else {}
    for k in sorted(tr):
        a, d = doors[k]
        if verdict(a, d, tr[k]) == 'through': continue
        best = tr[k]
        for A in attempts(a, d, tr[k], how.get(k, {})):
            r = parse(fu.run(save, door_lines(save, a, d, **A), timeout=120, quiet=True)).get(k)
            if not r: continue
            best = r
            if verdict(a, d, r) == 'through': how[k] = A; break
        tr[k] = best
    os.sync()
    json.dump(tr, open(O + '/drive.json', 'w')); json.dump(how, open(O + '/how.json', 'w'))
    cnt = {}
    for k, t in tr.items():
        v = verdict(*doors[k], t); cnt.setdefault(v, []).append(k)
    print(save, {v: len(x) for v, x in cnt.items()}, {v: x for v, x in cnt.items() if v != 'through'})

def parse(o):
    res = {}; cur = None; a3 = None
    for l in o.splitlines():
        if l.startswith('DOOR'): _, a, i = l.split(); cur = f'{int(a)}_{int(i):03d}'; res[cur] = []
        elif l.startswith(f'{AREA:08X}'): a3 = [int(x, 16) for x in l.split()[1:]]
        elif l.startswith(f'{MODE:08X}'):
            v = [int(x, 16) for x in l.split()[1:]]
            res[cur].append(dict(area=a3[0], room=a3[1], door=a3[2], mode=v[0], sub=v[2]))
    return res

def drive_area(args):
    save, a = args
    res = {}
    D = [d for x, d in doors_all() if x == a]
    for k in range(0, len(D), 40):   # a piece at a time: a failure loses little
        L = sum((door_lines(save, a, d) for d in D[k:k + 40]), [])
        res.update(parse(fu.run(save, L, timeout=1500, quiet=True)))
        os.sync()
    print('area', a, len(res), flush=True)
    return res

CONN = warp.area_connections()
EVENT_BASED = 0x20   # DOOR_TYPE_LOAD_EVENT_BASED_ROOM
def area_to(a, d): return CONN.get((a, d[0]), a) if (d[1] & 15) == warp.AREA_CONNECTION else a
def verdict(a, d, tr):
    """What the game did, from the peeks. Bounced: taken, then she landed on another door and left the room it leads to."""
    s, e = tr[0], tr[-1]
    if (s['area'], s['room'], s['mode'], s['sub']) != (a, d[2], IN_GAME, PLAYING): return 'bad start'
    if all((t['area'], t['room'], t['sub']) == (a, d[2], PLAYING) for t in tr): return 'not taken'
    if e['mode'] != IN_GAME: return 'cutscene'
    if e['sub'] != PLAYING: return 'still moving'
    to = area_to(a, d)
    if d[1] & EVENT_BASED: return 'through' if (e['area'], e['room']) != (a, d[2]) else 'bounced'   # which room depends on the story
    return 'through' if d[7] < len(warp.table(to)) and (e['area'], e['room']) == (to, warp.table(to)[d[7]][2]) else 'bounced'

def drive(save):
    fu.wd(save)
    os.makedirs(out(save), exist_ok=True)
    with mp.get_context('spawn').Pool(int(os.environ.get('WORKERS', 3))) as p:
        parts = p.map(drive_area, [(save, a) for a in range(7)], chunksize=1)
    res = {}
    for r in parts: res.update(r)
    json.dump(res, open(out(save) + '/drive.json', 'w'))
    doors = {f'{a}_{d[0]:03d}': (a, d) for a, d in doors_all()}
    cnt = {}
    for k, tr in res.items():
        v = verdict(*doors[k], tr); cnt[v] = cnt.get(v, 0) + 1
    print(save, 'doors', len(doors), 'ran', len(res), cnt)

def render(b, s3, png):
    pg = b.new_page(viewport={'width': 240, 'height': 160})
    errs = []; pg.on('pageerror', lambda x: errs.append(str(x)))
    pg.goto('file://' + HERE + '/scene3d/view.html')
    pg.evaluate('(a) => { window.VS = a[0]; window.FS = a[1]; }', [sweep.glsl('VS'), sweep.glsl('FS')])
    pg.evaluate('(a) => load(a)', base64.b64encode(open(s3, 'rb').read()).decode())
    pg.evaluate('() => draw("ortho", true)')
    pg.screenshot(path=png); pg.close()
    return errs[0] if errs else None

def diff(png, ppm):
    A = np.array(Image.open(png).convert('RGB'), np.int16); B = np.array(Image.open(ppm).convert('RGB'), np.int16)
    return int((np.abs(A - B).max(axis=2) > 24).sum())

def compare_part(args):
    save, keys, view = args
    from playwright.sync_api import sync_playwright
    res = {}
    O = out(save)
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-webgl', '--ignore-gpu-blocklist', '--enable-unsafe-swiftshader'])
        for c in range(0, len(keys), 16):
            part = keys[c:c + 16]
            jobs = []
            for k in part:
                fr = []
                for at in [0] + AT:
                    f = f'{O}/{k}/f{at}.bin'
                    for n in view:
                        if SHOTS[n] == at: f += f'>{O}/{k}/{n}.s3d'; break
                    fr.append(f)
                # one mark per frame: every view has its own frame
                jobs.append('\t'.join(fr))
            jf = f'{O}/_jobs{os.getpid()}.txt'
            open(jf, 'w').write('\n'.join(jobs) + '\n')
            r = subprocess.run(['java', '-Xmx1g', '-cp', sweep.CLS, 'com.jack.fusiondual.SceneDoor', fu.HOME + '/rom.gba', jf], capture_output=True, text=True)
            if r.returncode: print('java failed', r.stderr[-400:], flush=True)
            for l in r.stdout.splitlines():
                if not l.startswith('M '): continue
                _, s3, mapped, area, room, vmid, vmain, vfore, vspr = l.split()
                k, n = s3.split('/')[-2], s3.split('/')[-1][:-4]
                e = res.setdefault(k, {})[n] = dict(mapped=mapped == '1', area=int(area), room=int(room), vmid=int(vmid), vfore=int(vfore))
                if e['mapped']:
                    png = f'{O}/{k}/{n}.png'
                    er = render(b, s3, png)
                    if er: e['error'] = er
                    e['diff'] = diff(png, f'{O}/{k}/f{SHOTS[n]}.ppm')
                    if n == 'settled' and e['diff'] > 40:
                        # the same frame with a new Scene3D: is it the door, or the room?
                        fs = f'{O}/{k}/fresh.s3d'
                        subprocess.run(['java', '-cp', sweep.CLS, 'com.jack.fusiondual.SceneDump', fu.HOME + '/rom.gba', f'{O}/{k}/f{SHOTS[n]}.bin', fs], capture_output=True)
                        er = render(b, fs, f'{O}/{k}/fresh.png')
                        e['fresh'] = diff(f'{O}/{k}/fresh.png', f'{O}/{k}/f{SHOTS[n]}.ppm')
                        os.remove(fs)
                    elif e['diff'] <= 40: os.remove(png)
                os.remove(s3)
            os.remove(jf)
            print('.', end='', flush=True)
        b.close()
    return res

def compare(save):
    O = out(save)
    tr = json.load(open(O + '/drive.json'))
    doors = {f'{a}_{d[0]:03d}': (a, d) for a, d in doors_all()}
    keys = sorted(k for k in tr if verdict(*doors[k], tr[k]) in ('through', 'bounced', 'still moving', 'cutscene') and os.path.exists(f'{O}/{k}/f0.bin'))
    W = int(os.environ.get('WORKERS', 3))
    with mp.get_context('spawn').Pool(W) as pool:
        parts = pool.map(compare_part, [(save, keys[i::W], views(save)) for i in range(W)])
    res = {}
    for r in parts: res.update(r)
    json.dump(res, open(result_file(save), 'w'))
    print('\n', save, 'compared', len(res))

def report(saves):
    doors = {f'{a}_{d[0]:03d}': (a, d) for a, d in doors_all()}
    print('door rows', len(doors), 'of them area connections', sum((d[1] & 15) == warp.AREA_CONNECTION for a, d in doors.values()))
    # across the saves: a door only has to go through in one
    real, forced = set(), set()
    for save in saves:
        tr = json.load(open(out(save) + '/drive.json'))
        how = json.load(open(out(save) + '/how.json')) if os.path.exists(out(save) + '/how.json') else {}
        for k, t in tr.items():
            if verdict(*doors[k], t) == 'through': (forced if how.get(k, {}).get('force') else real).add(k)
    print('through in at least one save, Samus on the door:', len(real), 'only by writing the door variables:', sorted(forced - real), 'never:', sorted(set(doors) - real - forced))
    print('destination rooms reached:', len({(x['area'], x['room']) for save in saves for k, t in json.load(open(out(save) + '/drive.json')).items() if verdict(*doors[k], t) == 'through' for x in t[-1:]}))
    for save in saves:
        O = out(save)
        tr = json.load(open(O + '/drive.json')); res = json.load(open(result_file(save)))
        cnt = {}
        for k, t in tr.items():
            v = verdict(*doors[k], t); cnt.setdefault(v, []).append(k)
        print(f'== {save}:', {v: len(x) for v, x in cnt.items()})
        for v in ('bad start', 'not taken', 'bounced', 'cutscene', 'still moving'):
            if v in cnt: print('  ', v, cnt[v][:60])
        for n in views(save):
            R = {k: e[n] for k, e in res.items() if n in e}
            M = {k: e for k, e in R.items() if e['mapped']}
            print(f'  {n}: frames {len(R)} in 3D {len(M)} within 40 px {sum(e["diff"] <= 40 for e in M.values())}', 'errors', sum('error' in e for e in M.values()))
            if n == 'settled':
                worse = sorted(((e['diff'] - e.get('fresh', e['diff']), k, e['diff'], e.get('fresh')) for k, e in M.items()), reverse=True)
                print('   door made it worse than a new renderer by over 40 px:', [x for x in worse if x[0] > 40][:40])
                print('   worst overall:', sorted(((e['diff'], k, f'{e["area"]}_{e["room"]:02d}') for k, e in M.items()), reverse=True)[:25])
            else:
                print('   worst:', sorted(((e['diff'], k, f'{e["area"]}_{e["room"]:02d}') for k, e in M.items()), reverse=True)[:25])

if __name__ == '__main__':
    c = sys.argv[1]
    if c == 'drive': drive(sys.argv[2])
    elif c == 'retry': retry(sys.argv[2])
    elif c == 'compare': compare(sys.argv[2])
    else: report(sys.argv[2:] or list(STATES))
