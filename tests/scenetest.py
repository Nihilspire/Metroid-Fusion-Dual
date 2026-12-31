#!/usr/bin/env python3
"""The launcher's scene (app/assets/menu/scene.js, 0.12: the station over SR388) and the launcher laid out round it, in
headless Chromium. After Fire Emblem Dual's tests/scenetest.py.

  python3 tests/scenetest.py OUT                 stand-in: no ROM, so no game font; the logo a grey box its size (208 x 108),
                                                 or none (--nologo). Pictures safe to look at and share.
  python3 tests/scenetest.py OUT ROM KIT         the ROM's font and the logo cut from the title capture (KIT, from "drive ...
                                                 extract"). Pictures hold game art: keep them on the PC.
Checks, at ten screen shapes (two at a device pixel ratio over 1):
  - GBA limits: every palette at most 15 colours, each a 15-bit one; every pixel of the still layer one of the background
    palettes' colours, and every pixel of whole frames (12 moments, the ship's crossing among them) one of any palette's;
  - the station and the sun inside the scene's box; the logo (or name) over the column of buttons and the line and foot under it (0.17), the
    box beside or under them where there's room; everything on the screen; the six rows in the column;
  - the scene moves and stops while the app has the menu hidden (musicStop), and starts again (musicStart, show());
  - other pages dim the scene; no page errors;
  - GBA pixels: the menu canvas at least 240 x 160, every game pixel the same whole number of device pixels, and every pixel
    of the whole menu (launcher and Settings) a 15-bit colour, opaque.
"""
import base64, json, os, sys
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NOLOGO = '--nologo' in sys.argv
if NOLOGO: sys.argv.remove('--nologo')
OUT = sys.argv[1]
REAL = len(sys.argv) > 3
rom = open(sys.argv[2], 'rb').read() if REAL else b''
kit = base64.b64encode(open(sys.argv[3], 'rb').read()).decode() if REAL else ''
os.makedirs(OUT, exist_ok=True)
fails = []; npass = 0
def check(ok, msg):
    global npass
    if ok: npass += 1; print('PASS', msg)
    else: fails.append(msg); print('FAIL', msg)

def info(mode):
    return json.dumps({'version': '0.12', 'mode': mode, 'rom': {'present': True, 'ok': True, 'crc': '974e46ab', 'name': 'rom.gba'},
                       'kit': 'ready' if REAL else 'none', 'auto': True, 'settings': {'aspect': '3:2'},
                       'slots': [{'n': 1, 'time': 0}, {'n': 2, 'time': 0}, {'n': 3, 'time': 0}, {'n': 4, 'time': 0}],
                       'screens': {'how': 'hinge'}, 'linkShown': True})
def route(r):
    u = r.request.url.split('/'); off, ln = int(u[3]), int(u[4])
    r.fulfill(status=200, content_type='text/plain', headers={'Access-Control-Allow-Origin': '*'}, body=base64.b64encode(rom[off:off + ln]).decode())

