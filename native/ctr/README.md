# Fusion Dual 3DS (alpha)

*Metroid Fusion* on a New 3DS or New 2DS: the game on the top screen, flat or as the live 3D room, and the Link screen on the bottom. The old 3DS isn't a target. Built on Fire Emblem Dual 3DS's port (its frontend, renderer approach, Java-to-C++ scene and tests).

## Install
Extract the SD zip at the card's root. Install `cias/Fusion Dual 3DS.cia` with FBI, or run `3ds/fusion-dual/Fusion Dual 3DS.3dsx` from the Homebrew Launcher.

Put your own ROM in `sdmc:/3ds/fusion-dual`, as any `.gba` name: Metroid Fusion (Europe), game code AMTP, CRC32 `974E46AB`. Nothing from the game ships in these files. Sound needs `sdmc:/3ds/dspfirm.cdc`. Saves, the four save-state slots, settings, signed cards and what's captured from the title go in the same folder.

On first start the launcher boots the ROM with an empty throwaway save folder, presses START to the title by itself, keeps its video memory for the logo (`kit-1-974e46ab.bin`) and then records the title theme once for the menu music (`title-1.wav`, up to 44 seconds), as Android does. Your `game.sav` is never opened for this. Starting the game stops it, and it's done the next time.

## Buttons
All can be changed in Settings > Controller buttons, the combos too. The Circle Pad is always the D-pad, and SELECT + START always opens the pause menu.

| 3DS | Does |
|---|---|
| A, B, L, R, START, SELECT | As on the GBA |
| D-pad, Circle Pad | The D-pad |
| X | 3D camera: Tilt or Low |
| Y | Fast forward on or off (also the FF tab on the Link screen) |
| ZL | 3D on or off |
| ZR, SELECT + START, or MENU on the Link screen | Pause menu |
| C-Stick up / down | 3D zoom |
| L + X, L + Y | Quick save, quick load |
| L + ZL (held) | Rewind, with Settings > Gameplay > Rewind on |
| L + ZR | Fast forward on or off |
| 3D slider | Stereoscopic depth in the 3D view (not on a New 2DS) |

## What's here, against Android
- **Link screen:** `fuslink.c` and `fusgfx.c` are `link.js` and `fusgfx.js` line for line, at the layout `link.js` itself picks for 320 x 240: the MAP and STATUS tabs with the whole pane each, the quiet screen outside play, the FF tab, the app tour and the mission report with a signature. Where Android has BACK there's MENU. Touch works as on Android: tap the map for x2, drag it to look around.
- **Menus:** `fusmenu.c` is `menu.js` and `fuskit.js`, `fusscene.c` is `scene.js`: the launcher over the station and SR388, the standard one-column pages, SAVE STATES with a picture of the top screen on each card, SIGNED CARDS, the launcher's tour, the Konami-code playtest codes.
- **The top screen's borders** are Android's (`BezelTheme`, `GameView.drawBezels`): the room's own most common wall block, live tiles and palette, darkened, with a frame in its darkest and brightest colours; black with Borders off. Android's status numbers in the borders only show when no Link screen does, so never here. Frame the picture, in the 3D view's options, draws the same borders round where the picture would be.
- **Smooth scaling** (Settings > Picture, on at first; Android has no such setting): a GBA pixel is 1.5 of this screen's, and taken one for one every other one came out twice as wide as the next, so letters looked ragged. It was seen on the console in Aria of Sorrow Dual 3DS, whose way out this is: the flat picture is drawn at twice its size and brought down between neighbours, which at 1.5 is each pixel's exact share. Off: hard pixels, as before 0.7. Integer scale doesn't need it; the energy and ammo counters over the 3D view are still taken one for one.
- **Save states:** four slots by the shared rules in `DUAL PLAYBOOK\12-save-states.md`, in the menus only: SAVE on an empty slot saves at once; SAVE on a used slot and every LOAD turn into "Sure?" for 3 seconds and the same button again acts. Plus quick save (its own hidden file), plus the automatic one on quitting. 0.4-alpha and earlier had two slots; their saves are slots 1 and 2.
- **Files on the card** (`sdwrite.c`): everything the app writes goes to a new file on a thread of its own and only then takes the old one's place, and a start after a power-off picks up whichever is whole. The emulator never waits for the card, except before a state is loaded and as the console sleeps or the app closes. A failed write says so on the top screen and is tried again; quitting asks twice if the last place couldn't be kept.
- **3D cameras:** Tilt and Low only (the owner's choice, and Android's since 0.28).
- **No slowdown:** on by default, only while Samus is in a room, as Android (`gbacore3ds.c`, the same `mgba-dual.patch` with the DMA fix).

