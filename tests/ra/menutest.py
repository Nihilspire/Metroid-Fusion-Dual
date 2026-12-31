#!/usr/bin/env python3
"""tests/ra/menutest.py [ROM] [OUT] - RetroAchievements in the menus (0.12, Dual Playbook 13), in headless Chromium with a
stand-in Host and the ROM's own font and windows (fusgfx.js reads them through Host.rom, as the app does). Fire Emblem
Dual 0.43's tests/ra/menutest.py for this menu. Checked:
  - every letter Ra.plain lets through (capitals, digits and - . : ' % + ? > < , ! = & /), and the menu's ^, has a glyph
    in this game's font;
  - the pause menu's Achievements row (under Save states, only while a set is loaded); Settings' RetroAchievements row
    (before Back, On / Off, left and right don't switch it; none without RA); rcheevos and its licence in its page's foot (0.17);
  - the RetroAchievements page in each state MainActivity.raJson gives (off, not logged in, logging in, failed, token
    expired, logged in with a set, fetching, no set, RA's stand-in for a ROM not tested with the set, could not load):
    its rows and what they call, its lines, all on the screen and inside its window;
  - the Achievements page from tests/ra/jvm's saved list (run tests/ra/jvm/jvm.sh first), with made-up badge pictures
    as file:// URLs, as the app gives them: the groups in rc_client's order, the summary, every row's words within the
    list, the pictures placed and loaded, the pad (rows, groups, wrapping through Back), a tap on a row, a finger's
    drag, Back to the row it came from;
  - Ra.say's lines as toasts (none on the RetroAchievements page, long ones shortened);
  - at seven shapes (3:2, 4:3, 16:9, portrait, very wide, square, the Retroid Pocket Duo's lower screen): every word
    inside the screen, none over another, none with a letter the font hasn't got.
OUT (default ~/fusion-ra/menu) gets screenshots in the ROM's font and windows: game art, keep them on the PC (never in
chat or on a published page). The badges are made up."""
import base64, json, os, struct, sys, zlib
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HOME = os.path.expanduser('~')
ARGS = [a for a in sys.argv[1:] if not a.startswith('--')]
ROM = ARGS[0] if ARGS else HOME + '/fusion-work/rom.gba'
OUT = ARGS[1] if len(ARGS) > 1 else HOME + '/fusion-ra/menu'
PICS = OUT + '/pics'
os.makedirs(PICS, exist_ok=True)
rom = open(ROM, 'rb').read()
RA_LETTERS = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 -.:'%+?><,!=&/")   # Ra.plain's
TOURS_SEEN = "try { localStorage.setItem('fd.tour', '1'); localStorage.setItem('fd.menuTour', '1'); } catch (e) {}\n"
fails = checks = 0


def check(ok, what):
    global fails, checks
    checks += 1
    fails += not ok
    print(('PASS ' if ok else 'FAIL ') + what, flush=True)


def png(path, seed):
    """A made-up 64 x 64 picture: rings in two colours (nothing of RA's or the game's)."""
    rows = b''
    for y in range(64):
        rows += b'\0' + b''.join(bytes(((seed * 40 + 60) & 255, (x * 4) & 255, 200 - (seed * 30 & 127))) if ((x - 32) ** 2 + (y - 32) ** 2) // 90 % 2
                                 else bytes((30, 40 + seed * 20 & 255, 90)) for x in range(64))
    def chunk(t, d): return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    open(path, 'wb').write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 64, 64, 8, 2, 0, 0, 0))
                           + chunk(b'IDAT', zlib.compress(rows)) + chunk(b'IEND', b''))


# the Achievements list: the JVM test's (Ra.achievementsJson) with made-up pictures as file:// URLs, a long one and one
# unlocked long ago added (in the letters Ra.plain gives)
LIST = json.load(open(HOME + '/fusion-ra/jvm/list_almost.json', encoding='utf-8'))
for i, r in enumerate(LIST['list']):
    if r['badge']:
        r['badge'] = 'file://%s/b%d.png' % (PICS, i)
        png('%s/b%d.png' % (PICS, i), i)
