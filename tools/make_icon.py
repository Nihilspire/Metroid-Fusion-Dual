# The adaptive app icon of Fusion Dual, in the playbook's format (06 "Icons"), after Metroid Dual's: a 54 x 54 pixel grid (2 dp a pixel), pixel art of
# something from the game over a five-step banded background, DUAL in 7-row pixel letters on rows 31-37 (white, a one-pixel dark drop), a monochrome layer
# for themed icons, everything that matters within 16.5 px of the middle (the 66 dp circle). All drawn here from scratch: no game art, nothing traced.
#   helmet   the suit's red helmet and its green visor, on blue rings
#   x        an X parasite adrift, on deep space rings
#   station  the station over the planet, the launcher's scene in small
#   python3 tools/make_icon.py DESIGN RES_DIR            mipmap-*/ic_launcher* into RES_DIR (adaptive, plus the old square)
#   python3 tools/make_icon.py DESIGN --lab DIR          a Pixel Icon Lab export (project file to open and edit there, all sizes)
#   python3 tools/make_icon.py DESIGN --png FILE SIZE    the visible square (72 dp) as one picture
#   python3 tools/make_icon.py --sheet FILE              all designs side by side: layers, circle, squircle, monochrome
#   python3 tools/make_icon.py --glance FILE             all designs as a launcher shows them, large and at real size
import json, math, os, sys
from PIL import Image, ImageDraw

N = 54
WORD = os.environ.get('ICON_WORD', 'DUAL')
INK, WHITE = '#000000', '#fcfcfc'
#         outline    dark       main       light      shine
GREEN = ('#005000', '#00a800', '#4cdc48', '#a8f0bc', '#fcfcfc')
RED = ('#7c0800', '#a40000', '#d82800', '#fc7460', '#fcbcb0')
ORANGE = ('#7c0800', '#c84c0c', '#fc9838', '#fcd8a8', '#fcfcfc')
GREY = ('#000000', '#747474', '#bcbcbc', '#fcfcfc', '#fcfcfc')
GOLD = ('#887000', '#f0bc3c', '#fce4a0')
PLUM = ('#440058', '#8c0c8c', '#e020b8', '#fc8ce0')
JADE = ('#00805c', '#10e08c', '#b0fcd8')
SEA = ('#003c50', '#006878', '#40c0a8')
PBLUE = '#a8e4fc'
#         kind     outside    middle
BANDS = {'blue': ('rings', '#00081c', '#0050a0'), 'space': ('rings', '#000008', '#14306c')}
RINGS = (26.2, 19.6, 13.2, 7)
GLYPH = {
    'D': ['1111.', '1...1', '1...1', '1...1', '1...1', '1...1', '1111.'], 'U': ['1...1'] * 6 + ['.111.'],
    'A': ['.111.', '1...1', '1...1', '11111', '1...1', '1...1', '1...1'], 'L': ['1....'] * 6 + ['11111'],
    'I': ['111', '.1.', '.1.', '.1.', '.1.', '.1.', '111'], 'N': ['1...1', '11..1', '11..1', '1.1.1', '1..11', '1..11', '1...1'],
    'K': ['1...1', '1..1.', '1.1..', '11...', '1.1..', '1..1.', '1...1']}


def rgb(s): return tuple(int(s[i:i + 2], 16) for i in (1, 3, 5))
def hexa(c): return '#%02x%02x%02x' % tuple(c[:3])
def lum(c): return sum(k * v for k, v in zip((.3, .59, .11), rgb(c)))


def background(name):
    kind, a, b = BANDS[name]; a, b = rgb(a), rgb(b); out = {}
    for y in range(N):
        for x in range(N):
            if kind == 'rings': k = sum(math.hypot(x + .5 - N / 2, y + .5 - N / 2) < r for r in RINGS) / len(RINGS)
            else: k = min(4, int(5 * (y + .5 + (x + .5) * .5) / (N * 1.5))) / 4      # dark at the top left
            out[x, y] = hexa([round(p + (q - p) * k) for p, q in zip(a, b)])
    return out


def disc(cx, cy, r, ry=None):
    ry = ry or r
    return {(x, y) for y in range(N) for x in range(N) if ((x + .5 - cx) / r) ** 2 + ((y + .5 - cy) / ry) ** 2 <= 1}


def box(x0, y0, x1, y1): return {(x, y) for y in range(y0, y1 + 1) for x in range(x0, x1 + 1)}
def mirror(px): return {(N - 1 - x, y) for (x, y) in px}


def paint(fg, px, col):
    for p in px: fg[p] = col


