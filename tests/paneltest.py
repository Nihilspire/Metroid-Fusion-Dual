"""paneltest.py [OUTDIR] - SCREEN LAYOUT and the panel (after Shantae Dual 0.42), as far as they can run off the device.
  1. On a desktop JVM: PanelGeom, the panel's width and arrow on common screens; LayoutPick (0.17), where the Link goes by SCREEN LAYOUT and the screens.
  2. The Link page at the panel's size (headless Chromium, linktest's mock Native from a new-game dump): whole screen pixels per page
     pixel, the canvas centred, MAP, STATUS and FF answering taps at the right place. Without panelOn the page sizes itself as before.
  (The menu's SCREEN LAYOUT row: tests/menustdtest.py.)
The slide, the arrow and touches passing to the game are Android views: only the device can check those.
OUTDIR: saves what the page looks like (game art: stays on the desktop, never in chat)."""
import base64, json, os, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import fu
from playwright.sync_api import sync_playwright
TOURS_SEEN = "try { localStorage.setItem('fd.tour', '1'); localStorage.setItem('fd.menuTour', '1'); } catch (e) {}\n"   # 0.12: both app tours marked seen (DUAL PLAYBOOK 14)
OUT = sys.argv[1] if len(sys.argv) > 1 else ''
if OUT: os.makedirs(OUT, exist_ok=True)
fails = []

# 1. sizes
src = """package com.jack.fusiondual;
public class G { public static void main(String[] a) { int[][] s = {{1920,1080},{1280,720},{2400,1080},{1920,1200},{1600,1200},{1080,1920},{1240,1080}};
 for (int[] x : s) System.out.println(x[0]+" "+x[1]+" "+PanelGeom.width(x[0],x[1])+" "+PanelGeom.arrowW(x[0],x[1])+" "+PanelGeom.arrowH(x[0],x[1])); } }"""
with tempfile.TemporaryDirectory() as d:
    os.makedirs(d + '/com/jack/fusiondual'); open(d + '/com/jack/fusiondual/G.java', 'w').write(src)
    subprocess.run(['javac', '-d', d, ROOT + '/app/src/com/jack/fusiondual/PanelGeom.java', d + '/com/jack/fusiondual/G.java'], check=True)
    o = subprocess.run(['java', '-cp', d, 'com.jack.fusiondual.G'], capture_output=True, text=True).stdout
for l in o.strip().split('\n'):
    W, H, p, aw, ah = map(int, l.split()); print('screen %dx%d: panel %d wide (%.0f%%), arrow %dx%d' % (W, H, p, 100.0 * p / W, aw, ah))
    if p >= W or p < W / 2 or aw >= W - p: fails.append('size %s' % l)
    if W > H and W * 9 == H * 16 and p * 3 != H * 4: fails.append('16:9 not 4:3 %s' % l)

with tempfile.TemporaryDirectory() as d:
    subprocess.run(['javac', '-d', d, ROOT + '/app/src/com/jack/fusiondual/LayoutPick.java', HERE + '/panel/LayoutPickTest.java'], check=True)
    r = subprocess.run(['java', '-cp', d, 'com.jack.fusiondual.LayoutPickTest'], capture_output=True, text=True); print(r.stdout.strip())
    if r.returncode: fails.append('LayoutPick')

# 2. the page, fed from a new game in play
DUMP = fu.HOME + '/panel.bin'
if not os.path.exists(DUMP):
    fu.wd('new'); fu.run('new', ['load ng.st', 'run 120', 'dump ' + DUMP], quiet=True); os.sync()
rom = open(fu.HOME + '/rom.gba', 'rb').read(); d = open(DUMP, 'rb').read()
b64 = lambda x: base64.b64encode(x).decode()
iw, ew = d[:0x8000], d[0x8000:0x48000]
io, pal, vram, oam = d[0x48000:0x48400], d[0x48400:0x48800], d[0x48800:0x60800], d[0x60800:0x60C00]
MOCK = """
function __u(s){ var b=atob(s), a=new Uint8Array(b.length); for(var i=0;i<b.length;i++) a[i]=b.charCodeAt(i); return a; }
window.__iw=__u('%s'); window.__ew=__u('%s'); window.__vr=__u('%s'); window.__video='%s';
function __rd(a){ var r=a>>>24; if (r===3) return __iw[a & 0x7FFF]; if (r===2) return __ew[a & 0x3FFFF]; if (r===6) return __vr[a & 0x1FFFF]; return 0; }
window.Native = {
  dual: function(){return true;}, version: function(){return '0.8';}, running: function(){return true;},
  mem: function(spec){ var o=[]; spec.split(',').forEach(function(p){ var a=parseInt(p.split(':')[0],16), n=+(p.split(':')[1]||1);
     for(var i=0;i<n;i++){ var v=__rd(a+i); o.push((v<16?'0':'')+v.toString(16)); } }); return o.join(''); },
  video: function(){ return __video; },
  rom: function(off,len){ var x=new XMLHttpRequest(); x.open('GET','http://rom.local/'+off+'/'+len,false); x.send(); return x.responseText; },
  slots: function(){ return '[]'; }, thumb: function(){ return ''; }, devUsed: function(){ return false; },
  overlay: function(){return false;}, menu: function(){}, close: function(){}, saveSlot: function(){return true;}, loadSlot: function(){return true;},
  ff: function(m){ if (m === 2) window.__ff = (window.__ff || 0) + 1; return false; }
};
""" % (b64(iw), b64(ew), b64(vram), b64(vram + pal + oam + io[:0x60]))
PANEL = "Native.panelOn=function(){return %s;};window.__panel=[];Native.panel=function(o){window.__panel.push(o);};"
def route(r):
    u = r.request.url.split('/'); off, ln = int(u[3]), int(u[4])
    r.fulfill(status=200, content_type='text/plain', headers={'Access-Control-Allow-Origin': '*'}, body=b64(rom[off:off + ln]))