### Parity table: Android 0.12 to 0.29
What each Android version changed, and what 0.7-alpha does with it. *Scene*: through `Scene3D.java`, translated at build time.

| Android | Change | 3DS 0.7-alpha |
|---|---|---|
| 0.12 | Quiet Link screen outside play | Ported |
| 0.12 | FF tab; fast forward as a switch, x3, no sound | Ported. How fast it really runs depends on the room |
| 0.12 | App tours, launcher and Link | Ported, with the 3DS's words (MENU, two screens) |
| 0.12 | Launcher's pixel scene | Ported (`fusscene.c`) |
| 0.12 | Boss markers, NEXT hidden until tapped, report's date and CLOSE | Ported |
| 0.12 | Controller buttons and combos | Adapted: one function a key and one combo key held with another, from the 3DS's buttons. A long name is cut short to leave its key room |
| 0.12 | Rewind | Adapted: off at first, where Android has it on, with 8 MB of history (`native/rewind.c`) and a state every fourth frame. Its cost on a New 3DS isn't known yet: the log says |
| 0.12 | RetroAchievements | Left out for now: a login, the network and rcheevos are work of their own. Aria of Sorrow Dual 3DS has them since its 0.1, to build from |
| 0.12 | L and R on the touch pad; 0.8's SINGLE SCREEN | Left out: the 3DS has the buttons and always two screens |
| 0.12 | A picked file never replaces a good ROM | Doesn't apply: the ROM is a file you put on the card |
| 0.12 | Crash card, frame queue, live AUTO layout | Doesn't apply: Android's own. The 3DS has its log |
| 0.13 to 0.16 | Hangar floor, sprite fronts, thin railings, gaps, elevator number | Scene; `top3d.cpp` draws the number group |
| 0.17 | Menus to the shared standard; Link tabs MAP and STATUS; LINK PANEL settings; SIGNED CARDS | Ported. Not here: Screen layout, Two-screen options, Link panel on or off, Change ROM. Extra: Zoom as a row |
| 0.18 | Saves protected against a cut-off write; paused when saving on quit fails | Ported as `sdwrite.c`. 0.6-alpha could lose the last place to a power-off in the middle of writing it |
| 0.18 | Rewind keeps its history when memory is short | Ported (the same `rewind.c`) |
| 0.19, 0.20 | Pedestal, stations, elevator lights, enemies in the scene, outlines through margins, pipes, fans, background parallax, SA-X elevator | Scene |
| 0.21, 0.22 | STATUS laid out anew | Ported |
| 0.23 to 0.25 | Five 3D effects and their cost in SHOW FPS | Left out: they're pixel shaders, which this GPU doesn't have, and in 3D it's already the limit in big rooms |
| 0.26 | Wide picture in 2D | Left out: the 3:2 picture already fills 360 of the top screen's 400 pixels, so about 13 GBA pixels a side is all there would be |
| 0.26 | 2D effects | Left out for now. Not as shaders, but Aria of Sorrow Dual 3DS shows another way (the picture cut into planes, a light map in the texture stages): work of its own for this game |
| 0.26 | Sprites past the GBA's screen in 3D | Scene, with the second copy of IWRAM it needs in `top3d.cpp` |
| 0.27 | Menu music from your ROM's title theme | Adapted: recorded at 21,845 Hz in one channel, a few milliseconds at a time between the launcher's frames |
| 0.28 | Only TILT and LOW | So since 0.1-alpha |
| 0.29 | Thin fences, coral, nets, trusses; far blend; Main Deck 49 and 69 | Scene. The 3DS leaves the outline strips off except on thin art, which needs them to lose its dark folded sides |

