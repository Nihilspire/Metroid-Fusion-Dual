#!/bin/bash
# make_release.sh: a clean 3DS release of native/ctr's VERSION into the project folder, as the other Duals deliver: "Fusion Dual 3DS X.3dsx", ".cia",
# "(SD root).zip" (3ds/fusion-dual/ with the .3dsx, readme, mGBA licence and core patch; cias/ the .cia) and "source.zip" (tools/make_source_zip.py --3ds).
set -e -o pipefail
R=$(cd "$(dirname "$0")/../.." && pwd); P=$(dirname "$R")
cd "$R"
export DEVKITPRO=/opt/devkitpro DEVKITARM=/opt/devkitpro/devkitARM
OUT=$HOME/fusion-work/ctr/build
rm -f $OUT/obj/*.o "$OUT/Fusion Dual 3DS.3dsx" "$OUT/Fusion Dual 3DS.cia"
make -C native/ctr -j6 MGBA=$HOME/src/mgba-fusion OUT=$OUT 2>&1 | grep -E " error|3dsx$" || true
OUT=$OUT bash native/ctr/cia/build_cia.sh 2>&1 | tail -1
# both must be new: a failed step above used to leave the last release's file in place
[ "$OUT/Fusion Dual 3DS.3dsx" -nt native/ctr/Makefile ] && [ "$OUT/Fusion Dual 3DS.cia" -nt "$OUT/Fusion Dual 3DS.3dsx" ] || { echo "RELEASE FAILED: no new .3dsx or .cia"; exit 1; }
V=$(grep -E '^VERSION' native/ctr/Makefile | sed 's/.*:= *//')
Z=$HOME/fusion-work/ctr/sdzip; rm -rf $Z; mkdir -p "$Z/3ds/fusion-dual" "$Z/cias"
cp "$OUT/Fusion Dual 3DS.3dsx" "$Z/3ds/fusion-dual/"
cp "$OUT/Fusion Dual 3DS.cia" "$Z/cias/"
cp native/ctr/README.md "$Z/3ds/fusion-dual/README.md"
cp app/assets/licenses/mGBA-MPL-2.0.txt native/mgba-dual.patch "$Z/3ds/fusion-dual/"
cat > "$Z/3ds/fusion-dual/PUT YOUR ROM HERE.txt" <<EOF
Put your own Metroid Fusion ROM in this folder, as any .gba name:
Europe (En,Fr,De,Es,It), game code AMTP, CRC32 974E46AB.
Nothing from the game ships with Fusion Dual 3DS.
Sound needs sdmc:/3ds/dspfirm.cdc (dump it from your 3DS with DSP1).
EOF
rm -f "$P/Fusion Dual 3DS $V (SD root).zip"
(cd $Z && zip -qr -X "$P/Fusion Dual 3DS $V (SD root).zip" 3ds cias)
cp "$OUT/Fusion Dual 3DS.3dsx" "$P/Fusion Dual 3DS $V.3dsx"
cp "$OUT/Fusion Dual 3DS.cia" "$P/Fusion Dual 3DS $V.cia"
python3 tools/make_source_zip.py --3ds --force
ls -la "$P" | grep "3DS $V"
sync