INIT = """
try { localStorage.setItem('fd.menuTour', '1'); localStorage.setItem('fd.tour', '1'); } catch (e) {}
window.Host = { info: function(){ return window.__info; }, kit: function(){ return %s; }, binds: function(){ return '[]'; }, set: function(){},
  thumb: function(){ return ''; }, save: function(){ return true; }, load: function(){ return true; }, rom: %s };
""" % (json.dumps(kit), "function(o,l){ var x=new XMLHttpRequest(); x.open('GET','http://rom.local/'+o+'/'+l,false); x.send(); return x.responseText; }" if REAL else 'undefined')
# the stand-in logo: a grey box the logo's size, with an outline of its round middle
STANDIN_LOGO = """
(function () {
  var c = document.createElement('canvas'); c.width = 208; c.height = 108; var x = c.getContext('2d');
  x.fillStyle = '#888'; x.fillRect(0, 30, 208, 40); x.fillStyle = '#666'; x.fillRect(74, 0, 60, 108);
  x.fillStyle = '#333'; x.font = 'bold 12px sans-serif'; x.fillText('LOGO (stand-in)', 56, 54);
  FuKit.ok = true; FuKit.logo = function () { return { cv: c, x: 16, y: 10, w: 208, h: 108 }; }; FuKit.pic = function () { return null; };
  refresh();
})();
"""
PIXELS = """
(a) => {
  var S = MFScene, k15 = function (c) { return c.every(function (v) { return v >= 0 && v <= 31 && (v | 0) === v; }); };
  var c8 = function (v) { return v << 3 | v >> 2; }, key = function (c) { return c8(c[0]) + ',' + c8(c[1]) + ',' + c8(c[2]); };
  var pals = [], bg = {}, all = {};
  Object.keys(S.BG).forEach(function (n) { pals.push(['BG ' + n, S.BG[n]]); S.BG[n].forEach(function (c) { bg[key(c)] = all[key(c)] = 1; }); });
  Object.keys(S.SP).forEach(function (n) { pals.push(['SP ' + n, S.SP[n]]); S.SP[n].forEach(function (c) { all[key(c)] = 1; }); });
  var palBad = pals.filter(function (p) { return p[1].length > 15 || !p[1].every(k15); }).map(function (p) { return p[0]; });
  var W = a.W, H = a.H, cv = document.createElement('canvas'); cv.width = W; cv.height = H; var cx = cv.getContext('2d');
  var off = {}, shipSeen = 0;
  a.ts.forEach(function (t) {
    S.draw(cx, W, H, t, a.box);
    var d = cx.getImageData(0, 0, W, H).data;
    for (var i = 0; i < d.length; i += 4) { var k = d[i] + ',' + d[i + 1] + ',' + d[i + 2]; if (!all[k] || d[i + 3] !== 255) off[k + '/' + d[i + 3]] = (off[k + '/' + d[i + 3]] || 0) + 1; }
  });
  var sd = S._still().getContext('2d').getImageData(0, 0, W, H).data, soff = {};
  for (var i = 0; i < sd.length; i += 4) { var k = sd[i] + ',' + sd[i + 1] + ',' + sd[i + 2]; if (!bg[k]) soff[k] = (soff[k] || 0) + 1; }
  return { palBad: palBad, off: off, stillOff: soff, plan: S._plan(), nColours: Object.keys(all).length };
}
"""
GBA = """
() => {
  var c = document.getElementById('c'), r = c.getBoundingClientRect(), dpr = window.devicePixelRatio || 1;
  var d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data, off = {}, n = 0;
  var ok = function (v) { var f = v >> 3; return v === (f << 3 | f >> 2); };
  for (var i = 0; i < d.length; i += 4) if (!ok(d[i]) || !ok(d[i + 1]) || !ok(d[i + 2]) || d[i + 3] !== 255) { n++; var k = d[i] + ',' + d[i + 1] + ',' + d[i + 2] + '/' + d[i + 3]; off[k] = (off[k] || 0) + 1; }
  return { W: c.width, H: c.height, sx: r.width * dpr / c.width, sy: r.height * dpr / c.height, left: r.left, top: r.top, right: r.right, bottom: r.bottom,
           vw: innerWidth, vh: innerHeight, n: n, off: Object.keys(off).slice(0, 6) };
}
"""
def gba(pg, sz, where):
    g = pg.evaluate(GBA)
    whole = abs(g['sx'] - round(g['sx'])) < 1e-3 and abs(g['sy'] - round(g['sy'])) < 1e-3 and round(g['sx']) == round(g['sy']) >= 1
    check(g['W'] >= 240 and g['H'] >= 160 and whole, f'{sz} {where}: {g["W"]} x {g["H"]} game pixels, each {g["sx"]:g} x {g["sy"]:g} device pixels')
    check(g['left'] <= 0 and g['top'] <= 0 and g['right'] >= g['vw'] and g['bottom'] >= g['vh'] and g['right'] - g['left'] - g['vw'] < g['sx'] and g['bottom'] - g['top'] - g['vh'] < g['sy'],
          f'{sz} {where}: the canvas covers the screen, overhang under a game pixel ({g["left"]:g}, {g["top"]:g}, {g["right"]:g}, {g["bottom"]:g})')
    check(g['n'] == 0, f'{sz} {where}: every pixel of the menu a 15-bit colour, opaque ({g["n"]} not: {g["off"]})')
    return g
def inside(r, W, H): return r[0] >= 0 and r[1] >= 0 and r[0] + r[2] <= W and r[1] + r[3] <= H
def apart(a, b): return a[0] + a[2] <= b[0] or b[0] + b[2] <= a[0] or a[1] + a[3] <= b[1] or b[1] + b[3] <= a[1]

SIZES = ((720, 480, '3x2', 1), (640, 480, '4x3', 1), (854, 480, '16x9', 1), (480, 854, 'portrait', 1), (1280, 400, 'very_wide', 1),
         (600, 600, 'square', 1), (1240, 1080, 'duo_lower', 1), (1920, 1080, 'duo_upper', 1), (960, 540, '1080p_dpr2', 2), (411, 731, 'phone_dpr2.625', 2.625))
