# fu.py : desktop driver helper for Metroid Fusion. Each save works in ~/fusion-work/<s>/ with its own game.sav.
import subprocess, os, shutil, struct
from PIL import Image, ImageDraw
HOME = os.environ.get('FUSION_WORK') or os.path.expanduser('~/fusion-work')   # rom.gba, saves/, one folder per save
DRIVE = os.environ.get('DRIVE') or os.path.expanduser('~/.cache/fusion-dual-build/out/host/drive')
if not os.path.exists(DRIVE): DRIVE = os.path.expanduser('~/.cache/fe-dual-build/out/host/drive')
SP = os.path.dirname(os.path.abspath(__file__))
SAVES = {'full': 'metroid-fusion.19392', 'mid': 'metroid-fusion.34482', 'new': None}

def wd(s):
    d = f'{HOME}/{s}'
    if not os.path.isdir(d + '/sv'):
        os.makedirs(d + '/sv'); os.makedirs(d + '/r'); os.makedirs(d + '/d')
        sv = SAVES.get(s)
        if sv:
            # only the first 32 KB is the game's: it reads SRAM with a 32 KB mapping
            raw = open(f'{HOME}/saves/{sv}.sav', 'rb').read()[:0x8000]
            open(d + '/sv/game.sav', 'wb').write(raw)
    return d

def run(s, lines, load=None, save=None, timeout=900, quiet=False):
    d = wd(s)
    L = (['load ' + load] if load else []) + list(lines) + (['save ' + save] if save else [])
    fn = f'{d}/_s{os.getpid()}.txt'
    open(fn, 'w').write('\n'.join(L) + '\n')
    r = subprocess.run([DRIVE, '../rom.gba', fn, 'sv'], cwd=d, capture_output=True, text=True, timeout=timeout)
    os.remove(fn)
    if r.returncode and not quiet: print('drive failed', r.returncode, r.stderr[-400:])
    return r.stdout

def sheet(paths, out, cols=4, scale=1, labels=None):
    ims = []
    for i, p in enumerate(paths):
        if not os.path.exists(p): continue
        im = Image.open(p).convert('RGB')
        if scale != 1: im = im.resize((im.width * scale, im.height * scale), Image.NEAREST)
        if labels:
            ImageDraw.Draw(im).text((3, 3), str(labels[i]), fill=(255, 40, 40), stroke_width=1, stroke_fill=(255, 255, 255))
        ims.append(im)
    if not ims: print('no images'); return
    w, h = ims[0].size
    rows = (len(ims) + cols - 1) // cols
    g = Image.new('RGB', (w * cols, h * rows), (30, 30, 30))
    for i, im in enumerate(ims): g.paste(im, ((i % cols) * w, (i // cols) * h))
    g.save(out)

def seq(s, steps, name, load=None, cols=6, dump=False, savefinal=None, labels=None):
    """steps: list of [script lines]. One shot after each step."""
    d = wd(s); L = []; paths = []
    for i, st in enumerate(steps):
        L += list(st) + [f'shot r/{name}{i:02d}.ppm']
        if dump: L.append(f'dump d/{name}{i:02d}.bin')
        paths.append(f'{d}/r/{name}{i:02d}.ppm')
    out = run(s, L, load=load, save=savefinal)
    sheet(paths, f'{SP}/r_{s}_{name}.png', cols=cols, labels=labels or list(range(len(steps))))
    return out

class Dump:
    def __init__(self, p):
        d = open(p, 'rb').read()
        self.iw, self.ew = d[:0x8000], d[0x8000:0x48000]
        self.io, self.pal, self.vram, self.oam = d[0x48000:0x48400], d[0x48400:0x48800], d[0x48800:0x60800], d[0x60800:0x60C00]
    def u8(self, a):
        return (self.iw[a & 0x7FFF] if a >> 24 == 3 else self.ew[a & 0x3FFFF])
    def u16(self, a): return self.u8(a) | self.u8(a + 1) << 8
    def u32(self, a): return self.u16(a) | self.u16(a + 2) << 16
    def s16(self, a):
        v = self.u16(a); return v - 65536 if v >= 32768 else v
