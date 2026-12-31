#!/bin/bash
# az_script.sh SCRIPT STATE NAME "STEPS" [3D factor]: a CTR_TEST build playing tests/ctr/scripts/SCRIPT.h from the mGBA state STATE (loaded as x.st), in Azahar on its
# own display (:92) and home (~/fusion-work/ctr/az3d), with the 3D slider at the factor (side by side when not 0). Pictures go to ~/fusion-work/ctr/shots/NAME and are
# copied to "3DS renders" beside the project (they hold game art: never publish them).
R=$(cd "$(dirname "$0")/../.." && pwd)
T=$HOME/fusion-work/ctr/test4
B=$HOME/fusion-work/ctr/build bash "$R/tests/ctr/build_test.sh" "$R/tests/ctr/scripts/$1.h" $T
A=$HOME/fusion-work/ctr/az3d
mkdir -p $A/config/azahar-emu $A/data/azahar-emu/sdmc/3ds/fusion-dual
[ -f $A/config/azahar-emu/qt-config.ini ] || cp $HOME/fusion-work/ctr/az/config/azahar-emu/qt-config.ini $A/config/azahar-emu/
F=${5:-0}; RD=$([ "$F" = 0 ] && echo 0 || echo 1)
sed -i -e "s/^factor_3d=.*/factor_3d=$F/" -e 's/^factor_3d\\default=.*/factor_3d\\default=false/' -e "s/^render_3d=.*/render_3d=$RD/" -e 's/^render_3d\\default=.*/render_3d\\default=false/' $A/config/azahar-emu/qt-config.ini
mkdir -p /tmp/fz4; cp "$2" /tmp/fz4/x.st
AZHOME=$A DISP=92 EXTRA_FILES="/tmp/fz4/x.st" KEEP=1 bash "$R/tests/ctr/azahar_run.sh" "$T/Fusion Dual 3DS.3dsx" $HOME/fusion-work/ctr/shots/$3 "$4" | grep -v "^ nihil"
D="$(dirname "$R")/3DS renders"; mkdir -p "$D"
for f in $HOME/fusion-work/ctr/shots/$3/*.png; do [ -f "$f" ] && cp "$f" "$D/$3_$(basename "$f")"; done
sync
