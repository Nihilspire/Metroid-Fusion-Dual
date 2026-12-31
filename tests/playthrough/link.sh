#!/bin/bash
# libfus.so: the app's core and glue (glue.c) for Python (fp.py), into ~/fusion-play. After the host build: make -C native TARGET=host MGBA=... host
set -e; HERE=$(cd "$(dirname "$0")" && pwd); N=${NATIVE:-$HOME/.cache/fusion-dual-build}; M=${MGBA:-$HOME/src/mgba-fusion}; mkdir -p ~/fusion-play; cd "$HERE/../../native"
D="-DGBX_TRACE -DCOLOR_16_BIT -DCOLOR_5_6_5 -DDISABLE_THREADING -DENABLE_DIRECTORIES -DENABLE_VFS -DENABLE_VFS_FD -DHAVE_FREELOCALE -DHAVE_FUTIMENS -DHAVE_LOCALE -DHAVE_LOCALTIME_R -DHAVE_NEWLOCALE
 -DHAVE_PTHREAD_CREATE -DHAVE_REALPATH -DHAVE_SETLOCALE -DHAVE_STRDUP -DHAVE_STRLCPY -DHAVE_STRNDUP -DHAVE_USELOCALE -DHAVE_VASPRINTF -DMGBA_STANDALONE -DMINIMAL_CORE=2 -DM_CORE_GB -DM_CORE_GBA
 -DM_PI=3.14159265358979323846 -DUSE_PTHREADS -D_GNU_SOURCE -D__LIBRETRO__ -DNDEBUG"
clang -O2 -g -fPIC $D -I"$N/native/mgba_include" -I"$M/src" -I"$M/include" -I"$M/src/platform/libretro" -fwrapv -std=gnu11 -Wno-everything "$HERE/glue.c" -I. -shared \
  gbacore.c extract.c titlemusic.c rewind.c fusionwide.c "$N/out/host/libmgba.a" -lm -o "${1:-$HOME/fusion-play/libfus.so}"
