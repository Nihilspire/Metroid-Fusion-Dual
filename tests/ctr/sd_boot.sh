#!/bin/bash
# sd_boot.sh VERSION: the delivered "(SD root).zip" extracted onto a clean emulated SD card, the ROM added under its long name, then the .3dsx booted from where
# it landed, and the .cia installed (azahar -i) and booted from its .app. Each run reports unmapped memory accesses (a crash on a real 3DS) and the app's log.
R=$(cd "$(dirname "$0")/../.." && pwd); P=$(dirname "$R")
V=${1:?version, e.g. 0.3-alpha}
AZ=${AZAHAR:-/home/claude/work/azahar/squashfs-root/usr/bin/azahar}
A=$HOME/fusion-work/ctr/az6; rm -rf $A; mkdir -p $A/config/azahar-emu $A/data/azahar-emu/sdmc/3ds
cp $HOME/fusion-work/ctr/az/config/azahar-emu/qt-config.ini $A/config/azahar-emu/
SDR=$A/data/azahar-emu/sdmc
(cd $SDR && unzip -q "$P/Fusion Dual 3DS $V (SD root).zip")
cp ${ROM:-$HOME/fusion-work/rom.gba} "$SDR/3ds/fusion-dual/Metroid Fusion (Europe) (En,Fr,De,Es,It).gba"
cp $HOME/sma3d/azahar/data/azahar-emu/sdmc/3ds/dspfirm.cdc $SDR/3ds/ 2>/dev/null
echo "=== .3dsx from the zip"
AZHOME=$A KEEP=1 DISP=93 LOGLINES=6 bash "$R/tests/ctr/azahar_run.sh" "$SDR/3ds/fusion-dual/Fusion Dual 3DS.3dsx" $HOME/fusion-work/ctr/shots/sd_3dsx "w:25 s:a" | grep -v "^ nihil"
echo "=== .cia from the zip"
export XDG_CONFIG_HOME=$A/config XDG_DATA_HOME=$A/data DISPLAY=:93 LIBGL_ALWAYS_SOFTWARE=1 QT_QPA_PLATFORM=xcb
pgrep -f "Xvfb :93 " >/dev/null || { Xvfb :93 -screen 0 1280x1024x24 >/dev/null 2>&1 & XV=$!; sleep 1; }
timeout 60 "$AZ" -i "$SDR/cias/Fusion Dual 3DS.cia" 2>&1 | grep -i "install" | tail -1
APP=$(find "$SDR/Nintendo 3DS" -path "*0f5f0500*" -name "*.app" | head -1)
[ -n "$APP" ] || { echo "CIA DID NOT INSTALL"; exit 1; }
rm -f $SDR/3ds/fusion-dual/fusion-3ds.log $A/data/azahar-emu/log/azahar_log.txt
AZHOME=$A KEEP=1 DISP=93 LOGLINES=4 bash "$R/tests/ctr/azahar_run.sh" "$APP" $HOME/fusion-work/ctr/shots/sd_cia "w:20 s:a" | grep -v "^ nihil"
head -2 $SDR/3ds/fusion-dual/fusion-3ds.log
[ -n "$XV" ] && kill $XV          # only the display this script started
