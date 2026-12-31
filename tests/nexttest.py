"""nexttest.py (0.31): the Link page's NEXT against a game played from start to end. tests/steps.json has, for each step of the story (the event counter), the
area, the room and the map cell in it where the counter went up, from tests/playthrough's run. The page is put at every step, in the room where the step before it
happened, and has to name the next step and mark the room where it really comes; a step any navigation room will do for has to mark one in this sector.
python3 tests/nexttest.py     uses ~/fusion-work (Europe) and, if it's there, ~/fusion-usa."""
import base64, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
from playwright.sync_api import sync_playwright
STEPS = {s[0]: s[1:] for s in json.load(open(HERE + '/steps.json'))}; ANY = (11, 64, 75, 79, 97, 99)
NAV = {(0, 16), (0, 9), (0, 32), (0, 56), (0, 66)} | {(a, 2) for a in range(1, 7)}
b64 = lambda x: base64.b64encode(x).decode(); fails = []; n = 0
def ck(ok, what):
    global n
    n += 1
    if not ok: fails.append(what); print('FAIL  ' + what)
MOCK = """
try { localStorage.setItem('fd.tour', '1'); } catch (e) {}
function __u(s){ var b=atob(s), a=new Uint8Array(b.length); for(var i=0;i<b.length;i++) a[i]=b.charCodeAt(i); return a; }
window.__iw = __u('%s'); window.__ew = __u('%s');
function __rd(a){ var r=a>>>24; if (r===3) return __iw[a & 0x7FFF]; if (r===2) return __ew[a & 0x3FFFF]; return 0; }
window.Native = { dual: function(){return true;}, version: function(){return '0.31';}, running: function(){return true;},
  mem: function(spec){ var o=[]; spec.split(',').forEach(function(p){ var a=parseInt(p.split(':')[0],16), n=+(p.split(':')[1]||1);
     for(var i=0;i<n;i++){ var v=__rd(a+i); o.push((v<16?'0':'')+v.toString(16)); } }); return o.join(''); },
  video: function(){ return ''; }, kit: function(){ return ''; },
  rom: function(off,len){ var x=new XMLHttpRequest(); x.open('GET','http://rom.local/'+off+'/'+len,false); x.send(); return x.responseText; },
  slots: function(){ return '[]'; }, thumb: function(){ return ''; }, devUsed: function(){ return false; }, overlay: function(){return false;}, menu: function(){},
  close: function(){}, settings3d: function(){ return '{}'; }, set3d: function(){}, ff: function(){ return false; }, paused: function(){ return false; } };
window.__put = function (e, a, r, cx, cy) { var m = FG.room(a, r); __iw[0xB87] = e; __iw[0x2C] = a; __iw[0x2D] = r; __iw[0x31] = m.mapX + cx; __iw[0x32] = m.mapY + cy;
  __fu.tick(); __fu.tick(); return { g: __fu.goal(), s: __fu.seen() }; };
window.__cell = function (a, r, cx, cy) { var m = FG.room(a, r); return [m.mapX + cx, m.mapY + cy]; };
"""
with sync_playwright() as p:
    br = p.chromium.launch(args=['--allow-file-access-from-files', '--disable-web-security'])
    for name in ('fusion-work', 'fusion-usa'):
        w = os.path.expanduser('~/' + name)
        if not os.path.exists(w + '/rom.gba'): print(name, 'not there: skipped'); continue
        rom = open(w + '/rom.gba', 'rb').read(); d = open(os.path.expanduser('~/fusion-work/mid/d/a.bin'), 'rb').read(); n0 = n
        def route(r):
            u = r.request.url.split('/'); off, ln = int(u[3]), int(u[4])
            r.fulfill(status=200, content_type='text/plain', headers={'Access-Control-Allow-Origin': '*'}, body=b64(rom[off:off + ln]))
        pg = br.new_page(viewport={'width': 640, 'height': 480}); errs = []; pg.on('pageerror', lambda e: errs.append(str(e))); pg.route('http://rom.local/**', route)
        pg.add_init_script(MOCK % (b64(d[:0x8000]), b64(d[0x8000:0x48000]))); pg.goto('file://' + ROOT + '/app/assets/link/index.html'); pg.wait_for_timeout(1200)
        here = STEPS[1]; named = set()
        for e in range(1, 109):
            here = STEPS.get(e, here); q = pg.evaluate('(a) => __put.apply(null, a)', [e] + here); g = q['g']; tag = '%s, step %d' % (name, e)
            ck(q['s']['event'] == e and q['s']['area'] == here[0], tag + ': the page is there')
            if not g: ck(False, tag + ': no NEXT'); continue
            s = g['step']; named.add(s); ck(s > e and g['name'], tag + ': a later step with a name'); T = g['targets']; ck(bool(T), tag + ': a place for ' + g['name'])
            if s in ANY:
                ck(all((t['area'], t['room']) in NAV and t['area'] == here[0] for t in T), tag + ': any navigation room, here %s' % T); continue
            if s not in STEPS: ck(False, tag + ': step %d (%s) was never played' % (s, g['name'])); continue
            a, r, cx, cy = STEPS[s]; hit = [t for t in T if (t['area'], t['room']) == (a, r)]
            ck(len(hit) == 1, tag + ': %s is at %d:%d, the page says %s' % (g['name'], a, r, [(t['area'], t['room']) for t in T]))
            if hit and s != 16: ck([hit[0]['x'], hit[0]['y']] == pg.evaluate('(a) => __cell.apply(null, a)', [a, r, cx, cy]), tag + ': the cell of ' + g['name'])
            if s == 16: ck(len(T) == 5, tag + ': five stabilizers')
        ck(not errs, name + ': no page errors ' + str(errs[:2])); print(name, n - n0, 'checks,', len(named), 'named steps'); pg.close()
    br.close()
print('NEXT %s: %d checks, %d failed' % ('FAIL' if fails else 'PASS', n, len(fails))); sys.exit(1 if fails else 0)
