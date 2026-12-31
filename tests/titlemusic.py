"""titlemusic.py - the launcher's menu music, from the recorder to the page. The same file in all seven GBA Duals; APPS holds what differs.
    python3 titlemusic.py [java|native|page]
java: TitleMusic.java with stand-in Android classes: when it records, what stops it, when it gives up, what plays.  native: the desktop driver records the theme, a stop from
another thread ends it within a frame and the next try is the same file, a ROM with no title fails.  page: which screens ask for the music, its row, and Capture title again.
Needs the ROM in the app's work folder and the desktop driver built. The recording is the game's own music: it goes to a temporary folder and is deleted."""
import hashlib, json, os, re, shutil, struct, subprocess, sys, tempfile, wave
T = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(T); HOME = os.path.expanduser('~')
# app: work folder (the ROM), built driver, the theme's length in ms, the pages down to the Menu music row and to Capture title again
G, P, S = 'Gameplay', 'Settings', 'System'
APPS = {'aosdual': ('aos-work', 'aos', 24600, [P, G], [P, G]), 'cotmdual': ('cotm-work', 'cotm', 15700, [P, G], [P, G]), 'hoddual': ('hod-work', 'hod', 21800, [P, G], [P, G]),
        'fedual': ('fe-work', 'fe', 81100, [P, G], [P, S]), 'fe7dual': ('fe7-work', 'fe7', 99200, [P, G], [P, S]),
        'fusiondual': ('fusion-work', 'fusion', 44000, [P, G], [P, G]), 'zmdual': ('zm-work', 'zm', 98600, [P, 'Sound'], [P, S])}
src = [d for d, _, f in os.walk(ROOT + '/app/src') if 'TitleMusic.java' in f][0]; PKG = os.path.basename(src)
WORK, BLD, MS, WAY, WAY2 = APPS[PKG]
bad = []
def ck(ok, what):
    if not ok: bad.append(what); print('  WRONG:', what)

STUBS = {
 'android/content/SharedPreferences.java': """package android.content; public interface SharedPreferences { int getInt(String k, int d); Editor edit();
  interface Editor { Editor putInt(String k, int v); Editor remove(String k); boolean commit(); void apply(); } }""",
 'android/media/AudioAttributes.java': """package android.media; public class AudioAttributes { public static final int USAGE_GAME = 14, CONTENT_TYPE_MUSIC = 2;
  public static class Builder { public Builder setUsage(int u) { return this; } public Builder setContentType(int t) { return this; } public AudioAttributes build() { return new AudioAttributes(); } } }""",
 'android/media/MediaPlayer.java': """package android.media; import java.util.*; public class MediaPlayer { public static List<MediaPlayer> all = new ArrayList<>(); public static boolean broken;
  public boolean on, released; public int starts, seeks; public String path; OnCompletionListener c; OnErrorListener e; public MediaPlayer() { all.add(this); }
  public interface OnCompletionListener { void onCompletion(MediaPlayer m); } public interface OnErrorListener { boolean onError(MediaPlayer m, int a, int b); }
  void ok() { if (released) throw new IllegalStateException("released"); }
  public void setAudioAttributes(AudioAttributes a) { ok(); } public void setDataSource(String p) throws java.io.IOException { ok(); if (!new java.io.File(p).exists()) throw new java.io.FileNotFoundException(p); path = p; }
  public void setVolume(float l, float r) { ok(); } public void setOnCompletionListener(OnCompletionListener l) { c = l; } public void setOnErrorListener(OnErrorListener l) { e = l; }
  public void prepare() throws java.io.IOException { ok(); if (broken) throw new java.io.IOException("broken"); } public void start() { ok(); on = true; starts++; } public void pause() { ok(); on = false; } public boolean isPlaying() { ok(); return on; }
  public void seekTo(int ms) { ok(); seeks++; } public void release() { released = true; on = false; }
  public void end() { on = false; c.onCompletion(this); } public void fail() { e.onError(this, 1, 0); } }""",
 'android/os/Handler.java': """package android.os; import java.util.*; public class Handler { public long now; static class E { long at; Runnable r; } List<E> q = new ArrayList<>();
  public boolean post(Runnable r) { return postDelayed(r, 0); } public boolean postDelayed(Runnable r, long ms) { E e = new E(); e.at = now + ms; e.r = r; q.add(e); return true; }
  public void removeCallbacks(Runnable r) { for (Iterator<E> i = q.iterator(); i.hasNext();) if (i.next().r == r) i.remove(); }
  public void run(long ms) { long end = now + ms; for (;;) { E b = null; for (E e : q) if (e.at <= end && (b == null || e.at < b.at)) b = e; if (b == null) break; q.remove(b); now = Math.max(now, b.at); b.r.run(); } now = end; } }"""}
