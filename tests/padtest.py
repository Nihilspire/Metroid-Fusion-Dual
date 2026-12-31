"""padtest.py [--pics DIR] [--only NAME] [--part K/N] - Tap to sign (0.32; Dual Playbook 05 "Tap to sign: the field fills the screen") and the small box
in SINGLE SCREEN ("Single screen: the end card shrinks after it's signed"), in every layout of the devices, each at its real size and density.
After Fire Emblem Dual's padtest.py. Uses ~/fusion-work: ending.bin (a frame of the ending) and mid/d/a.bin (play).

The page runs in headless Chromium, its Native fed from the dumps, and this script plays the app: it takes the page's panelFull and
panelCompact, and gives it the pane DualLayout would (the sizes come from PanelGeom.java itself, on a desktop JVM), by MainActivity's
rules. Every press is a real touch (Chromium's own input, several fingers at once), never a call into the page.
- The card: TAP TO SIGN, SIGN and CLOSE. A tap, a stroke begun on the field and SIGN each open the big field as the finger lifts, with
  nothing drawn; the app is asked for the whole screen.
- The big field: over 95% of the screen's width, CLEAR / BACK / SAVE 48 dp tall with their tap area (or a sixth of the page), CLEAR and
  SAVE dim with no ink. The ink is under the finger, and the same proportions on the card and in the small box.
- A second finger (a resting palm) neither draws nor presses; a double tap at the same spot never does a second thing.
- BACK keeps the ink and the card's button reads SAVE; so do the controller's BACK, PAUSE MENU (onPadShut) and the panel shut and opened.
- SAVE: in SINGLE SCREEN straight to the small box, one tap target, nothing else; elsewhere the card, with SIGN AGAIN. Signed again it's
  still one card. The panel shut with the small box up shuts the card.
- The ending running out takes away neither the big field, nor unsaved ink, nor the small box; a card closed unsaved comes back as the
  panel opens again; the same run's ending again brings the same card, another run's a new one.
- The Link's place changing (a display plugged in or out; App.move plays MainActivity.layoutIs): the field folds, its ink kept.
- In SIGNED CARDS (the menu page): a card's strokes inside its field, in their own proportions, and a card from before 0.32, a picture.
--pics DIR: pictures (the game's font: they stay on the desktop, never in chat).
Device only: the pane growing over the screen and back, and signing with a real finger."""
import argparse, base64, json, os, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import fu
from playwright.sync_api import sync_playwright
ap = argparse.ArgumentParser(); ap.add_argument('--pics', default=''); ap.add_argument('--only', default=''); ap.add_argument('--part', default='0/1'); a = ap.parse_args()
PART, PARTS_N = map(int, a.part.split('/'))
rom = open(fu.HOME + '/rom.gba', 'rb').read()
if a.pics: os.makedirs(a.pics, exist_ok=True)
b64 = lambda x: base64.b64encode(x).decode()
fails, oks = [], 0
def ck(ok, what):
    global oks
    if ok: oks += 1
    else: fails.append(what); print('FAIL  ' + what)
    return ok