def ink(fg, shape, col=INK):
    """a one-pixel dark line round a shape (where nothing of the art is already)"""
    for (x, y) in list(shape):
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            q = (x + dx, y + dy)
            if q not in shape and q not in fg: fg[q] = col


def star(fg, x, y, col=WHITE, big=False):
    for d in ((0, 0),) + (((1, 0), (-1, 0), (0, 1), (0, -1)) if big else ()):
        q = (x + d[0], y + d[1])
        if q not in fg: fg[q] = col


HELMET = """
........KKKK
......KKRRLL
....KKRRRLLY
...KRRRRLRDY
..KRRRLLRRDY
..KRKKKRRRDY
.KRKVWVKRRDY
.KRKVVVWKRDD
.KRKVVVVWKKD
.KRDKVVVVVWK
.KRDKvVVVVVV
..KRDKvVVVVV
..KGRDKvVVVV
..KGGRDKvVVV
...KGGRDKvVV
...KKGGRDKvV
.....KGGRDKv
......KKRRDK
........KKKK
""".split()


def art_helmet(fg):
    # the suit's helmet from the front: a red dome with a gold crest, a green visor in a V, grey vents in the cheeks. The left half; the right is its mirror
    col = {'K': INK, 'R': RED[2], 'L': RED[3], 'D': RED[1], 'Y': GOLD[1], 'V': JADE[1], 'v': JADE[0], 'W': JADE[2], 'G': GREY[2]}
    for r, row in enumerate(HELMET):
        for k, ch in enumerate(row):
            if ch == '.': continue
            fg[15 + k, 11 + r] = col[ch]
            fg[N - 16 - k, 11 + r] = {RED[3]: RED[2]}.get(col[ch], col[ch])            # lit from the left
    for x, y in ((20, 17), (21, 18)): fg[x, y] = WHITE
    for x, y in ((12, 17), (41, 13), (10, 26), (43, 24)): star(fg, x, y, PBLUE)
    star(fg, 11, 12); star(fg, 42, 19)


def art_x(fg):
    # an X parasite adrift: a soft body with blunt spikes, a bright nucleus with two seeds in it
    cx, cy = 27, 20
    def body(grow):
        out = set()
        for y in range(N):
            for x in range(N):
                dx, dy = x + .5 - cx, y + .5 - cy; a = math.atan2(dy, dx)
                if math.hypot(dx, dy) <= 7.4 + grow + 2.1 * max(0, math.cos(a * 7 + 1.2)) ** 1.5: out.add((x, y))
        return out
    b = body(0); t = lambda p: ((p[0] + .5 - cx) + (p[1] + .5 - cy)) / 9
    paint(fg, b, PLUM[2])
    paint(fg, {p for p in b if t(p) < -.55}, PLUM[3])
    paint(fg, {p for p in b if t(p) > .55}, PLUM[1])
    n = disc(cx, cy, 5.4); paint(fg, disc(cx, cy, 6.3), PLUM[0]); paint(fg, n, JADE[1])
    paint(fg, {p for p in n if t(p) > .25}, JADE[0])
    paint(fg, {p for p in n if t(p) < -.5}, JADE[2])
    paint(fg, disc(25, 18, 1.7), WHITE); paint(fg, disc(29.5, 22, 1.2), PBLUE)
    ink(fg, b)
    for x, y in ((12, 15), (42, 14), (11, 25), (43, 25)): star(fg, x, y, PBLUE)
    star(fg, 40, 11, WHITE, True); star(fg, 14, 21)


def art_station(fg):
    # the station over the planet, as on the launcher
    pl = disc(27, 47, 24)
    paint(fg, pl, SEA[1]); paint(fg, {p for p in pl if p not in disc(27, 48, 23)}, SEA[2]); paint(fg, {p for p in pl if p in disc(28.5, 50, 23)}, SEA[0])
    hull = box(25, 11, 28, 28) | box(20, 14, 33, 17) | box(17, 19, 36, 22) | box(22, 23, 31, 26) | box(23, 9, 30, 11)
    arms = box(12, 20, 16, 21) | box(37, 20, 41, 21) | box(26, 6, 27, 8)
    pods = disc(12, 20.5, 2.5) | disc(42, 20.5, 2.5)
    for s in (hull, arms, pods):
        paint(fg, s, GREY[1]); paint(fg, {p for p in s if p[0] < 27 and (p[0] - 1, p[1]) not in s or (p[0], p[1] - 1) not in s}, GREY[2])
    for y in (15, 20, 24):
        for x in range(19 if y == 20 else 22, 35 if y == 20 else 32, 3): fg[x, y] = JADE[2]
    paint(fg, box(26, 12, 27, 13), GOLD[1])
    ink(fg, hull | arms | pods)
    for x, y in ((13, 13), (40, 12), (16, 9), (44, 16)): star(fg, x, y)
    star(fg, 38, 9, WHITE, True)