LIST['icon'] = 'file://%s/icon.png' % PICS
png(PICS + '/icon.png', 7)
LIST['list'].insert([r['b'] for r in LIST['list']].index(3), {'b': 1, 'id': 900099, 'pts': 25, 'title': 'A VERY LONG TITLE THAT GOES ON PAST THE LINE IT IS IN',
                     'desc': 'A DESCRIPTION LONG ENOUGH TO NEED THREE LINES OR MORE ON THE SMALLEST SCREEN THE MENU IS DRAWN ON, '
                             'AND CUT AT THE END IF IT RUNS PAST THEM ALL', 'prog': '', 'pct': 0, 'time': 0, 'type': 3, 'rarity': 0.5,
                     'badge': 'file://%s/b0.png' % PICS})
LIST['list'].append({'b': 2, 'id': 900098, 'pts': 10, 'title': 'UNLOCKED LONG AGO', 'desc': "FROM AN EARLIER SESSION, THE SERVER'S TIME",
                     'prog': '', 'pct': 0, 'time': 1767268800, 'type': 0, 'rarity': 12.34, 'badge': 'file://%s/b1.png' % PICS})
LIST['total'] += 2
LIST['unlocked'] += 1

STANDIN_WHY = "RETROACHIEVEMENTS HASN'T TESTED ITS SET WITH THIS ROM."
BASE = {'loading': False, 'noSet': False, 'noSetWhy': '', 'gameErr': '', 'game': '', 'unlocked': '', 'total': ''}
USER = dict(BASE, on=True, user='TESTUSER', points='1234', saved='TESTUSER', state='in', err='')
RA_STATES = {   # as MainActivity.raJson gives them: RA's words through Ra.plain
    'off':      dict(BASE, on=False, user='', points='', saved='', state='none', err=''),
    'nologin':  dict(BASE, on=True, user='', points='', saved='', state='none', err=''),
    'busy':     dict(BASE, on=True, user='', points='', saved='TESTUSER', state='busy', err=''),
    'failed':   dict(BASE, on=True, user='', points='', saved='', state='failed', err='INVALID USER/PASSWORD COMBINATION. PLEASE TRY AGAIN'),
    'expired':  dict(BASE, on=True, user='', points='', saved='', state='none', err='THE ACCESS TOKEN HAS EXPIRED. PLEASE LOG IN AGAIN.'),
    'set':      dict(USER, game="MOCK SET, NOT RA'S", unlocked='2', total='7'),
    'loading':  dict(USER, loading=True),
    'noset':    dict(USER, noSet=True, noSetWhy='RETROACHIEVEMENTS HAS NO SET FOR THIS ROM.'),
    'standin':  dict(USER, noSet=True, noSetWhy=STANDIN_WHY),
    'gameerr':  dict(USER, gameErr='NO RESPONSE FROM THE SERVER, IT MIGHT BE DOWN FOR MAINTENANCE'),
    'absent':   None,   # no RetroAchievements in the app: no rows for it
}
SAYS = {'off': ('NOT LOGGED IN', 'OFF: NOTHING IS SENT TO RETROACHIEVEMENTS.ORG.'),
        'nologin': ('NOT LOGGED IN', 'SOFTCORE ONLY. YOUR NAME, UNLOCKS AND THE GAME YOU PLAY GO TO RETROACHIEVEMENTS.ORG.'),
        'busy': ('LOGGING IN AS TESTUSER...',), 'failed': ('COULD NOT LOG IN: INVALID USER/PASSWORD COMBINATION.',),
        'expired': ('THE ACCESS TOKEN HAS EXPIRED. PLEASE LOG IN AGAIN.',),
        'set': ('LOGGED IN AS TESTUSER - 1234 POINTS', "MOCK SET, NOT RA'S: 2 OF 7 UNLOCKED"),
        'loading': ('FETCHING THE ACHIEVEMENTS...',), 'noset': ('RETROACHIEVEMENTS HAS NO SET FOR THIS ROM.',),
        'standin': (STANDIN_WHY,), 'gameerr': ('NO ACHIEVEMENTS THIS GAME: NO RESPONSE FROM THE SERVER',)}


