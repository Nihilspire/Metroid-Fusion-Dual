# sweep.py: every room in the game, the 3D view straight on (orthographic) against the 2D picture. The two should match pixel for pixel, so what's left is an odd place.
#   python3 tests/sweep.py dumps            warp into every room, keep a dump + the 2D picture of each in $FUSION_WORK/sweep
#   python3 tests/sweep.py compare [tag]    render + compare all of them (WORKERS=3), writes sweep/result_<tag>.json and sweep/<tag>/*.png
# SWEEP=early does it all in $FUSION_WORK/sweep_early: from a new game (event 0: the power's out, so the dim rooms are dim), coming into each room from
# Main Deck room 16, whose BG0 is blocks. What a room leaves behind matters: from the mid-game save alone, 0.3 never saw the wall of letters.
# Build tests/scene3d first. Pictures hold game art: they stay on the desktop.
import base64, glob, json, multiprocessing as mp, os, re, struct, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image
import fu, warp
HERE = os.path.dirname(os.path.abspath(__file__))
EARLY = os.environ.get('SWEEP') == 'early'
OUT = fu.HOME + ('/sweep_early' if EARLY else '/sweep')
SAVE, STATE = ('new', 'ng.st') if EARLY else ('mid', 'play.st')
CLS = os.environ.get('SCENE_CLS') or os.path.expanduser('~/.cache/fusion-dual-build/scene3d')
java = open(HERE + '/../app/src/com/jack/fusiondual/Renderer3D.java').read()
def glsl(name):
    s = re.search(r'static final String ' + name + r' =\s*(.*?);\n', java, re.S).group(1)
    return ''.join(re.findall(r'"((?:[^"\\]|\\.)*)"', s)).encode().decode('unicode_escape')

def dumps():
    os.makedirs(OUT, exist_ok=True)
    fu.wd(SAVE)
    for a in range(7):
        L = []
        for r in range(warp.COUNTS[a]):
            w = warp.warp_lines(a, r, wait=140)
            if not w: print('no door', a, r); continue
            L += [f'load {STATE}'] + (warp.warp_lines(0, 16, wait=100) if EARLY else []) + w + [f'shot {OUT}/{a}_{r:02d}.ppm', f'dump {OUT}/{a}_{r:02d}.bin']
        fu.run(SAVE, L, quiet=True)
        os.sync()   # WSL can stop its VM before the page cache is written: unsynced dumps come back empty
        print('area', a, len(glob.glob(f'{OUT}/{a}_*.bin')), flush=True)

def info(path):
    D = fu.Dump(path)
    io = lambda o: struct.unpack_from('<H', D.io, o)[0]
    oam = {'semi': 0, 'win': 0, 'aff': 0}
    for s in range(128):
        a0 = struct.unpack_from('<H', D.oam, s * 8)[0]
        if (a0 & 0x300) == 0x200: continue
        m = (a0 >> 10) & 3
        if m == 1: oam['semi'] += 1
        if m == 2: oam['win'] += 1
        if a0 & 0x100: oam['aff'] += 1
    return dict(mode=D.u16(0x3000bde), sub=D.u16(0x3000be0), area=D.u8(0x300002c), room=D.u8(0x300002d), disp=io(0), bg=[io(8 + i * 2) for i in range(4)], bld=io(0x50), alpha=io(0x52), bldy=io(0x54), win=[io(0x48), io(0x4a)], w1=[io(0x42), io(0x46)], w=D.u16(0x3000084 + 12), h=D.u16(0x3000084 + 14), haze=D.u8(0x3000043), oam=oam)

def worker(args):
    names, tag = args
    from playwright.sync_api import sync_playwright
    res = []
    os.makedirs(f'{OUT}/{tag}', exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-webgl', '--ignore-gpu-blocklist', '--enable-unsafe-swiftshader'])
        for n in names:
            s3 = f'{OUT}/{tag}/{n}.s3d'
            r = subprocess.run(['java', '-cp', CLS, 'com.jack.fusiondual.SceneDump', fu.HOME + '/rom.gba', f'{OUT}/{n}.bin', s3], capture_output=True, text=True)
            m = re.search(r'mapped (\w+).*verts mid (\d+) main (\d+) fore (\d+) \(slot (\d)\) sprites (\d+) first (\d+) us', r.stdout)
            e = info(f'{OUT}/{n}.bin'); e['name'] = n
            if not m: e['error'] = r.stderr[-300:]; res.append(e); continue
            e.update(mapped=m.group(1) == 'true', vmid=int(m.group(2)), vmain=int(m.group(3)), vfore=int(m.group(4)), slot=int(m.group(5)), vspr=int(m.group(6)), us=int(m.group(7)))
            if e['mapped']:
                pg = b.new_page(viewport={'width': 240, 'height': 160})
                errs = []; pg.on('pageerror', lambda x: errs.append(str(x)))
                pg.goto('file://' + HERE + '/scene3d/view.html')
                pg.evaluate('(a) => { window.VS = a[0]; window.FS = a[1]; }', [glsl('VS'), glsl('FS')])
                pg.evaluate('(a) => load(a)', base64.b64encode(open(s3, 'rb').read()).decode())
                pg.evaluate('() => draw("ortho", true)')
                png = f'{OUT}/{tag}/{n}.png'
                pg.screenshot(path=png); pg.close()
                A = np.array(Image.open(png).convert('RGB'), np.int16); B = np.array(Image.open(f'{OUT}/{n}.ppm').convert('RGB'), np.int16)
                d = np.abs(A - B).max(axis=2) > 24
                e['diff'] = int(d.sum())
                if errs: e['error'] = errs[0]
            os.remove(s3)
            res.append(e)
        b.close()
    return res

def compare(tag):
    names = sorted(os.path.basename(p)[:-4] for p in glob.glob(OUT + '/*_*.bin') if os.path.getsize(p))
    W = int(os.environ.get('WORKERS', 3))   # software GL is hungry: 6 at once took the WSL VM down
    parts = [(names[i::W], tag) for i in range(W)]
    with mp.get_context('spawn').Pool(W) as pool:
        res = sum(pool.map(worker, parts), [])
    res.sort(key=lambda e: -e.get('diff', -1))
    json.dump(res, open(f'{OUT}/result_{tag}.json', 'w'))
    ok = [e for e in res if e.get('mapped')]
    print('rooms', len(res), 'in 3D', len(ok), 'exact (<=40 px)', sum(e['diff'] <= 40 for e in ok), 'peak verts', max(e['vmid'] + e['vmain'] + e['vfore'] + e['vspr'] for e in ok), 'slowest first build ms', max(e['us'] for e in ok) // 1000)
    print('flat:', [(e['name'], e['mode'], e['sub']) for e in res if not e.get('mapped')][:30])
    for e in ok[:30]:
        print(e['name'], 'diff', e['diff'], 'slot', e['slot'], 'disp %04X bld %04X a %04X y %d' % (e['disp'], e['bld'], e['alpha'], e['bldy']), 'bg', ['%04X' % b for b in e['bg']], 'win %04X %04X' % tuple(e['win']), 'oam', e['oam'])

if __name__ == '__main__':
    if sys.argv[1] == 'dumps': dumps()
    else: compare(sys.argv[2] if len(sys.argv) > 2 else 'base')