# design: (drawing, background, which of its colours are white in the monochrome layer)
DESIGNS = {'helmet': (art_helmet, 'blue', lambda c: c not in (INK, RED[1], GOLD[1], JADE[0])),
           'x': (art_x, 'space', lambda c: c not in (INK, PLUM[0], JADE[0], JADE[1])),
           'station': (art_station, 'space', lambda c: lum(c) > 110)}

def letters(y0=31):
    w = sum(len(GLYPH[c][0]) for c in WORD) + len(WORD) - 1; x = math.ceil(N / 2 - w / 2); pts = set()
    for c in WORD:
        pts |= {(x + k, y0 + r) for r, row in enumerate(GLYPH[c]) for k, ch in enumerate(row) if ch == '1'}
        x += len(GLYPH[c][0]) + 1
    return pts


def foreground(design):
    fg = {}; DESIGNS[design][0](fg); pts = letters()
    for (x, y) in pts:
        if (x, y + 1) not in pts: fg[x, y + 1] = INK
    for p in pts: fg[p] = WHITE
    return fg, pts


def layer(px, size=N):
    im = Image.new('RGBA', (N, N), (0, 0, 0, 0))
    for (x, y), c in px.items():
        if 0 <= x < N and 0 <= y < N: im.putpixel((x, y), rgb(c) + (255,))
    return im.resize((size, size), Image.NEAREST)