# ------------------------------------------------------------------ the layouts, sized by the app's own PanelGeom
# name, window, density, SINGLE SCREEN, the Link page's pane or None (PanelGeom.width), hinge
H84 = lambda W, H: ((W - 84) // 2, 0, (W - 84) // 2 + 84, H) if W >= H else (0, (H - 84) // 2, W, (H - 84) // 2 + 84)
LAY = [('Duo, second display', (1280, 960), 2.0, False, (0, 0, 1280, 960), None),
       ('Duo, SINGLE SCREEN', (1920, 1080), 2.31, True, None, None),
       ('Duo, side panel', (1920, 1080), 2.31, False, (1280, 0, 1920, 1080), None),
       ('Duo, split left and right', (1920, 1080), 2.31, False, (960, 0, 1920, 1080), None),
       ('Duo, Link over the game', (1920, 1080), 2.31, False, (0, 0, 1920, 1080), None),
       ('Konkr, SINGLE SCREEN', (960, 640), 1.5, True, None, None),
       ('Konkr, side panel', (960, 640), 1.5, False, (640, 0, 960, 640), None),
       ('Pocket S, SINGLE SCREEN', (2560, 1440), 3.0, True, None, None),
       ('a phone, split top and bottom', (1080, 2400), 3.0, False, (0, 1200, 1080, 2400), None),
       ('Surface Duo spanned, its right screen', (2784, 1800), 2.5, False, (1434, 0, 2784, 1800), H84(2784, 1800)),
       ('Surface Duo spanned, SINGLE SCREEN', (2784, 1800), 2.5, True, None, H84(2784, 1800)),
       ('Surface Duo spanned tall, SINGLE SCREEN', (1800, 2784), 2.5, True, None, H84(1800, 2784))]
arr = lambda t: 'null' if t is None else 'new int[]{%s}' % ','.join(map(str, t))
src = 'package com.jack.fusiondual;\npublic class G { static void p(int W, int H, int[] h, int[] k) { int[] f = PanelGeom.full(W, H, h, k); System.out.println(PanelGeom.width(W, H) + " " + PanelGeom.compactW(W, H) + " " + PanelGeom.compactH(W, H) + " " + f[0] + " " + f[1] + " " + f[2] + " " + f[3]); }\n public static void main(String[] a) {\n'
src += ''.join('  p(%d, %d, %s, %s);\n' % (w[0], w[1], arr(hg), arr(None if single else k)) for _, w, _, single, k, hg in LAY) + ' } }\n'
with tempfile.TemporaryDirectory() as d:
    os.makedirs(d + '/com/jack/fusiondual'); open(d + '/com/jack/fusiondual/G.java', 'w').write(src)
    subprocess.run(['javac', '-d', d, ROOT + '/app/src/com/jack/fusiondual/PanelGeom.java', d + '/com/jack/fusiondual/G.java'], check=True, stderr=subprocess.DEVNULL)
    out = subprocess.run(['java', '-cp', d, 'com.jack.fusiondual.G'], capture_output=True, text=True, check=True).stdout.split('\n')
GEO = {}
for (name, (W, H), dens, single, k, hg), l in zip(LAY, out):
    pw, cw, ch, x0, y0, x1, y1 = map(int, l.split())
    if single: k = (W - pw, 0, W, H)
    GEO[name] = {'win': (W, H), 'dens': dens, 'single': single, 'pane': (k[2] - k[0], k[3] - k[1]), 'full': (x1 - x0, y1 - y0), 'small': (cw, ch)}
    if hg is None: ck((x0, y0, x1, y1) == (0, 0, W, H), '%s: the field takes the whole window' % name)
    else:          # spanned: one screen of the two, clear of the hinge, and the one the Link is on
        ck((x0 >= hg[2] if W >= H else y0 >= hg[3]) and (x1, y1) == (W, H), '%s: the field keeps to one screen, right of or below the hinge: %s' % (name, (x0, y0, x1, y1)))
    ck(abs(cw * 3 - ch * 4) <= 4 and ch <= H * 0.3 + 1 and cw <= W / 3 + 1, '%s: the small box is 4:3, at most 30%% by a third: %dx%d' % (name, cw, ch))
    if single:     # how much of the game's own 3:2 picture each covers: the panel most of it, the box a corner's worth
        g = (H * 1.5, H) if W >= H * 1.5 else (W, W / 1.5); gx1 = (W + g[0]) / 2; share = lambda w, h: max(0, w - (W - gx1)) * min(h, g[1]) / (g[0] * g[1])
        GEO[name]['covers'] = (share(pw, H), share(cw, ch)); ck(share(cw, ch) <= (0.10 if W >= H else 0.13), '%s: the small box covers %.1f%% of the game\'s picture' % (name, 100 * share(cw, ch)))

PARTS = {k: {'iw': b64(d[:0x8000]), 'ew': b64(d[0x8000:0x48000])} for k, d in (('ending', open(fu.HOME + '/ending.bin', 'rb').read()), ('after', open(fu.HOME + '/mid/d/a.bin', 'rb').read()))}
INIT = """
function __u(s){ var b=atob(s), a=new Uint8Array(b.length); for(var i=0;i<b.length;i++) a[i]=b.charCodeAt(i); return a; }
window.__min = 0; window.__set=function(p){ window.__iw=__u(p.iw); window.__ew=__u(p.ew); __iw[0x139] = (__iw[0x139] + __min) %% 60; };
function __rd(a){ var r=a>>>24; if (r===3) return __iw[a & 0x7FFF]; if (r===2) return __ew[a & 0x3FFFF]; return 0; }
window.__set(%s); window.__calls = []; window.__single = %s;
localStorage.setItem('fd.tour','1'); localStorage.setItem('fd.menuTour','1');
window.Native = { dual:function(){return true;}, version:function(){return '0.32';}, running:function(){return !window.__off;}, devUsed:function(){ return false; }, paused:function(){ return false; }, overlay:function(){ return false; }, close:function(){},
  mem:function(spec){ var o=[]; spec.split(',').forEach(function(p){ var a=parseInt(p.split(':')[0],16), n=+(p.split(':')[1]||1); for(var i=0;i<n;i++){ var v=__rd(a+i); o.push((v<16?'0':'')+v.toString(16)); } }); return o.join(''); },
  kit:function(){ return ''; }, panelOn:function(){ return !!window.__single; }, panel:function(o){ __calls.push(['panel', o]); },
  panelFull:function(o){ __calls.push(['full', o]); }, panelCompact:function(o){ __calls.push(['small', o]); },
  rom:function(off,len){ var x=new XMLHttpRequest(); x.open('GET','http://rom.local/'+off+'/'+len,false); x.send(); return x.responseText; } };
"""
def route(r):
    u = r.request.url.split('/'); off, ln = int(u[3]), int(u[4])
    r.fulfill(status=200, content_type='text/plain', headers={'Access-Control-Allow-Origin': '*'}, body=b64(rom[off:off + ln]))

class App:
    """The page in its pane, and MainActivity round it: setPanelFull, setPanelCompact, dropFull, stepBack, setPanel."""
    def __init__(self, br, name, ctx=None):
        self.g = g = GEO[name]; self.name = name
        self.css = lambda s: {'width': round(s[0] / self.g['dens']), 'height': round(s[1] / self.g['dens'])}
        self.ctx = ctx or br.new_context(viewport=self.css(g['pane']), device_scale_factor=g['dens'], has_touch=True)
        self.load()
    def load(self):
        self.pg = pg = self.ctx.new_page(); self.errs = []
        pg.on('pageerror', lambda e: self.errs.append(str(e))); pg.route('http://rom.local/**', route)
        pg.add_init_script(INIT % (json.dumps(PARTS['after']), 'true' if self.g['single'] else 'false'))
        pg.goto('file://' + ROOT + '/app/assets/link/index.html'); pg.wait_for_timeout(700)
        self.cdp = self.ctx.new_cdp_session(pg)
        self.full = self.small = False; self.panel = True; self.menu = False; self.log = []
        self.size()
    def js(self, s, *v): return self.pg.evaluate(s, *v)
    def end(self): return self.js('__fu.end()')
    def feed(self, which, polls=2, run=None):
        """run: another game's ending (its clock some minutes on)"""
        if run is not None: self.js('(m) => { __min = m; }', run)
        self.js('(p) => __set(p)', PARTS[which])
        for _ in range(polls): self.js('__fu.tick()')
    def size(self):
        g = self.g; self.pg.set_viewport_size(self.css(g['full'] if self.full else g['small'] if self.small else g['pane'])); self.pg.wait_for_timeout(60)
    def serve(self):
        """What the page asked of the app since last time, done by MainActivity's rules."""
        calls = self.js('__calls.splice(0)'); self.log += calls; was = (self.full, self.small)
        for k, on in calls:
            if k == 'full':
                if on and (self.menu or (self.g['single'] and not self.panel)): self.js('onPadShut()'); continue
                self.full = on
                if on: self.small = False
            elif k == 'small':
                if on and not (self.g['single'] and self.panel): self.js('onPanelShut()'); on = False
                self.small = on; self.full = False
            elif k == 'panel': self.set_panel(on)
        if (self.full, self.small) != was: self.size()
        return calls
    def set_panel(self, on):
        if on == self.panel: return
        if not on:
            if self.small: self.js('onPanelShut()')
            self.full = self.small = False
        self.panel = on
        if not on: self.js('onSlide(false)')
        self.serve(); self.size()
    def link(self, on):       # LINK PANEL: OFF and ON (0.17): Host.set's linkOn, in the pause menu
        if not on:
            if self.full: self.full = False; self.js('onPadShut()')
            if self.g['single']: self.set_panel(False)
        self.js('(o) => { window.__off = !o; onLayout(); }', on); self.size()
        if on and self.g['single']: self.set_panel(True)
        for _ in range(2): self.js('__fu.tick()')
        self.serve()
    def move(self, name, size_first):      # layoutIs: the Link's place changed; the page's new size comes before or after the app's word
        if self.small: self.js('onPanelShut()')
        self.g = GEO[name]; self.name = name; self.full = self.small = False; self.panel = not self.g['single']
        if size_first: self.size()
        self.js('(s) => { window.__single = s; onSlide(false); onLayout(); }', self.g['single']); self.size()
        for _ in range(2): self.js('__fu.tick()')
        self.serve()
    def pause_key(self):      # stepBack: PAUSE MENU, and the controller's BACK
        if self.full: self.full = False; self.js('onPadShut()'); self.size(); return 'field'
        if self.g['single'] and self.panel: self.set_panel(False); return 'panel'
        return 'menu'
    # ---- fingers
    def rect(self): return self.js("(() => { var c = document.getElementById('c').getBoundingClientRect(), s = __fu.size(); return [c.left, c.top, c.width / s[0], c.height / s[1], innerWidth, innerHeight, s[0], s[1]]; })()")
    def at(self, x, y): r = self.rect(); return r[0] + x * r[2], r[1] + y * r[3]
    def touch(self, kind, pts): self.cdp.send('Input.dispatchTouchEvent', {'type': kind, 'touchPoints': [{'x': x, 'y': y, 'id': i} for i, (x, y) in pts]})
    def tap_css(self, p, hold=20):
        self.touch('touchStart', [(0, p)]); self.pg.wait_for_timeout(hold); self.touch('touchEnd', [])
    def hit(self, label):
        hs = [h for h in self.js('__fu.buttons()') if h['label'] == label]; return hs[0] if hs else None
    def spot(self, label): h = self.hit(label); return self.at(h['x'] + h['w'] / 2, h['y'] + h['h'] / 2) if h else None
    def rest(self): self.pg.wait_for_timeout(int(self.end()['wait']) + 15)      # the 250 ms, over
    def tap(self, label, twice=False):
        """A tap on a button once the wait is over; twice: a second at the same place on the glass 90 ms later, whatever is there by then.
        'before': the second lands before the app has given the page its new size."""
        self.rest(); p = self.spot(label)
        if not p: ck(False, '%s: no %s to tap, only %s' % (self.name, label, self.labels())); return
        self.tap_css(p)
        if twice == 'before': self.pg.wait_for_timeout(60); self.tap_css(p)
        elif twice: self.serve(); self.pg.wait_for_timeout(30); self.tap_css(p)
        self.serve(); self.pg.wait_for_timeout(30)
    def labels(self): return [h['label'] for h in self.js('__fu.buttons()') if h.get('label')]
    def stroke(self, pts, box, palm=None):
        """A finger along shares of a box in page pixels; palm: a second finger down (at a css point) all the while, lifted last."""
        css = [self.at(box['x'] + u * box['w'], box['y'] + v * box['h']) for u, v in pts]
        self.touch('touchStart', [(0, css[0])]); held = [(0, css[0])]
        if palm: held.append((1, palm)); self.touch('touchStart', held)
        last = css[0]
        for q in css[1:]:
            for k in range(1, 9):
                p = (last[0] + (q[0] - last[0]) * k / 8, last[1] + (q[1] - last[1]) * k / 8)
                self.touch('touchMove', [(0, p)] + ([(1, palm)] if palm else [])); self.pg.wait_for_timeout(4)
            last = q
        if palm: self.touch('touchMove', [(1, palm)]); self.pg.wait_for_timeout(40)      # the pen lifts first (a touchEnd would lift both), the palm after it
        self.touch('touchEnd', []); self.pg.wait_for_timeout(25)
    def ink(self, box):
        """The bounds of the pen's colour inside a box of the page's own picture, and how many pixels."""
        return self.js("""(b) => { var c = document.getElementById('c'), x0 = Math.ceil(b.x) + 3, y0 = Math.ceil(b.y) + 3, w = Math.floor(b.w) - 6, h = Math.floor(b.h) - 6,
          d = c.getContext('2d').getImageData(x0, y0, w, h).data, r = [9999, 9999, -1, -1, 0];
          for (var y = 0; y < h; y++) for (var x = 0; x < w; x++) { var i = (y * w + x) * 4; if (d[i] === 248 && d[i + 1] === 248 && d[i + 2] === 248) { r[0] = Math.min(r[0], x + x0); r[1] = Math.min(r[1], y + y0); r[2] = Math.max(r[2], x + x0); r[3] = Math.max(r[3], y + y0); r[4]++; } }
          return r; }""", box)
    def pic(self, what):
        if a.pics: self.js('__fu.tick()'); self.pg.screenshot(path='%s/%s - %s.png' % (a.pics, self.name.replace(',', ''), what))

SIGN = [[(0.12, 0.62), (0.2, 0.22), (0.27, 0.66), (0.33, 0.45), (0.42, 0.63), (0.47, 0.42)], [(0.55, 0.3), (0.56, 0.66)], [(0.62, 0.5), (0.7, 0.4), (0.74, 0.64), (0.88, 0.35)]]
prop = lambda b: (b[2] - b[0]) / max(1, b[3] - b[1])
def same_shape(x, y, pen=4):
    """Two bounds of the same ink at different sizes: the same proportions, a pen's width either way."""
    w, h = x[2] - x[0], x[3] - x[1]; W, H = max(1, y[2] - y[0]), max(1, y[3] - y[1])
    return abs(W / H - w / h) <= (pen / h + pen / H) * max(1, w / h) + pen / min(h, H)
def open_card(app, run=None):
    app.feed('after'); app.feed('ending', run=run); e = app.end()
    return ck(e['shown'] == 'live' and not e['pad'] and not e['small'], '%s: the ending brings the card' % app.name)

def link_off(app):
    """LINK PANEL turned OFF and ON again with a card up: put away, and back as it was, never a second one to sign."""
    g, T = app.g, app.name + ', LINK PANEL OFF: '
    if not open_card(app): return
    app.tap('SIGNATURE'); app.rest(); app.stroke(SIGN[0], app.end()['padBox']); s0 = app.end()['strokes']
    ck(app.full and len(s0) == 1, T + 'a line written on the big field')
    app.link(False); ck(not app.full and not app.end()['pad'], T + 'off with the field up: it folds, the page its own size')
    app.link(True); e = app.end(); ck(e['shown'] and e['strokes'] == s0 and not e['card']['saved'], T + 'on again in the ending: the card with its ink: %s' % e['shown'])
    app.tap('SAVE'); n = len(app.end()['hall']); app.link(False); app.link(True); e = app.end()
    ck(n == 1 and len(e['hall']) == 1 and e['shown'] == 'live' and e['card']['saved'] and not e['small'], T + 'off and on with the card signed: the same one, signed (%s)' % e['shown'])
    app.feed('after'); app.feed('ending', run=5); e = app.end(); ck(e['shown'] == 'live' and not e['strokes'] and not e['card']['saved'], T + 'another run\'s ending has its own card')
    ck(not app.errs, T + 'page errors %s' % app.errs[:2])

def moves(br, one, two, size_first):
    """The end report up, the screens changing from one (the panel) to two and back."""
    app = App(br, one); T = '%s to %s%s: ' % (one, two, ', the size first' if size_first else ''); n0 = len(fails)
    if not open_card(app): return
    def card(what, ink, saved=False):
        e = app.end(); ck(e['shown'] == 'live' and not e['pad'] and not e['small'] and not app.full and not app.small and e['strokes'] == ink and e['card']['saved'] == saved
                          and app.labels() == ['SIGNATURE', 'SIGN AGAIN' if saved else 'SAVE' if ink else 'SIGN', 'CLOSE'], T + what + ': the card, its ink (%s, %s, %s)' % (e['shown'], len(e['strokes'] or []), app.labels()))
    app.move(two, size_first); card('plugged in', [])
    app.move(one, size_first); app.set_panel(True); card('out, and the panel opened', [])
    app.tap('SIGNATURE'); app.rest(); app.stroke(SIGN[0], app.end()['padBox']); s1 = app.end()['strokes']; ck(app.full and len(s1) == 1, T + 'a line on the big field')
    app.move(two, size_first); card('plugged in with the field up', s1)
    app.tap('SIGNATURE'); app.rest(); app.stroke(SIGN[1], app.end()['padBox']); s2 = app.end()['strokes']; ck(app.full and len(s2) == 2 and s2[0] == s1[0], T + 'another on the second screen\'s field')
    app.move(one, size_first); app.set_panel(True); card('out with the field up', s2)
    app.tap('SIGNATURE'); app.tap('SAVE'); ck(app.small and len(app.end()['hall']) == 1, T + 'saved: the small box')
    app.move(two, size_first); e = app.end(); ck(not e['small'] and not app.small and e['shown'] is None and len(e['hall']) == 1, T + 'plugged in with the small box up: its card shuts, signed and kept (%s)' % e['shown'])
    app.feed('ending', 4); ck(app.end()['shown'] is None and len(app.end()['hall']) == 1, T + 'and nothing asks to be signed again')
    ck(not app.errs, T + 'page errors %s' % app.errs[:2]); app.ctx.close()
    print('%s  %s' % ('ok  ' if len(fails) == n0 else 'FAIL', T[:-2]))

def layout(br, name):
    n0 = len(fails); app = App(br, name); link_off(app); app.ctx.close()
    app = App(br, name); g = app.g; pg = app.pg; T = name + ': '
    if not open_card(app): return
    ck(app.labels() == ['SIGNATURE', 'SIGN', 'CLOSE'], T + 'the card: the field, SIGN and CLOSE: %s' % app.labels())
    W_, H_ = app.js('__fu.size()'); sb = app.end()['sigBox']; L = app.js('__fu.layout()')
    bs = [app.hit(x) for x in ('SIGN', 'CLOSE')]
    ck(sb['w'] >= 140 and all(h['x'] >= sb['x'] + sb['w'] and h['x'] + h['w'] <= W_ and h['y'] >= sb['y'] and h['y'] + h['h'] <= min(L['tabY'], sb['y'] + sb['h']) for h in bs), T + 'both beside the field, in view: %s %s' % (sb, bs))
    app.pic('1 card'); old_css = (sb['w'] * app.rect()[2] * g['dens'], sb['h'] * app.rect()[3] * g['dens'])
    # the field opens the big one: a double tap on it, and nothing drawn or pressed by the second
    app.tap('SIGNATURE', twice=True); e = app.end()
    ck(e['pad'] and ['full', True] in app.log and e['strokes'] == [] and not e['pressed'], T + 'a double tap on the field opens the big one, and nothing more: %s' % app.log)
    ck(app.full and pg.viewport_size == app.css(g['full']), T + 'over the screen the Link page is on')
    r = app.rect(); pb = app.end()['padBox']; u = r[3]; wide, tall = pb['w'] * r[2], pb['h'] * r[3]
    ck(wide >= 0.95 * r[4], T + 'the field is %.1f%% of the screen\'s width' % (100 * wide / r[4]))
    ck(app.labels() == ['CLEAR', 'BACK', 'SAVE'], T + 'CLEAR, BACK and SAVE: %s' % app.labels())
    hs = [app.hit(x) for x in ('CLEAR', 'BACK', 'SAVE')]
    ck(all(h['h'] * u >= 47.5 or h['h'] >= round(r[7] / 6) - 0.5 for h in hs) and all(h['w'] * u >= 48 for h in hs), T + 'the buttons are %.0f dp tall' % (hs[0]['h'] * u))
    ck(all(h['x'] >= 0 and h['x'] + h['w'] <= r[6] and h['y'] + h['h'] <= r[7] and h['y'] >= pb['y'] + pb['h'] for h in hs), T + 'under the field and in view')
    ck(2.5 <= pb['pen'] * u <= 6, T + 'the pen is %.1f dp wide' % (pb['pen'] * u))
    app.pic('2 field'); ROWS.append((name, old_css, (wide * g['dens'], tall * g['dens'])))
    app.tap('SAVE'); app.tap('CLEAR'); e = app.end()
    ck(e['pad'] and not e['hall'] and not e['card']['saved'], T + 'SAVE and CLEAR with nothing written do nothing')
    # the ink: under the finger, with a palm resting on SAVE meanwhile
    app.rest(); palm = app.spot('SAVE')
    for i, s in enumerate(SIGN): app.stroke(s, pb, palm if i == 1 else None)
    e = app.end(); ck(len(e['strokes']) == 3 and e['pad'] and not e['hall'], T + 'three strokes written; a palm on SAVE neither draws nor saves')
    U = min(pb['w'], pb['h']); off = []
    for s, pts in zip(SIGN, e['strokes']):
        for q, at in ((s[0], 0), (s[-1], len(pts) - 2)): off.append(max(abs(pts[at] * U - q[0] * pb['w']), abs(pts[at + 1] * U - q[1] * pb['h'])))
    ck(max(off) <= 1.5, T + 'each stroke starts and ends under the finger (%.1f page pixels off at most)' % max(off))
    ib = app.ink(pb); want = [min(u for s in SIGN for u, v in s), min(v for s in SIGN for u, v in s), max(u for s in SIGN for u, v in s), max(v for s in SIGN for u, v in s)]
    ck(abs(ib[0] - pb['x'] - want[0] * pb['w']) < 8 and abs(ib[2] - pb['x'] - want[2] * pb['w']) < 8 and ib[4] > 150, T + 'and the picture has it there: %s' % ib)
    app.pic('3 written')
    # a press that starts on the field and lifts on a button is writing, not a press; off the edge the line stays in the field
    app.stroke([(0.9, 0.9), (0.95, 1.2)], pb); e = app.end()
    ck(e['pad'] and len(e['strokes']) == 4 and all(0 <= v * U <= (pb['h'] if i & 1 else pb['w']) for st in e['strokes'] for i, v in enumerate(st)), T + 'a stroke off the field\'s edge stays ink, inside it')
    app.tap('CLEAR'); ck(app.end()['strokes'] == [], T + 'CLEAR empties it'); app.rest()
    for s in SIGN: app.stroke(s, pb)
    ib = app.ink(pb); ink0 = app.end()['strokes']
    # BACK: the card, the ink kept, its button SAVE (a double tap's second does nothing)
    app.tap('BACK', twice=True); e = app.end()
    ck(not e['pad'] and e['shown'] == 'live' and e['strokes'] == ink0 and not e['card']['saved'] and not e['hall'] and not app.full, T + 'BACK: the card again, the ink kept, not saved')
    ck(app.labels() == ['SIGNATURE', 'SAVE', 'CLOSE'], T + 'its button is SAVE: %s' % app.labels())
    sb = app.end()['sigBox']; cb = app.ink(sb)
    ck(cb[4] > 30 and cb[0] >= sb['x'] + 2 and cb[2] <= sb['x'] + sb['w'] - 3 and cb[1] >= sb['y'] + 2 and cb[3] <= sb['y'] + sb['h'] - 3, T + 'the signature is inside the card\'s field: %s in %s' % (cb, sb))
    ck(same_shape(ib, cb), T + 'in the same proportions: %.2f on the big field, %.2f on the card' % (prop(ib), prop(cb)))
    ck(max((cb[2] - cb[0]) / (sb['w'] - 12), (cb[3] - cb[1]) / (sb['h'] - 12)) > 0.85, T + 'and fills it one way')
    app.pic('4 back')
    # a stroke begun on the small field opens the big one as the finger lifts, and draws nothing; the ink is where it was
    app.rest(); app.stroke([(0.3, 0.5), (0.6, 0.4)], sb); app.serve(); e = app.end()
    ck(e['pad'] and e['strokes'] == ink0 and app.ink(app.end()['padBox'])[:4] == ib[:4], T + 'a stroke begun on it opens the big one, the ink where it was')
    # the controller: BACK or PAUSE MENU folds the field; in SINGLE SCREEN the next shuts the panel, and it opens on the card again
    ck(app.pause_key() == 'field' and not app.end()['pad'] and app.end()['strokes'] == ink0 and not app.full, T + 'the controller\'s BACK folds it, the ink kept')
    if g['single']:
        ck(app.pause_key() == 'panel' and not app.panel, T + 'BACK again shuts the panel, not the card')
        app.set_panel(True); e = app.end(); ck(e['shown'] == 'live' and e['strokes'] == ink0, T + 'the panel opened again: the card, its ink')
        app.tap('SIGNATURE'); app.set_panel(False); app.set_panel(True); e = app.end()
        ck(not e['pad'] and e['strokes'] == ink0 and not app.full, T + 'the panel shut from the big field: the card, its ink')
        app.tap('CLOSE'); ck(app.end()['shown'] is None, T + 'CLOSE puts it away')
        app.set_panel(False); app.set_panel(True); e = app.end(); ck(e['shown'] == 'live' and e['strokes'] == ink0, T + 'and it comes back as the panel opens again, while the ending plays')
    else:
        app.menu = True; app.rest(); app.tap_css(app.spot('SIGNATURE')); app.serve(); app.menu = False
        ck(not app.end()['pad'] and app.end()['strokes'] == ink0, T + 'with the pause menu up the app says no, and the card stays')
    # SAVE from the big field, twice
    app.tap('SIGNATURE'); app.tap('SAVE', twice=True); e = app.end()
    ck(len(e['hall']) == 1 and e['hall'][0]['u'] == 1 and e['hall'][0]['strokes'] == 3 and e['hall'][0]['sig'] == 0, T + 'SAVE keeps the card, its ink as strokes')
    ck(e['shown'] == 'live' and e['card']['saved'] and not e['pad'], T + 'and the second tap closes nothing')
    if g['single']:
        ck(e['small'] and app.small and not app.full and pg.viewport_size == app.css(g['small']), T + 'straight to the small box')
        W2, H2 = app.js('__fu.size()'); h = app.hit('SIGNED CARD')
        ck(app.labels() == ['SIGNED CARD'] and (h['x'], h['y'], h['w'], h['h']) == (0, 0, W2, H2), T + 'one thing to tap, the whole box: %s' % app.labels())
        app.js("() => { window.__big = []; var w = FG.textC; FG.textC = function (c, s, x, y, col, k) { __big.push([s, k || 1, x, y, FG.width(s) * (k || 1)]); return w.apply(this, arguments); }; __fu.tick(); FG.textC = w; }")
        big = app.js('__big'); r = app.rect(); dev = r[3] * g['dens']
        ck([t[0] for t in big] == [e['card']['clock'], e['card']['date']], T + 'the time and the date: %s' % [t[0] for t in big])
        th = [5 * t[1] * dev for t in big]
        ck(th[0] >= 0.18 * g['small'][1] and th[1] >= 0.09 * g['small'][1] and th[1] >= 18, T + 'the time %d px tall on the glass, the date %d' % tuple(th))
        ck(all(t[2] - t[4] / 2 >= 3 and t[2] + t[4] / 2 <= W2 - 3 for t in big), T + 'inside the box')
        y0 = big[1][3] + 5 * big[1][1] + 1; low = {'x': 3, 'y': y0, 'w': W2 - 6, 'h': H2 - 3 - y0}; cb = app.ink(low)
        ck(cb[4] > 60 and same_shape(ib, cb, 5), T + 'the signature under them in its own proportions: %.2f' % prop(cb)); app.pic('5 small box')
        app.tap('SIGNED CARD', twice=True); e = app.end()
        ck(not e['small'] and e['card']['saved'] and not e['pad'] and app.log[-1] == ['small', False], T + 'a tap brings the card back, and a second does nothing')
    ck(app.labels() == ['SIGNATURE', 'SIGN AGAIN', 'CLOSE'], T + 'then SIGN AGAIN and CLOSE: %s' % app.labels()); app.pic('6 saved')
    # SIGN AGAIN, twice: the ink is still there; BACK with nothing changed leaves it saved
    saved = app.end()['strokes']; app.tap('SIGN AGAIN', twice=True); e = app.end()
    ck(e['pad'] and e['strokes'] == saved, T + 'SIGN AGAIN, tapped twice, wipes nothing')
    app.tap('BACK'); ck(app.end()['card']['saved'], T + 'BACK with nothing changed: still saved')
    app.tap('SIGN AGAIN'); app.rest(); app.stroke([(0.3, 0.85), (0.7, 0.85)], app.end()['padBox']); e = app.end()
    ck(not e['card']['saved'] and e['hall'][0]['strokes'] == 3 and len(e['strokes']) == 4, T + 'written on again: not saved yet, the kept card as it was')
    app.tap('BACK'); ck(app.labels() == ['SIGNATURE', 'SAVE', 'CLOSE'], T + 'SAVE on the card: %s' % app.labels())
    app.tap('SAVE', twice=True); e = app.end()
    ck(len(e['hall']) == 1 and e['hall'][0]['strokes'] == 4 and e['shown'] == 'live' and e['card']['saved'], T + 'signed again: the same card, not a second one, still up')
    if g['single']:
        ck(app.small, T + 'the small box again'); app.feed('after', 3); e = app.end()
        ck(not e['live'] and e['small'] and app.small, T + 'the ending over: the small box stays')
        ck(app.pause_key() == 'panel' and not app.panel and app.end()['shown'] is None and not app.small, T + 'BACK shuts the panel and the card with it')
        app.set_panel(True); ck(app.end()['shown'] is None and 'MAP' in app.labels(), T + 'and the panel opens on the page as usual')
    else:
        app.feed('after', 3); ck(app.end()['shown'] is None and 'MAP' in app.labels(), T + 'the ending over: a saved card goes')
    # the same run's ending again, then another run's; the ending running out with the field up, and with unsaved ink
    app.feed('ending'); e = app.end(); ck(e['shown'] == 'live' and e['card']['saved'] and len(e['hall']) == 1, T + 'the same run\'s ending again: its signed card, not a new one')
    app.feed('after'); app.feed('ending', run=7); ck(app.labels() == ['SIGNATURE', 'SIGN', 'CLOSE'], T + 'another run: a new card')
    app.tap('SIGN'); app.feed('after', 4); e = app.end(); ck(e['pad'] and app.full and not e['live'], T + 'the ending over with the big field up: it stays')
    app.rest(); app.stroke(SIGN[0], e['padBox']); app.tap('BACK'); app.feed('after', 4); e = app.end()
    ck(e['shown'] and len(e['strokes']) == 1 and not app.full, T + 'and the card with unsaved ink')
    app.tap('CLOSE', twice=True); ck(app.end()['shown'] is None, T + 'till it\'s closed')
    app.serve(); ck(not app.full and not app.small, T + 'the app has the page\'s own size back'); ck(not app.errs, T + 'page errors %s' % app.errs[:2])
    if name in ('Duo, second display', 'Duo, SINGLE SCREEN'):
        app.feed('ending', run=11); app.tap('SIGNATURE'); app.rest()
        app.js("""() => { var c = document.getElementById('c'); c.dispatchEvent(new PointerEvent('pointerdown', { pointerId: 77, pointerType: 'touch', isPrimary: true, clientX: 200, clientY: 100, bubbles: true })); }""")
        n = len(app.end()['strokes']); app.stroke(SIGN[1], app.end()['padBox']); ck(len(app.end()['strokes']) == n + 1, T + 'a touch whose lift never came doesn\'t stop the next')
        n = len(app.end()['strokes']); hall = len(app.end()['hall'])
        app.tap('BACK', twice='before'); e = app.end(); ck(not e['pad'] and e['shown'] and len(e['strokes']) == n and len(e['hall']) == hall and not app.full, T + 'BACK twice, the second before the new size: the card, and nothing more')
        app.tap('SIGNATURE', twice='before'); e = app.end(); ck(e['pad'] and len(e['strokes']) == n and not e['pressed'] and app.full, T + 'the field twice, the second before the new size: the big one, and nothing more')
        # the device's clock set back an hour just after a swap: the wait still ends
        app.js('() => { var d = Date.now; window.__dn = d; Date.now = function () { return d() - 3600000; }; }'); app.pg.wait_for_timeout(300)
        app.stroke(SIGN[1], app.end()['padBox']); ck(len(app.end()['strokes']) == n + 1, T + 'the clock set back: the field still answers'); app.js('() => { Date.now = window.__dn; }')
        # the page's size changed with the finger down: its line ends there, kept, and the next one is drawn as ever
        app.tap('CLEAR'); app.rest(); pb = app.end()['padBox']; q = [app.at(pb['x'] + u * pb['w'], pb['y'] + 0.5 * pb['h']) for u in (0.2, 0.3, 0.4)]
        app.touch('touchStart', [(0, q[0])])
        for c in q[1:]: app.touch('touchMove', [(0, c)]); app.pg.wait_for_timeout(10)
        app.pg.wait_for_timeout(150); s0 = app.end()['strokes']; app.pg.set_viewport_size({'width': 300, 'height': 640}); app.pg.wait_for_timeout(80)
        for c in ((60, 300), (120, 420), (200, 100)): app.touch('touchMove', [(0, c)]); app.pg.wait_for_timeout(10)
        app.touch('touchEnd', []); app.pg.wait_for_timeout(25); e = app.end()
        ck(len(s0) == 1 and e['strokes'] == s0 and not e['pressed'], T + 'the size changed mid-stroke: the line ends there, kept')
        app.stroke(SIGN[1], e['padBox']); ck(len(app.end()['strokes']) == 2, T + 'and the next stroke is drawn'); app.size()
        # turned, or on another screen: the ink is fitted in, and what's written after lands under the finger
        app.tap('CLEAR'); app.rest(); app.stroke([(0.1, 0.5), (0.97, 0.5)], app.end()['padBox'])
        app.pg.set_viewport_size({'width': 300, 'height': 640}); app.pg.wait_for_timeout(80); pb = app.end()['padBox']; ib = app.ink(pb)
        ck(ib[4] > 40 and ib[2] - ib[0] > 0.8 * pb['w'], T + 'the screen turned: the ink is fitted in: %s in %s' % (ib, pb))
        app.stroke([(0.2, 0.2), (0.6, 0.3)], pb); i2 = app.ink(pb)
        ck(abs(i2[1] - pb['y'] - 0.2 * pb['h']) < 5 and abs(i2[0] - ib[0]) <= 1 and abs(i2[2] - ib[2]) <= 1, T + 'and the next stroke is under the finger, the old ink unmoved: %s' % i2); app.size()
        ck(not app.errs, T + 'page errors %s' % app.errs[:2])
    app.ctx.close(); print('%s  %s' % ('ok  ' if len(fails) == n0 else 'FAIL', name))

ROWS = []
with sync_playwright() as p:
    br = p.chromium.launch(args=['--allow-file-access-from-files', '--disable-web-security'])
    jobs = [(layout, (n,)) for n in GEO if a.only in n]
    if not a.only: jobs += [(moves, (one, two, sf)) for one, two in (('Duo, SINGLE SCREEN', 'Duo, second display'), ('Konkr, SINGLE SCREEN', 'Duo, second display'), ('Surface Duo spanned tall, SINGLE SCREEN', 'Surface Duo spanned, its right screen')) for sf in (False, True)]
    for i, (f, v) in enumerate(jobs):
        if i % PARTS_N == PART: f(br, *v)
    br.close()
for n, o, f in ROWS: print('  %-42s field %4d x %-4d  big %4d x %-4d  %.1fx%s' % (n, o[0], o[1], f[0], f[1], f[0] * f[1] / (o[0] * o[1]), '   of the game: panel %.0f%%, box %.1f%%' % tuple(100 * x for x in GEO[n]['covers']) if GEO[n]['single'] else ''))
print('%d checks passed' % oks); print('RESULT', 'PASS' if not fails else 'FAIL %d' % len(fails)); sys.exit(1 if fails else 0)
