# Launcher and pause menu in headless Chromium, with the title capture from "drive ... extract file".
# python3 tests/menutest.py rom.gba kit.bin outprefix
# Screenshots hold game art: they stay on the desktop, never in chat or a published page.
import base64, json, os, sys
from playwright.sync_api import sync_playwright
TOURS_SEEN = "try { localStorage.setItem('fd.tour', '1'); localStorage.setItem('fd.menuTour', '1'); } catch (e) {}\n"   # 0.12: both app tours marked seen (DUAL PLAYBOOK 14)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
rom = open(sys.argv[1], 'rb').read()
kit = base64.b64encode(open(sys.argv[2], 'rb').read()).decode()
out = sys.argv[3]
def route(r):
    u = r.request.url.split('/')
    off, ln = int(u[3]), int(u[4])
    r.fulfill(status=200, content_type='text/plain', headers={'Access-Control-Allow-Origin': '*'}, body=base64.b64encode(rom[off:off + ln]).decode())
def info(mode):
    return json.dumps({'version': '0.1', 'mode': mode, 'rom': {'present': True, 'ok': True, 'crc': '974e46ab', 'name': 'rom.gba'}, 'kit': 'ready', 'auto': True,
                       'settings': {'aspect': '3:2', 'audio': True, 'cam3d': 'tilt', 'dev3d': True, 'split': 'auto'}, 'slots': [{'n': 1, 'time': 1762000000000}, {'n': 2, 'time': 0}, {'n': 3, 'time': 0}, {'n': 4, 'time': 0}],
                       'screens': {'how': 'external'}, 'linkShown': True})
for name, mode, steps in (('launcher', 'launcher', []), ('pause', 'pause', []), ('settings', 'pause', ['down', 'down', 'ok']), ('picture', 'pause', ['down', 'down', 'ok', 'ok']), ('fx2', 'pause', ['down', 'down', 'ok', 'ok', 'down', 'down', 'down', 'ok']),
                          ('3d', 'pause', ['down', 'down', 'ok', 'ok', 'down', 'down', 'down', 'down', 'ok']), ('fx', 'pause', ['down', 'down', 'ok', 'ok', 'down', 'down', 'down', 'down', 'ok', 'down', 'down', 'down', 'ok']),
                          ('states', 'pause', ['down', 'ok']), ('states_launcher', 'launcher', ['down', 'down', 'ok'])):   # tests/statestest.py checks SAVE STATES, menustdtest.py every page's layout
    init = """
    window.Host = { info: function(){ return %s; }, kit: function(){ return '%s'; }, binds: function(){ return '[]'; }, set: function(){}, thumb: function(){ return ''; },
      rom: function(o,l){ var x=new XMLHttpRequest(); x.open('GET','http://rom.local/'+o+'/'+l,false); x.send(); return x.responseText; } };
    """ % (json.dumps(info(mode)), kit)
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--allow-file-access-from-files', '--disable-web-security'])
        pg = b.new_page(viewport={'width': 720, 'height': 480})
        pg.route('http://rom.local/**', route)
        pg.add_init_script(TOURS_SEEN + init)
        msgs = []; pg.on('console', lambda m: msgs.append(m.text)); pg.on('pageerror', lambda e: msgs.append('ERR ' + str(e)))
        pg.goto('file://' + ROOT + '/app/assets/menu/index.html')
        pg.wait_for_timeout(600)
        for s in steps: pg.evaluate("(k) => pad(k)", s)
        pg.wait_for_timeout(300)
        pg.screenshot(path=f'{out}_{name}.png')
        print(name, msgs[:4])
        b.close()
