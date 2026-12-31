#!/bin/bash
# build_test.sh SCRIPTFILE [OUT]: the build with CTR_TEST, which starts the game at once and plays a compiled-in script by frame, because Azahar's input can't be driven
# headless (Fire Emblem Dual 3DS's). SCRIPTFILE is C:
#   #define TEST_SCRIPT { frame, frames, pad bits, tap x, tap y, ff, act, a, b }, ...
#   #define TEST_STATE "sdmc:/3ds/fusion-dual/x.st"     (loaded at frame 2; optional)
#   #define TEST_QUIT 3000                              (optional)
#   #define TEST_PREFS pf.view3d = 1; pf.cam = 0;      (optional: settings, after the saved ones are read)
#   #define TEST_LAUNCHER                               (optional: stay on the launcher)
#   #define TEST_TOURS                                  (optional: the tours not marked seen)
#   #define TEST_REWIND 900 / TEST_REWIND_END 1100      (optional: REWIND held from one frame to the other; pf.rewind = 1 in TEST_PREFS)
# Pad bits are libretro ids: B 1<<0, SELECT 1<<2, START 1<<3, UP 1<<4, DOWN 1<<5, LEFT 1<<6, RIGHT 1<<7, A 1<<8, L 1<<10, R 1<<11.
# act: 1 pause, 2 resume, 3 camera a and light b, 4 3D view a, 10-15 menu pad (MP_*).
set -e
HERE=$(cd "$(dirname "$0")/../../native/ctr" && pwd)
B=${B:-$HOME/fusion-work/ctr/build}
T=${2:-$HOME/fusion-work/ctr/test}
mkdir -p "$T/obj"
cp "$1" "$T/test_script.h"
[ -e "$T/obj/core" ] || ln -s "$B/obj/core" "$T/obj/core"
cp "$B/obj/mgba_version.o" "$B/obj/gbacore3ds.o" "$T/obj/"
rm -f "$T/obj/main.o"
export DEVKITPRO=/opt/devkitpro DEVKITARM=/opt/devkitpro/devkitARM
[ -n "$CTR_EXTRA" ] && rm -f "$T/obj/top3d.o"
cd "$HERE" && make -j6 OUT="$T" OBJDIR="$T/obj" MGBA="${MGBA:-$HOME/src/mgba-fusion}" EXTRA="-DCTR_TEST -I$T $CTR_EXTRA" 2>&1 | grep -E 'error|undefined|3dsx$' | tail -8 | cut -c1-220
