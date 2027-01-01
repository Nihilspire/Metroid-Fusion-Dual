#!/bin/bash
# Compiles Scene3D (+ Gba for constants) with this harness into a Linux-side folder. Native.java only supplies Gba's peek helpers;
# nothing in Scene3D calls them, so it's compiled as it is, never loaded. RendererRun (Renderer3D, Fx3D and GlTime on a GL that only counts) goes in a
# folder of its own, $O/run: java -cp "$O/run" com.jack.fusiondual.RendererRun rom.gba dump ...
set -e
D=$(cd "$(dirname "$0")" && pwd); S=$D/../../app/src/com/jack/fusiondual
O=${SCENE_OUT:-$HOME/.cache/fusion-dual-build/scene3d}
mkdir -p "$O"
javac -nowarn -d "$O" "$D/SceneDump.java" "$D/SceneSeq.java" "$D/SceneDoor.java" "$D/TorusTest.java" "$D/ObjectDepthTest.java" "$D/RevealTest.java" "$D/SpriteListTest.java" "$D/FlatTest.java" "$D/NavScreenTest.java" "$D/PassageTest.java" "$S/Scene3D.java" "$S/Gba.java" "$S/Native.java" 2>&1 | grep -v -e '^Note' -e JAVA_TOOL || true
rm -rf "$O/run"; mkdir -p "$O/run"
(cd "$D/stub" && javac -nowarn -d "$O/run" $(find . -name "*.java"))
javac -nowarn -cp "$O/run" -d "$O/run" "$D/RendererRun.java" "$D/SceneDump.java" "$S/Renderer3D.java" "$S/Fx3D.java" "$S/GlTime.java" "$S/Scene3D.java" "$S/Gba.java" "$S/Native.java" 2>&1 | grep -v -e '^Note' -e JAVA_TOOL || true
echo "classes in $O"
