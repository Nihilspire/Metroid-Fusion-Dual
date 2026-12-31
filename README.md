# Metroid Fusion Dual 0.32 - Initial Release

A mod for *Metroid Fusion* (Game Boy Advance, USA or Europe) on two screens: the game on the main screen, in widescreen or in
live 3D if you like, and a companion page (the Link screen) on the other. The Link screen keeps the sector map open and
follows you on it, points to where the story goes next when you ask, and shows Samus's suit, weapons and tanks at a
glance. Mainly for dual-screen handhelds, but it works on single-screen ones too, with the Link screen as a slide-out
panel.

![Metroid Fusion Dual, for Metroid Fusion on the Game Boy Advance. A mod by Nihilspire](social-preview.png)

## AI assisted?
- Feel free to skip if you feel strongly about the topic. Initial RAM mapping and code was done with assistance of
  Claude's `Opus 5.5` and `Opus 5.6` models. Code is open source so feel free to human it up if you want to.

An unofficial fan project for Android. You need your own copy of the game: nothing from the game comes with the app.

## Design Philosophy
The goal of these projects is to take the most common complaints of a game and see if they can be mitigated through more information. Old reviews, internet forums, and videos are researched beforehand to see where extra information can help. We want something that feels less like it's tacked on and more like the actual game's systems expanded.

## What it does
*The clips were filmed on a PC, from test saves. The white dots are taps, and the gold ring in the items clip only shows where to look.*

- **The sector map, always open (MAP):** the game's own map, live, filling in as you explore, with doors, save,
  recharge, navigation and data rooms as the pause screen shows them. Samus is the blinking square, and a red diamond
  marks a boss still to beat, once the map shows its room. Tap the map to switch between X1 and X2, drag to look around,
  and use the arrows to read the other sectors.

  ![The sector map filling in as Samus runs, zoomed with a tap, then the other sectors](gifs/01-the-whole-map-is-always-open.gif)

- **Where to go next (NEXT):** tap NEXT for the story's next goal, with a dotted line to it on the map and how far it is.
  It stays hidden until you tap, and hides again at each new goal, so it doesn't spoil anything by itself. GUIDE turns it
  off.

  ![A tap on NEXT names the next goal and dots the way to it on the map](gifs/02-know-where-to-go-next.gif)

