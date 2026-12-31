#!/usr/bin/env python3
"""The 3DS's Link screen and menus in C (fuslink.c, fusmenu.c, fusscene.c, through tests/ctr/linkhost) against Android's link.js and menu.js, from the same dumps, pixel
by pixel (River King Dual 3DS's approach).

    python3 -u tests/ctr/link_parity.py [link | menu | WORD...]     (WORD: only the cases with it in their name)

The pages run in headless Chromium at 640 x 480 (both then draw 320 x 240, each pixel twice), with their timers stopped and ticked by hand the same number of times as
the C, so blinking, the scene and the map's easing land on the same frame. One list of steps drives both sides: linkhost.c says what they are.

What the 3DS does its own way (a MENU button where link.js has BACK, no CHANGE ROM and so on) is put into the served JS by LINK_3DS and MENU_3DS below, each of which must
be found exactly once: so a page is compared whole, with nothing masked, and a change in Android's page that touches one of them stops the test instead of hiding.
Pictures hold game art: they go to ../3DS renders 0.7/parity only.
"""
import base64, io, json, mimetypes, os, shutil, subprocess, sys, tempfile, time
from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HOME = os.path.expanduser('~')
S = HOME + '/fusion-work/'
ROM = os.environ.get('ROM', S + 'rom.gba')
KIT = os.environ.get('KIT', S + 'kit.bin')
HOST = os.environ.get('LINKHOST', S + 'ctr/host/linkhost')
OUT = os.path.join(os.path.dirname(ROOT), '3DS renders 0.7', 'parity')
TMP = tempfile.mkdtemp(prefix='par')

LINK_3DS = [
    ("G.textC(ctx, 'BACK', bx + bw / 2, ty, C.white);", "G.textC(ctx, 'MENU', bx + bw / 2, ty, C.white); mark('menu', bx, y, bw, h);"),
    ("PRESS BACK, OR SELECT AND START TOGETHER. SETTINGS > LINK PANEL THERE SHOWS THIS TOUR AGAIN.', 'map', []]);",
     "TAP MENU, OR PRESS SELECT AND START TOGETHER. SETTINGS > LINK PANEL THERE SHOWS THIS TOUR AGAIN.', 'map', ['menu']]);"),
]
MENU_3DS = [
    ("        act(rom.present ? 'Change ROM' : 'Pick ROM', function () { H0.pickRom(); });\n", ""),
    ("var most = (info.rom || {}).present ? 6 : 5,", "var most = 5,"),
    ("'Save states', 'Change ROM', 'Pick ROM', 'Settings', 'Exit']", "'Save states', 'Settings', 'Exit']"),
    ("      sub('Touch pad', 'touch');\n", ""),
    ("      opt('Screen layout', ", "      if (0) opt('Screen layout', "),
    ("      if (s.layout !== 'single' && s.linkOn !== false) sub('Two-screen options', 'two');", ""),
    ("      flag('Wide picture', 'wide2d', true);\n", ""),
    ("      flag('Integer scale', 'integer');", "      flag('Smooth scaling', 'smooth', true);\n      flag('Integer scale', 'integer');"),
    ("'Integer scale': 'Even pixels, smaller picture',", "'Smooth scaling': 'Even letters. Off: hard pixels', 'Integer scale': 'Even pixels, smaller picture',"),
    ("      sub('2D effects', 'fx2',", "      if (0) sub('2D effects', 'fx2',"),
    ("      sub('Effects', 'fx', fxOn === FX.length ? 'On' : fxOn ? fxOn + ' of ' + FX.length : 'Off');", "      opt('Zoom', '100%', function () {});"),
    ("      flag('Link panel', 'linkOn', true);\n", ""),
    ("waiting === i ? 'Press a button'", "waiting === i ? '?'"), ("b.keys.join(' / ') : 'None'", "b.keys.join(' / ') : '-'"), ("act('Back to defaults',", "act('Defaults',"),
    ("    return textW(r.label || '') + (v ?", "    if (page === 'buttons') return 0;\n    return textW(r.label || '') + (v ?"),
    ("v = fitW(v, w - 16 - lw);", "v = fitW(v, w - 12 - lw);"),
    ("'Press it now. Back cancels'", "'Press it now. Tap to cancel'"),
    ("'Screens, 3D view, borders'", "'3D view, shape, borders'"),
    ("'On or off, tabs, guide, map'", "'Tabs, guide, map'"),
    ("'Hold REWIND to go back'", "'Hold REWIND to go back. Costs speed'"),
    ("'Depth': 'How deep the blocks are',", "'Depth': 'How deep the blocks are', 'Zoom': 'In play, the C-Stick too',"),
    ("with the Link screen beside it, or sliding in over it: the map,", "on the top screen, with the Link screen under it: the map,"),
    ("['SCREENS', 'The app\\'s version, its emulator, and how it uses your screens. It works that out by itself: PICTURE, under SETTINGS, changes it.',",
     "['VERSION', 'The app\\'s version, its emulator and the license that comes under.',"),
    ("In play, press Back, SELECT and START together, or the button set as PAUSE MENU, to open", "In play, tap MENU on the Link screen, press SELECT and START together, or press the button set as PAUSE MENU, to open"),
]
def served(path):
    t = open(ROOT + '/app/assets/' + path, encoding='utf-8').read()
    for a, b in {'link/link.js': LINK_3DS, 'menu/menu.js': MENU_3DS}.get(path, []):
        if t.count(a) != 1: sys.exit('%s has changed: found %d times: %s' % (path, t.count(a), a.strip()[:90]))
        t = t.replace(a, b)
    return t

