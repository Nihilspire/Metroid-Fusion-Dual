"""tourtest.py [OUTDIR] - the two app tours (0.12, DUAL PLAYBOOK 14), in headless Chromium. After Shantae Dual 0.62's tests/tourtest.py.

LAUNCHER (menu/index.html, a mock Host): cases - a ROM with CONTINUE, a ROM without, no ROM, an unknown ROM, no screens line - at six
  shapes. It starts by itself; every step: the card on the screen and clear of its gold frame, the frame on the screen and round the part
  the step names (its row, the ROM line, the screens plate), the words inside the card and above its buttons, the cursor on the step's row.
  Taps: NEXT, BACK, SKIP, DONE; a tap on the dim or on a framed row does nothing. The pad: A and right NEXT, left and B BACK (SKIP on the
  first), up and down nothing. The mark holds across a reload and the reset hook brings the tour back. APP TOUR under SETTINGS > GAMEPLAY on
  the launcher (back to the main page at the first step), and not in the pause menu.
LINK SCREEN (link/index.html, the quiet test's mock Native, drive dumps from ~/fusion-work): a mid-game room and a new game's first room, at
  seven shapes (the small, landscape, wide, portrait, very wide, square and the Duo's lower screen). Starting: by itself after 3 s of play,
  not while the pause menu is up, not on the title. Every step: its tab; the card on the screen and never over its part; the frame round
  the recorded part; every line inside the card. Hiding: the pause menu and the ending hide it and it comes back at the same step. Taps under
  it reach nothing (the map's zoom stays). The end: the player's tab back, the mark set and kept across a reload. LINK TOUR from the menu.
OUTDIR: pictures (the Link screen's hold game art: they stay on the PC)."""
import base64, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import fu
from playwright.sync_api import sync_playwright
OUT = sys.argv[1] if len(sys.argv) > 1 else ''
if OUT: os.makedirs(OUT, exist_ok=True)
fails = []; npass = 0
def ck(ok, what):
    global npass
    if ok: npass += 1
    else: fails.append(what); print('FAIL  ' + what)
def inside(r, W, H): return r['x'] >= 0 and r['y'] >= 0 and r['x'] + r['w'] <= W and r['y'] + r['h'] <= H
def apart(a, b, m=0): return a['x'] + a['w'] + m <= b['x'] or b['x'] + b['w'] + m <= a['x'] or a['y'] + a['h'] + m <= b['y'] or b['y'] + b['h'] + m <= a['y']
def clamp(b, W, H):
    x0, y0, x1, y1 = max(3, b['x']), max(3, b['y']), min(W - 3, b['x'] + b['w']), min(H - 3, b['y'] + b['h'])
    return {'x': x0, 'y': y0, 'w': x1 - x0, 'h': y1 - y0}

# ---------------------------------------------------------------- the launcher
def minfo(case, mode='launcher'):
    rom = {'present': case != 'norom', 'ok': case not in ('norom', 'unknown'), 'crc': '974e46ab' if case != 'unknown' else '12345678', 'name': 'rom.gba'}
    return json.dumps({'version': '0.12', 'mode': mode, 'rom': rom, 'kit': 'none', 'auto': case in ('continue', 'noscreens'), 'settings': {'aspect': '3:2'},
                       'slots': [{'n': i, 'time': 0} for i in range(1, 5)], 'screens': {} if case == 'noscreens' else {'how': 'hinge'}, 'linkShown': True})
MHOST = """window.__calls = [];
window.Host = { info: function(){ return window.__info; }, binds: function(){ return '[]'; }, set: function(k, v){ __calls.push('set ' + k); },
  start: function(c){ __calls.push('start ' + c); }, pickRom: function(){ __calls.push('pickRom'); }, exit: function(){ __calls.push('exit'); },
  thumb: function(){ return ''; }, save: function(){ return true; }, load: function(){ return true; }, resume: function(){ __calls.push('resume'); } };"""
CASES = ('continue', 'start', 'norom', 'unknown', 'noscreens')
MSIZES = ((720, 480), (640, 480), (854, 480), (480, 854), (1280, 400), (600, 600))
def mtour(pg): return pg.evaluate('_menuTour()')
def mtap(pg, b):
    r = pg.evaluate("() => { var c = document.getElementById('c').getBoundingClientRect(); return [c.left, c.top, c.width, c.height]; }")
    W, H = pg.evaluate('__menu.size()')
    pg.mouse.click(r[0] + (b['x'] + b['w'] / 2) * r[2] / W, r[1] + (b['y'] + b['h'] / 2) * r[3] / H); pg.wait_for_timeout(30)

