# hatches.py: a BG1 block changes in front of the renderer. Samus stands beside each hatch and shoots it open, one Scene3D carried through, against the 2D picture and a new Scene3D on the same frame.
#   python3 tests/hatches.py drive [save]     frames in $FUSION_WORK/hatches_<save> (mid by default: every lock level opens)
#   python3 tests/hatches.py compare [save]   writes result.json (TAG=x: result_x.json)
#   python3 tests/hatches.py report [save]
# BG2 leaves out the blocks BG1 hides, so a renderer that doesn't look again when BG1 changes leaves a hole there. tests/doors.py only sees what a door itself changes.
# Build tests/scene3d first. Pictures hold game art: they stay on the desktop.
import base64, json, multiprocessing as mp, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import fu, warp, sweep, doors
import re
TAG = os.environ.get('TAG')
BG1_MAP = int(re.search(r'BG1_MAP = (0x[0-9A-Fa-f]+)', open(doors.HERE + '/../app/src/com/jack/fusiondual/Gba.java').read()).group(1), 16)
def out(save): return f'{fu.HOME}/hatches_{save}'
def hatches():
    for a in range(7):
        for d in warp.table(a):
            if (d[1] & 15) in (3, 4): yield a, d

def lines(save, a, d):
    i = d[0]
    D = f'{out(save)}/{a}_{i:03d}'
    os.makedirs(D, exist_ok=True)
    face = 'L' if d[8] < 128 else 'R'     # xExit: she comes out on the side away from the hatch
    L = [f'echo HATCH {a} {i}', f'load {doors.STATES[save]}'] + warp.warp_lines(a, d[2], door=i, wait=120) + doors.pk(doors.ENERGY, 999)
    L += [f'run 12 {face}', 'run 4', f'dump {D}/f0.bin', 'run 3 B', 'run 12', f'dump {D}/f1.bin', 'run 12', f'dump {D}/f2.bin', 'run 12', f'dump {D}/f3.bin', f'shot {D}/f3.ppm']
    return L

def drive_area(args):
    save, a = args
    D = [d for x, d in hatches() if x == a]
    for k in range(0, len(D), 40):
        fu.run(save, sum((lines(save, a, d) for d in D[k:k + 40]), []), timeout=1500, quiet=True)
        os.sync()
    print('area', a, len(D), flush=True)

def drive(save):
    os.makedirs(out(save), exist_ok=True)
    with mp.get_context('spawn').Pool(int(os.environ.get('WORKERS', 7))) as p:
        p.map(drive_area, [(save, a) for a in range(7)], chunksize=1)

def changed(D):
    """BG1 cells that differ between the first frame and the last, inside the room."""
    A, B = fu.Dump(D + '/f0.bin'), fu.Dump(D + '/f3.bin')
    w, h = A.u16(0x3000084 + 12), A.u16(0x3000084 + 14)
    o = BG1_MAP & 0x3FFFF
    return sum(A.ew[o + k * 2:o + k * 2 + 2] != B.ew[o + k * 2:o + k * 2 + 2] for k in range(w * h))

def compare_part(args):
    save, keys = args
    from playwright.sync_api import sync_playwright
    res = {}; O = out(save)
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-webgl', '--ignore-gpu-blocklist', '--enable-unsafe-swiftshader'])
        for c in range(0, len(keys), 16):
            part = keys[c:c + 16]
            jf = f'{O}/_jobs{os.getpid()}.txt'
            open(jf, 'w').write(''.join(f'{O}/{k}/f0.bin\t{O}/{k}/f1.bin\t{O}/{k}/f2.bin\t{O}/{k}/f3.bin>{O}/{k}/carried.s3d\n' for k in part))
            r = subprocess.run(['java', '-Xmx1g', '-cp', sweep.CLS, 'com.jack.fusiondual.SceneDoor', fu.HOME + '/rom.gba', jf], capture_output=True, text=True)
            if r.returncode: print('java failed', r.stderr[-400:], flush=True)
            for l in r.stdout.splitlines():
                if not l.startswith('M '): continue
                _, s3, mapped, area, room, vmid, vmain, vfore, vspr = l.split()
                k = s3.split('/')[-2]
                e = res[k] = dict(mapped=mapped == '1', area=int(area), room=int(room), vmid=int(vmid), changed=changed(f'{O}/{k}'))
                if e['mapped']:
                    png = f'{O}/{k}/carried.png'
                    doors.render(b, s3, png)
                    e['diff'] = doors.diff(png, f'{O}/{k}/f3.ppm')
                    fs = f'{O}/{k}/fresh.s3d'
                    x = subprocess.run(['java', '-cp', sweep.CLS, 'com.jack.fusiondual.SceneDump', fu.HOME + '/rom.gba', f'{O}/{k}/f3.bin', fs], capture_output=True, text=True)
                    m = re.search(r'verts mid (\d+)', x.stdout)
                    e['vmid_fresh'] = int(m.group(1)) if m else -1
                    doors.render(b, fs, f'{O}/{k}/fresh.png')
                    e['fresh'] = doors.diff(f'{O}/{k}/fresh.png', f'{O}/{k}/f3.ppm')
                    os.remove(fs)
                os.remove(s3)
            os.remove(jf)
        b.close()
    return res

def result_file(save): return f'{out(save)}/result_{TAG}.json' if TAG else f'{out(save)}/result.json'
def compare(save):
    keys = sorted(f'{a}_{d[0]:03d}' for a, d in hatches() if os.path.exists(f'{out(save)}/{a}_{d[0]:03d}/f3.bin'))
    W = int(os.environ.get('WORKERS', 3))
    with mp.get_context('spawn').Pool(W) as pool:
        parts = pool.map(compare_part, [(save, keys[i::W]) for i in range(W)])
    res = {}
    for r in parts: res.update(r)
    json.dump(res, open(result_file(save), 'w'))

def report(save):
    R = json.load(open(result_file(save)))
    M = {k: e for k, e in R.items() if e['mapped']}
    C = {k: e for k, e in M.items() if e['changed']}
    print(f'{save}: hatches {len(R)} in 3D {len(M)} where BG1 changed {len(C)}')
    stale = {k: e for k, e in C.items() if e['vmid'] != e['vmid_fresh']}
    print(' BG2 geometry differs from a new Scene3D:', len(stale), sorted((k, e['vmid'], e['vmid_fresh']) for k, e in stale.items())[:40])
    worse = sorted(((e['diff'] - e['fresh'], k, e['diff'], e['fresh']) for k, e in C.items()), reverse=True)
    print(' carried worse than a new Scene3D against 2D by over 0 px:', sum(x[0] > 0 for x in worse), 'over 40:', sum(x[0] > 40 for x in worse), worse[:20])
    print(' carried: differing pixels in all', sum(e['diff'] for e in C.values()), 'new Scene3D', sum(e['fresh'] for e in C.values()), 'over 40 px:', sum(e['diff'] > 40 for e in C.values()), sum(e['fresh'] > 40 for e in C.values()))

if __name__ == '__main__':
    c = sys.argv[1]; s = sys.argv[2] if len(sys.argv) > 2 else 'mid'
    if c == 'drive': drive(s)
    elif c == 'compare': compare(s)
    else: report(s)