COMMON = """
window.setInterval = function () { return 0; };
function __u(s){ var b=atob(s), a=new Uint8Array(b.length); for(var i=0;i<b.length;i++) a[i]=b.charCodeAt(i); return a; }
function __rom(o,l){ var x=new XMLHttpRequest(); x.open('GET','/rom/'+o+'/'+l,false); x.send(); return x.responseText; }
function __kit(){ var x=new XMLHttpRequest(); x.open('GET','/kit',false); x.send(); return x.responseText; }
try { localStorage.setItem('fd.tour', '1'); localStorage.setItem('fd.menuTour', '1'); } catch (e) {}
"""
def native(dump, kit):
    d = open(dump, 'rb').read(); b64 = lambda x: base64.b64encode(x).decode()
    return COMMON + """
window.__iw=__u('%s'); window.__ew=__u('%s'); window.__run=true; window.__ff=false; window.__hasKit=%s;
function __rd(a){ var r=a>>>24; if (r===3) return __iw[a & 0x7FFF]; if (r===2) return __ew[a & 0x3FFFF]; return 0; }
window.Native = { dual: function(){return true;}, version: function(){return '0.7-alpha';}, running: function(){return __run;},
  mem: function(spec){ var o=[]; spec.split(',').forEach(function(p){ var a=parseInt(p.split(':')[0],16), n=+(p.split(':')[1]||1);
     for(var i=0;i<n;i++){ var v=__rd(a+i); o.push((v<16?'0':'')+v.toString(16)); } }); return o.join(''); },
  rom: __rom, kit: function(){ return __hasKit ? __kit() : ''; }, devUsed: function(){ return false; }, overlay: function(){return true;}, close: function(){},
  ff: function(m){ if (m >= 0) __ff = m === 2 ? !__ff : !!m; return __ff; } };
""" % (b64(d[:0x8000]), b64(d[0x8000:0x48000]), 'true' if kit else 'false')

