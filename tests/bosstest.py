"""bosstest.py [OUTDIR] - the Link map's boss markers (0.12), from three points in the game: a new game in play (no boss beaten), mid-game and
the full save's end. In headless Chromium with linktest's mock Native. Checks, by sector: which bosses the markers say are there and beaten,
against what Samus has in each dump (an ability a boss leaves behind means that boss is beaten); a new game shows every boss unbeaten; the
mid-game's Arachnus (Morph Ball) beaten. OUTDIR: each sector's map (game art: stays on the desktop)."""
import base64, json, os, sys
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
H = fu.HOME
DUMPS = {'new': H + '/panel.bin', 'mid': H + '/mid/d/a.bin'}
full = sorted([p for p in __import__('glob').glob(H + '/full/d/*.bin') if os.path.getsize(p) == 0x60C00])
if full: DUMPS['full'] = full[0]
rom = open(H + '/rom.gba', 'rb').read()
b64 = lambda x: base64.b64encode(x).decode()
NAMES = {0x0E: 'BEAM CORE-X', 0x3F: 'ARACHNUS', 0x44: 'ZAZABI', 0x46: 'VARIA CORE-X', 0x47: 'YAKUZA', 0x48: 'NIGHTMARE', 0x49: 'RIDLEY', 0x51: 'YAKUZA',
         0x54: 'NETTORI', 0x55: 'BOX 2', 0x62: 'BOX', 0xA6: 'SERRIS', 0xAF: 'MEGA CORE-X', 0xC0: 'SA-X', 0xC3: 'OMEGA', 0xCE: 'NIGHTMARE'}
def route(r):
    u = r.request.url.split('/'); off, ln = int(u[3]), int(u[4])
    r.fulfill(status=200, content_type='text/plain', headers={'Access-Control-Allow-Origin': '*'}, body=b64(rom[off:off + ln]))
with sync_playwright() as p:
    br = p.chromium.launch(args=['--allow-file-access-from-files', '--disable-web-security'])
    for name, path in DUMPS.items():
        d = open(path, 'rb').read(); dm = fu.Dump(path)
        suit, beams, ev = dm.u8(0x3001310 + 12), dm.u8(0x3001310 + 10), dm.u8(0x3000B87)
        mock = """
function __u(s){ var b=atob(s), a=new Uint8Array(b.length); for(var i=0;i<b.length;i++) a[i]=b.charCodeAt(i); return a; }
window.__iw=__u('%s'); window.__ew=__u('%s');
function __rd(a){ var r=a>>>24; if (r===3) return __iw[a & 0x7FFF]; if (r===2) return __ew[a & 0x3FFFF]; return 0; }
window.Native = { dual: function(){return true;}, version: function(){return '0.12';}, running: function(){return true;},
  mem: function(spec){ var o=[]; spec.split(',').forEach(function(p){ var a=parseInt(p.split(':')[0],16), n=+(p.split(':')[1]||1);
     for(var i=0;i<n;i++){ var v=__rd(a+i); o.push((v<16?'0':'')+v.toString(16)); } }); return o.join(''); },
  rom: function(off,len){ var x=new XMLHttpRequest(); x.open('GET','http://rom.local/'+off+'/'+len,false); x.send(); return x.responseText; },
  slots: function(){ return '[]'; }, thumb: function(){ return ''; }, devUsed: function(){ return false; }, overlay: function(){return false;},
  settings3d: function(){ return '{}'; } };""" % (b64(d[:0x8000]), b64(d[0x8000:0x48000]))
        pg = br.new_page(viewport={'width': 640, 'height': 480}); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e))); pg.route('http://rom.local/**', route); pg.add_init_script(TOURS_SEEN + mock)
        pg.goto('file://' + ROOT + '/app/assets/link/index.html'); pg.wait_for_timeout(1500)
        pg.evaluate("__fu.setTab('map'); __fu.tick()")
        print('%s: event %d suit %#x beams %#x' % (name, ev, suit, beams))
        allb = []
        for a in range(7):
            bs = pg.evaluate('(a) => __fu.bosses(a)', a); allb += [(a, b) for b in bs]
            print('  sector %d: %s' % (a, ', '.join('%s %d,%d %s' % (NAMES.get(b['id'], hex(b['id'])), b['x'], b['y'], 'beaten' if b['beaten'] else 'there') for b in bs)))
            if OUT: pg.evaluate('(a) => __fu.view(a)', a); pg.wait_for_timeout(50); pg.screenshot(path='%s/%s sector %d.png' % (OUT, name, a))
        if name == 'new': ck(allb and not any(b['beaten'] for a, b in allb), 'new game: %d bosses, none beaten' % len(allb))
        if name == 'mid': ck(any(b['id'] == 0x3F and b['beaten'] for a, b in allb), 'mid: Arachnus (Morph Ball) beaten')
        for a, b in allb:
            if b['id'] in (0x3F, 0x44, 0x47, 0x49, 0x48, 0xCE, 0xA6, 0x46, 0xAF):
                bit = {0x3F: 64, 0x44: 1, 0x47: 4, 0x49: 8, 0x48: 32, 0xCE: 32, 0xA6: 2, 0x46: 16, 0xAF: 16}[b['id']]
                if b['beaten'] != bool(suit & bit): ck(False, '%s sector %d %s beaten %s but suit %#x' % (name, a, NAMES[b['id']], b['beaten'], suit))
        ck(not errs, '%s page errors %s' % (name, errs))
        pg.close()
    br.close()
print('RESULT', 'PASS' if not fails else 'FAIL %d: ' % len(fails) + '; '.join(fails))
