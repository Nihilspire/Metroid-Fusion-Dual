"""esctest.py (0.32): the Link page's ESC clock in all three escapes (the boiler, the restricted laboratory, the station), at two sizes. The bytes are the
game's own from tests/playthrough's run and what stands beside them is what its picture showed then. The page has to write those minutes and seconds, once and
whole, and SKILLS again when the escape is over.     python3 tests/esctest.py [outdir]     uses ~/fusion-work"""
import base64, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
from playwright.sync_api import sync_playwright
src = open(HERE + '/nexttest.py', encoding='utf-8').read(); MOCK = src.split('MOCK = """', 1)[1].split('"""', 1)[0]      # the same page, fed the same way
W = os.path.expanduser('~/fusion-work'); out = sys.argv[1] if len(sys.argv) > 1 else None; b64 = lambda x: base64.b64encode(x).decode(); fails = []; n = 0
# event, area, room, then gEscapeStatus, gEscapeTimerCounter, gEscapeTimerDigits; what the game shows
T = [(59, 5, 2, (1, 132, 3, 9, 7, 5, 5, 0), '05:57'), (59, 5, 25, (1, 78, 8, 7, 4, 5, 5, 0), '05:54'), (59, 3, 15, (1, 254, 6, 0, 6, 5, 4, 0), '04:56'), (93, 0, 79, (1, 255, 0, 0, 0, 0, 1, 0), '01:00'),
     (93, 0, 79, (1, 51, 2, 2, 5, 5, 0, 0), '00:55'), (103, 0, 82, (1, 255, 0, 0, 0, 0, 3, 0), '03:00'), (103, 0, 85, (1, 185, 3, 1, 3, 5, 2, 0), '02:53'), (108, 0, 63, (1, 213, 7, 6, 0, 2, 1, 0), '01:20')]
def ck(ok, what):
    global n
    n += 1
    if not ok: fails.append(what); print('FAIL  ' + what)
rom = open(W + '/rom.gba', 'rb').read(); d = open(W + '/mid/d/a.bin', 'rb').read()
def route(r):
    u = r.request.url.split('/'); off, ln = int(u[3]), int(u[4]); r.fulfill(status=200, content_type='text/plain', headers={'Access-Control-Allow-Origin': '*'}, body=b64(rom[off:off + ln]))
with sync_playwright() as p:
    br = p.chromium.launch(args=['--allow-file-access-from-files', '--disable-web-security'])
    for w, h in ((640, 480), (1350, 1800)):
        pg = br.new_page(viewport={'width': w, 'height': h}); errs = []; pg.on('pageerror', lambda e: errs.append(str(e))); pg.route('http://rom.local/**', route)
        pg.add_init_script(MOCK % (b64(d[:0x8000]), b64(d[0x8000:0x48000]))); pg.goto('file://' + ROOT + '/app/assets/link/index.html'); pg.wait_for_timeout(1200)
        pg.evaluate("""() => { var t = FG.text; window.__said = []; FG.text = function (c, s) { __said.push(String(s)); return t.apply(FG, arguments); };
            window.__esc = function (e, a, r, b) { __iw[0xB87] = e; __iw[0x2C] = a; __iw[0x2D] = r; for (var i = 0; i < 8; i++) __iw[0x8D7 + i] = b[i]; __fu.tick(); __said = []; __fu.tick(); return __said; }; }""")
        pg.evaluate("() => __fu.setTab('status')")
        for e, a, r, b, want in T + [(94, 0, 78, (0, 26, 0, 6, 1, 5, 0, 0), None)]:
            s = pg.evaluate('(a) => __esc.apply(null, a)', [e, a, r, list(b)]); tag = '%dx%d %d:%d %s' % (w, h, a, r, want)
            if want: ck(s.count('ESC') == 1 and s.count(want) == 1 and 'SKILLS' not in s, tag + ': the page says %s' % [x for x in s if ':' in x or x in ('ESC', 'SKILLS')])
            else: ck('ESC' not in s and 'SKILLS' in s, tag + ': over')
            if out and want in ('05:54', '02:53'): os.makedirs(out, exist_ok=True); pg.screenshot(path='%s/esc_%d_%s.png' % (out, w, want.replace(':', '')))
        ck(not errs, 'no page errors ' + str(errs[:2])); pg.close()
    br.close()
print('ESC %s: %d checks, %d failed' % ('FAIL' if fails else 'PASS', n, len(fails))); sys.exit(1 if fails else 0)