KEYS = ['UP', 'DOWN', 'LEFT', 'RIGHT', 'A', 'B', 'X', 'Y', 'L', 'R', 'ZL', 'ZR', 'START', 'SELECT']
ACTS = ['UP', 'DOWN', 'LEFT', 'RIGHT', 'B', 'A', 'SELECT', 'START', 'L', 'R', 'TURBO B', 'TURBO A', 'PAUSE MENU', 'FAST FORWARD', 'QUICK SAVE', 'QUICK LOAD', '3D VIEW', '3D CAMERA', 'REWIND']
DEFS = {'UP': 'UP', 'DOWN': 'DOWN', 'LEFT': 'LEFT', 'RIGHT': 'RIGHT', 'A': 'A', 'B': 'B', 'X': '3D CAMERA', 'Y': 'FAST FORWARD', 'L': 'L', 'R': 'R', 'ZL': '3D VIEW', 'ZR': 'PAUSE MENU', 'START': 'START', 'SELECT': 'SELECT'}
BINDS = [{'name': 'FAST FWD' if a == 'FAST FORWARD' else a, 'keys': [k[:3] if k == 'SELECT' else k for k in KEYS if DEFS[k] == a]} for a in ACTS] + [{'head': 'COMBOS', 'name': 'COMBO KEY', 'keys': ['L']}, {'name': 'QUICK SAVE', 'keys': ['X']},
        {'name': 'QUICK LOAD', 'keys': ['Y']}, {'name': 'REWIND', 'keys': ['ZL']}, {'name': 'FAST FWD', 'keys': ['ZR']}]
def host(kit):
    info = {'version': '0.7-alpha', 'mode': 'launcher', 'rom': {'present': True, 'ok': True, 'crc': '974e46ab', 'name': 'rom.gba'}, 'kit': 'ready' if kit else '', 'auto': False, 'titleMusic': 'ready',
            'settings': {'aspect': '3:2', 'audio': True, 'overclock': True, 'cam3d': 'tilt', 'depth3d': 1, 'dev3d': True, 'bezels': True, 'rewind': False, 'music': True},
            'slots': [{'n': n, 'time': 0} for n in (1, 2, 3, 4)], 'screens': {'how': 'hinge'}, 'linkShown': True}
    f = 'function(){}'
    return COMMON + "window.__I=%s; window.Host = { info: function(){ return JSON.stringify(__I); }, kit: __kit, binds: function(){ return %s; }, thumb: function(){ return ''; }, rom: __rom, set: function(k,v){ __I.settings[k] = v === 'true' ? true : v === 'false' ? false : v; }, rebuildKit: %s, rebind: %s, cancelRebind: %s, resume: %s, start: %s, quit: %s, exit: %s, tellLink: %s, saveSlot: function(){return true;}, loadSlot: function(){return true;} };" \
        % ((json.dumps(info), json.dumps(json.dumps(BINDS))) + (f,) * 8)