def init(mode, ra):
    return TOURS_SEEN + """
var S = {aspect:'3:2',bezels:true,integer:false,colorfix:true,touch:'auto',padOpacity:70,split:'auto',swap:false,side:false,useExternal:true,
  layout:'second',skipLauncher:false,audio:true,overclock:true,rewind:true,dev3d:true,cam3d:'tilt'};
window.__calls = []; window.RA = %s; window.LIST = %s;
window.Host = { info: function () { var o = {version:'0.17', mode:%s, rom:{present:true,ok:true,crc:'974e46ab',name:'rom.gba'}, kit:'none', auto:true,
    settings:S, screens:{how:'hinge'}, linkShown:true, slots:[{n:1,time:Date.now()-3600e3},{n:2,time:0},{n:3,time:0},{n:4,time:0}]};
    if (RA) o.ra = RA; return JSON.stringify(o); },
  rom: function (o, l) { var x = new XMLHttpRequest(); x.open('GET', 'http://rom.local/' + o + '/' + l, false); x.send(); return x.responseText; },
  thumb: function () { return ''; }, set: function (k, v) { S[k] = v === 'true' ? true : v === 'false' ? false : v; },
  binds: function () { return '[]'; }, rebind: function () {}, resume: function () { __calls.push('resume'); }, start: function () {}, quit: function () {},
  reset: function () {}, showLink: function () {}, pickRom: function () {}, save: function () { return true; }, load: function () { return true; },
  exit: function () {},
  raOn: function (v) { __calls.push('raOn ' + v); RA.on = !!v; }, raLogin: function () { __calls.push('raLogin'); },
  raLogout: function () { __calls.push('raLogout'); }, raList: function () { return RA && RA.game ? JSON.stringify(LIST) : 'null'; } };
""" % (json.dumps(ra), json.dumps(LIST), json.dumps(mode))


# The words the menu draws (rowText's test log: the word, where, its width, its ink; the letters are rows y+5 to y+9),
# a missing-glyph probe, the page drawn again on demand.
PROBE = """
() => {
  window.__noGlyph = function (chars) {
    var c = document.createElement('canvas'); c.width = 16; c.height = 8;
    var x = c.getContext('2d'), out = '';
    for (var i = 0; i < chars.length; i++) {
      if (chars[i] === ' ') continue;
      x.clearRect(0, 0, 16, 8); FG.text(x, chars[i], 1, 1, '#ffffff');
      var d = x.getImageData(0, 0, 16, 8).data, any = false;
      for (var k = 3; k < d.length; k += 4) if (d[k]) { any = true; break; }
      if (!any) out += chars[i];
    }
    return out;
  };
  window.__draw = function () {
    window.__textLog = []; refresh(); var t = window.__textLog; window.__textLog = null;
    return t.map(function (e) { return { s: String(e[0]), x: e[1], y: e[2] + 5, x1: e[1] + e[3], yb: e[2] + 10, ink: e[4] || 'white' }; });
  };
}
"""


def route(r):
    u = r.request.url.split('/')
    off, ln = int(u[3]), int(u[4])
    r.fulfill(status=200, content_type='text/plain', headers={'Access-Control-Allow-Origin': '*'}, body=base64.b64encode(rom[off:off + ln]).decode())


def open_menu(b, vw, vh, mode, ra):
    ctx = b.new_context(viewport={'width': vw, 'height': vh}, has_touch=True); pg = ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.route('http://rom.local/**', route)
    pg.add_init_script(init(mode, ra))
    pg.goto('file://%s/app/assets/menu/index.html' % ROOT); pg.wait_for_timeout(500)
    pg.evaluate(PROBE)
    return ctx, pg, errs