## How the 3D view is built
- **One scene source:** `tools/java2cpp.py` makes `scene3d_gen.h` from `app/src/com/jack/fusiondual/Scene3D.java` and `Gba.java` at build time. `jrt.h` is the bit of Java it leans on (Fire Emblem's, plus `HashMap.values()` and `Arrays.equals`). Change `Scene3D.java`, not the output. The few places where Fusion's Java needs a C++ form are named in `java2cpp.py` (`FIXES`), and the script fails if one moves.
- **The thread:** Scene3D builds from a copy of the game's memory on the third core (else the second, else the main one at the lowest priority). The emulator never waits for it. While the 3D view is up the flat picture isn't drawn, which is what leaves that core free.
- **No pixel shaders** on this GPU, so `top3d.cpp` does Renderer3D's fragment shader another way:
  - Terrain textures are palette indices on Android. Here the scene's thread looks the colours up itself into RGBA5551 textures (GBA colours exactly), written straight in the GPU's tiled order. It converts only the 8x8 tiles that changed, and on a palette change only the tiles that use a changed palette row.
  - BG1's mask (sprites and BG0 cut where BG1 is in front) is a second texture unit reading BG1's own texture at the pixel's place in the room; the side faces' dark crevice, the GBA's blend (constant blend factors), the fade (BLDY) and LIGHT ON SAMUS (a third texture, the falloff laid flat on the room) are texture combiner stages.
  - Renderer3D clears depth before the sprites. Here the room draws into the back half of the depth range and the sprites into the front half.
  - Each layer's chunks are joined into one vertex buffer when the set in view changes, so the main core makes about ten draws a frame, not hundreds.
- **Stereo:** two eyes from the 3D slider, the screen's plane at the room's middle.

## Build
```
make -C native/ctr MGBA=$HOME/src/mgba-fusion OUT=$HOME/fusion-work/ctr/build
OUT=$HOME/fusion-work/ctr/build bash native/ctr/cia/build_cia.sh
python3 tools/make_source_zip.py --3ds
```
devkitARM + libctru + citro3d in `/opt/devkitpro`, makerom and bannertool in `/home/claude/work/ctr/tools`. mGBA is the libretro fork at 7a12d6d with `native/mgba-dual.patch`.

## Tests
- `tests/ctr/scene_parity.sh`: the generated C++ against the Java on real frames, every vertex and texture byte, as Android draws it and as the 3DS does (no outline strips), six at a time (`EVERY=n` for every n-th dump of both room sweeps). Needs `tests/scene3d/build.sh` first.
- `tests/ctr/scene_counts.sh [OLD_SOURCE_DIR]`: vertices a room in both cameras, against an older version's source when it's given one.
- `tests/ctr/render_parity.py [tilt|low] [dump...]`: the 3DS's own pictures (a `CTR_TEST` build in Azahar draws driver dumps instead of the game and saves its top screen, `TEST_DUMPS` in `main.c`) against Renderer3D's GLSL in headless Chromium on the same frames and camera.
- `tests/ctr/link_parity.py [WORD...]`: the Link screen's and the menus' C against `link.js` and `menu.js`, pixel by pixel, one list of steps driving both. What the 3DS does its own way is put into the served JS by the two lists at the script's top, so nothing is masked and a change on Android's side that touches one stops the test. `tests/ctr/build_host.sh` builds `linkhost` first.
- `tests/ctr/build_test.sh SCRIPT` + `tests/ctr/azahar_run.sh`: a build that plays a compiled-in script by frame (Azahar's input can't be driven headless) and takes pictures. Scripts in `tests/ctr/scripts`.

`fusion-3ds.log` in the data folder has each five seconds' frame rates and timings, the scene's build and conversion times and how many tiles it converted. **Read it from a device before changing anything for speed**: Azahar counts instructions, so its times only compare builds.

## Changes
**0.6-alpha:** Android 0.11's two 3D fixes, through the shared scene. The far wall (BG3) is centred where the camera's middle line meets it, so the tilted camera no longer shows a band of backdrop under far-back walls (Main Deck 46, Main Deck 71) and the far wall lines up with the flat picture; `top3d.cpp` moves the far plane's light with it. The red stripe across the tops of blocks is gone: the side faces' fold now starts inside the art's outline. Android also puts the outline on a strip at each side face's back edge, but on the 3DS that costs up to 62% more vertices (Main Deck 3 in Tilt, 123k to 199k), and this GPU is already the limit in big rooms, so `top3d.cpp` turns it off (`Scene3D.outlineStrips`): the vertex count is 0.5-alpha's exactly. `tests/ctr/scene_parity.sh`: identical to the Java on its 16 frames both ways and on 4 big rooms without the strips (`NO_OUTLINE=1`).

**0.5-alpha:** Android 0.10's save state menu (`DUAL PLAYBOOK\12-save-states.md`). Four slots instead of two (0.4-alpha's two are slots 1 and 2). The pause menu's SAVE STATE and LOAD STATE pages are one SAVE STATES page in `fusmenu.c`, with SAVE and LOAD on each card and the button asking (SURE?) instead of a Yes/No; the launcher's LOAD STATE opens it with SAVE dim. The Link screen's cards (`fuslink.c`) take link.js's shared words and rules; on this screen's narrow pane they're one column with the picture beside the words, so SURE? and YESTERDAY fit. After a load the top screen says "Loaded slot n". The version shown in the menus and on the Link screen now comes from the Makefile: 0.4-alpha's screens still said 0.3-alpha.

