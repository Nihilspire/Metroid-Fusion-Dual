#!/bin/bash
# REWIND (0.12, native/rewind.c) on the PC with the desktop driver (native/drive.c), as Dual Playbook 05 asks:
#  - every step back rebuilds exactly the state taken (its hash), over a walk, a branch (walk B after going back) and back
#    through both;
#  - going back then replaying walk A from there ends on the same memory and picture as walk A did;
#  - REWIND on with nothing held changes nothing (the same walk with it off ends the same);
#  - the cost: microseconds a state, bytes a frame, memory;
#  - a load then a save differs in a few bytes mGBA rebuilds on load, as a slot load does.
# Needs ~/fusion-work/rom.gba and a state from play (~/fusion-work/saves/*.st or any *.st there). About 20 seconds.
(cd $HOME/.cache/fusion-dual-build/native && make ROOT=$HOME/.cache/fusion-dual-build TARGET=host MGBA=$HOME/src/mgba-fusion host 2>&1 | grep -i error)
D=$HOME/.cache/fusion-dual-build/out/host/drive
W=$HOME/fusion-work; T=$W/rw; rm -rf $T; mkdir -p $T/sav; cd $T
ST=$(ls $W/saves/*.st 2>/dev/null | head -1); [ -z "$ST" ] && ST=$(find $W -maxdepth 2 -name "*.st" | head -1)
echo "start state: $ST"
cat > a.txt <<EOF
load $ST
run 2
rw 1 200
walk 300 1 0
ramhash A_end
rwinfo
back 100
walk 200 2 0
rwinfo
back 200
step1
walk 101 1 199
ramhash A_replayed
back 400
rwinfo
EOF
$D $W/rom.gba a.txt $T/sav 2>&1 | grep -v "^fps"
# ON with nothing held changes nothing: the same walk with REWIND off
cat > b.txt <<EOF
load $ST
run 2
walk 300 1 0
ramhash A_end_off
EOF
$D $W/rom.gba b.txt $T/sav 2>&1 | grep ramhash
# cost: 3600 frames of play
cat > c.txt <<EOF
load $ST
run 2
rw 1 200
walk 3600 5 0
rwinfo
EOF
/usr/bin/time -f "%e s %M KB" $D $W/rom.gba c.txt $T/sav 2>&1 | grep -E "rwinfo| s "
cat > d.txt <<EOF
load $ST
run 2
walk 3600 5 0
EOF
/usr/bin/time -f "off: %e s %M KB" $D $W/rom.gba d.txt $T/sav 2>&1 | grep -E " s "
# a slot load then a save: the same few bytes differ as after a REWIND step (fields mGBA rebuilds on load)
cat > f.txt <<EOF
load $ST
run 2
walk 50 3 0
save x.st
load x.st
save y.st
EOF
$D $W/rom.gba f.txt $T/sav >/dev/null 2>&1; echo "slot load then save: $(cmp -l x.st y.st | wc -l) bytes differ of $(stat -c %s x.st)"