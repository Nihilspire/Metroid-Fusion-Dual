#!/usr/bin/env python3
"""The 3DS's 3D view (top3d.cpp, in Azahar) against Android's Renderer3D (its own GLSL, in headless Chromium through tests/scene3d/view.html), on the same frames.

    python3 -u tests/ctr/render_parity.py [cam] [dump...]

A CTR_TEST build draws each driver dump for TEST_DUMP_FRAMES frames instead of the game and saves its top screen (main.c, TEST_DUMPS); SceneDump3ds builds the same
scene with the 3DS's camera reach, and shot.py draws it at 400 x 240. Both are cut to 5 bits a channel and compared: the share of pixels off by more than a step,
and pictures side by side with the difference. Needs tests/scene3d/build.sh and a 3DS build first. Pictures hold game art: ../3DS renders 0.7/render only.
"""
import os, subprocess, sys
from PIL import Image, ImageChops
HOME = os.path.expanduser('~')
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(os.path.dirname(ROOT), '3DS renders 0.7', 'render')
W = HOME + '/fusion-work/ctr/rpar'
CP = os.environ.get('SCENE_OUT', HOME + '/.cache/fusion-dual-build/scene3d')
ROM = HOME + '/fusion-work/rom.gba'
SD = HOME + '/fusion-work/ctr/az/data/azahar-emu/sdmc/3ds/fusion-dual'
CAMS = ['tilt', 'low']           # the 3DS's cameras (pf.cam 0 and 1); Renderer3D's other presets aren't offered there
os.makedirs(OUT, exist_ok=True); os.makedirs(W, exist_ok=True)
cam = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] in CAMS else 'tilt'
dumps = [d for d in sys.argv[1:] if d.endswith('.bin')] or [HOME + '/fusion-work/' + d + '.bin' for d in (
    'sweep/0_05', 'sweep/0_33', 'sweep/0_49', 'sweep/0_53', 'sweep/1_03', 'sweep/1_40', 'sweep/2_45', 'sweep/3_10', 'sweep/4_20', 'sweep/5_23', 'sweep/6_10',
    'sweep_early/0_05', 'sweep_early/1_10', 'sweep_early/4_30', 'sweep_early/5_05', 'sweep_early/3_40',
    # what Android 0.13 to 0.29 changed: docking bay, elevator number, mesh, coral, nets, truss, scaffold, frost, the reactor's glow, the window, heaviest rooms
    'sweep/0_03', 'sweep/0_25', 'sweep/6_24', 'sweep/4_24', 'sweep/2_20', 'sweep/3_08', 'sweep/0_01', 'sweep/5_06', 'sweep/0_55', 'sweep/0_69', 'sweep/0_59', 'sweep/2_36')]
dumps = [d for d in dumps if os.path.exists(d)]
F = 150
# 1. the 3DS side
names = ['d%02d.bin' % i for i in range(len(dumps))]
with open(W + '/rp.h', 'w') as h:
    h.write('#define TEST_DUMPS %s\n' % ', '.join('"sdmc:/3ds/fusion-dual/%s"' % n for n in names))
    h.write('#define TEST_DUMP_FRAMES %d\n' % F)
    h.write('#define TEST_PREFS pf.view3d = 1; pf.cam = %d; pf.stats = 0; pf.light3d = 0; pf.frame3d = 0; pf.zoom8 = 8; pf.depth4 = 4;\n' % CAMS.index(cam))
    h.write('#define TEST_SCRIPT { 0, 0, 0, -1, 0, 0, 0, 0, 0 }\n')
os.makedirs(SD, exist_ok=True)
for f in os.listdir(SD):
    if f.startswith('shot_') or (f.startswith('d') and f.endswith('.bin')): os.remove(os.path.join(SD, f))
for i, d in enumerate(dumps): subprocess.run(['cp', d, SD + '/' + names[i]])
T = HOME + '/fusion-work/ctr/test3'
subprocess.run(['bash', ROOT + '/tests/ctr/build_test.sh', W + '/rp.h', T], check=True)
secs = 30 + len(dumps) * F // 16
r = subprocess.run(['bash', ROOT + '/tests/ctr/azahar_run.sh', T + '/Fusion Dual 3DS.3dsx', W + '/az', 'w:%d' % secs], env=dict(os.environ, KEEP='1'), capture_output=True, text=True)
# 2. Android's renderer, and the comparison
subprocess.run(['javac', '-nowarn', '-cp', CP, '-d', CP, ROOT + '/tests/ctr/SceneDump3ds.java'], check=True)
bad = 0
for i, d in enumerate(dumps):
    key = os.path.basename(os.path.dirname(d)) + '_' + os.path.basename(d)[:-4] + '_' + cam
    s3d = W + '/%s.s3d' % key
    o = subprocess.run(['java', '-cp', CP, 'com.jack.fusiondual.SceneDump3ds', ROM, d, s3d, cam], capture_output=True, text=True).stdout.strip()
    subprocess.run(['python3', ROOT + '/tests/scene3d/shot.py', W + '/' + key, s3d, cam], env=dict(os.environ, SIZE='400x240'), capture_output=True)
    shot3ds = SD + '/shot_%02d.ppm' % i
    if not os.path.exists(shot3ds) or not os.path.exists(W + '/%s_%s.png' % (key, cam)):
        print('MISSING', key, o); bad += 1; continue
    a = Image.open(W + '/%s_%s.png' % (key, cam)).convert('RGB'); b = Image.open(shot3ds).convert('RGB')
    q = lambda im: im.point(lambda v: v >> 3)
    diff = ImageChops.difference(q(a), q(b)); px = diff.load()
    n = sum(1 for y in range(240) for x in range(400) if max(px[x, y]) > 1)
    sheet = Image.new('RGB', (400 * 3 + 16, 240), (30, 30, 34))
    sheet.paste(a, (0, 0)); sheet.paste(b, (408, 0)); sheet.paste(ImageChops.difference(a, b).point(lambda v: min(255, v * 3)), (816, 0))
    sheet.save(OUT + '/' + key + '.png')
    frac = n / 96000.0
    # what's left at 0.7-3.3% on the tilt camera (0.2): single texels at edges, where the two GPUs pick neighbouring texels, and the HUD's 1.5x scaling
    print('%-5s %-28s %5.2f%% of pixels differ  (%s)' % ('ok' if frac < 0.04 else 'DIFF', key, frac * 100, o), flush=True)
    bad += frac >= 0.04
print(r.stdout[-600:])
print('RESULT', 'PASS' if not bad else 'FAIL (%d)' % bad)
sys.exit(1 if bad else 0)
