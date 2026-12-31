"""anom.py [N]: every picture of play, the 3D view against the GBA's own of the same frame, coarsely (32 x 18 cells, the middle 4:3 part): the least alike, for a closer look. Rooms with
several pictures count by their best and worst. Nothing is decided here: it says where to look."""
import json, os, sys
import numpy as np
from multiprocessing import Pool
from PIL import Image
D = os.environ.get('DUO', 'duo') + '/'; F = os.path.expanduser('~/fusion-play/flat/')
def one(s):
    a = np.asarray(Image.open(D + 'shots/%d.a.png' % s[0]).convert('L').crop((150, 0, 1770, 1080)).resize((24, 16), Image.BOX), float); b = np.asarray(Image.open(F + '%d.png' % s[0]).convert('L').crop((0, 0, 240, 160)).resize((24, 16), Image.BOX), float)
    best = max(np.corrcoef(a[max(0, y):16 + min(0, y), max(0, x):24 + min(0, x)].ravel(), b[max(0, -y):16 + min(0, -y), max(0, -x):24 + min(0, -x)].ravel())[0, 1] if a.std() > 1 and b.std() > 1 else (1 if abs(a.mean() - b.mean()) < 14 else 0) for y in (-1, 0, 1, 2) for x in (-1, 0, 1))
    return [round(float(np.nan_to_num(best)), 3), round(a.mean(), 1), round(b.mean(), 1)] + s
if __name__ == '__main__':
    S = [s for s in json.load(open(D + 'shots.json')) if s[3] == 1]
    with Pool(6) as p: r = sorted(p.map(one, S, 16))
    json.dump(r, open(D + 'anom.json', 'w')); print(len(r), 'pictures; alike: median %.2f' % np.median([x[0] for x in r]))
    for x in r[:int(sys.argv[1]) if len(sys.argv) > 1 else 14]: print('%.2f  light %5.1f flat %5.1f  %d:%d ev %d f%d sub %d #%d' % (x[0], x[1], x[2], x[8], x[9], x[10], x[4], x[7], x[3] % 10000000))