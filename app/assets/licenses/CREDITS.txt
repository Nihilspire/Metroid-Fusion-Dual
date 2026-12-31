# Fusion Dual: credits

Copyright (C) 2026 Nihilspire

Fusion Dual is free software: you can redistribute it and/or modify it under
the terms of the GNU General Public License as published by the Free Software
Foundation, either version 3 of the License, or (at your option) any later
version. It comes with no warranty. The parts named below are other people's
work, and each keeps its own licence. In the source, `LICENSE` is the app's own
and the others are in `app/assets/licenses`; the app's APK has them all in
`assets/licenses`.

## The emulator

**mGBA**, by Vicki Pfau (endrift) and contributors, in the libretro project's
version (https://github.com/libretro/mgba, commit `7a12d6d`): Mozilla Public
License 2.0 (`mGBA-MPL-2.0.txt`). This app changes it, for NO SLOWDOWN and for
the wide picture: `native/mgba-dual.patch` has every change, and
`tools/setup_toolchain.sh` fetches mGBA and applies it. The built-in BIOS is
mGBA's own.

Built with it, their notices in `others.txt`:

- **inih**, by Ben Hoyt (BSD, 3 clauses)
- **libretro.h**, by the RetroArch team (MIT)

## RetroAchievements

**rcheevos** 12.3.0, by RetroAchievements.org
(https://github.com/RetroAchievements/rcheevos): MIT (`rcheevos-MIT.txt`), with
an MD5 by L. Peter Deutsch (zlib licence, in `others.txt`).

`native/ra.c`, between it and the app, goes back to `ra_client.c` of
**SeedlessDS** by SapphireRhodonite
(https://github.com/SapphireRhodonite/SeedlessDS): GNU General Public License,
version 3 or later. It is built into the app, so the whole app has the same
licence (`LICENSE`, and `GPL-3.0.txt` in the app).

The achievement set and its pictures come from retroachievements.org.

## How the game works

**The Metroid Fusion decompilation**, by YohannDR and contributors
(https://github.com/metroidret/mf): MIT (in `others.txt`). The names and layout
of the game's memory come from it, and the sector maps, the wide picture and
the 3D view follow what it worked out about the game.

## Smaller parts

- `tools/include/jni.h` and `jni_md.h` are OpenJDK's (GPL version 2 with the
  Classpath exception). They're only used to build the app.
- A few arithmetic routines of LLVM's compiler-rt (Apache 2.0 with LLVM's
  exceptions) are linked into the app's library.

## The game

Nothing from Metroid Fusion is in the app or its source. You pick your own game
file, and the app reads the pictures, letters, maps and music it uses from that.

Metroid is a trademark of Nintendo. This project isn't affiliated with
Nintendo or RetroAchievements.org.
