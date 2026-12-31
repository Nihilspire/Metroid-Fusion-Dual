#!/bin/bash
# SETTINGS > CONTROLS > CONTROLLER BUTTONS (0.12): Keymap.java on the PC (KeymapTest.java, the plain JVM), then the menu's page in headless
# Chromium fed the defaults' list (buttonstest.py). A few seconds. After Portrait of Ruin Dual's tests/keymap.
set -e
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
ANDROID_JAR=${ANDROID_JAR:-$HOME/src/platforms/android-33/android.jar}
O=$(mktemp -d)
trap 'rm -rf "$O"' EXIT
javac -nowarn --release 8 -encoding UTF-8 -cp "$ANDROID_JAR" -d "$O" \
  "$ROOT/app/src/com/jack/fusiondual/Keymap.java" "$ROOT/app/src/com/jack/fusiondual/Gba.java" "$ROOT/app/src/com/jack/fusiondual/Native.java" \
  "$ROOT/tests/keymap/KeymapTest.java"
# the plain JVM, no android.jar: Keymap and Gba must use nothing of Android's but constants (Gba's RAM reads go through Native, never
# called here, so its library is never loaded)
java -cp "$O" com.jack.fusiondual.KeymapTest "$O/describe.json"
python3 "$ROOT/tests/keymap/buttonstest.py" "$O/describe.json"
