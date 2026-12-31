#!/bin/bash
# The app's 3D renderer on this PC's own GLES driver (Mesa, no window needed): real pictures, real shader compilers. Then: run.sh, or java -cp ... Shot.
# Needs gcc, a JDK, libgles-dev and libegl-dev. Mesa's software driver is enough.
set -e
D=$(cd "$(dirname "$0")" && pwd); S=$D/../../../app/src/com/jack/fusiondual
O=${GLES_OUT:-$HOME/.cache/fusion-dual-build/gles}
rm -rf "$O"; mkdir -p "$O/gen" "$O/cls"
python3 "$D/make_gles.py" "$O/gen"
JH=$(dirname "$(dirname "$(readlink -f "$(command -v javac)")")")
gcc -O1 -w -shared -fPIC -I"$JH/include" -I"$JH/include/linux" -o "$O/libgles.so" "$O/gen/bridge.c" -lGLESv2 -lEGL
javac -nowarn -d "$O/cls" "$O"/gen/android/opengl/*.java "$D/stub/android/opengl/Matrix.java" "$D/../stub/android/opengl/GLSurfaceView.java" "$D/../stub/android/util/Log.java" \
  "$D"/../stub/javax/microedition/khronos/egl/*.java "$D"/../stub/javax/microedition/khronos/opengles/*.java \
  "$D/Shot.java" "$D/../SceneDump.java" "$S/Scene3D.java" "$S/Renderer3D.java" "$S/Fx3D.java" "$S/GlTime.java" "$S/Gba.java" "$S/Native.java" 2>&1 | grep -v -e '^Note' -e JAVA_TOOL || true
echo "built in $O"