TEST = """package PKG; import android.content.SharedPreferences; import android.media.MediaPlayer; import android.os.Handler; import java.io.*; import java.nio.file.*; import java.util.*;
public class TitleMusicTest {
  static class Prefs implements SharedPreferences { Map<String, Integer> m = new HashMap<>(); int commits; public int getInt(String k, int d) { return m.containsKey(k) ? m.get(k) : d; }
    public Editor edit() { return new Editor() { public Editor putInt(String k, int v) { m.put(k, v); return this; } public Editor remove(String k) { m.remove(k); return this; } public boolean commit() { commits++; return true; } public void apply() {} }; } }
  static class Fake implements TitleMusic.App { long rom = 0xabcd; boolean front = true, free = true, stopped; int result = 24000, records, changes; List<Runnable> jobs = new ArrayList<>(); String body = "one";
    public long rom() { return rom; } public boolean onLauncher() { return front; } public boolean coreFree() { return free; } public void run(Runnable j) { jobs.add(j); } public void stop(boolean on) { stopped = on; } public void changed() { changes++; }
    public int record(File out) { records++; if (stopped) return -3; if (result > 0) try { Files.write(out.toPath(), body.getBytes()); } catch (IOException e) { return -11; } return result; }
    void work() { List<Runnable> j = jobs; jobs = new ArrayList<>(); for (Runnable r : j) r.run(); } }
  File dir; Prefs prefs = new Prefs(); Handler ui = new Handler(); Fake app = new Fake(); TitleMusic t; static int wrong, checks;
  TitleMusicTest() throws IOException { dir = Files.createTempDirectory("tm").toFile(); MediaPlayer.all.clear(); MediaPlayer.broken = false; t = new TitleMusic(app, dir, prefs, ui); }
  void again() { t = new TitleMusic(app, dir, prefs, ui); }
  static void ck(boolean ok, String what) { checks++; if (!ok) { wrong++; System.out.println("  WRONG: " + what); } }
  static MediaPlayer last() { return MediaPlayer.all.isEmpty() ? null : MediaPlayer.all.get(MediaPlayer.all.size() - 1); }
  void made() { t.soon(); ui.run(300); app.work(); ui.run(0); }
  public static void main(String[] x) throws IOException {
    TitleMusicTest a = new TitleMusicTest(); a.t.soon(); ck(a.app.jobs.isEmpty(), "not at once"); a.ui.run(299); ck(a.app.jobs.isEmpty(), "a moment first"); a.ui.run(1); ck(a.app.jobs.size() == 1 && a.t.state.equals("working"), "records by itself");
    ck(a.prefs.commits == 1 && a.prefs.m.containsValue(1), "the try is on disk before it starts"); a.t.soon(); a.ui.run(400); a.t.ensure(true); ck(a.app.jobs.size() == 1, "one at a time");
    a.app.work(); a.ui.run(0); ck(a.t.state.equals("ready") && a.prefs.m.isEmpty(), "ready, and no try left behind: " + a.t.state + a.prefs.m); a.t.soon(); a.ui.run(300); ck(a.app.jobs.isEmpty() && a.app.records == 1, "once only");
    a.again(); a.made(); ck(a.t.state.equals("ready") && a.app.records == 1, "the next start finds it");
    // playing
    a.t.play(true); MediaPlayer p = last(); ck(p != null && p.on && p.starts == 1 && p.path.equals(a.t.file().getAbsolutePath()), "plays the file"); a.t.play(true); a.t.play(true); ck(p.starts == 1 && MediaPlayer.all.size() == 1, "asking again changes nothing");
    p.end(); a.ui.run(1500); a.t.play(true); ck(!p.on, "two seconds' gap"); a.ui.run(499); ck(!p.on, "still the gap"); a.ui.run(1); ck(p.on && p.seeks == 1, "again from the start, a refresh in the gap doesn't put it off");
    p.end(); a.ui.run(500); a.t.play(false); a.ui.run(5000); ck(!p.on, "stopped in the gap: stays silent"); a.t.play(true); a.ui.run(2000); ck(p.on, "and starts again when asked");
    a.t.play(false); ck(!p.on && !p.released, "off: paused"); a.t.play(true); ck(p.on && p.seeks == 2, "on: goes on where it was"); a.app.front = false; a.t.play(true); ck(!p.on, "never while the launcher isn't up"); a.app.front = true;
    a.t.play(true); a.t.free(); ck(p.on, "a save being checked doesn't silence it"); a.t.stop(); ck(!p.on, "a game's start does");
    a.t.play(true); p.fail(); ck(p.released, "a player that fails is let go"); a.t.play(true); ck(last() != p && last().on, "and made anew when next asked"); p = last();
    MediaPlayer.broken = true; p.fail(); a.t.play(true); ck(last().released, "a file that won't play: silence, no crash"); MediaPlayer.broken = false; a.t.play(true); p = last(); ck(p.on, "back");
    // Capture title again
    a.app.body = "two"; a.t.free(); a.t.ensure(true); ck(p.released && a.t.state.equals("working"), "again: the old player goes first"); a.t.play(true); ck(last() == p, "nothing plays meanwhile"); a.app.work(); a.ui.run(0); a.t.play(true); ck(a.t.state.equals("ready") && last() != p && last().on, "the new recording plays");
    a.app.result = -4; a.t.ensure(true); a.app.work(); a.ui.run(0); ck(a.t.state.equals("ready"), "a failed second try leaves the first one's file"); a.t.close(); ck(last().released, "closed: let go"); a.t.play(true); a.t.soon(); a.ui.run(900); ck(a.app.jobs.isEmpty(), "and nothing after");
    // stopped by START, then the launcher again
    a = new TitleMusicTest(); a.t.soon(); a.ui.run(300); a.app.front = false; a.t.stop(); ck(a.app.stopped, "START stops it"); a.app.work(); a.ui.run(0); ck(a.t.state.equals("none") && a.prefs.getInt("musicTry1-abcd", 0) == 0, "no try counted: " + a.t.state + a.prefs.m);
    a.t.soon(); a.ui.run(300); ck(a.app.jobs.isEmpty(), "not under a game"); a.app.front = true; a.made(); ck(a.t.state.equals("ready"), "made the next time");
    // straight back before the recorder has seen the stop
    a = new TitleMusicTest(); a.t.soon(); a.ui.run(300); a.t.stop(); a.t.soon(); a.ui.run(300); ck(a.app.jobs.size() == 1, "waits for the first to end"); a.app.work(); a.ui.run(0); ck(a.app.jobs.size() == 1 && !a.app.stopped, "then starts over"); a.app.work(); a.ui.run(0); ck(a.t.state.equals("ready"), "ready");
    // the core is busy with the title's picture
    a = new TitleMusicTest(); a.app.free = false; a.t.soon(); a.ui.run(300); ck(a.app.jobs.isEmpty() && a.t.state.equals("none"), "waits for the picture"); a.app.free = true; a.t.ensure(false); ck(a.app.jobs.size() == 1, "the picture's end starts it");
    // a crash twice, then give up; Capture title again tries once more
    a = new TitleMusicTest(); for (int i = 0; i < 2; i++) { a.t.soon(); a.ui.run(300); ck(a.app.jobs.size() == 1, "try " + i); a.app.jobs.clear(); a.again(); } a.t.soon(); a.ui.run(300); ck(a.app.jobs.isEmpty() && a.t.state.equals("failed"), "two runs that never ended: gives up"); a.t.ensure(true); a.app.work(); a.ui.run(0); ck(a.t.state.equals("ready"), "asked again: tries, and works");
    // a failure isn't retried by itself
    a = new TitleMusicTest(); a.app.result = -2; a.made(); ck(a.t.state.equals("failed"), "failed"); a.again(); a.made(); ck(a.app.records == 1 && a.t.state.equals("failed"), "not tried again by itself"); a.t.play(true); ck(MediaPlayer.all.isEmpty(), "nothing to play");
    // another ROM
    a = new TitleMusicTest(); a.made(); a.t.play(true); p = last(); File old = a.t.file(); a.app.rom = 0x1234; a.t.ensure(false); ck(p.released && a.app.jobs.size() == 1, "another ROM: another theme"); a.app.work(); a.ui.run(0); ck(!old.exists() && a.t.file().exists(), "one file kept");
    a.app.rom = 0; a.t.ensure(false); ck(a.t.state.equals("none") && a.app.jobs.isEmpty(), "no ROM, no music");
    a = new TitleMusicTest(); a.t.soon(); a.ui.run(300); a.app.rom = 0x1234; a.t.ensure(false); ck(a.app.stopped, "a ROM picked while it records: stopped"); a.app.work(); a.ui.run(0); a.app.work(); a.ui.run(0); ck(a.t.state.equals("ready") && a.t.file().getName().contains("1234"), "and the new one's recorded");
    System.out.println(checks + " checks, wrong " + wrong); System.exit(wrong > 0 ? 1 : 0); } }
"""

