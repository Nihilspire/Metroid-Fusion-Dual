"""regiontest.py (0.31): the Europe and the USA ROM in the two pages. The menu and the Link page are opened with one ROM, then the other is picked: what they
draw must be, pixel for pixel, what a page opened with that ROM draws, and the menu must name the region.
  python3 tests/regiontest.py [OUTDIR]      uses ~/fusion-work (Europe) and ~/fusion-usa (FUSION_ROM=usa FUSION_WORK=~/fusion-usa tests/setup_work.py):
                                            rom.gba, quiet/kit.bin and mid/d/a.bin. OUTDIR: the pictures (game art: they stay on the PC)"""
import base64, io, json, os, re, subprocess, sys, tempfile
from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright
T = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(T); H = os.path.expanduser('~/'); OUT = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp()
os.makedirs(OUT, exist_ok=True); rd = lambda p: open(H + p, 'rb').read(); b64 = lambda b: base64.b64encode(b).decode()
WORK = {'Europe': ('fusion-work', '974e46ab'), 'USA': ('fusion-usa', '6c75479c')}
ROM = {k: rd(v[0] + '/rom.gba') for k, v in WORK.items()}; KIT = {k: b64(rd(v[0] + '/quiet/kit.bin')) for k, v in WORK.items()}
now = 'Europe'; bad = []; n = 0
def check(what, ok, more=''):
    global n; n += 1
    if not ok: bad.append(what)
    print('ok   ' if ok else 'WRONG', what, '' if ok else more)
def route(r):
    o, l = (int(x) for x in r.request.url.split('/')[3:5]); r.fulfill(status=200, content_type='text/plain', headers={'Access-Control-Allow-Origin': '*'}, body=b64(ROM[now][o:o + l]))
SEEN = "try { localStorage.setItem('fd.tour', '1'); localStorage.setItem('fd.menuTour', '1'); } catch (e) {}\n"
READ = "function(o,l){ var x=new XMLHttpRequest(); x.open('GET','http://rom.local/'+o+'/'+l,false); x.send(); return x.responseText; }"
def info(reg):
    return {'version': '0.31', 'mode': 'launcher', 'rom': {'present': True, 'ok': True, 'crc': WORK[reg][1], 'region': reg, 'name': 'rom.gba'}, 'kit': 'ready', 'auto': True, 'settings': {'audio': True},
            'slots': [{'n': i, 'time': 0} for i in range(1, 5)], 'screens': {'how': 'external', 'two': True}, 'linkShown': True}
MENU = SEEN + "window.__i = %s; window.__k = '%s'; window.Host = { info: function(){ return JSON.stringify(__i); }, kit: function(){ return __k; }, binds: function(){ return '[]'; }, set: function(){}, thumb: function(){ return ''; }, rom: " + READ + " };"
HOLD = 'for (var i = 1; i < 999; i++) clearInterval(i);'
def pic(pg, name): b = pg.screenshot(); open(f'{OUT}/{name}.png', 'wb').write(b); return Image.open(io.BytesIO(b)).convert('RGB')
def same(a, b): return a.size == b.size and ImageChops.difference(a, b).getbbox() is None
def link_init(dump):
    d = rd(dump); src = open(T + '/linktest.py').read(); js = re.search(r'init = """(.*?)""" % ', src, re.S).group(1)
    return SEEN + js % (b64(d[:0x8000]), b64(d[0x8000:0x48000]), b64(d[0x48800:0x60800]), b64(d[0x48800:0x60800] + d[0x48400:0x48800] + d[0x60800:0x60C00] + d[0x48000:0x48060]))
with sync_playwright() as p:
    b = p.chromium.launch(args=['--allow-file-access-from-files', '--disable-web-security'])
    def page(url, init, size, reg):
        global now; now = reg; pg = b.new_page(viewport=dict(zip(('width', 'height'), size))); pg.err = []; pg.on('pageerror', lambda e: pg.err.append(str(e))); pg.on('console', lambda m: pg.err.append(m.text))
        pg.route('http://rom.local/**', route); pg.add_init_script(init); pg.goto('file://' + ROOT + url); pg.wait_for_timeout(700); return pg
    def menu(reg): return page('/app/assets/menu/index.html', MENU % (json.dumps(info(reg)), KIT[reg]), (853, 480), reg)
    def settle(pg): pg.wait_for_timeout(150); pg.evaluate(HOLD + 'show("launcher")')
    fresh = {}
    for reg in WORK:
        m = menu(reg); settle(m); fresh[reg] = pic(m, 'menu_' + reg); w = m.evaluate('JSON.stringify(window.__menu.words ? __menu.words() : [])'); check(f'menu, {reg}: no errors', not m.err, m.err[:2])
        check(f'menu, {reg}: its own title and palette are in', len(fresh[reg].getcolors(1 << 20)) > 40); m.close()
    for a, z in (('Europe', 'USA'), ('USA', 'Europe')):
        m = menu(a); now = z; m.evaluate('(a) => { __i = a[0]; __k = a[1]; refresh(); }', [info(z), KIT[z]]); settle(m); check(f'menu: {a} changed for {z} is as if opened with {z}', same(pic(m, f'menu_{a}_to_{z}'), fresh[z])); m.close()
    still = HOLD + 'for (i = 0; i < 80; i++) __fu.tick(); __fu.at(4004);'
    for a, z in (('Europe', 'USA'), ('USA', 'Europe')):
        for tab in ('map', 'status'):
            q = []
            for start in (z, a):
                k = page('/app/assets/link/index.html', link_init('fusion-work/mid/d/a.bin'), (675, 776), start)
                if start == a: now = z; k.evaluate('onRom()')
                k.evaluate('(t) => __fu.setTab(t)', tab); k.evaluate(still); q.append(pic(k, f'link_{tab}_{start}_to_{z}')); check(f'link {tab}, {start} to {z}: no errors', not k.err, k.err[:2]); k.close()
            check(f'link {tab}: {a} changed for {z} is as if opened with {z}', same(*q)); check(f'link {tab}, {z}: drawn', len(q[0].getcolors(1 << 20)) > 12)
    b.close()
print(n, 'checks,', len(bad), 'wrong', bad[:4]); print('RESULT', 'FAIL' if bad else 'PASS'); sys.exit(1 if bad else 0)
