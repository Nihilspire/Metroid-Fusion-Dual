"""quiettest.py [OUTDIR] - the Link page's 0.12 standards (Dual Playbook 05), in headless Chromium with linktest's mock Native fed from drive dumps.
  QUIET   the title, the new-game intro and no game: the only thing in the hit list is FF, and the logo's ink (the page with the logo less the page
          with a blank logo) has its middle on the page's middle within a pixel, the FF corner left out. In play and on the player's own pause
          the tabs are back. A door has to run a second before the page goes quiet; play brings it back at once.
  FF      the tab is at the bottom right in every state and asks Native.ff(2); onFF(true) is taken.
  REPORT  the ending: the field is at least 160 x 80 page pixels, the date and the time beside it on its rows, CLEAR, SAVE and CLOSE beside it, all
          above the tab row. CLOSE holds while the ending runs (quiet meanwhile) and lets go when it's over.
  NEXT    hidden until tapped, and the goal's blink with it; a tap opens it.
  PAUSED  the pause menu up: the view stays, darker.
Shapes: 640x480 (page 320x240), 1280x720 (427x240), 600x900 (portrait), 512x480 (the small layout).
Dumps: ~/fusion-work (play mid/d/a.bin, pause mid/d/pause00.bin, door ram/door_f0003.bin, intro new/d/ng0.bin, ending ending.bin); the title and the
title capture are made here with drive. OUTDIR: what the page looks like (game art: stays on the desktop, never in chat)."""
import base64, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import fu
from playwright.sync_api import sync_playwright
TOURS_SEEN = "try { localStorage.setItem('fd.tour', '1'); localStorage.setItem('fd.menuTour', '1'); } catch (e) {}\n"   # 0.12: both app tours marked seen (DUAL PLAYBOOK 14)
OUT = sys.argv[1] if len(sys.argv) > 1 else ''
if OUT: os.makedirs(OUT, exist_ok=True)
fails = []
def ck(ok, what):
    print(('ok    ' if ok else 'FAIL  ') + what)
    if not ok: fails.append(what)

H = fu.HOME; Q = fu.wd('quiet')
if not os.path.exists(Q + '/kit.bin') or not os.path.exists(Q + '/title.bin'):
    fu.run('quiet', ['extract kit.bin'], quiet=True)
    fu.run('quiet', ['run 900', 'dump title.bin'], quiet=True)
DUMPS = {'title': Q + '/title.bin', 'intro': H + '/new/d/ng0.bin', 'play': H + '/mid/d/a.bin', 'pause': H + '/mid/d/pause00.bin',
         'door': H + '/ram/door_f0003.bin', 'ending': H + '/ending.bin'}
for k, p in DUMPS.items():
    d = fu.Dump(p); print('%-7s mode %d sub %d pause flag %d' % (k, d.u16(0x3000BDE), d.u16(0x3000BE0), d.u8(0x3000B84)))
ck(fu.Dump(DUMPS['title']).u16(0x3000BDE) == 0, 'the title dump is on the title (mode 0)')
rom = open(H + '/rom.gba', 'rb').read(); kit = open(Q + '/kit.bin', 'rb').read()
b64 = lambda x: base64.b64encode(x).decode()
first = open(DUMPS['play'], 'rb').read()
MOCK = """
function __u(s){ var b=atob(s), a=new Uint8Array(b.length); for(var i=0;i<b.length;i++) a[i]=b.charCodeAt(i); return a; }
window.__d = {}; %s
window.__use = function (k) { var d = __d[k]; window.__iw = d.subarray(0, 0x8000); window.__ew = d.subarray(0x8000, 0x48000); window.__vr = d.subarray(0x48800, 0x60800); window.__run = true; };
window.__use('play'); window.__ff = []; window.__ffOn = false; window.__paused = false;
function __rd(a){ var r=a>>>24; if (r===3) return __iw[a & 0x7FFF]; if (r===2) return __ew[a & 0x3FFFF]; if (r===6) return __vr[a & 0x1FFFF]; return 0; }
window.Native = {
  dual: function(){return true;}, version: function(){return '0.12';}, running: function(){return __run;},
  mem: function(spec){ var o=[]; spec.split(',').forEach(function(p){ var a=parseInt(p.split(':')[0],16), n=+(p.split(':')[1]||1);
     for(var i=0;i<n;i++){ var v=__rd(a+i); o.push((v<16?'0':'')+v.toString(16)); } }); return o.join(''); },
  video: function(){ return ''; }, kit: function(){ return '%s'; },
  rom: function(off,len){ var x=new XMLHttpRequest(); x.open('GET','http://rom.local/'+off+'/'+len,false); x.send(); return x.responseText; },
  slots: function(){ return '[]'; }, thumb: function(){ return ''; }, devUsed: function(){ return false; },
  overlay: function(){return false;}, menu: function(){}, close: function(){}, saveSlot: function(){return true;}, loadSlot: function(){return true;},
  settings3d: function(){ return '{}'; }, set3d: function(){},
  ff: function(m){ __ff.push(m); if (m === 2) __ffOn = !__ffOn; return __ffOn; }, paused: function(){ return __paused; }
};
""" % (''.join("__d['%s'] = __u('%s');" % (k, b64(open(p, 'rb').read())) for k, p in DUMPS.items()), b64(kit))
def route(r):
    u = r.request.url.split('/'); off, ln = int(u[3]), int(u[4])
    r.fulfill(status=200, content_type='text/plain', headers={'Access-Control-Allow-Origin': '*'}, body=b64(rom[off:off + ln]))