LABELS = ('Continue', 'Start game', 'Save states', 'Change ROM', 'Settings', 'Exit')
with sync_playwright() as p:
    b = p.chromium.launch(args=['--allow-file-access-from-files', '--disable-web-security'])
    for vw, vh, sz, dpr in SIZES:
        pg = b.new_page(viewport={'width': vw, 'height': vh}, device_scale_factor=dpr)
        if REAL: pg.route('http://rom.local/**', route)
        errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.add_init_script('window.__info = %s;' % json.dumps(info('launcher')) + INIT)
        pg.goto('file://' + ROOT + '/app/assets/menu/index.html'); pg.wait_for_timeout(700)
        if not REAL and not NOLOGO: pg.evaluate(STANDIN_LOGO)
        pg.wait_for_timeout(200)
        W, H = pg.evaluate('__menu.size()')
        lay = pg.evaluate('__menu.layout()'); box = lay['box']
        print(f'{sz}: {W}x{H} {lay["head"]}{" DUAL" if lay["dual"] else ""} {lay["cols"]} column(s) at {lay["pitch"]} box {box}{" behind" if lay["boxBehind"] else ""}')
        check(lay['head'] == 'name' if NOLOGO else lay['head'] in ('logo', 'half'), f'{sz}: the logo, whole or at half size ({lay["head"]}, {W}x{H})')
        r = pg.evaluate(PIXELS, {'W': W, 'H': H, 'box': box, 'ts': [0, 2, 14, 66, 140, 302, 470, 610, 840, 1234, 1801, 2400]})
        check(not r['palBad'], f'{sz}: every palette 15 colours or fewer, each 15-bit {r["palBad"]}')
        check(not r['stillOff'], f'{sz}: the still layer only in the background palettes\' colours {list(r["stillOff"].items())[:6]}')
        check(not r['off'], f'{sz}: 12 whole frames only in the palettes\' colours, opaque {list(r["off"].items())[:6]}')
        pl = r['plan']; s = pl['station']; sun = pl['sun']
        bx = (box['x'], box['y'], box['w'], box['h'])
        check(s['x0'] >= bx[0] and s['x1'] < bx[0] + bx[2] and s['top'] >= bx[1] and s['base'] < bx[1] + bx[3], f'{sz}: the station inside the box {s} {box}')
        check(sun['x'] - sun['r'] >= bx[0] and sun['x'] + sun['r'] < bx[0] + bx[2] and sun['y'] - sun['r'] >= bx[1] and sun['y'] < bx[1] + bx[3], f'{sz}: the sun inside the box {sun}')
        check(pl['windows'] >= 3 and pl['stars'] >= 10, f'{sz}: lit windows {pl["windows"]}, bright stars {pl["stars"]}, station {pl["u"]} px')
        hits = [h for h in pg.evaluate('__menu.hits()') if h['w'] < W]
        card = (lay['x0'], lay['y0'], lay['blockW'], lay['blockH'])
        title = (lay['hx'], lay['hy'], lay['hw'], lay['hh'] + (7 if lay['dual'] else 0))
        check(inside(bx, W, H) and inside(card, W, H) and inside(title, W, H), f'{sz}: box {bx}, column {card}, title {title} on the {W}x{H} screen')
        check(title[1] + title[3] <= card[1] and card[1] + card[3] <= lay['lineY'] and lay['lineY'] + 5 <= lay['footY'], f'{sz}: title, column, line and foot in order')
        check(lay['boxBehind'] or (apart(bx, card) and apart(title, bx) and bx[1] + bx[3] <= lay['footY']), f'{sz}: the box clear of the title, the column and the foot')
        check(all(h['x'] >= card[0] and h['x'] + h['w'] <= card[0] + card[2] and h['y'] >= card[1] - 3 and h['y'] + h['h'] <= card[1] + card[3] + 3 for h in hits) and len(hits) == 6,
              f'{sz}: the six rows in the column {[(h["x"], h["y"]) for h in hits]}')
        texts = pg.evaluate("() => { window.__textLog = []; refresh(); var o = window.__textLog; window.__textLog = null; return o; }")
        rows = [t for t in texts if t[0] in LABELS]
        check(len(rows) == 6 and all(t[1] >= card[0] and t[1] + t[3] <= card[0] + card[2] for t in rows), f'{sz}: the six labels in the column {[(t[0], t[1], round(t[3])) for t in rows]}')
        # the pixels by the right edge (sky, the planet's glow and face; nothing of the menu on either page): its sum
        CORNER = "(y) => { var c = document.getElementById('c'), d = c.getContext('2d').getImageData(c.width - 3, y, 1, c.height - y).data, s = [0, 0, 0]; for (var i = 0; i < d.length; i += 4) { s[0] += d[i]; s[1] += d[i + 1]; s[2] += d[i + 2]; } return s; }"
        sky_y = 16
        px0 = pg.evaluate(CORNER, sky_y)
        g = gba(pg, sz, 'launcher')
        k = g['sx'] / pg.evaluate('window.devicePixelRatio || 1')
        clip = {'x': g['left'] + bx[0] * k, 'y': g['top'] + bx[1] * k, 'width': bx[2] * k, 'height': bx[3] * k}
        pg.screenshot(path=f'{OUT}/{sz}_launcher.png')
        a1 = pg.screenshot(clip=clip); pg.wait_for_timeout(1500); a2 = pg.screenshot(clip=clip)
        check(a1 != a2, f'{sz}: the scene moves')
        pg.evaluate('musicStop()'); t0 = pg.evaluate('__menu.now()'); pg.wait_for_timeout(400); t1 = pg.evaluate('__menu.now()')
        check(t0 == t1 and pg.evaluate('__menu.asleep()'), f'{sz}: asleep after musicStop (tick {t0} -> {t1})')
        pg.evaluate('musicStart()'); pg.wait_for_timeout(400); t2 = pg.evaluate('__menu.now()')
        check(t2 > t1 + 4, f'{sz}: awake after musicStart (tick {t1} -> {t2})')
        pg.evaluate('musicStop()'); pg.evaluate('(s) => { window.__info = s; show("pause"); }', info('pause')); pg.wait_for_timeout(300)
        check(pg.evaluate('__menu.now()') > t2 and not pg.evaluate('__menu.asleep()'), f'{sz}: show() wakes it')
        pg.screenshot(path=f'{OUT}/{sz}_pause.png')
        pg.evaluate("pad('down'); pad('down'); pad('ok')"); pg.wait_for_timeout(200)
        pg.screenshot(path=f'{OUT}/{sz}_settings.png')
        check(pg.evaluate('__menu.page()') == 'settings', f'{sz}: Settings from the pause menu ({pg.evaluate("__menu.page()")})')
        px = pg.evaluate(CORNER, sky_y)
        check(sum(px) < sum(px0) * 0.8 or sum(px0) < 30, f'{sz}: the scene dimmed under Settings (sky {px0} -> {px})')
        gba(pg, sz, 'Settings')
        check(not errs, f'{sz}: no page errors {errs[:3]}')
        pg.close()
    # the scene alone, larger, for a close look (nothing from the game in it)
    pg = b.new_page(viewport={'width': 1400, 'height': 900})
    pg.add_init_script(INIT.replace('window.__info', "'{}'"))
    pg.goto('file://' + ROOT + '/app/assets/menu/index.html'); pg.wait_for_timeout(300)
    for nm, W, H, bx2 in (('scene_3x2', 240, 160, {'x': 4, 'y': 28, 'w': 232, 'h': 81}), ('scene_side', 320, 180, {'x': 222, 'y': 14, 'w': 92, 'h': 162}),
                          ('scene_tall', 240, 427, {'x': 4, 'y': 126, 'w': 232, 'h': 250}), ('scene_4x3', 320, 240, {'x': 4, 'y': 126, 'w': 312, 'h': 63})):
        s = 4 if H <= 180 else 3 if H <= 240 else 2
        for t in (0, 300, 900):
            pg.evaluate("""(a) => { var c = document.createElement('canvas'); c.width = a.W; c.height = a.H; c.id = 'z';
                MFScene.draw(c.getContext('2d'), a.W, a.H, a.t, a.box); document.body.innerHTML = ''; c.style.cssText = 'position:fixed;left:0;top:0;image-rendering:pixelated;width:' + a.W * a.s + 'px;height:' + a.H * a.s + 'px';
                document.body.appendChild(c); }""", {'W': W, 'H': H, 'box': bx2, 't': t, 's': s})
            pg.screenshot(path=f'{OUT}/{nm}_t{t}.png', clip={'x': 0, 'y': 0, 'width': W * s, 'height': H * s})
    pg.close()
    b.close()
print('ALL PASS (%d checks)' % npass if not fails else '%d of %d FAILED: %s' % (len(fails), len(fails) + npass, '; '.join(fails[:8])))
print('pictures in', OUT, '(stand-in: nothing from the game)' if not REAL else '(the ROM\'s font and logo: game art, keep them on the PC)')
sys.exit(1 if fails else 0)