def java():
    with tempfile.TemporaryDirectory() as d:
        pkg = re.search(r'^package (\S+);', open(src + '/TitleMusic.java', encoding='utf-8').read(), re.M)[1]
        for n, t in list(STUBS.items()) + [('TitleMusicTest.java', TEST.replace('PKG', pkg, 1))]:
            os.makedirs(os.path.dirname(d + '/' + n) or d, exist_ok=True); open(d + '/' + n, 'w').write(t)
        shutil.copy(src + '/TitleMusic.java', d)
        r = subprocess.run(f'javac -nowarn -d o $(find . -name "*.java") && java -cp o {pkg}.TitleMusicTest', shell=True, cwd=d, capture_output=True, text=True)
        print('java:', r.stdout.strip() or r.stderr[-1500:]); ck(r.returncode == 0, 'java')

def native():
    rom, drv = f'{HOME}/{WORK}/rom.gba', f'{HOME}/.cache/{BLD}-dual-build/out/host/drive'
    with tempfile.TemporaryDirectory() as d:
        def run(rom, script, sv):
            os.makedirs(d + '/' + sv, exist_ok=True); open(d + '/s', 'w').write(script)
            r = subprocess.run([drv, rom, d + '/s', d + '/' + sv], cwd=d, capture_output=True, text=True, timeout=300); return re.findall(r'^music (?:stopped )?(-?\d+)', r.stdout, re.M)
        h = lambda p: hashlib.md5(open(p, 'rb').read()).hexdigest()
        a = run(rom, f'music {d}/a.wav\n', 'sa'); b = run(rom, f'music {d}/b.wav 60\n', 'sb')
        with wave.open(d + '/a.wav') as w: n, fmt = w.getnframes(), (w.getnchannels(), w.getsampwidth(), w.getframerate()); pcm = struct.unpack('<%dh' % n, w.readframes(n))
        ck(len(a) == 1 and abs(int(a[0]) - MS) < 400, f'length {a}, should be about {MS}'); ck(fmt == (1, 2, 22050) and abs(n * 1000 / 22050 - int(a[0])) < 2, f'format {fmt} {n}')
        ck(max(map(abs, pcm)) > 6000 and max(map(abs, pcm[2205:11025])) > 200 and abs(pcm[-1]) < 40, 'sound from the first half second, silent at its end')
        ck(len(b) == 2 and b[0] == '-3' and b[1] == a[0] and h(d + '/a.wav') == h(d + '/b.wav'), f'stopped, then the same recording: {b}')
        z = bytearray(4 << 20); z[0:4] = b'\xfe\xff\xff\xea'; z[0xb2] = 0x96; open(d + '/z.gba', 'wb').write(z)
        c = run(d + '/z.gba', f'music {d}/c.wav\n', 'sc'); ck(c == ['-2'] and not os.path.exists(d + '/c.wav'), f'a ROM with no title: {c}')
        ck(not [f for f in os.listdir(d) if f.endswith('.tmp')], 'no half file left'); print('native:', a[0], 'ms; stopped and again', b, '; no title', c)