def pad(pg, k): pg.evaluate("pad('%s')" % k); pg.wait_for_timeout(15)
def st(pg): return pg.evaluate('_achState()')
def calls(pg): return pg.evaluate('__calls.splice(0)')
def texts(pg): return pg.evaluate('__draw()')
def widths(pg, ss): return pg.evaluate('(a) => a.map(function (s) { return FG.width(s); })', ss)
def tap_at(pg, x, y):
    """A click at the menu's game pixel (x, y), through the canvas's place on the screen."""
    cx, cy = pg.evaluate('(a) => { var c = document.getElementById("c"), b = c.getBoundingClientRect(); return [b.left + a[0] * b.width / c.width, b.top + a[1] * b.height / c.height]; }', [x, y])
    pg.mouse.click(cx, cy)
def to_row(pg, label):
    """Down to the row labelled `label` on the page shown (notes are skipped as the pad skips them), then OK."""
    s = st(pg)
    if label not in s['rows0']: return False
    for _ in range(len(s['rows0']) + 1):
        s = st(pg)
        if s['rows0'][s['sel0']] == label: break
        pad(pg, 'down')
    pad(pg, 'ok'); pg.wait_for_timeout(120)
    return True
def fits(T, W, H, missing):
    """Every word inside the screen, none over another (letters' rows overlapping by 3 or more and columns by more than
    1), and none with a letter the font hasn't got."""
    out = [t['s'] for t in T if t['x'] < 0 or t['x1'] > W or t['y'] < 0 or t['yb'] > H]
    over = [(a['s'], b['s']) for i, a in enumerate(T) for b in T[i + 1:]
            if min(a['x1'], b['x1']) - max(a['x'], b['x']) > 1 and min(a['yb'], b['yb']) - max(a['y'], b['y']) >= 3]
    font = [t['s'] for t in T if set(t['s'].upper()) & set(missing)]
    return out, over, font
def shot(pg, name): pg.screenshot(path='%s/%s.png' % (OUT, name))


SIZES = ((720, 480, '3x2'), (640, 480, '4x3'), (854, 480, '16x9'), (480, 854, 'portrait'), (1280, 400, 'very_wide'),
         (600, 600, 'square'), (1240, 1080, 'duo_lower'))
