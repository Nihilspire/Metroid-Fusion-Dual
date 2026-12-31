# statestest.py: the SAVE STATES page (DUAL PLAYBOOK\12-save-states.md) in the pause menu and on the launcher, in headless Chromium with mocks. (Until 0.16 the Link
# page's OPTIONS had the slots too: 0.17 took that tab out.)
#   python3 tests/statestest.py rom.gba [outdir]
# Through the pages' test hooks: SAVE on an empty slot saves at once; SAVE on a used slot and LOAD arm first (SURE?) and the same button again acts; a tap on another
# button clears the arm and counts as a first tap; BACK clears it; it clears after 3 s; LOAD on an empty slot and SAVE on the launcher do nothing; the words.
# Then on every screen shape: the nine buttons fit, don't overlap, and the d-pad reaches all of them.
# outdir gets a picture of each page and shape. They hold game art: they stay on the desktop.
import base64, io, json, os, sys
from PIL import Image
from playwright.sync_api import sync_playwright
TOURS_SEEN = "try { localStorage.setItem('fd.tour', '1'); localStorage.setItem('fd.menuTour', '1'); } catch (e) {}\n"   # 0.12: both app tours marked seen (DUAL PLAYBOOK 14)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
rom = open(sys.argv[1], 'rb').read()
OUT = sys.argv[2] if len(sys.argv) > 2 else None
if OUT: os.makedirs(OUT, exist_ok=True)
b64 = lambda x: base64.b64encode(x).decode()
fails = []
def check(ok, what):
    if not ok: fails.append(what)
    print(('ok   ' if ok else 'FAIL ') + what, flush=True)

# a picture for slots 1 and 4, as MainActivity writes them: the raw 240 x 160 frame (here a flat test pattern, not game art)
im = Image.new('RGB', (240, 160), (40, 90, 160))
for y in range(0, 160, 20): im.paste((200, 200, 60), (0, y, 240, y + 4))
bio = io.BytesIO(); im.save(bio, 'PNG'); PIC = 'data:image/png;base64,' + b64(bio.getvalue())

def route(r):
    u = r.request.url.split('/')
    off, ln = int(u[3]), int(u[4])
    r.fulfill(status=200, content_type='text/plain', headers={'Access-Control-Allow-Origin': '*'}, body=b64(rom[off:off + ln]))

MENU = """
var now = Date.now(), DAY = 864e5;
window.__calls = [];
window.__slots = [{n:1,time:now-60000},{n:2,time:now-DAY},{n:3,time:0},{n:4,time:new Date(2026,10,3,14,5).getTime()}];
window.Host = {
  info: function(){ return JSON.stringify({version:'test', mode:'%s', rom:{present:true, ok:true, crc:'974e46ab', name:'rom.gba'}, kit:'none', auto:true,
    settings:{aspect:'3:2'}, slots:__slots, screens:{how:'hinge'}, linkShown:true}); },
  binds: function(){ return '[]'; }, set: function(){}, resume: function(){ __calls.push('resume'); },
  thumb: function(n){ return n === 1 || n === 4 ? '%s' : ''; },
  save: function(n){ __calls.push('save ' + n); __slots[n - 1].time = Date.now(); return true; },
  load: function(n){ __calls.push('load ' + n); return true; },
  rom: function(o,l){ var x=new XMLHttpRequest(); x.open('GET','http://rom.local/'+o+'/'+l,false); x.send(); return x.responseText; }
};
"""

def menu_page(b, mode, size):
    pg = b.new_page(viewport={'width': size[0], 'height': size[1]})
    pg.route('http://rom.local/**', route)
    pg.add_init_script(TOURS_SEEN + MENU % (mode, PIC))
    errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto('file://' + ROOT + '/app/assets/menu/index.html')
    pg.wait_for_timeout(500)
    rows = pg.evaluate('() => __menu.rows()')
    for _ in range(rows.index('Save states') - pg.evaluate('() => __menu.sel()')): pg.evaluate("() => pad('down')")
    pg.evaluate("() => pad('ok')")
    pg.wait_for_timeout(300)
    return pg, errs

S = lambda pg: pg.evaluate('() => __menu.states()')
P = lambda pg, i: pg.evaluate('(i) => __menu.press(i)', i)
calls = lambda pg: pg.evaluate('() => __calls.splice(0)')

