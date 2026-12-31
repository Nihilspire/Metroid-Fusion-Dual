"""more.py OUT N A:R ...: up to N pictures of play in each room, spread over its frames: the 3D view and under it, small, the GBA's own"""
import json, os, sys
from PIL import Image, ImageDraw
D = os.environ.get('DUO', 'duo') + '/'; F = os.path.expanduser('~/fusion-play/flat/'); S = json.load(open(D + 'shots.json')); N = int(sys.argv[2]); W, H = 480, 270; rows = []
for q in sys.argv[3:]:
    a, r = map(int, q.split(':')); l = [s for s in S if s[3] == 1 and s[4] == 2 and s[5] == a and s[6] == r]
    if len(l) > N: l = [l[round(i * (len(l) - 1) / (N - 1))] for i in range(N)]
    for i in range(0, len(l), 4): rows.append((q, l[i:i + 4]))
im = Image.new('RGB', (4 * (W + 4), len(rows) * (H + 14)), (40, 40, 40)); dr = ImageDraw.Draw(im)
for y, (q, l) in enumerate(rows):
    for x, s in enumerate(l):
        X, Y = x * (W + 4), y * (H + 14); dr.text((X + 3, Y + 1), '%s ev %d f%d #%s' % (q, s[7], s[1], str(s[0])[-7:]), fill=(255, 255, 0))
        im.paste(Image.open(D + 'shots/%d.a.png' % s[0]).convert('RGB').resize((W, H), Image.BOX), (X, Y + 13)); im.paste(Image.open(F + '%d.png' % s[0]).convert('RGB').crop((0, 0, 240, 160)).resize((144, 96)), (X + W - 144, Y + 13 + H - 96))
im.save(D + sys.argv[1]); print(im.size)