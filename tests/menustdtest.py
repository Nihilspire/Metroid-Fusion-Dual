"""menustdtest.py [OUTDIR] - the menus' standard layout (0.17; Dual Playbook 05 "Launcher and pause", after Portrait of Ruin Dual and Metroid Dual 0.58).
1. Every page at eleven screens, on the launcher and paused, by the pad: the rows; buttons all one width, inside the page, clear of the lines under
   them; every row shown when it's picked; every row's line drawn whole; no word over another or off the page; back lands on the row that opened it.
2. Rows that ask (START GAME over a CONTINUE, RESET GAME): SURE?, a double tap isn't an answer, 5 s or a move lets it go. Before a ROM.
3. SCREEN LAYOUT: what each choice says on one screen and on two, TWO-SCREEN OPTIONS there or not, the foot's words.
4. LINK PANEL's page: off dims the rest; each change kept in the Link page's store and told to it; LINK TOUR. The Link page takes them (onMenu).
5. SIGNED CARDS: newest first, DELETE pressed twice, the last card gone; the Link page adds a new one without bringing a deleted one back.
6. Touch: a drag scrolls a long page and presses nothing; a tap acts as the finger lifts; the left of a setting steps back.
7. A hidden page (0 x 0) and slivers: both pages answer and have their shape again after.
8. The launcher's tour in the game's own letters at every screen (tests/tourtest.py has it in the stand-in ones): each card on the screen, clear of
   its frame, its lines inside and above its buttons.
9. EFFECTS, under 3D VIEW (0.23), and 2D EFFECTS, on the PICTURE page (0.26, off at first): their rows, each one's own setting, and what the page
   above says of them. WIDE PICTURE (0.26).
10. The 3D view's cameras (0.28): TILT and LOW, the other three once the Konami code has unlocked them, by the pad.
Reads the words and the pages' own hooks, not pixels. Uses ~/fusion-work (rom.gba, mid/d/a.bin, ending.bin). OUTDIR: pictures (game art: they stay
on the PC). Exit code 1 on a failure."""
import base64, json, os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import fu
from playwright.sync_api import sync_playwright
OUT = sys.argv[1] if len(sys.argv) > 1 else ''
if OUT: os.makedirs(OUT, exist_ok=True)
rom = open(fu.HOME + '/rom.gba', 'rb').read(); kit = fu.HOME + '/quiet/kit.bin'
b64 = lambda x: base64.b64encode(x).decode()
KIT = b64(open(kit, 'rb').read()) if os.path.exists(kit) else ''
fails = []; npass = 0
def check(what, ok, more=''):
    global npass
    if ok: npass += 1
    else: fails.append(what); print('FAIL  %s  %s' % (what, more), flush=True)

def route(r):
    u = r.request.url.split('/'); off, ln = int(u[3]), int(u[4])
    r.fulfill(status=200, content_type='text/plain', headers={'Access-Control-Allow-Origin': '*'}, body=b64(rom[off:off + ln]))
BINDS = [{'name': n, 'keys': k} for n, k in (('UP', ['D-PAD UP']), ('DOWN', ['D-PAD DOWN']), ('LEFT', ['D-PAD LEFT']), ('RIGHT', ['D-PAD RIGHT']), ('B', ['B', 'KEY Z']), ('A', ['A', 'KEY X']),
         ('SELECT', ['SELECT', 'R SHIFT']), ('START', ['START', 'ENTER']), ('TURBO B', ['Y']), ('TURBO A', ['X']), ('PAUSE MENU', ['MODE', 'ESC']), ('FAST FORWARD', ['R3', 'TAB']), ('QUICK SAVE', ['L2', 'F5']),
         ('QUICK LOAD', ['R2', 'F7']), ('3D VIEW', ['F2']), ('REWIND', []))] + [{'name': 'COMBO KEY', 'keys': ['L3'], 'head': 'COMBOS'}] + \
        [{'name': n, 'keys': k} for n, k in (('SAVE SLOT 1', ['L3 & L1']), ('LOAD SLOT 1', ['L3 & L2']), ('REWIND', ['L3 & X']), ('FAST FORWARD', ['L3 & R1']))]
RA = {'on': True, 'user': 'TESTUSER', 'points': '1234', 'saved': 'TESTUSER', 'state': 'in', 'err': '', 'loading': False, 'noSet': False, 'noSetWhy': '', 'gameErr': '', 'game': 'MOCK SET', 'unlocked': '2', 'total': '7'}
SETT = {'aspect': 'stretch', 'audio': True, 'cam3d': 'diorama', 'dev3d': True, 'split': 'tb', 'gap': '26', 'layout': 'auto', 'linkOn': True, 'useExternal': True, 'bezels': True, 'devUnlock': True, 'depth3d': 1}    # every row there is, long words
INK = """(() => { var c = document.createElement('canvas'); c.width = 160; c.height = 80; var x = c.getContext('2d'); x.fillStyle = '#fff'; x.fillRect(4, 40, 150, 3); return c.toDataURL('image/png'); })()"""
def card(n, sig, **kw):
    c = {'t': 1000 + n, 'date': '2026-12-0%d' % n, 'clock': '21:0%d' % n, 'time': '%d:01:01' % n, 'percent': 10 * n, 'sig': sig, 'et': n, 'mt': n, 'pt': n, 'ab': n}
    c.update(kw); return {k: v for k, v in c.items() if v is not None}