def launcher(br):
    for vw, vh in MSIZES:
        for case in CASES:
            tag = 'launcher %dx%d %s' % (vw, vh, case)
            ctx = br.new_context(viewport={'width': vw, 'height': vh}); pg = ctx.new_page(); errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.add_init_script('window.__info = %s;' % json.dumps(minfo(case)) + MHOST)
            pg.goto('file://' + ROOT + '/app/assets/menu/index.html'); pg.wait_for_timeout(400)
            W, H = pg.evaluate('__menu.size()')
            t = mtour(pg)
            ck(t['on'] and t['card'] and t['card']['step'] == 0, tag + ': starts by itself %s' % (t['card'] or {}).get('title'))
            steps = t['steps']; n = len(steps)
            titles = [s[0] for s in steps]
            want = {'continue': ['YOUR ROM', 'CONTINUE', 'START GAME', 'SAVE STATES', 'CHANGE ROM', 'SETTINGS', 'EXIT', 'SCREENS'], 'start': ['YOUR ROM', 'START GAME', 'SAVE STATES'],
                    'norom': ['NEEDS YOUR ROM', 'START GAME', 'SAVE STATES', 'PICK ROM'], 'unknown': ['UNKNOWN ROM', 'START GAME', 'CHANGE ROM'], 'noscreens': ['CONTINUE']}[case]
            ck(all(w in titles for w in want) and titles[0] == 'WELCOME' and titles[-1] == 'THE LINK SCREEN' and (case != 'noscreens') == ('SCREENS' in titles),
               tag + ': the steps follow the screen %s' % titles)
            for i in range(n):
                pg.evaluate('(n) => _menuTourGo(n)', i); c = mtour(pg)['card']
                st = '%s step %d %s' % (tag, i + 1, c['title'] if c else '?')
                if not c: ck(False, st + ': no card'); continue
                card, fr = c['card'], c['frame']
                ck(inside(card, W, H), st + ': the card on the screen %s' % card)
                if fr:
                    gold = {'x': fr['x'] - 3, 'y': fr['y'] - 3, 'w': fr['w'] + 6, 'h': fr['h'] + 6}
                    ck(inside(gold, W, H), st + ': the frame on the screen %s' % gold)
                    ck(apart(card, gold), st + ': the card clear of the frame %s %s (%s)' % (card, gold, c['where']))
                    part = steps[i][2]
                    ck(part and clamp(part, W, H) == fr, st + ': the frame round its part %s %s' % (part, fr))
                ck(steps[i][2] is not None or c['title'] in ('WELCOME', 'YOUR ROM', 'IN PLAY', 'THE LINK SCREEN'), st + ': a part framed')
                bt = min(b['y'] for b in c['buttons'])
                ck(card['y'] + 18 + len(c['lines']) * c['lh'] - 3 <= bt and all(l for l in c['lines']), st + ': %d lines above the buttons' % len(c['lines']))
                if c['title'] in ('CONTINUE', 'START GAME', 'SAVE STATES', 'PICK ROM', 'CHANGE ROM', 'SETTINGS', 'EXIT'):
                    ck(c['sel'].upper() == c['title'], st + ': the cursor on its row (%s)' % c['sel'])
                if OUT and vw == 854 and case == 'continue': pg.screenshot(path='%s/launcher %d %s.png' % (OUT, i + 1, c['title']))
            # taps: on the dim and on a framed row nothing; NEXT, BACK, SKIP
            pg.evaluate('_menuTourGo(0)'); pg.evaluate('window.__calls = []')
            mtap(pg, {'x': 2, 'y': H // 2, 'w': 2, 'h': 2}); c = mtour(pg)['card']
            ck(c and c['step'] == 0 and pg.evaluate('__calls') == [], tag + ': a tap on the dim does nothing')
            rowstep = next((k for k, s in enumerate(steps) if s[0] in ('CONTINUE', 'START GAME', 'PICK ROM')), None)
            if rowstep is not None:
                pg.evaluate('(n) => _menuTourGo(n)', rowstep); c = mtour(pg)['card']; mtap(pg, c['frame'])
                ck(mtour(pg)['card']['step'] == rowstep and pg.evaluate('__calls') == [], tag + ': a tap on the framed row does nothing %s' % pg.evaluate('__calls'))
            pg.evaluate('_menuTourGo(0)'); b = mtour(pg)['card']['buttons']
            mtap(pg, b[1]); ck(mtour(pg)['card']['step'] == 1, tag + ': NEXT')
            b = mtour(pg)['card']['buttons']; ck(b[0]['label'] == 'BACK', tag + ': BACK after the first step')
            mtap(pg, b[0]); ck(mtour(pg)['card']['step'] == 0, tag + ': BACK')
            # the pad
            for k, want_step in (('ok', 1), ('right', 2), ('up', 2), ('down', 2), ('left', 1), ('back', 0)):
                pg.evaluate('(k) => pad(k)', k); s = mtour(pg)['card']['step']
                ck(s == want_step, tag + ': pad %s -> step %d (%d)' % (k, want_step + 1, s + 1))
            ck(pg.evaluate('__calls') == [], tag + ': the pad reached nothing under the tour %s' % pg.evaluate('__calls'))
            b = mtour(pg)['card']['buttons']; ck(b[0]['label'] == 'SKIP', tag + ': SKIP on the first step')
            if case == 'continue':
                mtap(pg, b[0]); t = mtour(pg); ck(not t['on'] and t['seen'], tag + ': SKIP ends it and marks it seen')
                pg.reload(); pg.wait_for_timeout(400); ck(not mtour(pg)['on'], tag + ': not again after a reload')
                pg.evaluate('_menuTourReset()'); pg.reload(); pg.wait_for_timeout(400); ck(mtour(pg)['on'], tag + ': back after the reset hook')
                pg.evaluate('(n) => _menuTourGo(n)', n - 1); b = mtour(pg)['card']['buttons']; ck(b[1]['label'] == 'DONE', tag + ': DONE on the last step')
                mtap(pg, b[1]); t = mtour(pg); ck(not t['on'] and t['seen'], tag + ': DONE ends it and marks it seen')
                # APP TOUR under SETTINGS > GAMEPLAY
                go = '(l) => { var r = __menu.rows(), i = r.indexOf(l); if (i < 0) return false; for (var k = 0; k < r.length && __menu.sel() !== i; k++) pad("down"); pad("ok"); return true; }'
                ck(pg.evaluate(go, 'Settings') and pg.evaluate(go, 'Gameplay'), tag + ': SETTINGS > GAMEPLAY')
                ck(pg.evaluate(go, 'App tour'), tag + ': APP TOUR there %s' % pg.evaluate('__menu.rows()'))
                t = mtour(pg); ck(pg.evaluate('__menu.page()') == 'main' and t['on'] and t['card']['step'] == 0, tag + ': APP TOUR: the main page, the first step')
                pg.evaluate('(s) => { window.__info = s; show("pause"); }', minfo(case, 'pause'))
                ck(not mtour(pg)['on'], tag + ': no tour in the pause menu')
                ck(pg.evaluate(go, 'Settings') and pg.evaluate(go, 'Gameplay') and 'App tour' not in pg.evaluate('__menu.rows()'), tag + ': no APP TOUR in the pause menu')
            ck(not errs, tag + ': page errors %s' % errs[:2])
            ctx.close()

# ---------------------------------------------------------------- the Link screen
H0 = fu.HOME
DUMPS = {'play': H0 + '/mid/d/a.bin', 'new': H0 + '/panel.bin', 'title': fu.wd('quiet') + '/title.bin', 'ending': H0 + '/ending.bin'}
rom = open(H0 + '/rom.gba', 'rb').read()
b64 = lambda x: base64.b64encode(x).decode()
LMOCK = """
function __u(s){ var b=atob(s), a=new Uint8Array(b.length); for(var i=0;i<b.length;i++) a[i]=b.charCodeAt(i); return a; }
window.__d = {}; %s
window.__use = function (k) { var d = __d[k]; window.__iw = d.subarray(0, 0x8000); window.__ew = d.subarray(0x8000, 0x48000); window.__run = true; };
window.__use(window.__first || 'play'); window.__paused = false; window.__calls = [];
function __rd(a){ var r=a>>>24; if (r===3) return __iw[a & 0x7FFF]; if (r===2) return __ew[a & 0x3FFFF]; return 0; }
window.Native = {
  dual: function(){return true;}, version: function(){return '0.12';}, running: function(){return __run;},
  mem: function(spec){ var o=[]; spec.split(',').forEach(function(p){ var a=parseInt(p.split(':')[0],16), n=+(p.split(':')[1]||1);
     for(var i=0;i<n;i++){ var v=__rd(a+i); o.push((v<16?'0':'')+v.toString(16)); } }); return o.join(''); },
  kit: function(){ return ''; },
  rom: function(off,len){ var x=new XMLHttpRequest(); x.open('GET','http://rom.local/'+off+'/'+len,false); x.send(); return x.responseText; },
  slots: function(){ return JSON.stringify([{n:1,time:0},{n:2,time:0},{n:3,time:0},{n:4,time:0}]); }, thumb: function(){ return ''; }, devUsed: function(){ return false; },
  overlay: function(){return false;}, menu: function(){ __calls.push('menu'); }, close: function(){}, saveSlot: function(n){ __calls.push('save ' + n); return true; },
  loadSlot: function(n){ __calls.push('load ' + n); return true; }, settings3d: function(){ return '{}'; }, set3d: function(){},
  ff: function(m){ if (m === 2) __calls.push('ff'); return false; }, paused: function(){ return __paused; }
};
""" % ''.join("__d['%s'] = __u('%s');" % (k, b64(open(p, 'rb').read())) for k, p in DUMPS.items())
def route(r):
    u = r.request.url.split('/'); off, ln = int(u[3]), int(u[4])
    r.fulfill(status=200, content_type='text/plain', headers={'Access-Control-Allow-Origin': '*'}, body=b64(rom[off:off + ln]))
LSIZES = ((512, 480), (640, 480), (1280, 720), (600, 900), (1600, 500), (600, 600), (1240, 1080))
def ltour(pg): return pg.evaluate('_linkTour()')
def ticks(pg, n): pg.evaluate('(n) => { for (var i = 0; i < n; i++) __fu.tick(); }', n)
def ltap(pg, x, y):
    r = pg.evaluate("() => { var c = document.getElementById('c').getBoundingClientRect(); return [c.left, c.top, c.width, c.height]; }")
    W, H = pg.evaluate('__fu.size()')
    pg.mouse.click(r[0] + (x + 0.5) * r[2] / W, r[1] + (y + 0.5) * r[3] / H); pg.wait_for_timeout(20)

def link(br):
    for vw, vh in LSIZES:
        for first in ('play', 'new'):
            tag = 'link %dx%d %s' % (vw, vh, first)
            ctx = br.new_context(viewport={'width': vw, 'height': vh}); pg = ctx.new_page(); errs = []
            pg.on('pageerror', lambda e: errs.append(str(e))); pg.route('http://rom.local/**', route)
            pg.add_init_script('window.__first = %s;' % json.dumps(first) + LMOCK)
            pg.goto('file://' + ROOT + '/app/assets/link/index.html'); pg.wait_for_timeout(1200)
            W, H = pg.evaluate('__fu.size()')
            t = ltour(pg)
            if t['step'] >= 0: pg.evaluate('_linkTourGo(-1)'); pg.evaluate('_linkTourReset()')
            # starting: not while paused, not on the title; by itself after 3 s of play
            pg.evaluate('window.__paused = true'); ticks(pg, 60); ck(ltour(pg)['step'] < 0, tag + ': not while the pause menu is up')
            pg.evaluate('window.__paused = false; __use("title")'); ticks(pg, 60); ck(ltour(pg)['step'] < 0, tag + ': not on the title')
            pg.evaluate('__use(%s)' % json.dumps(first)); pg.evaluate('__fu.setTab("status")'); ticks(pg, 20)
            ck(ltour(pg)['step'] < 0, tag + ': not before 3 s of play')
            ticks(pg, 40); t = ltour(pg)
            ck(t['step'] == 0 and t['shown'], tag + ': by itself after 3 s of play (calm %d)' % t['calm'])
            steps = t['steps']; n = len(steps)
            for i in range(n):
                pg.evaluate('(n) => _linkTourGo(n)', i); ticks(pg, 1); t = ltour(pg); c = t['card']
                st = '%s step %d %s' % (tag, i + 1, steps[i][1])
                if not c: ck(False, st + ': no card'); continue
                ck(t['tab'] == steps[i][3], st + ': on its tab %s (%s)' % (steps[i][3], t['tab']))
                card, fr = c['card'], c['frame']
                ck(inside(card, W, H), st + ': the card on the screen %s' % card)
                if fr:
                    gold = {'x': fr['x'] - 3, 'y': fr['y'] - 3, 'w': fr['w'] + 6, 'h': fr['h'] + 6}
                    ck(apart(card, gold), st + ': the card never over its part %s %s (%s)' % (card, gold, c['where']))
                    ck(inside(gold, W, H), st + ': the frame on the screen')
                    part = t['parts'].get(c['part'])
                    ck(part and clamp(part, W, H) == {k: fr[k] for k in 'xywh'}, st + ': the frame round %s %s' % (c['part'], fr))
                    # since 0.17 the map and, on most shapes, the status screen fill the pane: no room for the card beside them, so their tab is framed
                    ck(c['part'] == steps[i][4][0] or (steps[i][0] == 'map' and c['part'] == 'tab_map') or (steps[i][3] == 'status' and c['part'] == 'tab_status'), st + ': framed its own part (%s, first choice %s)' % (c['part'], steps[i][4][0]))
                else: ck(steps[i][0] == 'menu' and c['where'] == 'middle', st + ': nothing framed')
                bt = min(b['y'] for b in c['buttons'])
                ck(card['y'] + 18 + len(c['lines']) * 8 - 3 <= bt, st + ': %d lines above the buttons' % len(c['lines']))
                if OUT and (vw, vh) in ((640, 480), (512, 480)) and first == 'play': pg.screenshot(path='%s/link %dx%d %d %s.png' % (OUT, vw, vh, i + 1, steps[i][1]))
            # hiding and coming back
            pg.evaluate('_linkTourGo(2)'); ticks(pg, 1)
            pg.evaluate('window.__paused = true'); ticks(pg, 2); h1 = ltour(pg)['shown']
            pg.evaluate('window.__paused = false'); ticks(pg, 2); b1 = ltour(pg)
            pg.evaluate('__use("ending")'); ticks(pg, 3); h2 = ltour(pg)['shown']
            pg.evaluate('__use(%s)' % json.dumps(first)); ticks(pg, 3); b2 = ltour(pg)
            pg.wait_for_timeout(270)                                         # 0.32: nothing answers for 250 ms after the mission report went (a double tap)
            ck(not h1 and b1['shown'] and b1['step'] == 2 and not h2 and b2['shown'] and b2['step'] == 2, tag + ': hidden by the pause menu and the ending, back at the same step')
            # taps under it reach nothing: the map stays as it is, no calls
            pg.evaluate('_linkTourGo(0)'); ticks(pg, 1); z0 = pg.evaluate("localStorage.getItem('fd.opts')"); pg.evaluate('window.__calls = []')
            L = pg.evaluate('__fu.layout()'); p = L['pane']
            ltap(pg, p['x'] + p['w'] // 2, p['y'] + p['h'] // 2); ltap(pg, W - 5, H - 5); ticks(pg, 1)
            ck(ltour(pg)['step'] == 0 and pg.evaluate("localStorage.getItem('fd.opts')") == z0 and pg.evaluate('__calls') == [], tag + ': taps under it reach nothing %s' % pg.evaluate('__calls'))
            # NEXT and BACK by tap; DONE: the player's tab back, the mark
            b = ltour(pg)['card']['buttons']; ltap(pg, b[1]['x'] + 4, b[1]['y'] + 4); ticks(pg, 1); ck(ltour(pg)['step'] == 1, tag + ': NEXT')
            b = ltour(pg)['card']['buttons']; ltap(pg, b[0]['x'] + 4, b[0]['y'] + 4); ticks(pg, 1); ck(ltour(pg)['step'] == 0, tag + ': BACK')
            pg.evaluate('(n) => _linkTourGo(n)', n - 1); ticks(pg, 1); b = ltour(pg)['card']['buttons']
            ck(b[1]['label'] == 'DONE', tag + ': DONE on the last step')
            ltap(pg, b[1]['x'] + 4, b[1]['y'] + 4); ticks(pg, 1); t = ltour(pg)
            ck(t['step'] < 0 and t['seen'] and t['tab'] == 'status', tag + ': DONE ends it, marks it seen, the player\'s tab back (%s)' % t['tab'])
            pg.reload(); pg.wait_for_timeout(1200); ticks(pg, 60); ck(ltour(pg)['step'] < 0, tag + ': not again after a reload')
            # LINK TOUR, from SETTINGS > LINK PANEL in the pause menu
            pg.evaluate('__fu.setTab("status")'); pg.evaluate('onMenu({ tour: true })'); ticks(pg, 1); t = ltour(pg)
            ck(t['step'] == 0 and t['shown'], tag + ': LINK TOUR shows it from the first step')
            pg.evaluate('_linkTourGo(-1)'); ticks(pg, 1); ck(ltour(pg)['tab'] == 'status', tag + ': back on the player\'s tab at the end')
            ck(not errs, tag + ': page errors %s' % errs[:2])
            ctx.close()

with sync_playwright() as p:
    br = p.chromium.launch(args=['--allow-file-access-from-files', '--disable-web-security'])
    launcher(br)
    link(br)
    br.close()
print('RESULT', ('PASS (%d checks)' % npass) if not fails else 'FAIL %d of %d: ' % (len(fails), len(fails) + npass) + '; '.join(fails[:10]))
