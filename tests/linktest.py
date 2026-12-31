# Renders the Link page in headless Chromium with a mock Native fed from a drive "dump"
# (IWRAM 0x8000 | EWRAM 0x40000 | IO 0x400 | PAL 0x400 | VRAM 0x18000 | OAM 0x400).
# python3 tests/linktest.py rom.gba dump.bin outprefix [--size WxH] [--tabs map,status] [--js 'code run before each shot']
# Screenshots hold game art: they stay on the desktop, never in chat or a published page.
import argparse, base64, os
from playwright.sync_api import sync_playwright
TOURS_SEEN = "try { localStorage.setItem('fd.tour', '1'); localStorage.setItem('fd.menuTour', '1'); } catch (e) {}\n"   # 0.12: both app tours marked seen (DUAL PLAYBOOK 14)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ap = argparse.ArgumentParser()
ap.add_argument('rom'); ap.add_argument('dump'); ap.add_argument('out')
ap.add_argument('--size', default='675x776'); ap.add_argument('--tabs', default='map,status'); ap.add_argument('--js', default=''); ap.add_argument('--wait', type=int, default=1500)
a = ap.parse_args()
rom = open(a.rom, 'rb').read()
d = open(a.dump, 'rb').read()
b64 = lambda x: base64.b64encode(x).decode()
iw, ew = d[:0x8000], d[0x8000:0x48000]
io, pal, vram, oam = d[0x48000:0x48400], d[0x48400:0x48800], d[0x48800:0x60800], d[0x60800:0x60C00]
video = vram + pal + oam + io[:0x60]
init = """
function __u(s){ var b=atob(s), a=new Uint8Array(b.length); for(var i=0;i<b.length;i++) a[i]=b.charCodeAt(i); return a; }
window.__iw=__u('%s'); window.__ew=__u('%s'); window.__vr=__u('%s'); window.__video='%s';
function __rd(a){ var r=a>>>24;
  if (r===3) return __iw[a & 0x7FFF]; if (r===2) return __ew[a & 0x3FFFF];
  if (r===6) return __vr[a & 0x1FFFF]; return 0; }
window.Native = {
  dual: function(){return true;}, version: function(){return '0.1';}, running: function(){return true;},
  mem: function(spec){ var o=[]; spec.split(',').forEach(function(p){ var a=parseInt(p.split(':')[0],16), n=+(p.split(':')[1]||1);
     for(var i=0;i<n;i++){ var v=__rd(a+i); o.push((v<16?'0':'')+v.toString(16)); } }); return o.join(''); },
  video: function(){ return __video; },
  rom: function(off,len){ var x=new XMLHttpRequest(); x.open('GET','http://rom.local/'+off+'/'+len,false); x.send(); return x.responseText; },
  slots: function(){ return JSON.stringify([{n:1,time:Date.now()},{n:2,time:0},{n:3,time:0},{n:4,time:0}]); },
  thumb: function(){ return ''; }, devUsed: function(){ return false; },
  overlay: function(){return false;}, menu: function(){}, close: function(){}, saveSlot: function(){return true;}, loadSlot: function(){return true;},
  settings3d: function(){ return JSON.stringify({dev3d:true,cam3d:'tilt',depth3d:1,border3d:false}); }, set3d: function(){}
};
""" % (b64(iw), b64(ew), b64(vram), b64(video))
W, H = (int(v) for v in a.size.split('x'))
def route(r):
    u = r.request.url.split('/')
    off, ln = int(u[3]), int(u[4])
    r.fulfill(status=200, content_type='text/plain', headers={'Access-Control-Allow-Origin': '*'}, body=b64(rom[off:off + ln]))
with sync_playwright() as p:
    b = p.chromium.launch(args=['--allow-file-access-from-files', '--disable-web-security'])
    pg = b.new_page(viewport={'width': W, 'height': H})
    pg.route('http://rom.local/**', route)
    pg.add_init_script(TOURS_SEEN + init)
    msgs = []; pg.on('console', lambda m: msgs.append(m.text)); pg.on('pageerror', lambda e: msgs.append('ERR ' + str(e)))
    pg.goto('file://' + ROOT + '/app/assets/link/index.html')
    pg.wait_for_timeout(a.wait)
    for t in a.tabs.split(','):
        pg.evaluate("(t) => { __fu.setTab(t); }", t)
        if a.js: pg.evaluate(a.js)
        pg.wait_for_timeout(350)
        pg.screenshot(path=f'{a.out}_{t}.png')
    print('console', msgs[:8])
    b.close()
