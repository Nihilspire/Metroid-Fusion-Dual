"""sheet.py [FROM] [PER_ROOM]: contact sheets of the Duo's pictures: the 3D view, the GBA's own picture of the same frame, the Link page. One or more for each room and story step,
in the order played; duo/sheets/NN.png and a list of what's where. Those already on a sheet (duo/sheeted.json) aren't shown again."""
import bisect, json, os, sys
from PIL import Image, ImageDraw
D = os.environ.get('DUO', 'duo') + '/'; F = os.path.expanduser('~/fusion-play/flat/'); os.makedirs(D + 'sheets', exist_ok=True)
S = json.load(open(D + 'shots.json')); PER = int(sys.argv[1]) if len(sys.argv) > 1 else 1
def good(s):
    """a picture of play itself: not a door change, a fade or a black screen"""
    if s[3] != 1: return True
    g = Image.open(F + '%d.png' % s[0]).convert('L').crop((0, 24, 240, 160)); h = g.histogram(); return s[4] == 2 and sum(h[24:]) > .3 * 240 * 136
done = json.load(open(D + 'sheeted.json')) if os.path.exists(D + 'sheeted.json') else []; seen = {}; pick = []
for ms in done:
    s = next((s for s in S if s[0] == ms), None)
    if s and good(s): k = (s[3], s[5], s[6]); seen[k] = seen.get(k, 0) + 1
run = {}
for s in S:
    if s[0] in done: continue
    k = (s[3], s[5], s[6]); run.setdefault(k, []).append(s)
for k, l in run.items():
    need = PER - seen.get(k, 0)
    if k[0] != 1: need = max(need, 0)
    if need > 0: l = [s for s in l if good(s)]
    if need > 0 and l: st = max(1, len(l) // need); pick += l[st // 2::st][:need]
B = sorted(int(f[:-6]) for f in os.listdir(D + 'shots') if f.endswith('.b.png')); pick.sort(); W, H = 480, 270; CW, CH = W + 240 + 4, H + 60 + 14; C, R = 2, 4; no = len(os.listdir(D + 'sheets')); lines = []
for i in range(0, len(pick), C * R):
    im = Image.new('RGB', (C * CW, R * CH), (40, 40, 40)); dr = ImageDraw.Draw(im); no += 1
    for j, s in enumerate(pick[i:i + C * R]):
        x, y = j % C * CW, j // C * CH
        dr.text((x + 3, y + 1), '%d:%d ev %d mode %d f%d  #%d' % (s[5], s[6], s[7], s[3], s[1], s[0] % 10000000), fill=(255, 255, 0))
        im.paste(Image.open(D + 'shots/%d.a.png' % s[0]).convert('RGB').resize((W, H), Image.BOX), (x, y + 13))
        im.paste(Image.open(F + '%d.png' % s[0]).convert('RGB').crop((0, 0, 240, 160)), (x + W, y + 13))
        b = B[bisect.bisect(B, s[0]):][:1]
        if b and b[0] - s[0] < 900: im.paste(Image.open(D + 'shots/%d.b.png' % b[0]).convert('RGB').resize((213, 160), Image.BOX), (x + W + 13, y + 13 + 161))
        done.append(s[0])
    im.save(D + 'sheets/%02d.png' % no); print(no, ' '.join('%d:%d' % (s[5], s[6]) for s in pick[i:i + C * R]))
json.dump(done, open(D + 'sheeted.json', 'w')); print(len(pick), 'pictures')