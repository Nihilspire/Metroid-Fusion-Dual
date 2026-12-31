# The whole game, played by script

`steps.py` plays Metroid Fusion (USA) from power-on to the credits on the PC, with the app's own core. She is a boosted character: she flies along a path through each room (her place is
poked every frame), her energy is filled up, and bosses fall to one more hit after the first. The game does the rest: doors, lifts, navigation rooms, data pads, bosses, cores and scenes
are the real ones, in the story's order. Every frame's buttons and pokes are kept on a tape. The same tape then runs in the app on a device, 340,783 frames, about 95 minutes.

1. `~/fusion-usa` from `tests/setup_work.py` (`FUSION_ROM=usa`), with `tests/sweep.py dumps` and `SWEEP=early`; `~/fusion-play` is the work folder here.
2. `link.sh` builds `libfus.so` (the core and `glue.c`) out of the host build. `mkrooms.py` makes the rooms' collision grids.
3. `whole.sh OUT` plays it all (about 4 minutes), a tape a step. `join.py OUT` joins them, plays the result from power-on again and checks that the game's memory is the same at the end of every piece.
4. `mkplaces.py`/`putplaces.py OUT` take where each step happened: `tests/steps.json`, and `PLACES` in `link.js`. `tests/nexttest.py` checks NEXT against it.
5. `ptbuild.sh` makes the test copy: the app's source with `PlayTape.java` in the frame loop, its own package name (`com.jack.fusiondual.playtest`) and its own key. Never released.
6. `duo.ps1 install`, `feed`, `start`, `pull`: on a two-screen device. The test copy checks the memory at the end of each of the 98 pieces, taps through the Link page's tabs, and writes `play.log`; both
   screens are photographed every 3 seconds. `start -From N` goes on from a piece.
7. `flat.py` finds the frame of each picture and makes the GBA's own picture of it on the PC, `sheet.py` puts the 3D view, the flat picture and the Link page side by side, one or more a room, and
   `linkcheck.py` holds the Link page's values and NEXT against the game's memory and `steps.json`.
8. `anom.py N` lists the pictures least like the GBA's own, `zoom.py OUT ID...` and `more.py OUT N A:R...` lay some out larger, `pos.py FROM TO` prints where she and the camera are, frame by frame, and
   `esc.py PIECE` the escape clock's bytes. The script can push her further off a held camera than a sprite's position can count: the GBA then draws a stray copy of her in view, and LIGHT ON SAMUS stays where she really is.

The pictures, tapes and save states hold game art or data: they stay on the PC, outside this folder.
