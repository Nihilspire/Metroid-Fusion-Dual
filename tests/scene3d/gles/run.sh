#!/bin/bash
# Pictures from the app's own renderer (build.sh first): run.sh rom.gba W H es job ...    Shot.java says what a job is. es: 3, or 2 for the fallback.
O=${GLES_OUT:-$HOME/.cache/fusion-dual-build/gles}
[ -f "$O/libgles.so" ] || { echo "not built: run build.sh first"; exit 3; }
java -Xmx900m --enable-native-access=ALL-UNNAMED -Dgles.lib="$O/libgles.so" -cp "$O/cls" com.jack.fusiondual.Shot "$@" 2> >(grep -v -e JAVA_TOOL -e libEGL -e '^$' >&2)