HOST = """window.__calls = []; window.__info = INFO; try { ['as','cm','hod','fd','fe','f7','zd'].forEach(function (k) { localStorage.setItem(k + '.menuTour', '1'); localStorage.setItem(k + '.tour', '1'); }); } catch (e) {}
window.__own = { info: function () { return JSON.stringify(__info); }, kit: function () { return ''; }, binds: function () { return '[]'; }, thumb: function () { return ''; }, raList: function () { return 'null'; },
  set: function (k, v) { __calls.push(['set', k, String(v)]); __info.settings[k] = v === 'true' ? true : v === 'false' ? false : v; }, titleMusic: function (on) { __calls.push(['music', !!on]); return true; },
  rebuildKit: function () { __calls.push(['again']); }, start: function () { __calls.push(['start']); },
  rom: function (o, l) { var x = new XMLHttpRequest(); x.open('GET', 'http://rom.local/' + o + '/' + l, false); x.send(); return x.responseText; } };
window.Host = new Proxy(__own, { get: function (t, k) { return k in t ? t[k] : function () { __calls.push([String(k)]); return ''; }; } });"""

def page():
    import base64
    from playwright.sync_api import sync_playwright
    rom = open(f'{HOME}/{WORK}/rom.gba', 'rb').read()
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--allow-file-access-from-files', '--disable-web-security'])
        def menu(mode='launcher', music='ready', kit='none', **st):
            info = {'version': '0', 'mode': mode, 'rom': {'present': True, 'ok': True, 'crc': '1', 'name': 'rom.gba', 'region': ''}, 'kit': kit, 'titleMusic': music, 'auto': True, 'slots': [{'n': n, 'time': 0} for n in (1, 2, 3, 4)],
                    'screens': {'how': 'external', 'two': True}, 'linkShown': True, 'controller': True, 'ra': {'on': False, 'state': 'none'},
                    'settings': dict({'aspect': '3:2', 'bezels': True, 'audio': True, 'music': True, 'split': 'auto', 'layout': 'auto', 'linkOn': True, 'wide': True, 'overclock': True, 'touch': 'auto', 'padOpacity': 70}, **st)}
            pg = b.new_page(viewport={'width': 960, 'height': 540}); pg.errors = []; pg.on('pageerror', lambda e: pg.errors.append(str(e)))
            pg.route('http://rom.local/**', lambda r: r.fulfill(status=200, content_type='text/plain', headers={'Access-Control-Allow-Origin': '*'}, body=base64.b64encode(rom[int(r.request.url.split('/')[3]):][:int(r.request.url.split('/')[4])]).decode()))
            pg.add_init_script(HOST.replace('INFO', json.dumps(info), 1)); pg.goto('file://' + ROOT + '/app/assets/menu/index.html'); pg.wait_for_function('window.__menu'); pg.wait_for_timeout(150); return pg
        last = lambda pg: (pg.evaluate("__calls.filter(function (c) { return c[0] === 'music'; })") or [[0, None]])[-1][1]
        row = lambda pg: pg.evaluate('__menu.rows()[__menu.sel()]')
        def go(pg, *way):
            for l in way:
                rows = pg.evaluate('__menu.rows()'); assert l in rows, (l, rows)
                for _ in range(40):
                    if row(pg) == l: break
                    pg.evaluate("pad('down')")
                pg.evaluate("pad('ok')")
        def done(pg, what): ck(not pg.errors, f'{what}: {pg.errors[:2]}'); pg.close()
        pg = menu(); ck(last(pg) is True, 'the launcher plays it'); pg.evaluate('musicStop()'); ck(last(pg) is False, 'the app left: silent'); pg.evaluate('refresh()'); ck(last(pg) is False, 'a refresh meanwhile: still silent'); pg.evaluate('musicStart()'); ck(last(pg) is True, 'back: plays')
        pg.evaluate("__info.mode = 'pause'; show('pause')"); ck(last(pg) is False, 'the pause menu: silent'); pg.evaluate("__info.mode = 'launcher'; show('launcher')"); ck(last(pg) is True, 'Quit to title: plays')
        go(pg, *WAY); r = pg.evaluate('__menu.rows()'); ck(r.index('Menu music') == r.index('Game sound') + 1, f'its row is under Game sound: {r}'); go(pg, 'Menu music'); c = pg.evaluate('__calls'); ck(['set', 'music', 'false'] in c and last(pg) is False, f'Off: silent at once: {c[-4:]}')
        ck(row(pg) == 'Menu music', 'the cursor stays'); go(pg, 'Menu music'); ck(['set', 'music', 'true'] in pg.evaluate('__calls') and last(pg) is True, 'on again: plays'); done(pg, 'row')
        for kw, what in ((dict(mode='pause'), 'pause'), (dict(music='none'), 'not recorded yet'), (dict(music='working'), 'recording'), (dict(music='failed'), 'failed')):
            pg = menu(**kw); ck(last(pg) in (False, None), f'{what}: silent'); go(pg, *WAY); ck('Menu music' in pg.evaluate('__menu.rows()'), f'{what}: the row is there'); pg.wait_for_timeout(120); done(pg, what)
        pg = menu(music='working'); pg.evaluate("__info.titleMusic = 'ready'; refresh()"); ck(last(pg) is True, 'recorded: starts by itself'); done(pg, 'recorded')
        pg = menu(music=''); pg.evaluate("delete __info.titleMusic; delete __info.settings.music; refresh()"); ck(last(pg) in (False, None), 'an older app: silent'); done(pg, 'old')
        pg = menu(); go(pg, *WAY2, 'Capture title again'); ck(['again'] not in pg.evaluate('__calls'), 'Capture title again asks first'); pg.wait_for_timeout(700)
        pg.evaluate("pad('up'); pad('ok')" if PKG == 'zmdual' else "pad('ok')")
        if PKG == 'zmdual' and ['again'] not in pg.evaluate('__calls'): pg.evaluate("pad('down'); pad('ok')")
        ck(pg.evaluate('__calls').count(['again']) == 1, 'then does it once'); done(pg, 'again')
        pg = menu(music='working'); go(pg, *WAY2); l = [x for x in pg.evaluate('__menu.rows()') if x in ('Capture title again', 'Recording the music...')]; ck(len(l) == 1, f'the row while it records: {l}')
        if l: go(pg, l[0]); pg.wait_for_timeout(700); pg.evaluate("pad('ok')"); ck(['again'] not in pg.evaluate('__calls'), 'and it does nothing')
        done(pg, 'busy'); b.close(); print('page: done')

for w in (sys.argv[1:] or ['java', 'native', 'page']): {'java': java, 'native': native, 'page': page}[w]()
print('titlemusic', PKG, 'FAILED %d' % len(bad) if bad else 'PASS'); sys.exit(bool(bad))
