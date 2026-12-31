"""ptbuild.py: the test copy's source: the app's own, copied, with PlayTape in its frame loop. Its own package name and a new key; never released."""
import os, re, shutil, sys
S = os.path.dirname(os.path.abspath(__file__)) + '/../..'; T = os.path.expanduser('~/fusion-play/pt'); here = os.path.dirname(os.path.abspath(__file__))
K = os.path.expanduser('~/fusion-play/ptkey'); os.makedirs(K, exist_ok=True)                  # the test copy's own key, kept so a rebuild can update it
for f in os.listdir(T + '/tools') if os.path.isdir(T + '/tools') else []:
    if '.keystore' in f and not os.path.exists(K + '/' + f): shutil.copy2(T + '/tools/' + f, K)
for k in ('app', 'native', 'tools'):
    shutil.rmtree(T + '/' + k, ignore_errors=True); shutil.copytree(S + '/' + k, T + '/' + k, ignore=shutil.ignore_patterns('*.keystore*', '__pycache__'))
for f in os.listdir(K): shutil.copy2(K + '/' + f, T + '/tools/')
os.makedirs(T + '/out/android', exist_ok=True); shutil.copy2(S + '/out/android/libfusiondual.so', T + '/out/android/'); os.utime(T + '/out/android/libfusiondual.so')
J = T + '/app/src/com/jack/fusiondual/'
def edit(f, *prs):
    t = open(f, encoding='utf-8').read()
    for a, b in prs:
        if t.count(a) != 1: sys.exit('%s: %d of %r' % (f, t.count(a), a[:70]))
        t = t.replace(a, b)
    open(f, 'w', encoding='utf-8', newline='\n').write(t)
shutil.copy(here + '/PlayTape.java', J)
edit(J + 'MainActivity.java',
     ('                    int rr = Native.runFrame(bits, px);\n', '                    if (PlayTape.on != null) bits = PlayTape.on.next(bits);\n                    int rr = Native.runFrame(bits, px);\n                    if (PlayTape.on != null) PlayTape.on.after();\n'),
     ('        if (prefs.getBoolean("skipLauncher", false)', '        PlayTape.open(this);\n        if (PlayTape.on != null) ui.post(new Runnable() { public void run() { startGame(false); } });\n        if (prefs.getBoolean("skipLauncher", false)'))
edit(J + 'Renderer3D.java', ('public void onDrawFrame(GL10 unused) { time.begin();', 'public void onDrawFrame(GL10 unused) { PlayTape.drawn++; time.begin();'))
edit(J + 'AudioOut.java', ('void play() { try { track.play();', 'void play() { try { track.setVolume(0f); track.play();'))
edit(T + '/tools/build_apk.sh', ('aapt package -f -m', 'aapt package --rename-manifest-package com.jack.fusiondual.playtest --debug-mode -f -m'), ('OUT="$ROOT/out/Fusion Dual $VER.apk"', 'OUT="$ROOT/out/Fusion playthrough $VER.apk"'))
s = T + '/app/res/values/strings.xml'; t = open(s, encoding='utf-8').read(); t2 = re.sub(r'(<string name="app_name">)[^<]*', r'\1Fusion Playtest', t); assert t != t2; open(s, 'w', encoding='utf-8').write(t2)
print('ready')