- **Items on the map:** each missile, energy and power bomb tank the map shows is a ring until you have it and a filled
  square after.

  ![A missile tank's mark on the map changing as Samus takes it](gifs/03-items-tick-off-as-you-find-them.gif)

- **Your suit at a glance (STATUS):** energy, missiles and power bombs, every beam, missile, suit and ability you have,
  your E-tanks, the hatch levels that are open, your item percentage and the tanks found in this sector. During an escape
  the clock is there too.

  ![The STATUS tab with Samus's suit, weapons and energy](gifs/10-your-suit-at-a-glance.gif)

- **Widescreen (WIDE PICTURE):** in 2D the room carries on past both sides of the GBA's picture to fill your screen, with
  its enemies and doors, and nothing is stretched. On at first.

  ![The Game Boy Advance's picture, then the same run in widescreen](gifs/08-widescreen-with-proper-rendering.gif)

- **Every room in 3D (3D VIEW):** press R3 and the room you're in is built in 3D while you play, from the game's own art:
  walls and floors stand out, fences and railings are thin, and Samus runs in front. Two cameras: TILT and LOW. Off at
  first.

  ![The same room flat, then in 3D](gifs/04-every-room-in-real-3d.gif)

  ![The 3D view from the TILT and LOW cameras](gifs/05-see-it-from-tilt-or-low.gif)

- **Light, water and shadows (EFFECTS):** in the 3D view lava and acid glow, shots and lamps light the walls, water
  ripples and mirrors the room, Samus casts shadows, and vapor and dust drift by. Each of the five has its own switch.

  ![The 3D effects switched on in a lava room and under water](gifs/06-lava-glows-and-water-ripples.gif)

- **The same effects in 2D (2D EFFECTS):** the five again for the flat picture, each off at first.

  ![The effects switched on in the flat 2D picture](gifs/09-light-and-shadow-in-2d-too.gif)

- **Explore by Samus's light (LIGHT ON SAMUS):** in the 3D view the room goes dark and a light goes with her. Off at first.

  ![A cave gone dark, with a light that goes with Samus](gifs/07-explore-by-samuss-light.gif)

- **One screen (SINGLE SCREEN):** the game fills the screen and the Link screen slides in over it as a panel, while the
  game keeps running. With SCREEN LAYOUT on AUTO, the app picks this by itself on a one-screen device.

  ![On one screen, the Link screen sliding in over the game](gifs/11-one-screen-the-map-slides-in.gif)

- **Mission report:** through the ending and the credits, the Link screen shows your time, item percentage, tanks and
  abilities with the date, and a field for your signature. Tap the field and it fills the screen, so you can sign with your
  finger; SAVE keeps the card under SIGNED CARDS. On one screen the signed card then shrinks to a small box at the edge, so
  you can watch the credits.

  ![Signing the mission report with a finger on the whole screen](gifs/12-sign-your-ending.gif)

- **Rewind (REWIND):** hold L3 and X to go back, up to about four and a half minutes of play.
- **Fast forward:** three times the speed, without sound: let go of L3 on its own, press L3 + R1, or tap FF on the Link
  screen; again for normal speed.
- **Save states (SAVE STATES):** four slots, each with a picture and the time, plus a quick save and CONTINUE.
- **Less slowdown (NO SLOWDOWN):** extra speed for the busy rooms where the GBA slowed down. On at first.
- **Your own buttons (CONTROLLER BUTTONS):** every function on any button, plus combos with one COMBO KEY.
- **The launcher:** the station over SR388 in GBA-style pixels, drawn for this app, with the game's own logo and title
  theme, which the app records from your game file (MENU MUSIC turns the theme off).
- **Tours:** the launcher and the Link screen each show a short tour the first time, saying what each part does.
- **RetroAchievements (softcore):** log in with your RetroAchievements.org account and earn *Metroid Fusion*'s
  achievements as you play. ACHIEVEMENTS lists the whole set.

## What you need
- **Android 6.0 or newer**, 64-bit (arm64-v8a).
- **Two screens or one.** Two show the full layout. On one, the Link screen slides in over the game (see Screens). See
  "What has been tested" for the devices it has run on.
- **Your own *Metroid Fusion* game file, the USA or the Europe version:** a plain `.gba` file of 8 MB, not zipped.
  - USA (English): CRC32 `6C75479C`, SHA-1 `ca33f4348c2c05dd330d37b97e2c5a69531dfe87`.
  - Europe (English, French, German, Spanish, Italian): CRC32 `974E46AB`, SHA-1
    `cc46d54b70c1ee38c856ee6e58ec712136763389`.

  The app checks the file when you pick it and refuses any other. **The Japanese version isn't supported.** Each version
  keeps its own saves, so you can change from one to the other and back.
- **No BIOS file:** the emulator has its own.

## What has been tested
Every room and every door has been checked on a PC, in 2D, in widescreen and in 3D. On real handhelds:

- **Retroid Pocket Duo (two screens):** version 0.31 ran the whole USA game there, from power-on to the end of the credits,
  in the 3D view with the LOW camera and every effect on. A script did the playing, with Samus's energy kept full. Pictures
  of 251 rooms were compared with the GBA's own; the four faults that showed are fixed in 0.32. Earlier versions, up to
  0.26, have been played there.
- **Konkr Pocket Advance and AYANEO Pocket S (one screen):** only older versions, 0.14 and 0.16, have been run there.

**Not confirmed on any device yet:**
- What's new in 0.32: signing on the whole screen, the small signed card over the game on one screen, the escape clock as it
  is now, and the four fixes in 3D.
- The launcher's music.
- WIDE PICTURE and 2D EFFECTS: only their speed has been measured on a handheld.
- The Link screen sliding in by itself on a one-screen device (SCREEN LAYOUT at AUTO).
- Any other two-screen setup: AYN Thor, Surface Duo, a TV or monitor.
- RetroAchievements with a real account: tested only against a stand-in server, and only with the Europe version.
- A whole game played by a person, from start to finish.

If you try one of these, a note on how it went is welcome.

## Install
1. Download `Fusion.Dual.0.32.apk` from the Assets of the latest release: <https://github.com/Nihilspire/Metroid-Fusion-Dual/releases/latest>
2. Open it on the device. The first time, Android asks you to allow installs from the app you opened it with (your
   browser or file manager).
3. Start **Fusion Dual**. A short tour of the launcher comes up: go through it, or choose **SKIP**. Choose **PICK ROM** and
   pick your game file. The app keeps its own copy, so the file can stay where it is.
4. The app reads the title screen from your game file, then records the title theme in the background. Your save isn't
   touched.
5. Choose **START GAME**.
6. For the 3D view, press R3, or turn on SETTINGS > PICTURE > 3D VIEW > 3D VIEW.

**Updating:** install the new APK over the old one. Your saves stay. New versions:
<https://github.com/Nihilspire/Metroid-Fusion-Dual/releases>

**Uninstalling deletes your saves, save states and signed cards,** and this version has no way to take them out first.

## Screens
SETTINGS > PICTURE > SCREEN LAYOUT. AUTO is the default.

| SCREEN LAYOUT | Main screen | Second screen |
|---|---|---|
| **AUTO** | The game | The Link screen. With no second screen, the same as SINGLE SCREEN |
| **SECOND SCREEN** | The game | The Link screen. With no second screen, LINK PANEL in the pause menu opens it over the game |
| **SINGLE SCREEN** | The game fills it; the Link screen slides in over it (the arrow at the right edge, LINK PANEL in the pause menu, or F4 on a keyboard) | Not used |

SETTINGS > PICTURE > TWO-SCREEN OPTIONS has the rest:
- **SPLIT** (AUTO, OFF, SIDE BY SIDE, TOP + BOTTOM) and **HINGE GAP** divide one tall or spanned screen in two.
- **SWAP SCREENS** puts the game on the other screen.
- **LINK SIDE PANEL** puts the Link screen beside the game on one wide screen.
- **SECOND DISPLAY** (on by default) puts the Link screen on a second display when one is connected.

**To play without the Link screen,** turn off SETTINGS > LINK PANEL > LINK PANEL. An ending you play through then leaves
no card to sign.

## Controls
Face buttons are named by position, as on a Nintendo-style pad: B is the bottom one, A the right, Y the left, X the top.

| Button | Does |
|---|---|
| D-pad | D-pad |
| B / A | B / A |
| Y / X | Turbo B / turbo A |
| L1 / R1 | L / R |
| Select, Start | Select, Start |
| L2 / R2 | Quick save / quick load |
| L3 | Fast forward on or off (when let go), and the COMBO KEY while held |
| L3 + L1 / L3 + L2 | Save to slot 1 / load slot 1, without asking |
| L3 + X (hold) | Rewind |
| L3 + R1 | Fast forward on / off |
| R3 | 3D view on or off |
| Mode, Back, or Select + Start | Pause menu. If the Link panel is open over the game, Back shuts it first |

Every function, the COMBO KEY and each combo can be changed in SETTINGS > CONTROLLER BUTTONS: pick a row, then press its
new button; a button already in use swaps with it. Back can't be changed. BACK TO DEFAULTS puts the table above back.
LINK PANEL, 3D CAMERA, 3D ZOOM and REWIND have no pad button of their own at first: give them one there. On a device
without buttons an on-screen pad appears (SETTINGS > TOUCH PAD: AUTO, ON or OFF, and PAD OPACITY).

**Keyboard:** arrow keys, Z / X are B / A, A / S are L / R, Enter is Start, right Shift is Select, Esc the pause menu, Tab
fast forward, F5 / F7 quick save / load, F2 the 3D view, F3 the 3D camera, F4 the Link panel, Page Up / Page Down zoom
the 3D view.

## The Link screen
Tap a tab at the bottom to switch:
- **MAP:** the sector's map, with NEXT under it. Below that it says whether you've downloaded the sector's map and how
  many squares of it you've been in.
- **STATUS:** Samus's suit with her beams, missiles, gear and moves round it, and the counts along the bottom.
- **FF:** fast forward on or off. It lights while it's on.

Outside play (the title, picking a save, cutscenes, conversations) the Link screen shows the game's logo, dimmed. The
tabs come back when play does.

## Default Settings
- **PICTURE:** SCREEN LAYOUT (AUTO), TWO-SCREEN OPTIONS, WIDE PICTURE (ON), 2D EFFECTS (OFF), 3D VIEW, PICTURE SHAPE (3:2,
  or STRETCH), INTEGER SCALE (OFF), GBA LCD COLORS (OFF), FRAME BLEND (OFF), BORDERS (ON), SHOW FPS (OFF).
- **PICTURE > 3D VIEW:** 3D VIEW (OFF), CAMERA (TILT; LOW), DEPTH (100%), EFFECTS, LIGHT ON SAMUS (OFF), FRAME THE PICTURE
  (OFF).
- **EFFECTS** (for 3D, each ON) and **2D EFFECTS** (each OFF):
  - LIGHT AND GLOW: acid, lava, shots and lamps shine on what's near them.
  - LIVING LIQUIDS: water, lava and acid ripple, mirror the room and get murkier with depth.
  - SHADOWS: Samus and the walls cast them.
  - VAPOR AND DUST: over lava and acid, and in the air.
  - CLEAN EDGES: smooth edges and even pixels.
- **GAMEPLAY:** NO SLOWDOWN (ON), REWIND (ON), GAME SOUND (ON), MENU MUSIC (TITLE THEME), SKIP LAUNCHER (OFF). From the
  launcher also APP TOUR and CAPTURE TITLE AGAIN (the logo and the music); in a game, RESET GAME.
- **LINK PANEL:** LINK PANEL (ON), TAB SIZE (NORMAL), GUIDE (ON), ALL ROOMS (OFF; ON shows rooms you haven't seen), MAP ZOOM
  (X1), and in a game LINK TOUR.
- **TOUCH PAD:** TOUCH PAD (AUTO), PAD OPACITY (70%).
- **CONTROLLER BUTTONS:** every function, the COMBO KEY and each combo (see Controls).
- **RETROACHIEVEMENTS** (OFF): softcore only. ON / OFF, LOG IN or LOG OUT, and ACHIEVEMENTS once the set is loaded.
- **SIGNED CARDS** (once you've signed one; in a game it's in the pause menu): your last 20 mission reports. DELETE asks
  first, and a deleted card can't be brought back.

## Saves
- **The game's own save** (the save rooms) is kept in the app and written when you pause, quit or leave the app.
- **CONTINUE** starts where you left off: the app keeps your place when you leave the game. START GAME then asks first
  (SURE?), since that place is left behind; your game's own saves stay.
- **SAVE STATES** (the launcher and the pause menu): four slots, each with a picture and the time. SAVE over a used slot
  and every LOAD take a second tap (SURE?).
- **Quick save and load** (L2 / R2) use a slot of their own and don't ask.
- **REWIND** goes back through what you played since the last load.
- **Saves can't be brought in from another emulator or taken out** in this version.
- **Pause menu:** RESUME, LINK PANEL (when the Link screen isn't showing), SAVE STATES, ACHIEVEMENTS (while a set is
  loaded), SIGNED CARDS (once there's one), SETTINGS, QUIT TO TITLE.

## RetroAchievements and your data
SETTINGS > RETROACHIEVEMENTS, off at first. Turn it on and LOG IN with your RetroAchievements.org account (it needs an
internet connection). Unlocks show as cards over the game.
- **Your password** is typed into the app's own box and sent once, over HTTPS, to retroachievements.org. The app keeps
  only the login token it gets back. LOG OUT forgets it.
- **What's sent to retroachievements.org:** your user name and token, the game's fingerprint (a hash of the ROM, not the
  ROM), each achievement you unlock, and while you play, what you're doing in the game. While RETROACHIEVEMENTS is OFF the
  app sends nothing.
- **Pictures:** the badges and the game's icon are downloaded from media.retroachievements.org and kept on the device.
- Save states, rewind and fast forward all stay usable (softcore).

## Known issues
- **3D speed:** measured only on the Retroid Pocket Duo. Over the whole game, with the LOW camera and every effect on,
  version 0.31 averaged 59.5 pictures a second, and was under 55 in 47 of 5,679 seconds. If play feels slow on yours, turn
  CLEAN EDGES off first, then the other EFFECTS.
- **3D view:** 27 of the 382 rooms still have small flaws. The game's heat haze and its own water wobble don't show in 3D.
  Menus and cutscenes are always the flat picture.
- **WIDE PICTURE** fills the sides only: on a screen taller than 3:2 the picture isn't carried on above and below. Menus,
  the title, the map and cutscenes stay at the GBA's shape.
- **CONTINUE:** if you close the app from the recent apps list in the same moment it saves your place, CONTINUE goes back
  to the place before. Use QUIT TO TITLE first, or a save state.
- **RetroAchievements:** unlocks made offline wait in memory; if the app is closed before the connection comes back, they
  aren't sent.

Found a problem? Message on discord or put a note on the github. If the app closed by itself, its next start says so and
where the crash report is (`last-crash.txt`, in `Android/data/com.jack.fusiondual/files`; on newer Android versions you
may need a PC to reach that folder): please send that with it. It holds the version, what the app was doing and the error,
never your password, account name or saves.

## Source and licence
Fusion Dual is free software under the GNU General Public License, version 3 or later (`LICENSE`). This repository is its
source, and `Fusion.Dual.0.32.source.zip` is beside the APK. `CREDITS.md` names every part made by others, and their
licences are in `app/assets/licenses` (in the APK, `assets/licenses`).

It's built on mGBA, under the Mozilla Public License 2.0. This project's changes to mGBA are in `native/mgba-dual.patch`, and
the build script fetches the exact mGBA version they go on.

## Source layout
| Path | |
|---|---|
| `app/` | The Android app (Java). `assets/menu` is the launcher and pause menu, `assets/link` the Link screen (HTML and JS) |
| `native/` | The emulator's front end, the wide picture, rewind, crash reports and RetroAchievements (C), and a test driver for the PC (`drive.c`) |
| `native/ctr/` | An early Nintendo 3DS version. Not part of this release |
| `tools/` | Build scripts and the icon maker |
| `tests/` | The tests. Those that run the game need your own ROM |
| `RAM-MAP.md` | What the app reads from the game's memory |

**Building** (on Linux or WSL, no NDK needed):
```
bash tools/setup_toolchain.sh      # bionic headers, stub libraries, android.jar, mGBA with the patch
bash tools/build_apk.sh            # -> out/Fusion Dual <version>.apk
```
Needs clang, lld, llvm, aapt, zipalign, apksigner, dalvik-exchange and openjdk-17. The signing key isn't in the repository,
so an APK you build is signed with a key of your own and can't update an installed release.

## Credits
- **Emulation:** mGBA by Vicki Pfau (endrift) and contributors, libretro port (MPL-2.0,
  <https://github.com/libretro/mgba>), with this project's patch for NO SLOWDOWN and WIDE PICTURE.
- **How the game works inside:** the *Metroid Fusion* decompilation by YohannDR and contributors (MIT,
  <https://github.com/metroidret/mf>). The app's RAM map, its sector maps and parts of the widescreen and the 3D view
  follow what that project worked out.
- **RetroAchievements:** rcheevos by the RetroAchievements team (MIT, <https://github.com/RetroAchievements/rcheevos>),
  joined to the app with code that began in SeedlessDS by SapphireRhodonite (GPL-3.0-or-later,
  <https://github.com/SapphireRhodonite/SeedlessDS>). The achievement set and its pictures come from
  retroachievements.org. This app isn't affiliated with RetroAchievements.org.
- **Link screen, widescreen, 3D view and effects:** this project's own work from the game's ROM and RAM.

*Metroid* is a trademark of Nintendo. This project isn't affiliated with or endorsed by Nintendo.