def menu_rules(b):
    pg, errs = menu_page(b, 'pause', (720, 480))
    s = S(pg)
    check(pg.evaluate('() => __menu.page()') == 'states', 'pause: SAVE STATES opens the page')
    check([x['label'] for x in s['buttons']] == ['Save', 'Load'] * 4 + ['Back'], 'pause: SAVE and LOAD on each card, BACK')
    check([x['dim'] for x in s['buttons']] == [False, False, False, False, False, True, False, False, False], 'pause: only LOAD on the empty slot is dim')
    check(s['sel'] == 0, 'pause: starts on slot 1 SAVE')
    P(pg, 2); P(pg, 5); s = S(pg)
    check(calls(pg) == [] and not s['arm'], 'LOAD on an empty slot does nothing (and clears the arm)')
    P(pg, 4); s = S(pg)
    check(calls(pg) == ['save 3'] and s['line'] == 'Saved to slot 3' and not s['arm'], 'SAVE on an empty slot saves at once: "Saved to slot 3"')
    P(pg, 0); s = S(pg)
    check(calls(pg) == [] and s['arm'] == 'save 1' and s['buttons'][0]['label'] == 'Sure?' and s['line'] == 'Tap again to save over slot 1.', 'SAVE on a used slot arms: Sure?, "Tap again to save over slot 1."')
    P(pg, 0); s = S(pg)
    check(calls(pg) == ['save 1'] and not s['arm'] and s['line'] == 'Saved to slot 1', 'the second tap saves over it')
    P(pg, 1); s = S(pg)
    check(calls(pg) == [] and s['arm'] == 'load 1' and s['line'] == 'Tap again to load slot 1. Play since then is lost.', 'LOAD arms: "Tap again to load slot 1. Play since then is lost."')
    P(pg, 2); s = S(pg)
    check(calls(pg) == [] and s['arm'] == 'save 2', 'a tap on another button clears the arm and is a first tap there')
    P(pg, 3); pg.evaluate("() => pad('back')"); s = S(pg)
    check(not s['arm'] and pg.evaluate('() => __menu.page()') == 'states', 'BACK (B) clears the arm and stays')
    P(pg, 3); P(pg, 8); s = S(pg)
    check(not s['arm'] and pg.evaluate('() => __menu.page()') == 'states', 'BACK (the button) clears the arm and stays')
    # in one call, so the page's own 50 ms timer can't add a tick in between
    a59, a60 = pg.evaluate("() => { __menu.press(1); __menu.tick(59); var a = __menu.states().arm; __menu.tick(1); return [a, __menu.states().arm]; }")
    check(a59 == 'load 1' and not a60 and calls(pg) == [], 'the arm clears after 3 s (60 ticks of 50 ms)')
    P(pg, 1); check(calls(pg) == [] and S(pg)['arm'] == 'load 1', 'after the timeout the next tap arms again')
    P(pg, 1); check(calls(pg) == ['load 1'], 'the second tap loads')
    pg.evaluate("() => { __menu.select(0); pad('ok'); pad('ok'); }")
    check(calls(pg) == ['save 1'], 'A taps the selected button (twice saves over slot 1)')
    pg.evaluate("() => pad('back')")
    check(pg.evaluate('() => __menu.page()') == 'main', 'BACK with nothing armed leaves the page')
    check(not errs, 'pause: no page errors ' + (errs[0][:80] if errs else ''))
    pg.close()
    pg, errs = menu_page(b, 'launcher', (720, 480)); s = S(pg)
    check(pg.evaluate('() => __menu.page()') == 'states' and [x['dim'] for x in s['buttons']][0:8:2] == [True] * 4, 'launcher: SAVE STATES opens the page with SAVE dim')
    check(s['sel'] == 1, 'launcher: starts on slot 1 LOAD')
    P(pg, 0); check(calls(pg) == [] and not S(pg)['arm'], 'launcher: SAVE does nothing')
    P(pg, 7); s = S(pg); check(s['line'] == 'Tap again to load slot 4.' and calls(pg) == [], 'launcher: LOAD arms, "Tap again to load slot 4."')
    P(pg, 7); check(calls(pg) == ['load 4'], 'launcher: the second tap loads (the game starts from that slot)')
    check(not errs, 'launcher: no page errors ' + (errs[0][:80] if errs else ''))
    pg.close()

def menu_fit(b):
    for size in ((720, 480), (854, 480), (1080, 480), (960, 720), (1280, 320), (1600, 400), (480, 640), (480, 854), (400, 900)):
        pg, errs = menu_page(b, 'pause', size)
        P(pg, 3)                                                   # slot 2's LOAD armed: SURE? and the longest line under the cards show
        s = S(pg); bs = s['buttons']; W, H = s['W'], s['H']
        inside = all(x['x'] >= 0 and x['y'] >= 0 and x['x'] + x['w'] <= W and x['y'] + x['h'] <= H for x in bs)
        apart = all(not (a['x'] < c['x'] + c['w'] and c['x'] < a['x'] + a['w'] and a['y'] < c['y'] + c['h'] and c['y'] < a['y'] + a['h']) for i, a in enumerate(bs) for c in bs[i + 1:])
        seen, todo = {0}, [0]
        while todo:
            i = todo.pop()
            for k in ('up', 'down', 'left', 'right'):
                pg.evaluate('(a) => { __menu.select(a[0]); pad(a[1]); }', [i, k]); j = S(pg)['sel']
                if j not in seen: seen.add(j); todo.append(j)
        if OUT: pg.evaluate('() => __menu.select(2)'); pg.screenshot(path=f'{OUT}/menu_{size[0]}x{size[1]}.png')
        check(inside and apart and len(seen) == 9 and not errs, 'pause %dx%d (page %dx%d, %s): 9 buttons inside, apart, all reached by d-pad' % (size + (W, H, 'beside' if s['side'] else 'under')))
        pg.close()

with sync_playwright() as p:
    b = p.chromium.launch(args=['--allow-file-access-from-files', '--disable-web-security'])
    menu_rules(b); menu_fit(b)
    b.close()
print('RESULT', 'PASS' if not fails else 'FAIL (%d): %s' % (len(fails), '; '.join(fails)))
sys.exit(1 if fails else 0)
