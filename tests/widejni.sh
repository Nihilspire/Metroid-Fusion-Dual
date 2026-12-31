#!/bin/bash
# WideJniTest: the app's WIDE calls through its own JNI library built for the PC's JVM, under -Xcheck:jni. Needs the host driver built (make ... host).
#   bash tests/widejni.sh
set -e
ROOT=$(cd "$(dirname "$0")/.." && pwd); B=$HOME/.cache/fusion-dual-build; W=$HOME/fusion-work/widejni; H=$HOME/fusion-work; M=${MGBA:-$HOME/src/mgba-fusion}
JDK=${JDK:-/usr/lib/jvm/java-25-openjdk-amd64}; rm -rf "$W"; mkdir -p "$W/lib" "$W/cls" "$W/inc/android"
echo '#pragma once
#include <stdio.h>
#define ANDROID_LOG_INFO 4
#define ANDROID_LOG_WARN 5
#define ANDROID_LOG_ERROR 6
#define __android_log_print(p, t, ...) (fprintf(stderr, __VA_ARGS__), fputc(10, stderr))
#define __android_log_write(p, t, s) fprintf(stderr, "%s\n", s)' > "$W/inc/android/log.h"
# the host build's own defines (native/Makefile), so the headers agree with libmgba.a
FLAGS=$(make -n -B -s -C "$B/native" ROOT="$B" TARGET=host MGBA="$M" host | grep -- 'fusionwide.c' | grep -o -- ' -[DI][^ ]*' | tr '\n' ' ')
mapfile -t RCS < <(find "$ROOT/native/rcheevos/src" -name '*.c' | sort); cd "$ROOT/native"
gcc -shared -fPIC -O2 -w -fwrapv -std=gnu11 $FLAGS -DRC_DISABLE_LUA=1 -DRC_HASH_NO_DISC -DRC_HASH_NO_ENCRYPTED -DRC_HASH_NO_ZIP -I"$W/inc" -I"$JDK/include" -I"$JDK/include/linux" -I"$ROOT/native" \
  -Ircheevos/include -Ircheevos/src -o "$W/lib/libfusiondual.so" gbajni.c gbacore.c extract.c titlemusic.c rewind.c fusionwide.c rajni.c ra.c "${RCS[@]}" "$(ls "$B"/out/host/libmgba*.a | head -1)" -lpthread -lm
"$JDK/bin/javac" -nowarn -d "$W/cls" "$ROOT/app/src/com/jack/fusiondual/Native.java" "$ROOT/tests/WideJniTest.java"
"$JDK/bin/java" -Xcheck:jni -Djava.library.path="$W/lib" -cp "$W/cls" com.jack.fusiondual.WideJniTest "$H/rom.gba" "$H/mid/play.st" "$W/a.pic" 2> "$W/err.txt" || { tail -5 "$W/err.txt"; exit 1; }
grep -iE "WARNING in native|FATAL" "$W/err.txt" | head -3
printf 'load play.st\nwide 284\nrun 10\ndump2 %s\n' "$W/b.pic" > "$W/s.txt"; (cd "$H/mid" && "$B/out/host/drive" "$H/rom.gba" "$W/s.txt" "$W" > /dev/null)
cmp "$W/a.pic" "$W/b.pic" && echo "the same picture and classes as the driver"