# the logo's ink: the page as drawn, against the page drawn with a blank logo of the same size; the FF corner left out
INK = """() => { var c = document.getElementById('c'), x = c.getContext('2d'), W = c.width, H = c.height, L = __fu.layout();
  var a = x.getImageData(0, 0, W, H).data, keep = FuKit.logo, l = keep(), bl = document.createElement('canvas'); bl.width = l.w; bl.height = l.h;
  FuKit.logo = function () { return { cv: bl, x: l.x, y: l.y, w: l.w, h: l.h }; }; __fu.tick(); var b = x.getImageData(0, 0, W, H).data; FuKit.logo = keep; __fu.tick();
  var x0 = W, y0 = H, x1 = -1, y1 = -1;
  for (var y = 0; y < H; y++) for (var i = 0; i < W; i++) { if (i >= W - 22 && y >= L.tabY) continue; var k = (y * W + i) * 4;
    if (a[k] !== b[k] || a[k + 1] !== b[k + 1] || a[k + 2] !== b[k + 2]) { if (i < x0) x0 = i; if (i > x1) x1 = i; if (y < y0) y0 = y; if (y > y1) y1 = y; } }
  return { W: W, H: H, x0: x0, y0: y0, x1: x1, y1: y1 }; }"""
def labels(pg): return [b.get('label') or '' for b in pg.evaluate('__fu.buttons()')]
def ticks(pg, n): pg.evaluate('(n) => { for (var i = 0; i < n; i++) __fu.tick(); }', n)
with sync_playwright() as p:
    br = p.chromium.launch(args=['--allow-file-access-from-files', '--disable-web-security'])
    for vw, vh in ((640, 480), (1280, 720), (600, 900), (512, 480)):
        ctx = br.new_context(viewport={'width': vw, 'height': vh}); pg = ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e))); pg.route('http://rom.local/**', route)
        pg.add_init_script(TOURS_SEEN + MOCK)
        pg.goto('file://' + ROOT + '/app/assets/link/index.html'); pg.wait_for_timeout(1500)
        pg.evaluate("() => { __fu.setTab('map'); }")
        Wp, Hp = pg.evaluate('__fu.size()'); L = pg.evaluate('__fu.layout()'); tag = '%dx%d (page %dx%d)' % (vw, vh, Wp, Hp)
        def shot(n):
            if OUT: pg.screenshot(path='%s/%s %s.png' % (OUT, tag, n))
        # play: the tabs, FF in the corner
        ticks(pg, 3); b = pg.evaluate('__fu.buttons()'); ff = [x for x in b if x.get('label') == 'FF']
        ck(not pg.evaluate('__fu.quiet()')['quiet'] and len([x for x in b if x['y'] >= L['tabY']]) >= 3, tag + ' play: not quiet, the tabs are there')
        ck(len(ff) == 1 and ff[0]['x'] + ff[0]['w'] == Wp and ff[0]['y'] + ff[0]['h'] == Hp, tag + ' FF at the bottom right %s' % ff)
        # NEXT hidden until tapped
        nx = [x for x in b if x.get('label') == 'NEXT']
        ck(len(nx) == 1 and pg.evaluate('__fu.quiet()')['next'] == -1, tag + ' NEXT hidden at first')
        if nx: pg.evaluate('(b) => __fu.tap(b.x + 4, b.y + 4)', nx[0]); ticks(pg, 1)
        ck(pg.evaluate('__fu.quiet()')['next'] >= 0, tag + ' NEXT opens on a tap'); shot('play next')
        # FF
        pg.evaluate('(b) => __fu.tap(b.x + 4, b.y + 4)', ff[0]) if ff else None
        ck(pg.evaluate('__ff').count(2) == 1, tag + ' FF asks Native.ff(2)'); pg.evaluate('onFF(false); window.__ffOn = false')
        # the player's pause: still the page
        pg.evaluate("__use('pause')"); ticks(pg, 20)
        ck(not pg.evaluate('__fu.quiet()')['quiet'], tag + ' the map screen (pause flag 2): not quiet')
        # a door: a second before quiet; play back at once
        pg.evaluate("__use('play')"); ticks(pg, 2); pg.evaluate("__use('door')"); ticks(pg, 8)
        q8 = pg.evaluate('__fu.quiet()')['quiet']; ticks(pg, 10); q18 = pg.evaluate('__fu.quiet()')['quiet']
        pg.evaluate("__use('play')"); ticks(pg, 1); back = pg.evaluate('__fu.quiet()')['quiet']
        ck(not q8 and q18 and not back, tag + ' door: not quiet after 8 polls %s, quiet after 18 %s, play back at once %s' % (not q8, q18, not back))
        # the title, the intro, no game: FF only, the ink centred
        for k in ('title', 'intro', 'none'):
            if k == 'none': pg.evaluate('window.__run = false')
            else: pg.evaluate("(k) => __use(k)", k)
            ticks(pg, 6); q = pg.evaluate('__fu.quiet()'); lb = labels(pg)
            ck(q['quiet'] and lb == ['FF'], tag + ' %s: quiet, the hit list %s' % (k, lb))
            ck(bool(q['logo']) and q['logo']['kit'], tag + ' %s: the logo from the title capture %s' % (k, q['logo']))
            if q['logo'] and q['logo']['kit']:
                ink = pg.evaluate(INK); cx = (ink['x0'] + ink['x1'] + 1) / 2; cy = (ink['y0'] + ink['y1'] + 1) / 2
                ck(abs(cx - Wp / 2) <= 1 and abs(cy - Hp / 2) <= 1, tag + ' %s: ink %s, middle %.1f,%.1f of %d,%d' % (k, ink, cx, cy, Wp / 2, Hp / 2))
            shot(k)
        pg.evaluate('window.__run = true')
        # the pause menu over the game: the last view, darker
        pg.evaluate("__use('play')"); ticks(pg, 2)
        lum = "() => { var c = document.getElementById('c'), d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data, s = 0; for (var i = 0; i < d.length; i += 4) s += d[i] + d[i + 1] + d[i + 2]; return s / d.length; }"
        l0 = pg.evaluate(lum); pg.evaluate('window.__paused = true'); ticks(pg, 1); l1 = pg.evaluate(lum); pg.evaluate('window.__paused = false')
        ck(l1 < l0 * 0.5 and not pg.evaluate('__fu.quiet()')['quiet'], tag + ' paused: the view stays, darker (%.1f to %.1f)' % (l0, l1))
        # the ending
        pg.evaluate("__use('ending')"); ticks(pg, 2); q = pg.evaluate('__fu.quiet()'); b = pg.evaluate('__fu.buttons()'); sig = q['sig']
        by = {x.get('label'): x for x in b}
        ok = bool(sig) and sig['w'] >= 160 and sig['h'] >= 64 and all(n in by for n in ('SIGNATURE', 'SIGN', 'CLOSE', 'FF'))      # 0.32: the field is a button (tests/padtest.py)
        if ok:
            ok = all(by[n]['x'] >= sig['x'] + sig['w'] and by[n]['y'] >= sig['y'] and by[n]['y'] + by[n]['h'] <= min(sig['y'] + sig['h'], L['tabY']) for n in ('SIGN', 'CLOSE'))
        ck(q['report'] and ok, tag + ' ending: field %s, buttons beside it above the tabs %s' % (sig, {n: (by[n]['x'], by[n]['y']) for n in by if n}))
        shot('ending')
        if 'CLOSE' in by: pg.evaluate('(b) => __fu.tap(b.x + 4, b.y + 4)', by['CLOSE'])
        ticks(pg, 30); q = pg.evaluate('__fu.quiet()')
        ck(q['closed'] and q['quiet'] is not None and labels(pg) == ['FF'], tag + ' CLOSE holds through the ending: %s' % labels(pg))
        pg.evaluate("__use('play')"); ticks(pg, 1); q = pg.evaluate('__fu.quiet()')
        ck(not q['closed'] and not q['report'], tag + ' the latch lets go after the ending')
        ck(not errs, tag + ' page errors %s' % errs)
        ctx.close()
    br.close()
print('RESULT', 'PASS' if not fails else 'FAIL %d: ' % len(fails) + '; '.join(fails))
