"""heretest.py (0.33): where Samus is on the Link's map. Her square has to do what it does on the game's own minimap: all of it white for 8 frames, the map as
it is for 8 (two polls of the page each), at both zooms and two screens, and stand where the game's own cell is.     python3 tests/heretest.py [outdir]     uses ~/fusion-work"""
import base64, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
from playwright.sync_api import sync_playwright
src = open(HERE + '/nexttest.py', encoding='utf-8').read(); MOCK = src.split('MOCK = """', 1)[1].split('"""', 1)[0]      # the same page, fed the same way
W = os.path.expanduser('~/fusion-work'); out = sys.argv[1] if len(sys.argv) > 1 else None; b64 = lambda x: base64.b64encode(x).decode(); fails = []; n = 0
def ck(ok, what):
    global n
    n += 1
    if not ok: fails.append(what); print('FAIL  ' + what)
rom = open(W + '/rom.gba', 'rb').read(); d = open(W + '/mid/d/a.bin', 'rb').read()
def route(r):
    u = r.request.url.split('/'); off, ln = int(u[3]), int(u[4]); r.fulfill(status=200, content_type='text/plain', headers={'Access-Control-Allow-Origin': '*'}, body=b64(rom[off:off + ln]))
JS = """(z) => { __fu.setTab('map'); __fu.opts().zoom = z; for (var i = 0; i < 60; i++) __fu.at(i);          // the view has come to rest on her
    var c = document.getElementById('c'), x = c.getContext('2d'), get = function (n) { __fu.at(n); return x.getImageData(0, 0, c.width, c.height).data; }, m = __fu.parts().map;
    var a = get(1000), b = get(1002), q = c.width / __fu.size()[0], X0 = 1e9, Y0 = 1e9, X1 = -1, Y1 = -1, left = 0, px = [], i, k;
    for (i = 0; i < a.length; i += 4) if (a[i] !== b[i] || a[i + 1] !== b[i + 1] || a[i + 2] !== b[i + 2]) { k = i / 4; px.push(k); X0 = Math.min(X0, k % c.width); X1 = Math.max(X1, k % c.width); Y0 = Math.min(Y0, k / c.width | 0); Y1 = Math.max(Y1, k / c.width | 0); }
    var white = function (p) { for (var y = Y0; y <= Y1; y++) for (var x = X0; x <= X1; x++) { var o = (y * c.width + x) * 4; if (p[o] < 240 || p[o + 1] < 240 || p[o + 2] < 240) return 0; } return 1; };
    var run = []; for (i = 0; i < 16; i++) run.push(white(get(1000 + i)));
    return { run: run.join(''), w: (X1 - X0 + 1) / q, h: (Y1 - Y0 + 1) / q, inside: !!m && X0 / q >= m.x - 1 && Y0 / q >= m.y - 1 && (X1 + 1) / q <= m.x + m.w + 1 && (Y1 + 1) / q <= m.y + m.h + 1, cell: __fu.seen().cell, box: m }; }"""
with sync_playwright() as p:
    br = p.chromium.launch(args=['--allow-file-access-from-files', '--disable-web-security'])
    for w, h in ((640, 480), (1350, 1800)):
        pg = br.new_page(viewport={'width': w, 'height': h}); errs = []; pg.on('pageerror', lambda e: errs.append(str(e))); pg.route('http://rom.local/**', route)
        pg.add_init_script(MOCK % (b64(d[:0x8000]), b64(d[0x8000:0x48000]))); pg.goto('file://' + ROOT + '/app/assets/link/index.html'); pg.wait_for_timeout(1200)
        for z in (1, 2):
            r = pg.evaluate(JS, z); tag = '%dx%d zoom %d: ' % (w, h, z); cell = 16 if z == 2 else 8
            ck(r['run'] == '0011' * 4, tag + 'white two polls, not white two: ' + r['run'])
            ck(cell - 1.01 <= r['w'] <= cell + .01 and cell - 1.01 <= r['h'] <= cell + .01, tag + 'the whole square changes: %.1f x %.1f of %d' % (r['w'], r['h'], cell))      # a column of the map may be white already
            ck(r['inside'], tag + 'on the map ' + str(r['box'])); ck(r['cell'] == [d[0x31], d[0x32]], tag + 'the game\'s own cell %s' % r['cell'])
            if out:
                os.makedirs(out, exist_ok=True)
                for k in (1000, 1002): pg.evaluate('(n) => __fu.at(n)', k); pg.screenshot(path='%s/here_%d_%d_%s.png' % (out, w, z, 'on' if k & 2 else 'off'))
        ck(not errs, 'no page errors ' + str(errs[:2])); pg.close()
    br.close()
ms = int(re.search(r'setInterval\(tick, (\d+)\)', open(ROOT + '/app/assets/link/link.js', encoding='utf-8').read()).group(1)); ck(abs(2 * ms - 8000 / 59.73) < 8, 'two polls last as long as the game\'s 8 frames: %d ms' % (2 * ms))
print('HERE %s: %d checks, %d failed' % ('FAIL' if fails else 'PASS', n, len(fails))); sys.exit(1 if fails else 0)