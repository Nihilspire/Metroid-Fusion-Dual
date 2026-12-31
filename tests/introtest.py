# The new-game intro from an empty save with the same inputs at real speed, as the app runs it, and with the overclock forced on. All three must reach the game.
# As the app runs it, every step must match real speed exactly. Forced on, timing shifts, so only check that it gets through.
import os, shutil, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fu
import numpy as np
from PIL import Image
N = 170
def play(oc):
    s = f'intro{oc}'; d = fu.HOME + '/' + s
    shutil.rmtree(d, ignore_errors=True); fu.wd(s)
    L = [f'oc {oc}', 'run 200', 'tap T', 'run 80', 'tap T', 'run 80', 'tap A', 'run 80', 'tap A', 'run 80', 'tap A', 'run 80', 'tap A', 'run 80', 'tap A', 'run 120']
    for i in range(N): L += ['tap ' + ('A' if i % 2 else 'T'), 'run 110', f'shot r/f{i:03d}.ppm', 'peek 3000BDE 2']
    last = [l for l in fu.run(s, L, quiet=True).splitlines() if l.startswith('03000BDE')][-1]
    print('oc', oc, 'ended in game mode', last.split(':')[1].strip(), '(want 03 00: the map screen, paused in the first room)')
    return d
a, b = play(0), play(1); play(2)
diff = sum(int((np.array(Image.open(f'{a}/r/f{i:03d}.ppm').convert('RGB')) != np.array(Image.open(f'{b}/r/f{i:03d}.ppm').convert('RGB'))).any()) for i in range(N))
print('steps differing, real speed vs the app:', diff, 'of', N, '(want 0)')