HOST = """
(function () { var st = %s; try { for (var k in st) if (localStorage.getItem('__set') == null) localStorage.setItem(k, st[k]); localStorage.setItem('__set', '1'); } catch (e) {} })();
window.__info = %s; window.__calls = [];
window.Host = { info: function () { return JSON.stringify(__info); }, kit: function () { return '%s'; }, binds: function () { return %s; },
  set: function (k, v) { __calls.push(k + '=' + v); __info.settings[k] = v === 'true' ? true : v === 'false' ? false : v; }, thumb: function () { return ''; },
  start: function (c) { __calls.push('start ' + c); }, reset: function () { __calls.push('reset'); }, exit: function () { __calls.push('exit'); }, quit: function () { __calls.push('quit'); },
  pickRom: function () { __calls.push('pickRom'); }, resume: function () { __calls.push('resume'); }, showLink: function (v) { __calls.push('showLink ' + v); }, tellLink: function (s) { __calls.push('tell ' + s); },
  rebuildKit: function () { __calls.push('rebuildKit'); }, rebind: function () {}, cancelRebind: function () {}, resetBinds: function () { __calls.push('resetBinds'); },
  raOn: function () {}, raLogin: function () {}, raLogout: function () {}, raList: function () { return 'null'; }, dev: function (w) { __calls.push('dev ' + w); return 'DONE'; },
  save: function () { return true; }, load: function () { return true; },
  rom: function (o, l) { var x = new XMLHttpRequest(); x.open('GET', 'http://rom.local/' + o + '/' + l, false); x.send(); return x.responseText; } };
"""
def info(mode='launcher', **kw):
    o = {'version': '0.17', 'mode': mode, 'rom': {'present': True, 'ok': True, 'crc': '974e46ab', 'name': 'rom.gba'}, 'kit': 'ready' if KIT else 'none', 'auto': True, 'controller': False, 'settings': dict(SETT),
         'slots': [{'n': i, 'time': 0} for i in range(1, 5)], 'screens': {'how': 'panel', 'two': False}, 'linkShown': True, 'ra': RA}
    o['settings'].update(kw.pop('set', {})); o.update(kw)
    if o['rom']['present'] is False: o['kit'] = 'none'
    return o
def host(i, store): return HOST % (json.dumps(dict({'fd.tour': '1', 'fd.menuTour': '1'}, **(store or {}))), json.dumps(i), KIT if i['kit'] == 'ready' else '', json.dumps(json.dumps(BINDS)))

class Menu:
    def __init__(self, b, w=853, h=480, d=3, store=None, **kw):
        self.ctx = b.new_context(viewport={'width': w, 'height': h}, device_scale_factor=d, has_touch=True); self.pg = self.ctx.new_page(); self.err = []
        self.pg.on('pageerror', lambda e: self.err.append(str(e))); self.pg.route('http://rom.local/**', route)
        self.pg.add_init_script(host(info(**kw), store)); self.pg.goto('file://' + ROOT + '/app/assets/menu/index.html'); self.pg.wait_for_timeout(250)
        self.W, self.H = self.js('__menu.size()')
    def js(self, s, a=None): return self.pg.evaluate(s, a) if a is not None else self.pg.evaluate(s)
    def rows(self): return self.js('__menu.rows()')
    def label(self): return self.js('__menu.rows()[__menu.sel()]')
    def pad(self, *ks):
        for k in ks: self.js('(k) => pad(k)', k)
    def pick(self, l):
        rs = self.rows()
        if l not in rs: return False
        i = rs.index(l)
        for _ in range(len(rs) + 2):
            if self.js('__menu.sel()') == i: return True
            self.pad('down')
        return False
    def go(self, *ls):
        for l in ls:
            if not self.pick(l): return False
            self.pad('ok')
        return True
    def texts(self):
        t = self.js("(() => { window.__textLog = []; refresh(); var t = window.__textLog; window.__textLog = null; return t.map(function (e) { return { s: String(e[0]), x: e[1], y: e[2] + 5, x1: e[1] + e[3], yb: e[2] + 10, ink: e[4] || 'white' }; }); })()")
        return [q for q in t if q['ink'] != 'shade']                       # DUAL's drop shadow
    def words(self): return [q['s'] for q in self.texts()]
    def calls(self): return self.js('__calls')
    def value(self, l): return self.js('__menu.values()')[self.rows().index(l)]
    def close(self): self.ctx.close()
def misfits(T, W, H):
    out = [t['s'] for t in T if t['x'] < 0 or t['x1'] > W or t['y'] < 0 or t['yb'] > H]
    over = [(a['s'], b['s']) for i, a in enumerate(T) for b in T[i + 1:] if min(a['x1'], b['x1']) - max(a['x'], b['x']) > 1 and min(a['yb'], b['yb']) - max(a['y'], b['y']) >= 1]
    return out, over

SCREENS = (('GBA 240x160', 480, 320, 1), ('Pocket S 2560x1440', 853, 480, 3), ('1080p', 960, 540, 2), ('Konkr 960x640', 640, 426, 1.5), ('4:3 640x480', 640, 480, 1), ('4:3 1280x960', 640, 480, 2), ('Duo both 1240x1080', 620, 540, 2),
           ('Duo tall 1350x1800', 540, 720, 2.5), ('phone landscape', 915, 412, 2.6), ('phone portrait', 412, 915, 2.6), ('very wide', 1200, 480, 1))
PATHS = [['Settings'], ['Settings', 'Picture'], ['Settings', 'Picture', 'Two-screen options'], ['Settings', 'Picture', '2D effects'], ['Settings', 'Picture', '3D view'], ['Settings', 'Picture', '3D view', 'Effects'], ['Settings', 'Gameplay'], ['Settings', 'Gameplay', 'Playtest codes'], ['Settings', 'Link panel'],
         ['Settings', 'Touch pad'], ['Settings', 'RetroAchievements'], ['Settings', 'Controller buttons']]
