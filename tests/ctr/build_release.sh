#!/bin/bash
# build_release.sh [make args]: the 3DS build (native/ctr) into ~/fusion-work/ctr/build, showing only errors, warnings and the result
R=$(cd "$(dirname "$0")/../.." && pwd)
export DEVKITPRO=/opt/devkitpro DEVKITARM=/opt/devkitpro/devkitARM
make -C "$R/native/ctr" -j6 MGBA=$HOME/src/mgba-fusion OUT=${OUT:-$HOME/fusion-work/ctr/build} "$@" 2>&1 | grep -E " error|warning:|undefined|\.3dsx|Error" | grep -v "Entering" | head -${LINES_MAX:-60}
sync
