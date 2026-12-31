"""buttonstest.py DESCRIBE.json - SETTINGS > CONTROLLER BUTTONS in headless Chromium, fed the list Keymap.describe gives for the
defaults (KeymapTest writes it). The rows are the functions in Keymap's order, a COMBOS heading, the COMBO KEY and the combos; a row's value is
its keys joined ' / ' or None; choosing a row asks Host.rebind with its Keymap row (a heading never counts); BACK while waiting cancels;
onRebind(-1) and (-2) say Not changed; BACK TO DEFAULTS asks Host.resetBinds. No ROM needed (the menu's stand-in look)."""
import json, os, sys
from playwright.sync_api import sync_playwright
TOURS_SEEN = "try { localStorage.setItem('fd.tour', '1'); localStorage.setItem('fd.menuTour', '1'); } catch (e) {}\n"   # 0.12: both app tours marked seen (DUAL PLAYBOOK 14)
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
binds = json.load(open(sys.argv[1]))
fails = []
def ck(ok, what):
    print(('ok    ' if ok else 'FAIL  ') + what)
    if not ok: fails.append(what)
info = json.dumps({'version': '0.12', 'mode': 'pause', 'rom': {'present': False}, 'kit': 'none', 'auto': True, 'controller': True,
                   'settings': {'touch': 'auto'}, 'slots': [], 'screens': {}, 'linkShown': True})
init = """window.__calls = []; window.__binds = %s;
window.Host = { info: function(){ return %s; }, binds: function(){ return JSON.stringify(__binds); }, set: function(k, v){ __calls.push(['set', k, v]); },
  rebind: function(i){ __calls.push(['rebind', i]); }, cancelRebind: function(){ __calls.push(['cancel']); }, resetBinds: function(){ __calls.push(['reset']); },
  thumb: function(){ return ''; }, resume: function(){}, showLink: function(){} };""" % (json.dumps(binds), json.dumps(info))
with sync_playwright() as p:
    b = p.chromium.launch(args=['--allow-file-access-from-files'])
    pg = b.new_page(viewport={'width': 720, 'height': 480}); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.add_init_script(TOURS_SEEN + init)
    pg.goto('file://' + ROOT + '/app/assets/menu/index.html'); pg.wait_for_timeout(500)
    def walk(label):
        rows = pg.evaluate('__menu.rows()'); i = rows.index(label); n = 0
        while pg.evaluate('__menu.sel()') != i and n < 80: pg.evaluate("pad('down')"); n += 1
        pg.evaluate("pad('ok')"); pg.wait_for_timeout(50)
    walk('Settings'); walk('Controller buttons')
    ck(pg.evaluate('__menu.page()') == 'buttons', 'on the buttons page')
    rows, vals = pg.evaluate('__menu.rows()'), pg.evaluate('__menu.values()')
    # the list as the page should show it: a heading before the COMBO KEY
    want, wantv = [], []
    for x in binds:
        if x.get('head'): want.append(None); wantv.append('#' + x['head'][0] + x['head'][1:].lower())
        want.append(x['name']); wantv.append(' / '.join(x['keys']) if x['keys'] else 'None')
    want += ['Back to defaults', 'Back']; wantv += ['', '']
    ck(rows == want, 'rows in Keymap order with the COMBOS heading: %s' % rows)
    ck(vals == wantv, 'values: %s' % vals)
    ck(vals[rows.index('B')] == 'B / KEY Z' and vals[rows.index('REWIND')] == 'None' and vals[rows.index('COMBO KEY')] == 'L3'
       and vals[rows.index('FAST FORWARD', rows.index('COMBO KEY'))] == 'L3 & R1', 'B / KEY Z, REWIND None, COMBO KEY L3, the FAST combo L3 & R1')
    # choosing rows: the Keymap row, never counting the heading
    for name, start, row in (('B', 0, 4), ('REWIND', 0, 21), ('COMBO KEY', 0, 22), ('SAVE SLOT 1', 0, 23), ('FAST FORWARD', rows.index('COMBO KEY'), 26)):
        pg.evaluate('window.__calls = []')
        i = rows.index(name, start); n = 0
        while pg.evaluate('__menu.sel()') != i and n < 80: pg.evaluate("pad('down')"); n += 1
        pg.evaluate("pad('ok')"); pg.wait_for_timeout(30)
        c = pg.evaluate('__calls'); v = pg.evaluate('__menu.values()')[i]; t = pg.evaluate('__menu.toast()')
        ck(c == [['rebind', row]] and v == 'Press a button', '%s asks rebind(%d): %s, shows %r, toast %r' % (name, row, c, v, t))
        if row > 22: ck(t == 'Press the button to use with L3', '%s: the toast says which key to press with L3' % name)
        if row == 22: ck(t == 'Press the new combo key', 'COMBO KEY: its toast')
        pg.evaluate("pad('back')"); pg.wait_for_timeout(30)
        c = pg.evaluate('__calls'); v = pg.evaluate('__menu.values()')[i]
        ck(c[-1:] == [['cancel']] and v == wantv[i] and pg.evaluate('__menu.page()') == 'buttons', '%s: BACK cancels and stays on the page (%s)' % (name, v))
    # the app's answers
    pg.evaluate('onRebind(-1)'); ck(pg.evaluate('__menu.toast()') == 'Not changed', 'onRebind(-1): Not changed')
    pg.evaluate('onRebind(-2)'); ck(pg.evaluate('__menu.toast()') == 'Not changed: that is the combo key', 'onRebind(-2): the combo key')
    pg.evaluate("__binds[4].keys = ['R3']; onRebind(4)")
    ck(pg.evaluate('__menu.values()')[rows.index('B')] == 'R3', 'onRebind(4) reads the list again')
    pg.evaluate('window.__calls = []'); walk('Back to defaults')
    ck(pg.evaluate('__calls') == [['reset']] and pg.evaluate('__menu.toast()') == 'Defaults restored', 'BACK TO DEFAULTS asks resetBinds')
    ck(not errs, 'page errors %s' % errs)
    b.close()
print('RESULT', 'PASS' if not fails else 'FAIL %d: ' % len(fails) + '; '.join(fails))
sys.exit(1 if fails else 0)