def page_check(m, name):
    bad = []; n = len(m.rows())
    for k in range(n):
        if m.js('__menu.rows()[__menu.sel()] == null'): bad.append((name, 'cursor on nothing')); break
        T = m.texts(); lab = m.label(); pl = m.js('__menu.plan()'); hs = [h for h in m.js('__menu.hits()') if h['w'] < m.W]
        o, v = misfits(T, m.W, m.H)
        if o or v: bad.append((name, lab, 'off the page', o[:2], 'over', v[:2]))
        if lab not in [h['label'] for h in hs] or not any(t['s'] == lab for t in T): bad.append((name, lab, 'picked but not shown'))
        if len({h['w'] for h in hs}) != 1: bad.append((name, lab, 'widths', {h['w'] for h in hs}))
        if any(h['x'] < 0 or h['x'] + h['w'] > m.W or h['y'] < 0 for h in hs): bad.append((name, lab, 'a button off the page'))
        if pl['y0'] + pl['blockH'] > (pl['lineY'] if pl['lines'] else pl['footY']): bad.append((name, lab, 'buttons over the lines'))
        hp = m.js('__menu.helps()[__menu.sel()]'); got = ' '.join(l[0] for l in pl['lines'])
        if name not in ('main', 'RetroAchievements', 'Controller buttons') and lab != 'Back' and (not hp or got != hp): bad.append((name, lab, 'line', hp, got))
        if name not in ('main', 'RetroAchievements') and len(pl['lines']) > 1: bad.append((name, lab, 'its line takes', len(pl['lines'])))
        if m.js('__menu.foot()') not in [t['s'] for t in T]: bad.append((name, lab, 'no foot'))
        if pl['lines'] and pl['lines'][-1][3] + 5 > pl['footY']: bad.append((name, lab, 'the lines on the foot', pl['lines'][-1][3], pl['footY']))
        m.pad('down')
    return bad

LINK = """
(function () { var st = %s; try { for (var k in st) if (localStorage.getItem('__set') == null) localStorage.setItem(k, st[k]); localStorage.setItem('__set', '1'); } catch (e) {} })();
function __u(s){ var b=atob(s), a=new Uint8Array(b.length); for(var i=0;i<b.length;i++) a[i]=b.charCodeAt(i); return a; }
window.__d = %s; window.__use = function (k) { var d = __u(__d[k]); window.__iw = d.subarray(0, 0x8000); window.__ew = d.subarray(0x8000, 0x48000); }; __use('play'); window.__calls = []; window.__over = false;
function __rd(a){ var r=a>>>24; if (r===3) return __iw[a & 0x7FFF]; if (r===2) return __ew[a & 0x3FFFF]; return 0; }
window.Native = { dual: function(){return true;}, version: function(){return '0.17';}, running: function(){return true;}, kit: function(){ return ''; }, devUsed: function(){ return false; }, paused: function(){ return false; },
  mem: function(spec){ var o=[]; spec.split(',').forEach(function(p){ var a=parseInt(p.split(':')[0],16), n=+(p.split(':')[1]||1); for(var i=0;i<n;i++){ var v=__rd(a+i); o.push((v<16?'0':'')+v.toString(16)); } }); return o.join(''); },
  rom: function(off,len){ var x=new XMLHttpRequest(); x.open('GET','http://rom.local/'+off+'/'+len,false); x.send(); return x.responseText; },
  overlay: function(){ return __over; }, close: function(){ __calls.push('close'); }, ff: function(){ return false; } };
"""
DUMPS = {'play': fu.HOME + '/mid/d/a.bin', 'ending': fu.HOME + '/ending.bin'}
def link_init(store): return LINK % (json.dumps(dict({'fd.tour': '1'}, **(store or {}))), json.dumps({k: b64(open(p, 'rb').read()[:0x48000]) for k, p in DUMPS.items()}))
def link(b, w=640, h=480, store=None):
    pg = b.new_page(viewport={'width': w, 'height': h}); pg.err = []; pg.on('pageerror', lambda e: pg.err.append(str(e))); pg.route('http://rom.local/**', route)
    pg.add_init_script(link_init(store)); pg.goto('file://' + ROOT + '/app/assets/link/index.html'); pg.wait_for_timeout(900); return pg
def finger(m, kind, x, y): m.js("([k, x, y]) => document.getElementById('c').dispatchEvent(new PointerEvent(k, { pointerType: 'touch', pointerId: 7, clientX: x, clientY: y, bubbles: true }))", [kind, x, y])
def touch(m, kind, x, y):
    m.js("""([k, x, y]) => { var c = document.getElementById('c'), t = new Touch({ identifier: 1, target: c, clientX: x, clientY: y }); c.dispatchEvent(new TouchEvent(k, { touches: k === 'touchend' ? [] : [t], bubbles: true })); }""", [kind, x, y])
def css(m, x, y):
    r = m.js("(() => { var c = document.getElementById('c').getBoundingClientRect(); return [c.left, c.top, c.width, c.height]; })()"); return r[0] + x * r[2] / m.W, r[1] + y * r[3] / m.H

