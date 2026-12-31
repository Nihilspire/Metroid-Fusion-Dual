#!/bin/bash
# DevShot for a phone: the app's 3D renderer on the phone's own graphics chip, off screen, without the app. Makes devshot.jar; then, with adb:
#   adb push devshot.jar dump.bin /data/local/tmp/fd/
#   adb shell "cd /data/local/tmp/fd && CLASSPATH=devshot.jar app_process /system/bin com.jack.fusiondual.DevShot ROM.gba 1920 1080 'dump.bin|out.png|tilt|all|1.0|time=60'"
# Needs what tools/build_apk.sh needs. The dumps are game data: delete the folder on the phone afterwards.
set -e
D=$(cd "$(dirname "$0")" && pwd); S=$D/../../../app/src/com/jack/fusiondual
O=${DEV_OUT:-$HOME/.cache/fusion-dual-build/device}; J=${ANDROID_JAR:-$HOME/src/platforms/android-33/android.jar}
rm -rf "$O"; mkdir -p "$O/cls"
javac -nowarn --release 8 -encoding UTF-8 -cp "$J" -d "$O/cls" "$D/DevShot.java" "$D/../SceneDump.java" "$S/Scene3D.java" "$S/Renderer3D.java" "$S/Fx3D.java" "$S/GlTime.java" "$S/Gba.java" "$S/Native.java" 2>&1 | grep -E 'error|\.java:[0-9]+' || true
dalvik-exchange --dex --min-sdk-version=26 --output="$O/devshot.jar" "$O/cls"
ls -la "$O/devshot.jar"