with sync_playwright() as p:
    b = p.chromium.launch(args=['--allow-file-access-from-files', '--disable-web-security'])
    # ---------------------------------------------------------------- the font: every letter RA's words can have
    ctx, pg, errs = open_menu(b, 720, 480, 'pause', RA_STATES['set'])
    check(pg.evaluate('!!FG.ok'), 'the ROM\'s font loaded')
    MISSING = pg.evaluate('(s) => __noGlyph(s)', ''.join(sorted(RA_LETTERS)) + '^')
    check(not MISSING, 'every letter Ra.plain lets through, and ^, has a glyph in this game\'s font (missing: %r)' % MISSING)
    # every printable letter the font hasn't got (FG.text draws capitals): a word with one draws a gap
    MISSING = pg.evaluate('(s) => __noGlyph(s)', ''.join(chr(c) for c in range(33, 127)).upper())
    print('  not in the font: %s' % MISSING)
    ctx.close()

    for vw, vh, sz in SIZES:
        # ---------------------------------------------------------------- the rows, Settings, the RetroAchievements page per state
        for stn, ra in RA_STATES.items():
            ctx, pg, errs = open_menu(b, vw, vh, 'pause', ra)
            s = st(pg); W, H = s['W'], s['H']
            rows = s['rows0']
            if stn == 'set':
                check(rows[:3] == ['Resume', 'Save states', 'Achievements'], f'{sz}: pause menu, Achievements under Save states ({rows[:4]})')
                T = texts(pg); out, over, font = fits(T, W, H, MISSING); over = [o for o in over if o[0] != o[1]]       # DUAL over its own shadow
                check(not out and not over and not font, f'{sz}: the pause menu fits {out} {over} {font}')
                shot(pg, f'{sz}_pause')
            else:
                check('Achievements' not in rows, f'{sz} {stn}: no Achievements row without a set')
            to_row(pg, 'Settings')
            s = st(pg); rows = s['rows0']
            if ra is None:
                check('RetroAchievements' not in rows and rows[-2:] == ['Controller buttons', 'Back'], f'{sz}: no RetroAchievements, no row ({rows})')
                check(not errs, f'{sz} {stn}: no page errors {errs}')
                ctx.close(); continue
            i = rows.index('RetroAchievements') if 'RetroAchievements' in rows else -1
            check(i >= 0 and rows[i + 1] == 'Back' and s['values'][i] == ('On' if ra['on'] else 'Off'),
                  f'{sz} {stn}: Settings has RetroAchievements {s["values"][i] if i >= 0 else "-"} before Back')
            while st(pg)['rows0'][st(pg)['sel0']] != 'RetroAchievements': pad(pg, 'down')
            pad(pg, 'left'); pad(pg, 'right')
            check(calls(pg) == [] and st(pg)['page'] == 'settings', f'{sz} {stn}: left and right on its row change nothing')
            if stn == 'off':
                # Settings, every row drawn on the way down through them (scrolling where it must), every frame fitting
                bad, drawn, k0 = [], set(), st(pg)['sel0']
                for _ in range(len(rows)):
                    T = texts(pg); out, over, font = fits(T, W, H, MISSING)
                    bad += out + over + font
                    drawn |= {t['s'] for t in T}
                    pad(pg, 'down')
                while st(pg)['sel0'] != k0: pad(pg, 'down')
                check(not bad and all(r in drawn for r in rows),
                      f'{sz}: Settings fits, every row drawn {bad} {[r for r in rows if r not in drawn]}')
                shot(pg, f'{sz}_settings')
                check('mGBA' in pg.evaluate('__menu.foot()'), f'{sz}: the other pages credit mGBA ({pg.evaluate("__menu.foot()")})')
                while st(pg)['rows0'][st(pg)['sel0']] != 'RetroAchievements': pad(pg, 'down')
            pad(pg, 'ok'); pg.wait_for_timeout(120)
            T = texts(pg); s = st(pg)
            V = s['raView'] or {}
            lines = [l[0] for l in V.get('lines', [])]
            text = ' '.join(lines).upper()
            wl = widths(pg, lines)
            listW = V.get('w', 0) - 12
            check(s['page'] == 'ra' and all(w <= listW for w in wl) and all(set(l.upper()) <= RA_LETTERS for l in lines),
                  f'{sz} {stn}: RetroAchievements page, its lines within {listW} px in the font\'s letters: {lines}')
            check(all(w in text for w in SAYS[stn]), f'{sz} {stn}: says {SAYS[stn]} ({text})')
            r0 = s['rows0']
            check(r0[0] == 'RetroAchievements' and s['values'][0] == ('On' if ra['on'] else 'Off') and ('Log out' in r0) == bool(ra['user'])
                  and ('Achievements' in r0) == bool(ra['on'] and ra.get('game')) and ('Logging in...' in r0) == (stn == 'busy')
                  and ('Log in' in r0) == (not ra['user'] and stn != 'busy') and r0[-1] == 'Back',
                  f'{sz} {stn}: rows {r0}')
            out, over, font = fits(T, W, H, MISSING)
            drawn = [t['s'] for t in T]
            check(not out and not over and not font, f'{sz} {stn}: the page fits {out} {over} {font}')
            check(all(l in drawn for l in lines) and all(r in drawn for r in r0) and drawn.count('RetroAchievements') == 1 and drawn[0].endswith('RetroAchievements')
                  and V['y'] + V['h'] <= H and V['x'] + V['w'] <= W and V['x'] >= 0 and V['y'] >= 0,
                  f'{sz} {stn}: the title, every row and line on the screen {[l for l in lines + r0 if l not in drawn]}')
            inside = [t['s'] for t in T if not (V['x'] <= t['x'] and t['x1'] <= V['x'] + V['w'] and V['y'] <= t['y'] and t['yb'] <= V['y'] + V['h'])]
            check(not inside, f'{sz} {stn}: every word inside the page\'s window {inside}')
            check('rcheevos' in pg.evaluate('__menu.foot()') and pg.evaluate('__menu.foot()') in drawn, f'{sz} {stn}: the foot credits rcheevos ({pg.evaluate("__menu.foot()")})')
            shot(pg, f'{sz}_ra_{stn}')
            if stn == 'off':
                pad(pg, 'ok'); pg.wait_for_timeout(100)
                check(calls(pg) == ['raOn true'], f'{sz}: OK on the first row turns it on')
            if stn == 'nologin':
                to_row(pg, 'Log in')
                check(calls(pg) == ['raLogin'], f'{sz}: Log in asks the app for its box')
            if stn == 'busy':
                to_row(pg, 'Logging in...')
                check(calls(pg) == [], f'{sz}: Logging in... (dim) does nothing')
                check([t['ink'] for t in T if t['s'] == 'Logging in...'] == ['gray'], f'{sz}: Logging in... drawn dim')
            if stn == 'set':
                to_row(pg, 'Log out')
                check(calls(pg) == ['raLogout'], f'{sz}: Log out')
                # Ra.say on this page: its own lines say it, no toast
                pg.evaluate("say('LOGGED IN AS TESTUSER')")
                check(pg.evaluate('__menu.toast()') == '' and not any(t['s'] == 'LOGGED IN AS TESTUSER' for t in texts(pg)),
                      f'{sz}: say() on the RetroAchievements page: no toast')
                # its Achievements row, and Back from the list to it
                to_row(pg, 'Achievements'); pg.wait_for_timeout(150)
                check(st(pg)['page'] == 'ach', f'{sz}: Achievements from the RetroAchievements page')
                pad(pg, 'back')
                s = st(pg)
                check(s['page'] == 'ra' and s['rows0'][s['sel0']] == 'Achievements', f'{sz}: B goes back to its row ({s["page"]}, {s["rows0"][s["sel0"]]})')
            check(not errs, f'{sz} {stn}: no page errors {errs}')
            ctx.close()

        # ---------------------------------------------------------------- the launcher: the standard six rows with a set or without; while a set is
        # still loaded from a game, its list is under Settings > RetroAchievements (0.17)
        for stn in ('set', 'nologin'):
            ctx, pg, errs = open_menu(b, vw, vh, 'launcher', RA_STATES[stn])
            rows = st(pg)['rows0']
            check(rows == ['Continue', 'Start game', 'Save states', 'Change ROM', 'Settings', 'Exit'], f'{sz} launcher {stn}: {rows}')
            T = texts(pg); out, over, font = fits(T, st(pg)['W'], st(pg)['H'], MISSING)
            lay = pg.evaluate('__menu.layout()')
            check(not out and not font and not [o for o in over if o[0] != o[1]], f'{sz} launcher {stn}: fits {out} {over} {font}')      # DUAL over its own shadow
            check(all(lay['x0'] <= t['x'] and t['x1'] <= lay['x0'] + lay['blockW'] and lay['y0'] <= t['y'] and t['yb'] <= lay['y0'] + lay['blockH']
                      for t in T if t['s'] in rows), f'{sz} launcher {stn}: the rows in the column')
            if stn == 'set':
                shot(pg, f'{sz}_launcher')
                to_row(pg, 'Settings'); to_row(pg, 'RetroAchievements'); to_row(pg, 'Achievements'); pg.wait_for_timeout(150)
                check(st(pg)['page'] == 'ach', f'{sz} launcher: Achievements opens the list')
                pad(pg, 'back'); s = st(pg)
                check(s['page'] == 'ra' and s['rows0'][s['sel0']] == 'Achievements', f'{sz} launcher: B back to its row')
            check(not errs, f'{sz} launcher {stn}: no page errors {errs}')
            ctx.close()

        # ---------------------------------------------------------------- Achievements from the pause menu
        ctx, pg, errs = open_menu(b, vw, vh, 'pause', RA_STATES['set'])
        to_row(pg, 'Achievements'); pg.wait_for_timeout(600)
        T = texts(pg); pg.wait_for_timeout(200)   # drawn again once the pictures have come, as the app does
        T = texts(pg)
        s = st(pg); W, H, V = s['W'], s['H'], s['view']; nA = len(LIST['list'])
        heads = [r['text'] for r in s['rows'] if r['kind'] == 'head']
        check(s['page'] == 'ach' and s['n'] == nA, f'{sz}: Achievements, {s["n"]} listed')
        check([h.split(':')[0] for h in heads] == ['Recently unlocked', 'Almost there', 'Locked', 'Not checked by this app', 'Unlocked'],
              f'{sz}: the groups in rc_client\'s order {heads}')
        sw = widths(pg, s['summary'])
        check(s['summary'] and all(w <= W - 12 for w in sw) and 'SOFTCORE' in ' '.join(s['summary']).upper()
              and "MOCK SET, NOT RA'S" in ' '.join(s['summary']), f'{sz}: the summary fits and says Softcore {s["summary"]}')
        words = []
        for r in s['rows']:
            if r['kind'] != 'ach': continue
            words += [str(x) for x in (r['title'] or []) + (r['desc'] or []) + (r['st'] or [])]
        tw = V['w'] - 40                                # a row's words, right of its badge (achLayout's tw)
        ww, hw = widths(pg, words), widths(pg, heads)
        long_ = [t for t, w in zip(words, ww) if w > tw] + [t for t, w in zip(heads, hw) if w > V['w'] - 4]
        check(all(set(t.upper()) <= RA_LETTERS for t in words + heads) and not long_,
              f'{sz}: every row\'s words within the list ({tw} px), in the font\'s letters {long_}')
        long_row = [r for r in s['rows'] if r['kind'] == 'ach' and r['i'] == [a['id'] for a in s['ach']['list']].index(900099)][0]
        whole = ' '.join(long_row['desc']) == LIST['list'][[a['id'] for a in LIST['list']].index(900099)]['desc']
        check(len(long_row['title']) == 2 and len(long_row['desc']) <= 3 and (whole or long_row['desc'][-1].endswith('...')),
              f'{sz}: the long one: its title on two lines, its description at most three, cut with ... {long_row["title"]} {long_row["desc"]}')
        # the words outside the list (the heading, the summary, Back, the marks) on the screen; those inside within it
        inV = lambda t: V['x'] <= t['x'] and t['x1'] <= V['x'] + V['w'] and V['y'] <= t['y'] and t['yb'] <= V['y'] + V['h']
        offV = lambda t: t['yb'] <= V['y'] or t['y'] >= V['y'] + V['h'] or t['x1'] <= V['x'] or t['x'] >= V['x'] + V['w']
        out, over, font = fits([t for t in T if offV(t)], W, H, MISSING)
        check(not out and not over and not font and 'Achievements' in [t['s'] for t in T] and 'Back' in [t['s'] for t in T],
              f'{sz}: the heading, summary and Back on the screen {out} {over} {font}')
        part = [t['s'] for t in T if not inV(t) and not offV(t) and t['x1'] > V['x'] + V['w']]
        out, over, font = fits([t for t in T if inV(t)], W, H, MISSING)
        check(not part and not over and not font, f'{sz}: the list\'s words inside its window, none over another {part} {over} {font}')
        pics = s['pics']
        icon = [q for q in pics if q['s'] == 9]
        rowsPics = [q for q in pics if q['s'] != 9]
        check(len(icon) == 1 and icon[0]['shown'] and icon[0]['y'] >= 0, f'{sz}: the set\'s icon by the heading, loaded {icon}')
        check(rowsPics and all(q['shown'] and q['u'].startswith('file:///') for q in rowsPics)
              and all(V['x'] <= q['x'] and q['x'] + q['s'] <= V['x'] + V['w'] for q in rowsPics),
              f'{sz}: the rows\' badges loaded and inside the list ({len(rowsPics)} drawn)')
        shot(pg, f'{sz}_ach')
        # the pad: down a row, right and left a group, up from the first to Back, down from Back to the first, OK on Back
        firsts = [r['i'] for r in s['rows'] if r['kind'] == 'head']
        pad(pg, 'down'); a1 = st(pg)['sel']
        pad(pg, 'right'); a2 = st(pg)['sel']
        pad(pg, 'right'); a3 = st(pg)['sel']
        pad(pg, 'left'); a4 = st(pg)['sel']
        check(a1 == 1 and a2 == firsts[1] and a3 == firsts[2] and a4 == firsts[1], f'{sz}: the pad: a row, a group on, a group back ({a1} {a2} {a3} {a4}, groups at {firsts})')
        for _ in range(len(firsts) + 1): pad(pg, 'right')
        aB = st(pg)['sel']
        pad(pg, 'down'); a0 = st(pg)['sel']
        pad(pg, 'up'); aU = st(pg)['sel']
        check(aB == nA and a0 == 0 and aU == nA, f'{sz}: right past the last group is Back; down from Back the first; up from the first Back')
        # the last one in view: the list scrolled to it
        pad(pg, 'up')                                   # from Back: the last one
        texts(pg); s = st(pg)
        lr = [r for r in s['rows'] if r['kind'] == 'ach' and r['i'] == nA - 1][0]
        check(s['sel'] == nA - 1 and lr['y'] >= s['top'] and lr['y'] + lr['h'] <= s['top'] + V['h'], f'{sz}: the last one scrolled into view (top {s["top"]})')
        # a finger's drag scrolls the list by the pixel
        top0 = st(pg)['top']
        top1 = pg.evaluate("""(dy) => { var c = document.getElementById('c'), b = c.getBoundingClientRect();
            var mk = function (y) { return new Touch({ identifier: 1, target: c, clientX: b.left + 20, clientY: y }); };
            c.dispatchEvent(new TouchEvent('touchstart', { touches: [mk(b.top + 120)], bubbles: true }));
            c.dispatchEvent(new TouchEvent('touchmove', { touches: [mk(b.top + 120 + dy)], bubbles: true }));
            return _achState().top; }""", 60)
        check(top1 < top0, f'{sz}: a drag down scrolls the list up ({top0} -> {top1})')
        # a tap on a row picks it
        texts(pg); s = st(pg)
        hb = [h for h in s['hits'] if h[0].startswith('ach')]
        if hb:
            h = hb[len(hb) // 2]
            tap_at(pg, h[1] + h[3] / 2, h[2] + h[4] / 2); pg.wait_for_timeout(50)
            check(st(pg)['sel'] == int(h[0][3:]), f'{sz}: a tap on a row picks it ({h[0]})')
        # OK on Back, and B: back to the pause menu's Achievements row
        while st(pg)['sel'] != nA: pad(pg, 'down')
        pad(pg, 'ok'); s = st(pg)
        check(s['page'] == 'main' and s['rows0'][s['sel0']] == 'Achievements', f'{sz}: OK on Back: the pause menu, on Achievements')
        # Ra.say elsewhere: a toast; a long one shortened to its start; RA's "log in again" said shortly
        pg.evaluate("say('LOGGED IN AS TESTUSER')")
        t1 = pg.evaluate('__menu.toast()')
        pg.evaluate("say('LOGIN FAILED: INVALID USER/PASSWORD COMBINATION. PLEASE TRY AGAIN WITH THE NAME AND PASSWORD YOU USE ON THE SITE')")
        t2 = pg.evaluate('__menu.toast()')
        pg.evaluate("say('THE ACCESS TOKEN HAS EXPIRED. PLEASE LOG IN AGAIN WITH THE NAME AND PASSWORD YOU USE ON RETROACHIEVEMENTS.ORG')")
        t3 = pg.evaluate('__menu.toast()')
        tws = widths(pg, [t1, t2, t3])
        check(t1 == 'LOGGED IN AS TESTUSER' and (t2 == 'LOGIN FAILED' or tws[1] <= W - 40)
              and t3 in ('RetroAchievements: log in again', 'Achievements: log in again')
              and all(w <= W - 40 for w in tws), f'{sz}: say() as toasts, long ones shortened ({t1} / {t2} / {t3})')
        T = texts(pg); out, over, font = fits(T, W, H, MISSING)
        check(not out and not font, f'{sz}: the toast on the screen {out} {font}')
        check(not errs, f'{sz} achievements: no page errors {errs}')
        ctx.close()
    b.close()

print('ALL PASS (%d checks)' % checks if not fails else '%d of %d FAILED' % (fails, checks))
sys.exit(1 if fails else 0)
