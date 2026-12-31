#!/bin/bash
# scene_parity.sh [dump...] : the C++ made from Scene3D.java against the Java itself, on real frames, every vertex and texture byte. Run tests/scene3d/build.sh first.
# With no dumps: every dump of both room sweeps, the elevator rooms and the stabilizers (~/fusion-work/sweep, sweep_early, elev, stabilizer20), and LIGHT ON SAMUS on
# every 40th, by hash (SceneBatch.java, scene_dump --batch), in J (6) processes; twice: as Android, and as the 3DS builds (Scene3D.outlineStrips off, top3d.cpp).
# EVERY=n takes every n-th. A frame that differs is then compared section by section, as the dumps named on the command line are (NO_OUTLINE=1 for the 3DS's way).
R=$(cd "$(dirname "$0")/../.." && pwd)
W=${W:-$HOME/fusion-work/ctr/host}
CP=${SCENE_OUT:-$HOME/.cache/fusion-dual-build/scene3d}
ROM=${ROM:-$HOME/fusion-work/rom.gba}
J=${J:-6}
mkdir -p "$W/par"
python3 "$R/tools/java2cpp.py" "$R/app/src/com/jack/fusiondual/Scene3D.java" "$W/scene3d_gen.h" "$R/app/src/com/jack/fusiondual/Gba.java" >/dev/null || exit 1
( cd "$W" && g++ -std=gnu++17 -O1 -g -DJRT_CHECK -fwrapv -Wno-narrowing -w -I"$R/native/ctr" -I. "$R/tests/ctr/scene_dump.cpp" -o scene_dump ) || exit 1
javac -nowarn -cp "$CP" -d "$CP" "$R/tests/ctr/SceneBatch.java" 2>&1 | grep -v -e '^Note' -e JAVA_TOOL
bad=0; n=0
one() {  # dump [light]
  local k=$(basename "$(dirname "$1")")_$(basename "$1" .bin)${2:+_$2}
  java -cp "$CP" com.jack.fusiondual.SceneDump "$ROM" "$1" "$W/par/$k.j.s3d" $2 >/dev/null || { echo "java failed $k"; bad=1; return; }
  "$W/scene_dump" "$ROM" "$1" "$W/par/$k.c.s3d" $2 >"$W/par/$k.txt" 2>&1 || { echo "C++ failed $k: $(tail -1 "$W/par/$k.txt")"; bad=1; return; }
  python3 "$R/tests/ctr/scene_compare.py" "$W/par/$k.j.s3d" "$W/par/$k.c.s3d" | sed "s/^[^ ]*/$k/" | cut -c1-260
  [ "${PIPESTATUS[0]}" = 0 ] || bad=1
  n=$((n + 1))
  rm -f "$W/par/$k.j.s3d" "$W/par/$k.c.s3d"
}
hashes() {  # java|cpp list out : J processes, the lines sorted by dump
  local i pids=()
  for ((i = 0; i < J; i++)); do
    if [ "$1" = java ]; then java -Xmx400m -XX:+UseSerialGC -XX:ActiveProcessorCount=1 -cp "$CP" com.jack.fusiondual.SceneBatch "$ROM" "$2" $i $J "/dev/shm/fusion_par_$$_$i" >"$3.part$i" 2>"$3.err$i" &
    else "$W/scene_dump" "$ROM" --batch "$2" $i $J >"$3.part$i" 2>"$3.err$i" & fi
    pids+=($!)
  done
  for i in "${pids[@]}"; do wait "$i" || bad=1; done
  cat "$3".part* | sort >"$3"; cat "$3".err* | grep -v JAVA_TOOL | head -5; rm -f "$3".part* "$3".err*
}
if [ $# -gt 0 ]; then for d in "$@"; do one "$d"; done
else
  S=$HOME/fusion-work; L=$W/par/list.txt; i=0; : >"$L"
  for d in $S/sweep/*.bin $S/sweep_early/*.bin $S/elev/*.bin $S/stabilizer20/*.bin; do
    [ -f "$d" ] && [ "$(stat -c %s "$d")" -ge 396288 ] || continue
    [ $((i % ${EVERY:-1})) = 0 ] && echo "$d" >>"$L"
    [ $((i % 40)) = 0 ] && echo "$d light" >>"$L"
    i=$((i + 1))
  done
  for way in android 3ds; do
    if [ $way = 3ds ]; then export NO_OUTLINE=1; else unset NO_OUTLINE; fi
    hashes java "$L" "$W/par/$way.java"; hashes cpp "$L" "$W/par/$way.cpp"
    k=$(wc -l <"$W/par/$way.java"); n=$((n + k))
    [ "$k" = "$(wc -l <"$L")" ] || { echo "$way: only $k of $(wc -l <"$L") frames came out"; bad=1; }
    diff "$W/par/$way.java" "$W/par/$way.cpp" >"$W/par/$way.diff" || bad=1
    echo "$way: $k frames, $(grep -c '^<' "$W/par/$way.diff") differ"
    for d in $(grep '^<' "$W/par/$way.diff" | awk '{print $2}' | head -4); do case $d in *+light) one "${d%+light}" light ;; *) one "$d" ;; esac; done
  done
fi
echo "$n frames, $([ $bad = 0 ] && echo all identical || echo DIFFERENCES)"
exit $bad
