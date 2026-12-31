"""zoom.py OUT ID ...: pictures (the #numbers on the sheets) larger, two across: the 3D view and the GBA's own"""
import json, os, sys
from PIL import Image, ImageDraw
D = os.environ.get('DUO', 'duo') + '/'; F = os.path.expanduser('~/fusion-play/flat/'); S = json.load(open(D + 'shots.json')); ids = sys.argv[2:]; W, H = 800, 450; im = Image.new('RGB', (2 * (W + 6), len(ids) * (H + 16)), (40, 40, 40)); dr = ImageDraw.Draw(im)
for i, q in enumerate(ids):
    s = next(s for s in S if str(s[0]).endswith(q)); y = i * (H + 16); dr.text((3, y + 2), '%d:%d ev %d mode %d sub %d f%d #%s' % (s[5], s[6], s[7], s[3], s[4], s[1], q), fill=(255, 255, 0))
    im.paste(Image.open(D + 'shots/%d.a.png' % s[0]).convert('RGB').resize((W, H), Image.LANCZOS), (0, y + 14)); im.paste(Image.open(F + '%d.png' % s[0]).convert('RGB').crop((0, 0, 240, 160)).resize((675, 450), Image.NEAREST), (W + 6, y + 14))
im.save(D + sys.argv[1])