#!/bin/bash
# build_host.sh: the 3DS port's screens built for the desktop (tests/ctr/linkhost), into ~/fusion-work/ctr/host
set -e
R=$(cd "$(dirname "$0")/../.." && pwd)
W=${W:-$HOME/fusion-work/ctr/host}
mkdir -p "$W"
C=$R/native/ctr
gcc -std=gnu11 -O1 -g -Wall -Wno-unused-parameter -Wno-misleading-indentation -I"$C" "$C/canvas.c" "$C/fusgfx.c" "$C/fuslink.c" "$C/fusmenu.c" "$C/fusscene.c" "$C/hall.c" "$R/tests/ctr/linkhost.c" -lm -o "$W/linkhost"
echo "$W/linkhost"