def card(n):                                                    # linkhost.c's addCard
    im = Image.new('RGBA', (200, 56), (0, 0, 0, 0))
    for i in range(150): im.putpixel((20 + i, 8 + i // 4), (255,) * 4); im.putpixel((30 + i, 48 - i // 5), (255,) * 4)
    b = io.BytesIO(); im.save(b, 'PNG')
    return {'dev': n == 2, 'sig': 'data:image/png;base64,' + base64.b64encode(b.getvalue()).decode(), 'date': '2026-12-%02d' % (10 + n), 'clock': '12:%02d' % (30 + n), 'time': '5:%02d:09' % (10 + n),
            'percent': 40 + n, 't': 1000 + n, 'et': 10, 'mt': 20 + n, 'pt': 10, 'ab': 15}

SETS = {'view3d': 'dev3d', 'rewind': 'rewind', 'devUnlock': 'devUnlock', 'stats': 'stats', 'bezels': 'bezels', 'light3d': 'light3d', 'menuMusic': 'music'}
LSETS = {'guide': 'guide', 'reveal': 'reveal', 'mapZoom': 'zoom', 'tabSize': 'tabSize'}
def js_run(pg, steps, shots):
    """The steps on a page; returns them as linkhost takes them ("tnext" becomes a tap where the JS's tour has its NEXT)."""
    out = []; opts = {}
    def tap(x, y):
        pg.mouse.move(x * 2 + 1, y * 2 + 1); pg.mouse.down(); pg.mouse.up()
    for st in steps.split(';'):
        w = st.split(); k = w[0]; a = w[1] if len(w) > 1 else ''; b = int(w[2]) if len(w) > 2 else 0
        if k == 'tnext':
            x, y = pg.evaluate("() => { var b = _linkTour().card.buttons[1]; return [b.x + 5, b.y + 5]; }"); st = 'tap %d,%d' % (x, y); k = 'tap'; a = st.split()[1]
        out.append(st)
        if k == 'tick': pg.evaluate('(n) => { for (var i = 0; i < n; i++) __fu.tick(); }', int(a))
        elif k == 'tap': tap(*map(int, a.split(','))); pg.evaluate('() => __fu.tick()')
        elif k == 'drag':
            x, y, x2, y2 = map(int, a.split(',')); pg.mouse.move(x * 2 + 1, y * 2 + 1); pg.mouse.down(); pg.mouse.move(x2 * 2 + 1, y2 * 2 + 1); pg.mouse.up(); pg.evaluate('() => __fu.tick()')
        elif k == 'ltour': pg.evaluate("() => onMenu({tour: true})")
        elif k in ('shot', 'mshot'):
            pg.wait_for_timeout(30); shots[a] = Image.open(io.BytesIO(pg.screenshot())).resize((320, 240), Image.NEAREST).convert('RGB')
        elif k == 'menu': pg.evaluate("(m) => { __I.mode = m ? 'pause' : 'launcher'; show(__I.mode); }", int(a)); pg.wait_for_timeout(30)
        elif k == 'pad':
            for c in a: pg.evaluate('(k) => pad(k)', {'u': 'up', 'd': 'down', 'l': 'left', 'r': 'right', 'a': 'ok', 'b': 'back'}[c])
        elif k == 'mtick': pg.evaluate('(n) => __menu.tick(n)', int(a))
        elif k == 'mtap': tap(*map(int, a.split(',')))
        elif k == 'set':
            if a == 'toursSeen':
                if not b: pg.evaluate("() => { localStorage.removeItem('fd.tour'); localStorage.removeItem('fd.menuTour'); if (window._menuTourReset) _menuTourReset(); if (window._linkTourReset) _linkTourReset(); }")
            elif a in LSETS: opts[LSETS[a]] = bool(b) if a in ('guide', 'reveal') else b; pg.evaluate("(o) => localStorage.setItem('fd.opts', o)", json.dumps(opts))
            else: pg.evaluate("(q) => { __I.settings[q[0]] = q[1]; }", [SETS[a], bool(b)])
        elif k == 'opts': pg.evaluate('(o) => onMenu({opts: o})', opts)
        elif k == 'slot': pg.evaluate('(q) => { __I.slots[q[0] - 1].time = q[1] * 1000; }', [int(a), b])
        elif k == 'auto': pg.evaluate('(v) => { __I.auto = !!v; }', int(a))
        elif k == 'ff': pg.evaluate('(v) => { __ff = !!v; }', int(a))
        elif k == 'music': pg.evaluate("(v) => { __I.titleMusic = ['failed', 'working', 'ready'][v]; }", int(a))
        elif k == 'kit': pg.evaluate("(v) => { if (window.__I) __I.kit = ['', 'working', 'ready'][v]; }", int(a))
        elif k == 'card': pg.evaluate("(c) => { var h = JSON.parse(localStorage.getItem('fd.hall') || '[]'); h.push(c); localStorage.setItem('fd.hall', JSON.stringify(h)); }", card(int(a)))
        elif k == 'running': pg.evaluate('(v) => { __run = !!v; }', int(a))
        else: sys.exit('step not understood: ' + st)
    return ';'.join(out)

def q565(im):
    r, g, b = im.convert('RGB').split()
    return Image.merge('RGB', (r.point(lambda v: v >> 3 << 3), g.point(lambda v: v >> 2 << 2), b.point(lambda v: v >> 3 << 3)))
def compare(name, js, c):
    d = ImageChops.difference(q565(js), q565(c)); px = d.load(); bad = [(x, y) for y in range(240) for x in range(320) if max(px[x, y]) > 16]
    sheet = Image.new('RGB', (320 * 3 + 16, 240), (30, 30, 34))
    sheet.paste(js, (0, 0)); sheet.paste(c.convert('RGB'), (328, 0)); sheet.paste(d.point(lambda v: min(255, v * 4)), (656, 0))
    sheet.save(os.path.join(OUT, name + '.png'))
    return len(bad), (min(x for x, _ in bad), min(y for _, y in bad), max(x for x, _ in bad), max(y for _, y in bad)) if bad else None

MAP, ST, MENU, FF = '60,232', '200,232', '280,232', '309,232'
BOTH = 'tick 80;shot map;tap ' + ST + ';tick 4;shot status'
LINK = [('0_33', 'sweep/0_33.bin', 1, BOTH), ('1_03', 'sweep/1_03.bin', 1, BOTH), ('early_2_10', 'sweep_early/2_10.bin', 1, BOTH), ('5_23', 'sweep/5_23.bin', 1, BOTH), ('3_10', 'sweep/3_10.bin', 1, BOTH),
        ('zoom', 'sweep/1_03.bin', 1, 'tick 40;tap 160,100;tick 40;shot map;tap 160,100;tick 9;shot back'), ('drag', 'sweep/1_03.bin', 1, 'tick 40;drag 160,100,130,120;tick 5;shot map'),
        ('sector', 'sweep/3_10.bin', 1, 'tick 40;tap 300,8;tick 20;shot next;tap 18,8;tap 18,8;tick 20;shot before;tick 121;shot home'),
        ('next', 'sweep/0_33.bin', 1, 'tick 40;tap 100,200;tick 20;shot shown;tap 100,200;tick 2;shot hidden'), ('next_early', 'sweep_early/2_10.bin', 1, 'tick 40;tap 100,200;tick 13;shot shown'),
        ('ff', 'sweep/1_03.bin', 1, 'tick 20;tap ' + FF + ';tick 2;shot on;tap ' + FF + ';tick 2;shot off'), ('options', 'sweep/1_03.bin', 1, 'tick 20;set guide 0;set reveal 1;set mapZoom 2;opts;tick 9;shot map'),
        ('tabs1', 'sweep/1_03.bin', 1, 'set tabSize 1;opts;' + BOTH), ('tabs2', 'sweep/1_03.bin', 1, 'set tabSize 2;opts;' + BOTH),
        ('quiet', 'sweep/1_03.bin', 1, 'running 0;tick 5;shot logo;ff 1;tick 1;shot ff;running 1;tick 3;shot back'), ('quiet_nokit', 'sweep/1_03.bin', 0, 'running 0;tick 5;shot name'),
        ('ending', 'ending.bin', 1, 'tick 80;shot report;tap 290,150;tick 4;shot later'),
        ('tour', 'sweep/1_03.bin', 1, 'tick 20;ltour;tick 1;shot 1;' + ';'.join('tnext;tick 1;shot %d' % (i + 2) for i in range(8)) + ';tnext;tick 1;shot over')]
D = 'sweep/0_33.bin'
MENUS = [('launcher', 1, 'menu 0;mtick 1;mshot 1;mtick 36;mshot 37;mtick 400;mshot 437;auto 1;menu 0;mshot auto;pad da;mshot armed;pad b;mshot let_go'),
         ('launcher_nokit', 0, 'menu 0;mshot name;kit 1;menu 0;mtick 17;mshot working'),
         ('launcher_tour', 1, 'auto 1;set toursSeen 0;menu 0;mshot 1;' + ';'.join('pad a;mshot %d' % (i + 2) for i in range(9)) + ';pad a;mshot over'),
         ('pause', 1, 'menu 1;mshot main;pad da;mshot states;pad b;card 1;menu 1;mshot cards_row;pad ddda;mshot settings;pad a;mshot picture;pad a;mshot 3d;pad bda;mshot integer_none'),
         ('gameplay', 1, 'menu 1;pad ddada;mshot pause;pad ddd;mshot music;music 1;pad u;pad d;mshot recording;music 0;pad u;pad d;mshot none;pad dda;mshot armed;menu 0;pad ddada;mshot launcher;pad dddddd;mshot kit_row;music 1;pad u;pad d;mshot kit_dim'),
         ('panel', 1, 'menu 1;pad dda;pad dda;mshot pause;pad a;mshot large;pad da;mshot guide;menu 0;pad dda;pad dda;mshot launcher'),
         ('buttons', 1, 'menu 1;pad dda;pad ddda;mshot page;pad ddddd;mshot down;pad r;mshot right;pad a;mtick 3;mshot waiting;mtick 6;mshot blink'),
         ('dev', 1, 'set devUnlock 1;menu 1;pad dda;pad da;pad dddddd;mshot row;pad a;mshot page;pad dddddddddddd;mshot foot'),
         ('states', 1, 'slot 1 %d;slot 3 1700000000;menu 1;pad da;mshot page;pad a;mshot save_armed;pad r;pad a;mshot load_armed;pad b;mshot let_go;pad ddd;mshot back;menu 0;pad da;mshot launcher' % (int(time.time()) - 60)),
         ('cards', 1, 'card 1;card 2;card 3;menu 1;pad dda;mtick 2;mshot newest;pad r;mshot second;pad u;mshot delete;pad a;mshot armed;pad b;pad b;menu 0;pad dda;mshot launcher_settings'),
         ('toggles', 1, 'set view3d 0;set stats 1;set light3d 1;menu 1;pad dda;pad a;mshot picture;pad a;mshot 3d')]

def main():
    words = sys.argv[1:]
    cases = [('link_' + n, S + d, kit, st) for n, d, kit, st in LINK] + [('menu_' + n, S + D, kit, st) for n, kit, st in MENUS]
    if words: cases = [c for c in cases if any(w in c[0] for w in words)]
    os.makedirs(OUT, exist_ok=True)
    rom = open(ROM, 'rb').read(); kitb = base64.b64encode(open(KIT, 'rb').read()).decode(); js = {p: served(p) for p in ('link/link.js', 'menu/menu.js')}
    def route(r):
        p = r.request.url.split('://', 1)[1].split('/', 1)[1]
        if p.startswith('rom/'): o, n = map(int, p.split('/')[1:3]); return r.fulfill(status=200, content_type='text/plain', body=base64.b64encode(rom[o:o + n]).decode())
        if p == 'kit': return r.fulfill(status=200, content_type='text/plain', body=kitb)
        f = ROOT + '/app/assets/' + p
        if p in js: return r.fulfill(status=200, content_type='text/javascript; charset=utf-8', body=js[p])
        if not os.path.exists(f): return r.fulfill(status=404, body='')
        r.fulfill(status=200, content_type=mimetypes.guess_type(f)[0] or 'text/plain', body=open(f, 'rb').read())
    fails = shotsN = 0
    with sync_playwright() as p:
        b = p.chromium.launch()
        for name, dump, kit, steps in cases:
            if not os.path.exists(dump): print('no dump', dump); fails += 1; continue
            cx = b.new_context(viewport={'width': 640, 'height': 480}); pg = cx.new_page()                  # a store of its own
            pg.route('http://app.local/**', route)
            link = name.startswith('link_')
            pg.add_init_script(native(dump, kit) if link else host(kit))
            errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.goto('http://app.local/%s/index.html' % ('link' if link else 'menu')); pg.wait_for_timeout(100)
            shots = {}; cs = js_run(pg, steps, shots); cx.close()
            if errs: print('PAGE ERROR', name, errs[0][:160]); fails += 1
            dd = tempfile.mkdtemp(dir=TMP); pre = os.path.join(dd, 'c')
            r = subprocess.run([HOST, ROM, dump, pre, KIT if kit else '-', cs], capture_output=True, text=True, env=dict(os.environ, DATA_DIR=dd))
            if r.returncode: print('linkhost failed', name, r.returncode, r.stderr[:300]); fails += 1; continue
            for s, im in shots.items():
                n, box = compare(name + '_' + s, im, Image.open('%s_%s.ppm' % (pre, s))); shotsN += 1
                if n: fails += 1
                print('%-4s %s %s%s' % ('ok' if not n else 'DIFF', name, s, ': %d pixels differ in %s' % (n, box) if n else ''), flush=True)
        b.close()
    shutil.rmtree(TMP, ignore_errors=True)
    print('RESULT', 'PASS' if not fails else 'FAIL (%d)' % fails, 'of %d pictures' % shotsN)
    return 1 if fails else 0

if __name__ == '__main__':
    sys.exit(main())