with sync_playwright() as p:
    b = p.chromium.launch(args=['--allow-file-access-from-files', '--disable-web-security'])
    pg = b.new_page(); SIG = pg.evaluate(INK); pg.close()
    HALL = {'fd.hall': json.dumps([card(1, SIG, t=None, et=None, mt=None, pt=None, ab=None), card(2, SIG), card(3, SIG, dev=True)])}
    # ------------------------------------------------------------ 1. every page, every screen
    MAIN = {'launcher': ['Continue', 'Start game', 'Save states', 'Change ROM', 'Settings', 'Exit'], 'pause': ['Resume', 'Link panel', 'Save states', 'Achievements', 'Signed cards', 'Settings', 'Quit to title']}
    for name, w, h, d in SCREENS:
        bad = []; landed = []
        for mode in ('launcher', 'pause'):
            m = Menu(b, w, h, d, mode=mode, store=HALL, linkShown=False); r = m.rows()
            if r != MAIN[mode]: bad.append((mode, r))
            bad += [(mode,) + x for x in page_check(m, 'main')]
            if OUT: m.pg.screenshot(path='%s/%s %s.png' % (OUT, name.replace(':', 'x'), mode))
            for path in PATHS:
                m.js('(m) => show(m)', mode)
                if not m.go(*path): bad.append((mode, path, 'not found', m.rows())); continue
                r = m.rows()
                if path == ['Settings'] and len(r) > 8: bad.append((mode, 'SETTINGS has', len(r)))
                if r[-1] != 'Back': bad.append((mode, path, 'no Back last'))
                if m.js('__menu.heading()').split(' - ')[-1] != {'Two-screen options': 'Two-screen options'}.get(path[-1], path[-1]): bad.append((mode, path, m.js('__menu.heading()')))
                bad += [(mode,) + x for x in page_check(m, path[-1])]
                m.pad('back')
                if m.label() != path[-1]: landed.append((mode, path[-1], m.label()))
            if m.err: bad.append((mode, 'page error', m.err[:1]))
            m.close()
        check('1 %s: every page fits, one width, whole lines' % name, not bad, bad[:6]); check('1 %s: back lands on the row that opened the page' % name, not landed, landed[:4])

    # ------------------------------------------------------------ 2. rows that ask
    m = Menu(b, store=HALL); m.go('Start game'); t = m.words()
    check('2 START GAME over a CONTINUE asks: SURE?, and what stays', m.js('__menu.armed()') == {'label': 'Start game', 'line': 'Press again. Your saves stay'} and 'Sure?' in t and 'Press again. Your saves stay' in t and not m.calls(), (t, m.calls()))
    m.js("show('launcher')"); m.pick('Start game'); m.js("(pad('ok'), pad('ok'))"); check('2 a double tap is not an answer', not m.calls() and m.js('!!__menu.armed()'), m.calls())
    m.pg.wait_for_timeout(500); m.pad('ok'); check('2 pressed again, it starts', m.calls() == ['start false'], m.calls())
    m.js("show('launcher')"); m.pick('Start game'); m.pad('ok', 'down', 'up'); check('2 a move lets it go', m.label() == 'Start game' and not m.js('__menu.armed()'))
    m.pad('ok', 'back'); check('2 BACK lets it go', not m.js('__menu.armed()') and m.js('__menu.page()') == 'main' and m.label() == 'Start game')
    m.pad('ok'); m.pg.wait_for_timeout(5300); check('2 5 s lets it go', not m.js('__menu.armed()') and 'Sure?' not in m.words() and m.calls() == ['start false'], m.calls()); m.close()
    m = Menu(b, auto=False); m.go('Start game'); check('2 with no CONTINUE, START GAME starts at once', m.calls() == ['start false'] and 'Continue' not in m.rows(), m.calls()); m.close()
    m = Menu(b, mode='pause'); m.go('Settings', 'Gameplay', 'Reset game'); r = m.rows()
    check('2 RESET GAME asks', (m.js('__menu.armed()') or {}).get('label') == 'Reset game' and not m.calls() and 'App tour' not in r, (r, m.calls()))
    m.pg.wait_for_timeout(500); m.pad('ok'); check('2 and resets on the second press', m.calls() == ['reset'], m.calls()); m.close()
    m = Menu(b, rom={'present': False}, auto=False); r = m.rows(); t = m.words()
    check('2 no ROM: starts on PICK ROM', m.label() == 'Pick ROM' and r == ['Start game', 'Save states', 'Pick ROM', 'Settings', 'Exit'] and 'Pick your own Metroid Fusion ROM, Europe or USA' in t, (m.label(), r, t))
    m.go('Start game'); check('2 a dim row does nothing and says why', not m.calls() and m.js('__menu.toast()') == 'Pick your ROM first', (m.calls(), m.js('__menu.toast()'))); m.close()
    m = Menu(b); m.pad('up', 'up', 'down', 'down', 'left', 'right', 'left', 'right', 'back', 'ok'); check('2 the code hides the playtest codes, and its last A picks nothing', m.calls()[:1] == ['devUnlock=false'] and m.js('__menu.page()') == 'main' and not [c for c in m.calls() if c.startswith('start')], m.calls())
    m.go('Settings', 'Gameplay'); check('2 and their row is gone', 'Playtest codes' not in m.rows()); m.close()

    # ------------------------------------------------------------ 3. SCREEN LAYOUT
    for how, two, st, say, foot in (('panel', False, {}, 'One screen: the Link slides in', 'Single screen'), ('hinge', True, {}, 'Two screens: one for the Link', 'Dual screen'), ('external', True, {}, 'Two screens: one for the Link', '2nd display'),
                                    ('split', False, {}, 'The Link is where you set it', 'Split'), ('panel', True, {'useExternal': False}, 'Two screens, one turned off', 'Single screen'), ('alone', True, {'linkOn': False}, 'The Link panel is off', 'Link off'),
                                    ('external', True, {'layout': 'second'}, 'The Link has its own screen', '2nd display'), ('single', False, {'layout': 'second'}, 'No second screen found', 'One screen')):
        m = Menu(b, screens={'how': how, 'two': two}, set=st); f = m.js('__menu.foot()'); m.go('Settings', 'Picture'); hp = m.js('__menu.helps()[0]')
        check('3 %s %s: %s' % (how, st, say), f.endswith(' - ' + foot) and m.rows()[0] == 'Screen layout' and hp == say, (f, hp))
        check('3 %s %s: TWO-SCREEN OPTIONS' % (how, st), ('Two-screen options' in m.rows()) == (st.get('linkOn') is not False), m.rows()); m.close()
    m = Menu(b); m.go('Settings', 'Picture'); check('3 AUTO', m.value('Screen layout') == 'Auto')
    m.pad('right'); check('3 RIGHT: SINGLE SCREEN, saved, TWO-SCREEN OPTIONS gone', m.calls() == ['layout=single'] and m.value('Screen layout') == 'Single screen' and 'Two-screen options' not in m.rows() and m.js('__menu.helps()[0]') == 'The Link slides in', (m.calls(), m.rows()))
    m.pad('ok'); check('3 OK: SECOND SCREEN', m.calls()[-1] == 'layout=second' and m.value('Screen layout') == 'Second screen', m.calls())
    m.pad('right'); a = m.calls()[-1]; m.pad('left'); check('3 round to AUTO, and LEFT steps back', a == 'layout=auto' and m.calls()[-1] == 'layout=second', m.calls()); m.close()

    # ------------------------------------------------------------ 4. LINK PANEL's page, and the Link page
    m = Menu(b, mode='pause', store={'fd.opts': json.dumps({'guide': False, 'other': 5})}); m.go('Settings', 'Link panel'); r = m.rows()
    check("4 its rows and the Link page's own values", r == ['Link panel', 'Tab size', 'Guide', 'All rooms', 'Map zoom', 'Link tour', 'Back'] and m.js('__menu.values()')[:5] == ['On', 'Normal', 'Off', 'Off', 'X1'], (r, m.js('__menu.values()')))
    told = []
    for lab, want, k, v in (('Tab size', 'Large', 'tabSize', 1), ('Guide', 'On', 'guide', True), ('All rooms', 'On', 'reveal', True), ('Map zoom', 'X2', 'zoom', 2)):
        m.go(lab); o = m.js("JSON.parse(localStorage.getItem('fd.opts'))")
        check('4 %s: %s, kept and told to the Link page' % (lab, want), m.value(lab) == want and o[k] == v and o['other'] == 5 and m.calls()[-1] == 'tell ' + json.dumps({'opts': {k: v}}, separators=(',', ':')), (m.value(lab), o, m.calls()[-1:])); told.append({k: v})
    m.go('Link tour'); check('4 LINK TOUR: the Link page told, then the game', m.calls()[-2:] == ['tell {"tour":true}', 'resume'], m.calls()[-2:])
    m.go('Link panel'); n = len(m.calls()); check('4 off: linkOn=false, LINK TOUR gone', m.calls()[-1] == 'linkOn=false' and 'Link tour' not in m.rows(), m.calls()[-1:])
    m.go('Guide'); check('4 a dim one does nothing and says why', len(m.calls()) == n and m.js('__menu.toast()') == 'Turn the Link panel on first', (m.calls()[n:], m.js('__menu.toast()')))
    m.js('(() => { __info.linkShown = false; show("pause"); })()'); check('4 off, the pause menu has no LINK PANEL', 'Link panel' not in m.rows(), m.rows()); m.close()
    m = Menu(b, mode='pause', linkShown=False); m.go('Settings', 'Link panel', 'Link tour'); check('4 LINK TOUR with the Link put away: slides it in', m.calls()[-1] == 'showLink true', m.calls()); m.close()
    lp = link(b); H = lp.evaluate('__fu.size()[1]'); hs = []
    for v in (0, 1, 2): lp.evaluate('(v) => onMenu({ opts: { tabSize: v } })', v); hs.append(H - lp.evaluate('__fu.layout().tabY'))
    check('4 Link: TAB SIZE makes the tabs taller', hs == [14, 20, 25], hs)
    for t in told: lp.evaluate('(t) => onMenu({ opts: t })', t)
    o = lp.evaluate("JSON.parse(localStorage.getItem('fd.opts'))"); check('4 Link: takes and keeps every one', all(o[k] == v for t in told for k, v in t.items()) and lp.evaluate('__fu.opts().zoom') == 2, o)
    lp.evaluate("onMenu({ opts: { nonsense: 1 } })"); check('4 Link: a name it does not know is left out', 'nonsense' not in lp.evaluate('__fu.opts()'))
    labs = [x['label'] for x in lp.evaluate('__fu.buttons()') if x['y'] >= lp.evaluate('__fu.layout().tabY')]; check('4 Link: MAP, STATUS and FF, no BACK on a screen of its own', labs == ['MAP', 'STATUS', 'FF'], labs)
    lp.evaluate('__over = true'); lp.wait_for_timeout(150); bk = [x for x in lp.evaluate('__fu.buttons()') if x['label'] == 'BACK']
    if bk: lp.evaluate('(q) => __fu.tap(q.x + 3, q.y + 3)', bk[0])
    check('4 Link over the game: BACK closes it', len(bk) == 1 and lp.evaluate('__calls') == ['close'], (bk, lp.evaluate('__calls')))
    lp.evaluate('__over = false'); lp.evaluate("onMenu('{\"tour\":true}')"); lp.wait_for_timeout(150); q = lp.evaluate('_linkTour()'); check('4 Link: the tour, from its first step, though it was seen', q['step'] == 0 and q['shown'], q['step'])
    check('4 Link: no page errors', not lp.err, lp.err[:1]); lp.close()

    # ------------------------------------------------------------ 5. SIGNED CARDS
    C = lambda m: m.js('_cards()')
    for name, w, h, d in SCREENS:
        m = Menu(b, w, h, d, mode='pause', store=HALL); m.go('Signed cards'); bad = []
        for i in range(3):
            m.pg.wait_for_timeout(120); T = m.texts(); m.pg.wait_for_timeout(80); T = m.texts(); c = C(m); ws = [q['s'] for q in T]; o, v = misfits(T, m.W, m.H)
            if c['at'] != i or o or v or ('2026-12-0%d' % (3 - i)) not in ws or len(c['ink']) != 1: bad.append((i, c['at'], o[:2], v[:2], len(c['ink']), ws))
            if ('codes' in ' '.join(ws)) != (i == 0): bad.append((i, 'dev codes', ws))
            if ('E-tanks' in ws) == (i == 2): bad.append((i, 'an old card has no tanks', ws))
            f = c['box']['field']
            for k in c['ink']:
                if k[0] < f[0] or k[0] + k[2] > f[0] + f[2] + 0.01 or k[1] < f[1] or k[1] + k[3] > f[1] + f[3] + 0.01: bad.append((i, 'ink outside its field', k, f))
            if OUT and i == 0: m.pg.screenshot(path='%s/%s card.png' % (OUT, name.replace(':', 'x')))
            m.pad('right')
        check('5 %s: three cards, newest first, all in place' % name, not bad and C(m)['at'] == 2, bad[:3])
        m.pad('left', 'up', 'ok'); c = C(m); check('5 %s: DELETE asks' % name, c['armed'] and 'Sure?' in m.words() and c['msg'] == 'Press again to delete for good' and c['n'] == 3, c)
        m.pad('down', 'up'); m.js("(pad('ok'), pad('ok'))"); check('5 %s: a double tap deletes nothing' % name, C(m)['n'] == 3 and C(m)['armed'])
        m.pg.wait_for_timeout(450); m.pad('ok'); c = C(m); left = [x['date'] for x in m.js("JSON.parse(localStorage.getItem('fd.hall'))")]
        check('5 %s: pressed again it goes, the others stay' % name, c['n'] == 2 and c['msg'] == 'Card deleted' and not c['del'] and left == ['2026-12-01', '2026-12-03'], (c, left))
        if name.startswith('Pocket S'):
            m.pad('up', 'ok', 'down'); check('5 DOWN lets DELETE go', not C(m)['armed'] and not C(m)['del'])
            for i in range(2): m.pad('up', 'ok'); m.pg.wait_for_timeout(450); m.pad('ok')
            t = m.words(); check('5 the last one gone: says so, only BACK', C(m)['n'] == 0 and 'Back' in t and 'Delete' not in t and 'Card deleted' in t, t)
            m.pad('ok'); check('5 and the row is gone from the pause menu', m.js('__menu.page()') == 'main' and 'Signed cards' not in m.rows(), m.rows())
        check('5 %s: no page errors' % name, not m.err, m.err[:1]); m.close()
    lp = link(b, store=HALL); lp.evaluate("__use('ending')"); lp.wait_for_timeout(250); s = lp.evaluate('__fu.quiet().sig')
    lp.evaluate("localStorage.setItem('fd.hall', JSON.stringify(JSON.parse(localStorage.getItem('fd.hall')).slice(1)))")                      # the menu deletes the first, with the Link page up
    W, H = lp.evaluate('__fu.size()'); kx, ky = 640 / W, 480 / H                                                                               # 0.32: a tap on the field opens the big one, for the pen
    lp.wait_for_timeout(280); lp.mouse.click((s['x'] + 40) * kx, (s['y'] + 40) * ky); lp.wait_for_timeout(280); s = lp.evaluate('__fu.end().padBox')
    lp.mouse.move((s['x'] + 20) * kx, (s['y'] + 60) * ky); lp.mouse.down(); lp.mouse.move((s['x'] + 90) * kx, (s['y'] + 20) * ky, steps=8); lp.mouse.move((s['x'] + 190) * kx, (s['y'] + 50) * ky, steps=8); lp.mouse.up()
    q = [x for x in lp.evaluate('__fu.buttons()') if x['label'] == 'SAVE'][0]; lp.mouse.click((q['x'] + 9) * kx, (q['y'] + 9) * ky); hall = lp.evaluate("JSON.parse(localStorage.getItem('fd.hall'))")
    check('5 Link: signing adds a card and brings no deleted one back', [x['date'] for x in hall[:2]] == ['2026-12-02', '2026-12-03'] and len(hall) == 3 and all(k in hall[2] for k in ('et', 'mt', 'pt', 'ab')) and not lp.err, (len(hall), lp.err)); lp.close()
    m = Menu(b, 640, 426, 1.5, mode='pause', store={'fd.hall': json.dumps(json.loads(HALL['fd.hall'])[:1] + hall[2:])}); m.go('Signed cards'); c = C(m); f = c['box']['field']; k = c['ink'][0]                 # 0.32: a card of strokes, drawn inside its field; the one after it still has its picture
    n = m.js("""(f) => { var v = document.querySelectorAll('canvas'), n = 0; for (var c of v) { try { var x = c.getContext('2d'); if (!x) continue; var d = x.getImageData(0, 0, c.width, c.height).data; for (var i = 0; i < d.length; i += 4) if (d[i] === 248 && d[i + 1] === 248 && d[i + 2] === 248 && d[i + 3] === 255) n++; } catch (e) {} } return n; }""", f)
    check('5 a card of strokes: drawn in its field', len(c['ink']) == 1 and k[0] >= f[0] and k[1] >= f[1] and k[0] + k[2] <= f[0] + f[2] and k[1] + k[3] <= f[1] + f[3] and n > 60 and not m.err, (c['ink'], f, n, m.err[:1]))
    if OUT: m.pg.screenshot(path=OUT + '/card strokes.png')
    m.pad('right'); m.pg.wait_for_timeout(100); check('5 and the older one, a picture', len(C(m)['ink']) == 1, C(m)['ink']); m.close()

    # ------------------------------------------------------------ 6. touch
    m = Menu(b, 640, 426, 1.5, store=HALL); m.go('Settings', 'Controller buttons'); check('6 CONTROLLER BUTTONS scrolls here', m.js('__menu.plan().scroll'))
    h = m.js('__menu.hits()')[3]; x, y = css(m, h['x'] + h['w'] / 2, h['y'] + h['h'] / 2); finger(m, 'pointerdown', x, y); touch(m, 'touchstart', x, y)
    for k in range(1, 12): finger(m, 'pointermove', x, y - 14 * k); touch(m, 'touchmove', x, y - 14 * k)
    for k in range(1, 6): touch(m, 'touchmove', x, y - 154 - 30 * k)
    finger(m, 'pointerup', x, y - 300); top = m.js('__menu.hits()')[0]['label']; m.pg.wait_for_timeout(300); v = m.js('__menu.values()')
    check('6 a drag up scrolls, presses nothing, and stays there', top != 'UP' and m.js('__menu.hits()')[0]['label'] == top and 'Press a button' not in v, (top, m.js('__menu.hits()')[0]['label']))
    m.js("show('launcher')"); m.go('Settings', 'Picture'); n = len(m.calls()); h = [q for q in m.js('__menu.hits()') if q['label'] == 'Picture shape'][0]
    x, y = css(m, h['x'] + 8, h['y'] + h['h'] / 2); finger(m, 'pointerdown', x, y); mid = len(m.calls()); finger(m, 'pointerup', x, y); check('6 a tap acts as the finger lifts', mid == n and m.calls()[n:] == ['aspect=3:2'], m.calls()[n:])
    m.go('Screen layout'); h = [q for q in m.js('__menu.hits()') if q['label'] == 'Screen layout'][0]; x, y = css(m, h['x'] + 8, h['y'] + h['h'] / 2); finger(m, 'pointerdown', x, y); finger(m, 'pointerup', x, y)
    check('6 the left of a setting steps back', m.calls()[-2:] == ['layout=single', 'layout=auto'], m.calls()[-2:]); check('6 no page errors', not m.err, m.err[:1]); m.close()

    # ------------------------------------------------------------ 7. no size: each page in a frame, so it really has none
    for which in ('menu', 'link'):
        pg = b.new_page(viewport={'width': 900, 'height': 900}); err = []; pg.on('pageerror', lambda e: err.append(str(e))); pg.set_default_timeout(8000); pg.route('http://rom.local/**', route)
        pg.add_init_script(host(info(), HALL) if which == 'menu' else link_init(None)); html = os.path.join(tempfile.mkdtemp(), 'frame.html')
        open(html, 'w').write('<body style="margin:0"><iframe id=f style="border:0;width:0;height:0" src="file://%s/app/assets/%s/index.html"></iframe>' % (ROOT, which)); bad = []
        try:
            pg.goto('file://' + html); pg.wait_for_timeout(400); fr = pg.frames[1]
            for w, h in ((0, 0), (0, 300), (300, 0), (1, 300), (300, 1), (0, 0), (640, 480), (0, 0), (412, 800)):
                pg.evaluate('([w, h]) => { var f = document.getElementById("f"); f.style.width = w + "px"; f.style.height = h + "px"; }', [w, h]); pg.wait_for_timeout(200)
                W, H, iw = fr.evaluate('() => [document.getElementById("c").width, document.getElementById("c").height, innerWidth]')
                if iw != w or not (0 < W <= 2400 and 0 < H <= 2400): bad.append((w, h, 'page', W, H, iw))
                if w >= 400 and abs(W / H - w / h) > 0.03: bad.append((w, h, 'not its shape again', W, H))
        except Exception as e: bad.append(str(e)[:160])
        check('7 the %s page at 0 x 0 and slivers: still answering, and its shape again after' % which, not bad and not err, (bad, err[:1])); pg.close()
    # ------------------------------------------------------------ 8. the launcher's tour in the ROM's letters
    for name, w, h, d in SCREENS:
        bad = []
        for kw in ({}, {'auto': False}):
            m = Menu(b, w, h, d, store={'fd.menuTour': ''}, **kw); m.js('(_menuTourReset(), show("launcher"))'); t = m.js('_menuTour()')
            if not t['on']: bad.append('no tour'); m.close(); continue
            for i, s in enumerate(t['steps']):
                m.js('(i) => _menuTourGo(i)', i); c = m.js('_menuTour()')['card']; k, f = c['card'], c['frame']
                if c['title'] != s[0] or k['x'] < 0 or k['y'] < 0 or k['x'] + k['w'] > m.W or k['y'] + k['h'] > m.H: bad.append((s[0], 'card', k))
                if f and not (k['x'] + k['w'] <= f['x'] - 3 or f['x'] + f['w'] + 3 <= k['x'] or k['y'] + k['h'] <= f['y'] - 3 or f['y'] + f['h'] + 3 <= k['y']): bad.append((s[0], 'card over its frame', k, f))
                if k['y'] + 18 + len(c['lines']) * c['lh'] - 3 > min(q['y'] for q in c['buttons']): bad.append((s[0], 'lines', len(c['lines'])))
            if m.err: bad.append(m.err[:1])
            m.close()
        check('8 %s: every card of the tour on the screen and clear of its frame' % name, not bad, bad[:4])
    # ------------------------------------------------------------ 9. the 3D view's effects
    FX = [('Light and glow', 'fxLight'), ('Living liquids', 'fxLiquid'), ('Shadows', 'fxShadow'), ('Vapor and dust', 'fxAir'), ('Clean edges', 'fxClean')]
    m = Menu(b, mode='pause'); m.go('Settings', 'Picture', '3D view'); check('9 all on at first', m.value('Effects') == 'On', m.value('Effects'))
    m.go('Effects'); r = m.rows(); check('9 its rows', r == [f[0] for f in FX] + ['Show FPS', 'Back'] and m.js('__menu.values()')[:5] == ['On'] * 5, (r, m.js('__menu.values()')))
    for i, (lab, k) in enumerate(FX):
        m.go(lab); check('9 %s off: its own setting' % lab, m.calls()[-1] == k + '=false' and m.value(lab) == 'Off' and len(m.calls()) == i + 1, m.calls())
        m.pad('back'); v = m.value('Effects'); check('9 and the 3D page says so', m.label() == 'Effects' and v == ('%d of 5' % (4 - i) if i < 4 else 'Off'), (m.label(), v)); m.pad('ok')
    m.go('Shadows'); check('9 on again', m.calls()[-1] == 'fxShadow=true' and m.value('Shadows') == 'On', m.calls()[-1:])
    m.go('Show FPS'); check('9 SHOW FPS is the PICTURE page\'s own', m.calls()[-1] == 'stats=true' and not m.err, (m.calls()[-1:], m.err[:1])); m.close()
    FX2 = [(n, k.replace('fx', 'fx2')) for n, k in FX]
    m = Menu(b, mode='pause'); m.go('Settings', 'Picture'); check('9 2D: off at first, wide on', m.value('2D effects') == 'Off' and m.value('Wide picture') == 'On', (m.value('2D effects'), m.value('Wide picture')))
    m.go('Wide picture'); check('9 WIDE PICTURE off', m.calls()[-1] == 'wide2d=false' and m.value('Wide picture') == 'Off', m.calls()[-1:]); m.go('Wide picture'); check('9 and on', m.calls()[-1] == 'wide2d=true', m.calls()[-1:])
    m.go('2D effects'); r = m.rows(); check('9 2D: its rows', r == [f[0] for f in FX2] + ['Show FPS', 'Back'] and m.js('__menu.values()')[:5] == ['Off'] * 5, (r, m.js('__menu.values()')))
    for i, (lab, k) in enumerate(FX2):
        m.go(lab); check('9 2D: %s on: its own setting' % lab, m.calls()[-1] == k + '=true' and m.value(lab) == 'On', m.calls()[-1:])
        m.pad('back'); v = m.value('2D effects'); check('9 2D: and the PICTURE page says so', m.label() == '2D effects' and v == ('%d of 5' % (i + 1) if i < 4 else 'On'), (m.label(), v)); m.pad('ok')
    m.pad('back'); m.go('3D view'); check('9 2D: the 3D view\'s own are left alone', m.value('Effects') == 'On' and not m.err, (m.value('Effects'), m.err[:1])); m.close()

    # ------------------------------------------------------------ 10. the 3D view's cameras
    def cams(m, key, n):
        o = []
        for _ in range(n): m.pad(key); o.append((m.value('Camera'), m.calls()[-1]))
        return o
    say = lambda l: [(c.capitalize(), 'cam3d=' + c) for c in l.split()]; CODE = ('up', 'up', 'down', 'down', 'left', 'right', 'left', 'right', 'back', 'ok')
    for mode in ('launcher', 'pause'):
        m = Menu(b, mode=mode, set={'devUnlock': False, 'cam3d': 'tilt'}); m.go('Settings', 'Picture', '3D view'); m.go('Camera'); r = cams(m, 'right', 2) + cams(m, 'left', 3)
        check('10 %s, locked: TILT and LOW only' % mode, r == say('tilt low tilt low tilt') and not m.err, (r, m.err[:1])); m.close()
    m = Menu(b, set={'devUnlock': False, 'cam3d': 'tilt'}); m.pad(*CODE); check('10 the code unlocks', m.calls()[:1] == ['devUnlock=true'] and m.js('__menu.toast()') == 'Codes and cameras unlocked', (m.calls(), m.js('__menu.toast()')))
    m.go('Settings', 'Picture', '3D view', 'Camera'); n = len(m.calls()); r = [(m.value('Camera'), m.calls()[-1])] + cams(m, 'right', 4) + cams(m, 'left', 2)
    check('10 unlocked: all five, both ways', r == say('diorama low far hero tilt hero far') and not m.err, (r, m.err[:1])); m.close()
    b.close()
print('RESULT', ('PASS (%d checks)' % npass) if not fails else 'FAIL %d of %d: ' % (len(fails), len(fails) + npass) + '; '.join(fails[:12]))
sys.exit(1 if fails else 0)