**0.4-alpha:** Android 0.9's sprite fix, through the shared scene: in the 3D view, where two sprites overlapped, which one showed came down to rounding once the camera turned (Samus cut off at the knees on a navigation console, nearly hidden in a save station, the recharge monitor's screen missing). Sprites now go in the game's order, each a hair nearer than the last. `tests/ctr/scene_parity.sh`: the C++ scene is identical to the Java on its 16 frames and on 5 that showed the fault. The Homebrew Launcher shows this build's own version (0.3-alpha's said 0.1-alpha). Nothing else changed; Android 0.8's SINGLE SCREEN layout isn't here.

**0.3-alpha:** matches Android Fusion Dual 0.7 where 0.2 didn't: the borders beside the flat picture are the room's own wall (Android's default, BORDERS on) instead of a dark grid, and DISPLAY has Android's rows (Integer scale for 0.2's 1:1 shape; no Smooth, which Android doesn't have). FRAME frames the whole picture area in the 3D view, as Android's overlay does, also with integer scale. Settings saved by 0.2 aren't read (the file's layout changed), so they start at Android's defaults. The scene, Link screen and menus were already Android's. The test helpers now live in `tests/ctr` (`build_release.sh`, `az_script.sh`, `make_release.sh`).

**0.2-alpha:** 0.1-alpha crashed on a real New 3DS on its first frame (its log stopped after the 3D view's setup). The flat picture's setup unbound texture units 1 and 2 with `C3D_TexBind(n, NULL)`, and citro3d reads the texture's format before storing it, so it read address 0xC. Azahar reads unmapped memory as 0 and carried on, logging it only in its own log file. `tests/ctr/azahar_run.sh` now reports every unmapped access from that file; none are left on the launcher, the title capture, a new game with 3D, light and pause, or the route through doors. Also: the 3D view's thread doesn't start if its setup failed, and the log has a line for each start-up step and the memory the 3DS gave the app.

## Not yet confirmed
0.1-alpha's crash on start is fixed and 0.2-alpha ran on a New 3DS (its log); 0.3 to 0.6-alpha haven't been run on the device yet. Only a device can show the frame rate, the GPU's time for two eyes, whether texture writes from the scene's thread tear while the GPU reads them, and the CIA's behaviour.
