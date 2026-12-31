#!/bin/bash
# build_cia.sh - Fusion Dual 3DS as a .cia (HOME Menu title), from the .3dsx build's ELF. Fire Emblem Dual 3DS's.
#   needs: makerom and bannertool in $TOOLS (default /home/claude/work/ctr/tools), Pillow. The icon is the Android launcher icon; the banner is silent, thick 3D text, with no game art.
set -e
HERE=$(cd "$(dirname "$0")/.." && pwd)
ROOT=$(cd "$HERE/../.." && pwd)
TOOLS=${TOOLS:-/home/claude/work/ctr/tools}
OUT=${OUT:-$HOME/fusion-work/ctr/build}
VER=$(grep -E '^VERSION' "$HERE/Makefile" | sed 's/.*:= *//')
B=$OUT/cia; mkdir -p "$B"
# An installed title only gets the services its .rsf lists; a .3dsx gets its host's. Up to 0.6-alpha ir:rst wasn't listed, which is ZL, ZR and the C-Stick.
for s in ir:rst hid:USER dsp::DSP gsp::Gpu fs:USER cfg:u ptm:sysm soc:U ssl:C; do
  if grep -aqF "$s" "$OUT/fusiondual3ds.elf" && ! grep -qE "^ +- $s\s*$" "$HERE/cia/fusiondual.rsf"; then echo "NO CIA: the program asks for $s and fusiondual.rsf doesn't list it"; exit 1; fi
done
python3 -I "$HERE/banner/make_art.py" "$B" "$ROOT/app/res/mipmap-xxxhdpi/ic_launcher.png"
python3 -I -c "import wave,sys; w=wave.open(sys.argv[1],'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(32728); w.writeframes(bytes(4*3273)); w.close()" "$B/silence.wav"
"$TOOLS/bannertool-bin" makebanner -i "$B/banner.png" -a "$B/silence.wav" -o "$B/banner.bnr"
"$TOOLS/bannertool-bin" makesmdh -s "Fusion Dual" -l "Fusion Dual 3DS $VER: the game in 3D + a Link screen" -p "Fan port" -i "$B/icon.png" -o "$B/icon.icn"
"$TOOLS/makerom-bin" -f cia -o "$OUT/Fusion Dual 3DS.cia" -target t -exefslogo \
    -elf "$OUT/fusiondual3ds.elf" -rsf "$HERE/cia/fusiondual.rsf" -icon "$B/icon.icn" -banner "$B/banner.bnr" \
    -major "$(echo "$VER" | cut -d. -f1)" -minor "$(echo "$VER" | cut -d. -f2 | cut -d- -f1)" -micro 0
ls -la "$OUT/Fusion Dual 3DS.cia"