SIZE = "(function(){var c=document.getElementById('c'),r=c.getBoundingClientRect();return [c.width,c.height,r.left,r.top,r.width,r.height]})()"
with sync_playwright() as p:
    b = p.chromium.launch(args=['--allow-file-access-from-files', '--disable-web-security'])
    def page(vw, vh, dpr, on):
        ctx = b.new_context(viewport={'width': vw, 'height': vh}, device_scale_factor=dpr); pg = ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e))); pg.route('http://rom.local/**', route)
        pg.add_init_script(TOURS_SEEN + MOCK + PANEL % on)
        pg.goto('file://' + ROOT + '/app/assets/link/index.html'); pg.wait_for_timeout(1200)
        return ctx, pg, errs
    # (viewport, dpr) -> (page W, H, screen px per page px). 1440x1080: a 1920x1080 screen's panel; 810x1080: a 1080p screen held tall.
    for (vw, vh, dpr, want) in ((1440, 1080, 1, (360, 270, 4)), (480, 360, 3, (360, 270, 4)), (960, 720, 1, (320, 240, 3)), (1440, 1200, 1, (288, 240, 5)), (945, 1080, 1, (315, 360, 3)), (1000, 750, 1, (333, 250, 3))):
        ctx, pg, errs = page(vw, vh, dpr, 'true')
        s = pg.evaluate(SIZE); n = s[4] * dpr / s[0]
        centred = abs(s[2] * 2 + s[4] - vw) <= 1 and abs(s[3] * 2 + s[5] - vh) <= 1
        ok = s[0] == want[0] and s[1] == want[1] and abs(n - want[2]) < 1e-6 and centred
        print('panel %dx%d at %dx: page %dx%d, %.3f screen px per page px, at %.1f,%.1f, page errors %s' % (vw, vh, dpr, s[0], s[1], n, s[2], s[3], errs or 'none'))
        if not ok or errs: fails.append('page %s %s %s' % ((vw, vh, dpr), s, errs))
        if OUT: pg.screenshot(path='%s/panel %dx%d.png' % (OUT, vw, vh))
        if (vw, vh) == (1000, 750):
            # a tap goes to what's under it, through the canvas's offset and scale: the tab row (no BACK in the panel: it has its arrow)
            u = s[4] / s[0]; L = pg.evaluate('__fu.layout()'); tabs = [x for x in pg.evaluate('__fu.buttons()') if x['y'] >= L['tabY']]
            seen = []
            for t in tabs:
                pg.mouse.click(s[2] + (t['x'] + t['w'] / 2) * u, s[3] + (t['y'] + t['h'] / 2) * u); pg.wait_for_timeout(150); seen.append(pg.evaluate('__fu.tab()'))
            labs = [t['label'] for t in tabs]; ff = pg.evaluate('window.__ff')
            print('tabs tapped:', labs, seen, 'FF', ff)
            if labs != ['MAP', 'STATUS', 'FF'] or seen != ['map', 'status', 'status'] or ff != 1 or pg.evaluate('window.__panel') != []: fails.append('tabs %s %s %s' % (labs, seen, ff))
            if OUT: pg.screenshot(path=OUT + '/panel status.png')
        ctx.close()
    # without panelOn: as it always was, the whole window
    ctx, pg, errs = page(640, 480, 1, 'false'); s = pg.evaluate(SIZE)
    print('not in the panel, 640x480:', s, 'page errors', errs or 'none')
    if s != [320, 240, 0, 0, 640, 480] or errs: fails.append('plain %s %s' % (s, errs))
    ctx.close()
    b.close()
print('RESULT', 'PASS' if not fails else 'FAIL ' + '; '.join(fails))