def mono(design, size):
    """white for the art's lit parts and the letters: the dark shades and the ink stay clear, so the shapes keep their lines"""
    fg, pts = foreground(design); lit = DESIGNS[design][2]
    halo = {(x + dx, y + dy) for (x, y) in pts for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
    return layer({p: WHITE for p, c in fg.items() if p in pts or (lit(c) and p not in halo)}, size)


def full(design):
    im = layer(background(DESIGNS[design][1])); im.alpha_composite(layer(foreground(design)[0])); return im


MASKS = {}


def mask(shape):
    """576 x 576: a circle, or the squircle-ish rounded square most launchers use"""
    if shape not in MASKS:
        m = Image.new('L', (576, 576), 0); p = m.load(); r = 288 if shape == 'round' else 105
        for y in range(576):
            for x in range(576):
                if math.hypot(max(r - x - .5, x + .5 - (576 - r), 0), max(r - y - .5, y + .5 - (576 - r), 0)) <= r: p[x, y] = 255
        MASKS[shape] = m
    return MASKS[shape]


def square(design, size, shape=None):
    """the visible 72 dp (the middle 36 pixels), as a launcher without adaptive icons shows it"""
    big = full(design).crop((9, 9, 45, 45)).resize((576, 576), Image.NEAREST)
    if shape: big.putalpha(mask(shape))
    return big.resize((size, size), Image.BOX if 576 % size == 0 else Image.LANCZOS)


XML = '''<?xml version="1.0" encoding="utf-8"?>
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@mipmap/%(n)s_background"/>
    <foreground android:drawable="@mipmap/%(n)s_foreground"/>
    <monochrome android:drawable="@mipmap/%(n)s_monochrome"/>
</adaptive-icon>
'''


def resources(design, res, name='ic_launcher', rounds=False):
    fg, pts = foreground(design); bg = background(DESIGNS[design][1])
    for d, k in (('mdpi', 2), ('hdpi', 3), ('xhdpi', 4), ('xxhdpi', 6), ('xxxhdpi', 8)):
        out = os.path.join(res, 'mipmap-' + d); os.makedirs(out, exist_ok=True); s = N * k; old = 24 * k
        layer(bg, s).convert('RGB').save(os.path.join(out, name + '_background.png'), optimize=True)
        layer(fg, s).save(os.path.join(out, name + '_foreground.png'), optimize=True)
        mono(design, s).save(os.path.join(out, name + '_monochrome.png'), optimize=True)
        square(design, old, 'square').save(os.path.join(out, name + '.png'), optimize=True)
        if rounds: square(design, old, 'round').save(os.path.join(out, name + '_round.png'), optimize=True)
    out = os.path.join(res, 'mipmap-anydpi-v26'); os.makedirs(out, exist_ok=True)
    for f in [name] + ([name + '_round'] if rounds else []): open(os.path.join(out, f + '.xml'), 'w', newline='\n').write(XML % {'n': name})


def lab(design, out):
    name = 'fusion_dual' if WORD == 'DUAL' else 'fusion_link'; os.makedirs(out, exist_ok=True)
    resources(design, os.path.join(out, 'res'), name, True)
    square(design, 512).convert('RGB').save(os.path.join(out, name + '-playstore.png'), optimize=True)

    def packed(px):
        pal = []; d = []
        for y in range(N):
            for x in range(N):
                c = px.get((x, y))
                if c and c not in pal: pal.append(c)
                d.append(pal.index(c) + 1 if c else 0)
        return {'pal': pal, 'd': d}
    _, a, b = BANDS[DESIGNS[design][1]]
    proj = {'app': 'pixel-icon-lab', 'v': 1, 'n': N, 'fg': packed(foreground(design)[0]), 'bg': packed(background(DESIGNS[design][1])),
            'primary': WHITE, 'secondary': b, 'palette': 'endesga', 'monoMode': 'light', 'custom': [],
            'recent': [WHITE, INK, a, b, RED[2], RED[1], JADE[1], PLUM[2]],
            'mask': 'circle', 'grid': True, 'guides': True, 'name': name, 'label': 'Fusion ' + WORD.title(), 'dimOther': False}
    json.dump(proj, open(os.path.join(out, 'project.pixelicon.json'), 'w'), separators=(',', ':'))


def sheet(path):
    """per design: the whole 108 dp grid with the 66 dp circle drawn, the icon in a circle and a squircle, small, monochrome"""
    names = list(DESIGNS); S = 324; pad = 24; col = S * 2 + pad
    im = Image.new('RGB', (pad + len(names) * (col + pad), S * 2 + 3 * pad + 40), (40, 40, 46)); d = ImageDraw.Draw(im)
    for i, n in enumerate(names):
        x0 = pad + i * (col + pad); y0 = pad + 30
        d.text((x0, pad), '%d  %s' % (i + 1, n.upper()), fill=(255, 255, 255))
        g = full(n).resize((S, S), Image.NEAREST); im.paste(g, (x0, y0))
        c = S / 2; r = 16.5 * S / N; d.ellipse([x0 + c - r, y0 + c - r, x0 + c + r, y0 + c + r], outline=(255, 255, 255))
        im.paste(square(n, S, 'round'), (x0 + S + pad, y0), square(n, S, 'round'))
        im.paste(square(n, S, 'square'), (x0, y0 + S + pad), square(n, S, 'square'))
        for k, sz in enumerate((96, 48)):
            sq = square(n, sz, 'round'); im.paste(sq, (x0 + S + pad, y0 + S + pad + k * 104), sq)
        m = mono(n, N).crop((9, 9, 45, 45)).resize((192, 192), Image.NEAREST)
        dark = Image.new('RGBA', (192, 192), (30, 50, 60, 255)); dark.alpha_composite(m)
        mk = Image.new('L', (192, 192), 0); ImageDraw.Draw(mk).ellipse([0, 0, 191, 191], fill=255)
        im.paste(dark, (x0 + S + pad + 112, y0 + S + pad), mk)
    im.save(path)


def glance(path):
    """each design as a launcher shows it: a big circle and squircle, then at about real size, on a plain wallpaper"""
    names = list(DESIGNS); B = 288; pad = 40; col = B + pad
    im = Image.new('RGB', (pad + len(names) * col, pad * 2 + B * 2 + 30 + 120), (52, 58, 70)); d = ImageDraw.Draw(im)
    for i, n in enumerate(names):
        x0 = pad + i * col; y0 = pad
        d.text((x0, y0 - 24), '%d  %s' % (i + 1, n.upper()), fill=(255, 255, 255))
        for k, shape in enumerate(('round', 'square')):
            sq = square(n, B, shape); im.paste(sq, (x0, y0 + k * (B + 20)), sq)
        for k, sz in enumerate((144, 72)):
            sq = square(n, sz, 'round'); im.paste(sq, (x0 + (0 if k == 0 else 160), y0 + 2 * (B + 20) + (0 if k == 0 else 36)), sq)
    im.save(path)


if __name__ == '__main__':
    if sys.argv[1] == '--sheet': sheet(sys.argv[2])
    elif sys.argv[1] == '--glance': glance(sys.argv[2])
    else:
        design = sys.argv[1].lower()
        if sys.argv[2] == '--lab': lab(design, sys.argv[3])
        elif sys.argv[2] == '--png': square(design, int(sys.argv[4])).save(sys.argv[3], optimize=True)
        else: resources(design, sys.argv[2])
    print('icon:', sys.argv[1:])
