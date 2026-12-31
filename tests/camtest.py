"""camtest.py - the 3D cameras a player gets (0.28): TILT and LOW, the other three only with the playtest codes unlocked.
  1. CamPick on a desktop JVM: the lists, a stored pick that's locked, unknown or missing, the 3D CAMERA button's steps.
  2. menu.js's Camera row steps through the same lists in the same order, both ways.
  3. MainActivity takes the camera from CamPick with devUnlock everywhere, and nothing else lists the cameras.
(The menu by the pad, the Konami code included: tests/menustdtest.py, part 10.)"""
import os, re, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); J = ROOT + '/app/src/com/jack/fusiondual/'
fails = []
def ck(what, ok, more=''):
    print(('ok    ' if ok else 'FAIL  ') + what + ('' if ok else '  %s' % (more,)))
    if not ok: fails.append(what)
src = """package com.jack.fusiondual;
public class C { public static void main(String[] a) { for (int d = 0; d < 2; d++) { boolean dev = d == 1; System.out.println(String.join(",", CamPick.list(dev)));
 for (String s : new String[] { null, "", "x", "tilt", "diorama", "low", "far", "hero" }) System.out.println(d + " " + s + " " + CamPick.pick(s, dev) + " " + CamPick.next(s, dev)); } } }"""
with tempfile.TemporaryDirectory() as d:
    os.makedirs(d + '/com/jack/fusiondual'); open(d + '/com/jack/fusiondual/C.java', 'w').write(src)
    subprocess.run(['javac', '-d', d, J + 'CamPick.java', d + '/com/jack/fusiondual/C.java'], check=True)
    o = subprocess.run(['java', '-cp', d, 'com.jack.fusiondual.C'], capture_output=True, text=True, check=True).stdout.strip().split('\n')
LOCK, ALL = ['tilt', 'low'], ['tilt', 'diorama', 'low', 'far', 'hero']
ck('locked: TILT and LOW', o[0].split(',') == LOCK, o[0]); ck('unlocked: all five', o[9].split(',') == ALL, o[9])
for l in o[1:9] + o[10:]:
    d, s, p, n = l.split(' '); L = ALL if d == '1' else LOCK; i = L.index(s) if s in L else 0
    ck('%s, stored %-8s shows %s, the button goes to %s' % ('unlocked' if d == '1' else 'locked  ', s or '(empty)', p, n), p == L[i] and n == L[(i + 1) % len(L)], l)
m = open(ROOT + '/app/assets/menu/menu.js', encoding='utf-8').read(); r = re.search(r"opt\('Camera'.*?\n", m).group(0); lists = [re.findall(r"'(\w+)'", x) for x in re.findall(r"\[([^\]]*)\]", r)]
ck("menu.js has the same two lists, unlocked first", lists == [ALL, LOCK] and 's.devUnlock ?' in r, r)
a = open(J + 'MainActivity.java', encoding='utf-8').read()
ck('MainActivity: both uses go through CamPick with devUnlock', len(re.findall(r'CamPick\.(?:pick|next)\(prefs\.getString\("cam3d", "tilt"\), prefs\.getBoolean\("devUnlock", false\)\)', a)) == 2, re.findall(r'CamPick.*', a))
ck('and no list of its own', '"diorama"' not in a and '"hero"' not in a)
print('%s' % ('FAILED: %d' % len(fails) if fails else 'all good')); sys.exit(1 if fails else 0)
