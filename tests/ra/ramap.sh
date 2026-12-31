#!/bin/bash
# tests/ra/ramap.sh (0.12): RetroAchievements' GBA addresses (native/ra.c) against the real core, over the driver states
# in ~/fusion-work (tests/ra/ramap.c), with a real battery save in the save region. Builds the host core's library first
# if it's out of date (make, as for out/host/drive). Under a minute. Fire Emblem Dual 0.43's, for Metroid Fusion.
# Run: wsl -e bash "/mnt/c/.../fusion-dual/tests/ra/ramap.sh"
set -e
P=$(cd "$(dirname "$0")/../.." && pwd)
WORK=${FUS_WORK:-$HOME/fusion-work}
MGBA=${MGBA:-$HOME/src/mgba-fusion}
BUILD=${FUS_BUILD:-$HOME/.cache/fusion-dual-build}
B=${B:-$HOME/fusion-ra/map}
mkdir -p "$B/sav"
# the library is built where tools/build_apk.sh builds (native/ is a link back here): the path has no spaces there
mkdir -p "$BUILD/out/host"
ln -sfn "$P/native" "$BUILD/native"
make -s -C "$BUILD/native" ROOT="$BUILD" TARGET=host MGBA="$MGBA" "$BUILD/out/host/libmgba.a"
cd "$BUILD/native"
mapfile -t RCS < <(find rcheevos/src -name '*.c' | sort)
# the Makefile's DEFS (gbacore.c includes mGBA's libretro.c), its host -DGBX_TRACE, and rcheevos' own
clang -O1 -g -w -std=gnu11 -fwrapv -DCOLOR_16_BIT -DCOLOR_5_6_5 -DDISABLE_THREADING -DENABLE_DIRECTORIES -DENABLE_VFS \
  -DENABLE_VFS_FD -DHAVE_FREELOCALE -DHAVE_FUTIMENS -DHAVE_LOCALE -DHAVE_LOCALTIME_R -DHAVE_NEWLOCALE \
  -DHAVE_PTHREAD_CREATE -DHAVE_REALPATH -DHAVE_SETLOCALE -DHAVE_STRDUP -DHAVE_STRLCPY -DHAVE_STRNDUP -DHAVE_USELOCALE \
  -DHAVE_VASPRINTF -DMGBA_STANDALONE -DMINIMAL_CORE=2 -DM_CORE_GB -DM_CORE_GBA -DM_PI=3.14159265358979323846 \
  -DUSE_PTHREADS -D_GNU_SOURCE -D__LIBRETRO__ -DNDEBUG -DGBX_TRACE -DRC_DISABLE_LUA=1 -DRC_HASH_NO_DISC -DRC_HASH_NO_ENCRYPTED -DRC_HASH_NO_ZIP \
  -Imgba_include -I"$MGBA/src" -I"$MGBA/include" -I"$MGBA/src/platform/libretro" -I. -Ircheevos/include -Ircheevos/src \
  -o "$B/ramap" "$P/tests/ra/ramap.c" gbacore.c extract.c rewind.c fusionwide.c "${RCS[@]}" "$BUILD/out/host/libmgba.a" -lm -lpthread
# a copy of a real battery save, so the save region has the game's own bytes in it, then the driver states
cp "$WORK/intro0/sv/game.sav" "$B/sav/game.sav"
STATES=("$B/run600")
for s in mid/boot mid/play full/play new/ng rw/x; do [ -f "$WORK/$s.st" ] && STATES+=("$WORK/$s.st"); done
echo "== rom.gba: 600 frames from the start, then ${#STATES[@]} states"
"$B/ramap" "$WORK/rom.gba" "$B/sav" "${STATES[@]}"
