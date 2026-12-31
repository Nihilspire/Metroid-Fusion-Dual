#!/bin/bash
# scene_counts.sh [OLD_SOURCE_DIR] : the vertices the 3DS draws in every swept room, in Tilt and Low, and against an older version's when its source is given (an unpacked
# source zip: its app/src, tools/java2cpp.py and native/ctr/jrt.h). The GPU is this port's limit in big rooms, so a change to Scene3D.java should be looked at here.
R=$(cd "$(dirname "$0")/../.." && pwd); W=${W:-$HOME/fusion-work/ctr/host}/counts; ROM=${ROM:-$HOME/fusion-work/rom.gba}; J=${J:-6}
mkdir -p "$W/new" "$W/old"
make1() { python3 "$1/tools/java2cpp.py" "$1/app/src/com/jack/fusiondual/Scene3D.java" "$2/scene3d_gen.h" "$1/app/src/com/jack/fusiondual/Gba.java" >/dev/null && (cd "$2" && g++ -std=gnu++17 -O2 -fwrapv -Wno-narrowing -w $3 -I"$1/native/ctr" -I. "$R/tests/ctr/scene_counts.cpp" -o counts); }
make1 "$R" "$W/new" "" || exit 1
[ -n "$1" ] && { make1 "$1" "$W/old" -DOLD_SCENE || exit 1; }
rm -f "$W"/part.*
ls "$HOME"/fusion-work/sweep/*.bin "$HOME"/fusion-work/sweep_early/*.bin >"$W/all.txt"; split -n r/$J -d "$W/all.txt" "$W/part."
for cam in tilt low; do for v in new ${1:+old}; do
  for i in $(seq 0 $((J - 1))); do p=$W/part.$(printf %02d "$i"); "$W/$v/counts" "$ROM" "$p" $cam >"$W/out.$i" & done; wait
  cat "$W"/out.* | sort >"$W/$v.$cam.txt"; rm -f "$W"/out.*
done; done
rm -f "$W"/part.*
python3 - "$W" "${1:+old}" <<'PY'
import sys
W, old = sys.argv[1], sys.argv[2]
def rd(v, c): return {l.split()[0]: list(map(int, l.split()[1:])) for l in open('%s/%s.%s.txt' % (W, v, c))}
T = lambda r: sum(r[1:4])
name = lambda k: '/'.join(k.split('/')[-2:])
for cam in ('tilt', 'low'):
    n = rd('new', cam); o = rd('old', cam) if old else {}
    top = sorted(n, key=lambda k: -T(n[k]))[:8]
    print('%s: %d rooms in 3D of %d, heaviest %d, most sprite vertices %d' % (cam, sum(r[0] for r in n.values()), len(n), T(n[top[0]]), max(r[4] for r in n.values())))
    for k in top: print('   %-22s %7d' % (name(k), T(n[k])) + ('   was %7d' % T(o[k]) if k in o else ''))
    if o:
        both = [k for k in n if k in o and n[k][0] and o[k][0]]
        a, b = sum(T(n[k]) for k in both), sum(T(o[k]) for k in both)
        up = sorted(both, key=lambda k: T(o[k]) - T(n[k]))[:6]
        print('   all rooms %d, was %d (%+.1f%%); heaviest was %d; most added: %s' % (a, b, 100.0 * (a - b) / b, max(T(o[k]) for k in both), ', '.join('%s %+d' % (name(k), T(n[k]) - T(o[k])) for k in up)))
PY
