# Metroid Fusion (Europe) - RAM / ROM map used by Fusion Dual

ROM: *Metroid Fusion (Europe) (En,Fr,De,Es,It)*, game code AMTP, 8 MB. CRC32 of the whole file: **`974E46AB`** (the app checks this; `Gba.FUSION_CRC`). Since 0.31 the app takes the USA ROM too (AMTE, `6C75479C`): the RAM is the same, the ROM data below sits 0x65C earlier there and its pointer tables 0x834 earlier.

GBA address space: `02xxxxxx` EWRAM (256 KB), `03xxxxxx` IWRAM (32 KB), `04` IO, `05` palette, `06` VRAM, `07` OAM, `08` ROM.

**Where these come from.** The RAM names and addresses are from the [metroidret/mf](https://github.com/metroidret/mf) decompilation, which targets the USA ROM. RAM sits at the same
addresses on this Europe ROM. In the **Checked** column, T means the value was read back in the desktop driver (`native/drive.c`) and matched what the game showed, and C means the app reads it, with no test comparing the value.
A blank means the address comes from the decomp and fits the layout around it, but nothing here tested that one on the Europe ROM. **ROM offsets do differ** between USA and Europe, so the ROM
section below only lists Europe offsets, each found in this ROM. Positions are in sub-pixels: 4 per pixel, 64 per block.

## Game modes

`gMainGameMode` (`03000BDE`): 0 title, **1 in game**, 2 soft reset, **3 map screen (pause)**, 4 cutscene, 5 SA-X close-up, 6 erase SRAM menu, 7 file select or intro, 8 game over, 9 ending, 10 died from SR388 collision, 11 credits, 12 demo, 13 unknown, 14 debug.

`gSubGameMode1` (`03000BE0`) in game: 0 loading the room, 1 door transition, **2 playing**, 3 loading a room (fade out), 4 SA-X elevator, 5 dying, 6 no-clip (debug). At title: 2 Nintendo Presents and the logo, 3 leaving, 1 the asteroids.

Offsets in this file are hex, written without the 0x: `gSamusData` +16 is byte 22.

**In a room and playing = mode 1, sub mode 2.** The 3D view stays up through sub modes 1 and 3 and drops to the flat picture for sub mode 0 and every other game mode.

Title screen, for the first-start capture: mode 0, sub mode 2, DISPCNT has BG1 + BG3, BG1CNT `1E09`, BG3CNT `1F03`.

**The title's frame counter** is `gNonGameplayRam` +2 (`03001486`), u16. Held at 160 (`native/titlemusic.c` puts 160 back whenever it reads 161) the title stayed up for 13,500 frames with its music looping, instead of going to the demo. Found in the driver: the only counter that ran with the title and whose hold kept it up.

## Samus and equipment

`gEquipment` (`03001310`):

| Offset | Size | Meaning |
|---|---|---|
| +00 | u16 | energy now |
| +02 | u16 | energy max (99 + 100 per tank) |
| +04 | u16 | missiles now. **Reads 10 from the very start**: it only counts once +0B has a missile bit |
| +06 | u16 | missiles max (10 + 5 per tank). Also 10 from the start, and tanks found before the download still add to it |
| +08 | u8 | power bombs now. **Reads 10 from the very start**: it only counts once +0B has bit 20 |
| +09 | u8 | power bombs max (10 + 2 per tank). Also 10 from the start |
| +0A | u8 | beams: 01 charge, 02 wide, 04 plasma, 08 wave, 10 ice |
| +0B | u8 | missiles and bombs: 01 missiles, 02 super, 04 ice, 08 diffusion, 10 bombs, 20 power bombs |
| +0C | u8 | suit and misc: 01 hi-jump, 02 speed booster, 04 space jump, 08 screw attack, 10 varia, 20 gravity, 40 morph ball, 80 SA-X suit |
| +0D | u8 | security hatch level (FF none yet, 4 all) |
| +0E | u8 | downloaded maps: one bit per area, bit 0 Main Deck |
| +0F | u8 | low health flag |

Items % = energy tanks + missile tanks + power bomb tanks (20 + 48 + 32 = 100), worked out from the three maximums. That's the game's own formula (ending.c).

**Whether to show missiles and power bombs:** the game's HUD shows missiles with any of +0B's bits 01-08 and power bombs with bit 20. Its status screen is stricter: missile numbers need bit 01, power bomb numbers need both bits 10 and 20. Both were tested on this ROM by setting the bits on a new game: the HUD's sprites in OAM, the status screen's tile map in VRAM. Never go by the maximums, which are never 0.

`gSamusData` (`03001244`):

| Offset | Size | Meaning |
|---|---|---|
| +00 | u8 | unk_0 (selects the update functions) |
| +01 | u8 | pose |
| +02 | u8 | turning |
| +03 | u8 | forced movement |
| +04 | u8 | wall jump timer |
| +05 | u8 | invincibility timer |
| +06 | u8 | speed boost counter |
| +07 | u8 | arm cannon direction |
| +08 | u8 | weapon highlighted |
| +09 | u8 | new projectile |
| +0A | u8 | cooldown timer |
| +0C | u8 | charge beam counter |
| +0D | u8 | diagonal aim |
| +0E | u8 | arm running flag |
| +0F | u8 | counter |
| +10 | u16 | last wall touched in mid-air |
| +12 | u16 | direction |
| +14 | u16 | elevator or climbing direction |
| +16 | u16 | **x position** |
| +18 | u16 | **y position** |
| +1A | s16 | x velocity |
| +1C | s16 | y velocity |
| +1E | u16 | slope type |
| +20 | u8 | standing status |
| +21 | u8 | animation duration counter |
| +22 | u8 | animation frame |
| +23 | u8 | shooting |
| +24 | s16 x 4 | draw distances: left, top, right, bottom |

`gSpriteData` (`03000140`): 24 sprites, 0x38 bytes each. +00 u16 status, +02 u16 y, +04 u16 x, +06 u16 work y, +08 u16 work x, +0A s16 hitbox top, +0C bottom, +0E left, +10 right, +12 u16 scaling, +14 u16 health, +16 u16 animation frame, +18 u32 OAM frame pointer, +1C u8 animation counter, +1D u8 sprite id, +1E room slot, +1F gfx slot, +20 palette row, +21 BG priority, +22 draw order, +23 primary sprite slot, +24 pose, +25 Samus collision, then more work bytes.

## Rooms in memory

The whole room stays decoded in EWRAM, one u16 per 16x16 block, row by row, `gBackgroundsData` holding each layer's pointer, width and height:

| Address | Layer |
|---|---|
| `02026000` | clipdata (collision) |
| `02029000` | BG0: 0 when the room has none. Its priority varies by room, and in most rooms it's a see-through sheet |
| `0202C000` | BG1: the walls and floors. Samus's priority puts her behind this layer, she just never overlaps its solid blocks |
| `0202F000` | BG2: the wall behind Samus |
| `02032000` | BG3 |

`gTilemapAndClipPointers` (`03004DDC`) +00 points into ROM at the room tileset's block table: 4 u16 tile entries per block value, `table + value * 8`. Values with bit 15 set use the shared table instead (ROM section). BG tiles are at VRAM `06004000` (char block 1), the block table's palette bits index BG palette rows.
World position of the picture: BG1's scroll register (9 bits) unwrapped against `gBg1XPosition / 4`. The scroll registers belong to the frame on screen, the RAM value to the next one, so the 3D view uses the registers.

## Map

- `gMinimapData_Visited` `02034000`, `gMinimapData` `02034800`: 32x32 u16 cells: bits 0-9 tile, 10-11 flips, 12-15 palette row (0 unexplored grey, 1 explored pink, 2 hidden green). 0xA0 is the background cell.
- `gVisitedMinimapTiles` `02037C00`: 32 u32 rows per area, one bit per column. Saved with the game.
- `gCollectedTanks` `02037200`: 256 bytes per area (Main Deck takes the first two blocks, area n the block n + 1): rows of {room, type, block x, block y}, FF ends. Each adds 1 to its map cell's tile, which is how the dot disappears: x = (block x - 2) / 15 + room map x, y = (block y - 2) / 10 + room map y.
- How a sector's map is put together: `MinimapSetVisitedTiles` / `MinimapSetCollectedItems` in `link.js cellsFor`.

## ROM (Europe, file offsets)

| Offset | What |
|---|---|
| `079C0C8` | door table pointers, 7 areas. Rows of 12 bytes: type, source room, x start, x end, y start, y end, destination door, x exit, y exit |
| `079C0F0` | room entry pointers, 10 areas. Rows of 60 bytes: +00 tileset, +01..04 BG props, +08 BG0 data, +0C BG1, +10 BG2, +14 clip, +18 BG3, +1C BG3 scroll, +1D transparency, +35 map x, +36 map y, +37 effect, +38 effect y, +3A music |
| `03C068C` `03C1034` `03C15A4` `03C1C88` `03C26A8` `03C20CC` `03C2C3C` | doors of Main Deck, Sectors 1-6 |
| `03C32A8` `03C470C` `03C53B4` `03C6200` `03C7754` `03C6B24` `03C8294` | rooms of Main Deck, Sectors 1-6 (87, 54, 61, 39, 48, 52, 41 rooms) |
| `03BED9C` | block -> tiles table every room shares (sCommonTilemap): block values with bit 15 set use entry value & 7FFF, 8 bytes each: hatches, tanks, breakable blocks |
| `0562604` | map cell tiles, 0x3800 bytes, not compressed (sMinimapTilesGfx) |
| `0565E04` | map cell palette, 3 rows |
| `0565E64` | pause screen BG palette, 13 rows, loaded from row 3 |
| `0566004` | navigation room BG palette, 13 rows |
| `05661A4` | pause screen OBJ palette, 16 rows |
| `056A8B0` | LZ77: pause BG tiles, 0x8000 bytes. Tiles 96-121 A-Z, 128-137 0-9, 38 / |
| `056CEC4` | LZ77: navigation room tiles |
| `056E4DC` | LZ77: ship conversation tiles |
| `056FD78` | LZ77: pause OBJ tiles, 0x8000 bytes, 2D mapping |
| `05732A8` | LZ77: blank map |
| `079C690` | map pointers: Main Deck, Sectors 1-6, then copies; index 9 is Main Deck without the Restricted Lab. `05733A4` `05735F8` `0573DA4` `05737D8` `0573B94` `0573FB8` `05739C0` `05741B0` |
| `0574758` | LZ77: map screen frame tile map |
| `0574944` | LZ77: navigation text boxes tile map |
| `0574C04` | LZ77: sleep prompt tile map |
| `0574F08` | LZ77: status screen tile map |
| `05753A4` | LZ77: navigation room tile map |
| `05760BC` | event table, 110 rows of 12 bytes (below) |
| `05765E4` | tanks per area: 8 rows of energy, missile, power bomb; the last row is the total (20, 48, 32) |

Status screen tile numbers (word and panel tiles, palette row B) are in `link.js`.

## Events

`gEventCounter` (`03000B87`) only goes up: it's the story's progress. The next row says where the game wants you next: `a` area, `r` room (counts from 1, so 17 is room 16; FF none), `nav` navigation room (index into the list after the table; 0 none), `conv` the conversation there.

| Event | Name | a | r | conv | nav |
|---|---|---|---|---|---|
| 0 | NONE | 0 | 1 | 1 |  |
| 1 | NAVIGATION_ROOM_BEFORE_QUARANTINE_BAY |  |  | 2 | 1 |
| 2 | QUARANTINE_BAY_HORNOAD_DEAD |  |  | 3 |  |
| 3 | NAVIGATION_ROOM_AFTER_QUARANTINE_BAY |  |  | 4 | 1 |
| 4 | NAVIGATION_ROOM_BEFORE_ELEVATOR |  |  | 5 | 2 |
| 5 | SKIPPED_BY_NOT_TALKING_TO_COMPUTER_1 |  |  | 6 | 3 |
| 6 | ENTERED_MISSILE_DATA_ROOM | 0 | 40 |  |  |
| 7 | MISSILE_DATA_DOWNLOADED |  |  | 7 |  |
| 8 | ENTERED_NAVIGATION_ROOM_POWER_OUTAGE | 0 | 33 |  |  |
| 9 | NAVIGATION_ROOM_AFTER_MISSILES |  |  | 8 | 3 |
| 10 | MORPH_BALL_ABILITY_RECOVERED |  |  | 9 |  |
| 11 | NAVIGATION_ROOM_AFTER_MORPH_BALL |  |  | 10 | 12 |
| 12 | ENTERED_ELEVATOR_ROOM | 0 | 20 |  |  |
| 13 | SA_X_ELEVATOR_CUTSCENE_ENDS | 0 | 25 |  |  |
| 14 | NAVIGATION_ROOM_ENTERING_SRX |  |  | 11 | 4 |
| 15 | CHARGE_BEAM_ABILITY_RECOVERED |  |  | 12 |  |
| 16 | ALL_STABILIZERS_ONLINE |  |  |  |  |
| 17 | NAVIGATION_ROOM_LEAVING_SRX |  |  | 13 | 4 |
| 18 | NAVIGATION_ROOM_ENTERING_TRO |  |  | 14 | 6 |
| 19 | SECURITY_LEVEL_1_UNLOCKED |  |  |  |  |
| 20 | SKIPPED_BY_NOT_TALKING_TO_COMPUTER_2 |  |  | 15 | 6 |
| 21 | ENTERING_BOMB_DATA_ROOM | 2 | 9 |  |  |
| 22 | BOMB_DATA_DOWNLOADED |  |  | 16 |  |
| 23 | SA_X_QUAKE | 2 | 32 |  |  |
| 24 | LEFT_SA_X_QUAKE_ROOM | 2 | 10 |  |  |
| 25 | HIGH_JUMP_ABILITY_RECOVERED |  |  |  |  |
| 26 | ESCAPED_TRO_1_SA_X | 2 | 47 |  |  |
| 27 | NAVIGATION_ROOM_LEAVING_TRO |  |  | 17 | 6 |
| 28 | NAVIGATION_ROOM_ENTERING_AQA |  |  | 18 | 7 |
| 29 | SPEED_BOOSTER_ABILITY_RECOVERED |  |  | 19 |  |
| 30 | SKIPPED_BY_NOT_TALKING_TO_COMPUTER_3 |  |  | 20 | 7 |
| 31 | ENTERED_PUMP_CONTROL_UNIT | 4 | 34 |  |  |
| 32 | WATER_LEVEL_LOWERED |  |  |  |  |
| 33 | NAVIGATION_ROOM_LEAVING_AQA |  |  | 21 | 7 |
| 34 | NAVIGATION_ROOM_ENTERING_PYR |  |  | 22 | 8 |
| 35 | SECURITY_LEVEL_2_UNLOCKED |  |  |  |  |
| 36 | SKIPPED_BY_NOT_TALKING_TO_COMPUTER_4 |  |  | 23 | 8 |
| 37 | ENTERED_SUPER_MISSILE_DATA_ROOM | 3 | 22 |  |  |
| 38 | SUPER_MISSILE_DATA_DOWNLOADED |  |  | 24 |  |
| 39 | TRIGGERED_BOX_RUMBLE | 3 | 23 |  |  |
| 40 | BOX_DEFEATED |  |  |  |  |
| 41 | NAVIGATION_ROOM_LEAVING_PYR |  |  | 25 | 8 |
| 42 | LEFT_NAVIGATION_ROOM | 3 | 21 |  |  |
| 43 | SECRET_CONVERSATION |  |  | 26 |  |
| 44 | SECRET_CONVERSATION_OVER | 0 | 30 |  |  |
| 45 | SKIPPED_BY_USING_NOC_NAVIGATION_ROOM |  |  | 27 | 12 |
| 46 | ENTERED_NOC_NAVIGATION_ROOM | 6 | 3 |  |  |
| 47 | NAVIGATION_ROOM_ENTERING_NOC |  |  | 28 | 9 |
| 48 | NOC_SA_X_ENCOUNTER | 6 | 28 |  |  |
| 49 | ESCAPED_NOC_SA_X | 6 | 11 |  |  |
| 50 | NOC_DATA_ROOM_DESTROYED |  |  | 29 |  |
| 51 | VARIA_SUIT_ABILITY_RECOVERED |  |  |  |  |
| 52 | REACHED_TOP_OF_ROOM_AFTER_VARIA | 6 | 32 |  |  |
| 53 | NAVIGATION_ROOM_LEAVING_NOC |  |  | 30 | 9 |
| 54 | NAVIGATION_ROOM_ENTERING_ARC |  |  | 31 | 5 |
| 55 | SECURITY_LEVEL_3_UNLOCKED |  |  |  |  |
| 56 | SKIPPED_BY_NOT_TALKING_TO_COMPUTER_5 |  |  | 32 | 5 |
| 57 | ENTERED_ICE_MISSILE_DATA_ROOM | 5 | 6 |  |  |
| 58 | ICE_MISSILE_DATA_DOWNLOADED |  |  | 33 |  |
| 59 | NAVIGATION_ROOM_LEAVING_ARC |  |  | 34 | 5 |
| 60 | WIDE_BEAM_ABILITY_RECOVERED |  |  |  |  |
| 61 | COOLING_UNIT_OPERATIONAL |  |  | 35 |  |
| 62 | NAVIGATION_ROOM_LEAVING_PYR_2 |  |  | 36 | 8 |
| 63 | ANIMALS_RELEASED |  |  | 37 |  |
| 64 | NAVIGATION_ROOM_AFTER_ANIMALS |  |  | 38 | 12 |
| 65 | NAVIGATION_ROOM_ENTERING_ARC_2 |  |  | 39 | 5 |
| 66 | POWER_BOMB_DATA_DOWNLOADED |  |  | 40 |  |
| 67 | ARC_SA_X_ENCOUNTER | 5 | 44 |  |  |
| 68 | ESCAPED_ARC_SA_X | 5 | 23 |  |  |
| 69 | NAVIGATION_ROOM_LEAVING_ARC_2 |  |  | 41 | 5 |
| 70 | POWER_OUTAGE | 0 | 44 |  |  |
| 71 | ENTERED_SHIP |  |  | 42 | 12 |
| 72 | ENTERED_YAKUZA_ROOM | 0 | 87 |  |  |
| 73 | SPACE_JUMP_ABILITY_RECOVERED |  |  |  |  |
| 74 | AUXILARY_POWER_ENGAGED |  |  | 43 |  |
| 75 | NAVIGATION_ROOM_AFTER_YAKUZA |  |  | 44 | 12 |
| 76 | ENGAGED_TRO_2_SA_X | 2 | 25 |  |  |
| 77 | ESCAPED_TRO_2_SA_X | 2 | 33 |  |  |
| 78 | PLASMA_BEAM_ABILITY_RECOVERED |  |  |  |  |
| 79 | NAVIGATION_ROOM_LEAVING_TRO_2 |  |  | 45 | 12 |
| 80 | NAVIGATION_ROOM_ENTERING_ARC_3 |  |  | 46 | 5 |
| 81 | GRAVITY_SUIT_ABILITY_RECOVERED |  |  |  |  |
| 82 | ENTERED_LEVEL_4_SECURITY_ROOM | 4 | 27 | 47 |  |
| 83 | SECURITY_LEVEL_4_UNLOCKED |  |  |  |  |
| 84 | SECRET_MESSAGE_2 |  |  | 48 | 7 |
| 85 | ENTERED_DIFFUSION_MISSILE_DATA_ROOM | 4 | 5 |  |  |
| 86 | DIFFUSION_MISSILE_DATA_DOWNLOADED |  |  |  |  |
| 87 | NAVIGATION_ROOM_LEAVING_AQA_2 |  |  | 49 | 7 |
| 88 | NAVIGATION_ROOM_ENTERING_NOC_2 |  |  | 50 | 9 |
| 89 | RESTRICTED_ZONE_WARNING | 6 | 23 |  |  |
| 90 | TRIGGERED_BOX_2_RUMBLE | 6 | 21 |  |  |
| 91 | WAVE_BEAM_ABILITY_RECOVERED |  |  |  |  |
| 92 | RESTRICTED_LABORATORY_EXPLOSION | 0 | 79 |  |  |
| 93 | 60_SECONDS_TO_DETACHMENT |  |  |  |  |
| 94 | ESCAPED_RESTRICTED_LABORATORY | 0 | 78 |  |  |
| 95 | NAVIGATION_ROOM_AFTER_RESTRICTED_LABORATORY |  |  | 51 | 11 |
| 96 | SCREW_ATTACK_ABILITY_RECOVERED |  |  |  |  |
| 97 | NAVIGATION_ROOM_LEAVING_SRX_2 |  |  | 52 | 12 |
| 98 | END_OF_FIRST_CONVERSATION |  |  |  |  |
| 99 | SECOND_CONVERSATION |  |  | 53 | 12 |
| 100 | SKIPPED_BY_NOT_TALKING_TO_COMPUTER_6 |  |  | 54 | 12 |
| 101 | ENTERED_OPERATION_DECK | 0 | 86 |  |  |
| 102 | SA_X_DEFEATED |  |  |  |  |
| 103 | ORBIT_CHANGE_IMPLEMENTED |  |  | 55 |  |
| 104 | SKIPPED_BY_NOT_TALKING_TO_COMPUTER_7 |  |  | 56 | 12 |
| 105 | ENTERED_SHIP_ROOM | 0 | 64 |  |  |
| 106 | SA_X_KILLED_BY_OMEGA_METROID |  |  |  |  |
| 107 | ICE_BEAM_ABILITY_RECOVERED |  |  |  |  |
| 108 | OMEGA_METROID_DEFEATED |  |  |  |  |
| 109 | ESCAPED_ON_SHIP |  |  | 57 |  |

Navigation rooms by index: 0 none, 1 Main Deck 16, 2 Main Deck 9, 3 Main Deck 32, 4 Sector 1 room 2, 5 Sector 5 room 2, 6 Sector 2 room 2, 7 Sector 4 room 2, 8 Sector 3 room 2, 9 Sector 6 room 2, 10 Main Deck 56, 11 Main Deck 66, 12 any.

Bytes 2 to 5 of a row are a part of the room in blocks (x0, y0, x1, y1), 6 the conversation, 8 flags (1 a data pad, 2 a step that can be skipped). About 40 steps have no place in the table: `PLACES` in `link.js` has them, from a game played to the end by script (`tests/steps.json`).

**Doors that move with the story:** `03C92C4` (USA `03C8C68`), 60 rows of 4 bytes: area, door, event, new door. From that event on, going through the door comes out at the new one. A route planned from the door table alone goes wrong without it.

## Found by testing on this ROM

- **The game's clock:** `gInGameTimer.frames` runs 0 to 63, then the second goes up. A game second is 64 frames, not 60, so the clock runs a little slow against real time (the GBA draws about 59.7 frames a second).
- **Input:** `gButtonInput` and `gButtonInputCopy` hold the same value every frame. `gChangedInput` has a bit only on the frame that button goes down.
- **Scroll registers:** BG1 and BG2 = position / 4. BG0 adds `gBg0Movement`'s offsets (water drifting, fog) and BG3 adds `gBg3Movement.xOffset`. A haze writes a layer's horizontal scroll line by line.
- **Water:** `gCurrentRoomEntry.effectY` = the ROM's value x 64 sub-pixels. In a draining room (BG0 prop 46) it reads 640 more once the water is down: 10 blocks lower. `gSamusUnderwaterFlag` is set under water and acid. The one lava room with Samus below the line (Sector 1 room 17) had it clear.
- **Power bomb:** laying one takes one from `gEquipment` and sets `gCurrentPowerBomb.powerBombPlaced` straight away, then it's a projectile (type +0F = 11 hex) with its fuse in the timer +1E. After about 160 frames it goes off: animation state 3, 4, 5, `gCurrentHazeValue` 8 then 9, and everything back to 0.
- **Status screen:** BG1's tile map, `0600C800` (screen block 25). Each item has a fixed row and the panel's bottom edge goes under the last one owned: beams rows 6-10 (charge, wide, plasma, wave, ice), missiles heading row 13 then 14-16 (super, ice, diffusion), bombs heading row 5 then 6 (power), suit rows 9-10 (varia, gravity), misc heading row 12 then 13-17 (morph, hi-jump, speed, space, screw). Normal missiles and bombs get a heading and no row. Beam and Suit always have a heading; the others are a dim outline until their bit is set. +0C bit 80 shows nothing here. The tile numbers are in `link.js`.
- **Gradient rooms:** `gHazeValues` holds the 160 lines worked out from palette row 14 and goes to the backdrop line by line, so palette RAM's colour 0 only holds the last line's.
- **Block maps left behind:** a room only decompresses BG0 and BG2 into `gDecompBg0Map` and `gDecompBg2Map` if `gCurrentRoomEntry.bg0Prop` (+1) or `bg2Prop` (+3) has bit 10, and `gBackgroundsData`'s pointer stays set, so without it the last room's blocks are still there. For BG2 that's one room of the 382: Main Deck room 5.
- **Doors:** through a hatch, `gSubGameMode1` is 3 for about 40 frames, 0 for 3 or 4, then 1 until she has control 100 to 116 frames in. With no hatch: 14 frames, 2, then 1 until 26. `tests/doors.py` took all 891 rows of the door tables (each ends at the first row of type 0). 9 rows have no transition block under them in their rooms, so nothing Samus does takes them: Main Deck 0, 10, 12, 196, Sector 2 50, 102, Sector 3 59, Sector 4 98, Sector 5 84. Main Deck 12 is the only row besides 5 that leads into room 5.

## Warp, for testing

Poke `gCurrentArea`, `gCurrentRoom`, `gLastDoorUsed` = a door whose source room is the room (not type 1, an elevator's area connection), then `gSubGameMode1` = 0. The game loads the room as after a door. `tests/warp.py` and the app's playtest codes do this.

## All IWRAM symbols

**Type** and **Size** come from the decomp's headers (hex bytes). **Seen** is every value the symbol held across 764 dumps (all 382 rooms, mid-game and from a new game) and the scripted play in `tests/ramtest.py`, for symbols of 1, 2 or 4 bytes; a value the tests never saw change may still change elsewhere. **Checked**, with the number of cases that passed: see the top of this file.

| Address | Symbol | Type | Size | Seen | Checked |
|---|---|---|---|---|---|
| `03000000` | gDebugFlag | u8 | 1 | always 0 |  |
| `03000002` | gFrameCounter16Bit | u16 | 2 | changes in play | T ticks; +1 every frame |
| `03000004` | gWrittenToBldalpha | u16 | 2 | 0, 907, A06 |  |
| `03000006` | gWrittenToBldcnt | u16 | 2 | always 0 |  |
| `03000008` | gWrittenToDispcnt | u16 | 2 | always 0 |  |
| `0300000A` | gWrittenToBg3cnt | u16 | 2 | always 0 |  |
| `0300000C` | gWrittenToWinin_H | u8 | 1 | always 0 |  |
| `0300000D` | gWrittenToWinout_L | u8 | 1 | always 0 |  |
| `0300000E` | gBackdropColor | u16 | 2 | 0, 7FFF |  |
| `03000011` | gLanguage | s8 | 1 | always 2 | T 2 on the test save |
| `03000014` | gGameCompletion | struct GameCompletion | 2 | 100, 101 | C |
| `03000018` | gMonochromeFading | u8 | 1 | always 0 |  |
| `03000019` | gWhichBgPositionIsWrittenToBg3Ofs | u8 | 1 | 3, 4 |  |
| `0300001A` | gSamusOnTopOfBackgrounds | u8 | 1 | 0, 1 |  |
| `0300001B` | gAbilityCount | u8 | 1 | 0, 11 | CT 17 on the save with 17 abilities |
| `0300001C` | gSecurityHatchLevel | u8 | 1 | 4, FF | CT FF at new game, 4 with all locks open |
| `0300001D` | gSecurityHatchLevelBackup | u8 | 1 | always FF |  |
| `0300001E` | gCurrentDemo | u8 | 1 | always 0 |  |
| `0300001F` | gDemoPlaying | u8 | 1 | always 0 |  |
| `03000020` | gRebootGame | u8 | 1 | always 0 |  |
| `03000021` | gDisableScrolling | u8 | 1 | always 0 |  |
| `03000022` | gDisableMusicFlag | u8 | 1 | always 0 |  |
| `03000024` | gSkipDoorTransition | u8 | 1 | always 0 |  |
| `03000025` | gDisableSoftReset | u8 | 1 | always 0 |  |
| `03000026` | gCollectingTank | bools8 | 1 | always 0 |  |
| `03000027` | gDisableAnimatedGraphicsTimer | u8 | 1 | always 0 |  |
| `03000028` | gAnimatedGraphicsToUpdate | u16 | 2 | 0, 7, F, 1F, 1FFF, 8001 |  |
| `0300002A` | gDisableDoorsAndTanks | u8 | 1 | always 0 |  |
| `0300002B` | gDisablePauseFlag | s8 | 1 | always 0 |  |
| `0300002C` | gCurrentArea | u8 | 1 | 0, 1, 2, 3, 4, 5, 6 | CT 0..6, poked to warp |
| `0300002D` | gCurrentRoom | u8 | 1 | changes in play | CT poked to warp; the room Samus is in, across a door |
| `0300002E` | gLastDoorUsed | u8 | 1 | changes in play | CT a room loads as doors[this].srcRoom; the door she came out of, across a door |
| `0300002F` | gLastDoorProperties | u8 | 1 | 12, 13, 14, 22, 23, 24, 52, 53 ... |  |
| `03000030` | gDisplayLocationName | u8 | 1 | 0, 1 |  |
| `03000031` | gMinimapX | u8 | 1 | changes in play | CT |
| `03000032` | gMinimapY | u8 | 1 | changes in play | CT |
| `03000033` | gNumberOfNeverReformBlocks | u8[MAX_AMOUNT_OF_AREAS] | 8 |  |  |
| `0300003B` | gNumberOfCollectedTanks | u8[MAX_AMOUNT_OF_AREAS] | 8 |  |  |
| `03000043` | gCurrentHazeValue | u8 | 1 | 0, 1, 2, 3, 4, 6, 7, 8 ... | T the room effect's value in sHazeData (754/754); the power bomb values while one goes off |
| `03000044` | gEffectYPosition | u16 | 2 | changes in play | T 0 without water; else effect y + the wave (764/764) |
| `03000046` | gDoorUnlockTimer | s8 | 1 | 0, FF |  |
| `03000047` | gUnk_3000047 | s8 | 1 | 0, 2 |  |
| `03000048` | gCurrentNavigationRoom | u8 | 1 | always 0 |  |
| `03000049` | gLastElevatorUsed | u8 | 1 | always 0 |  |
| `0300004A` | gCurrentEventBasedEffect | u8 | 1 | 0, 1, 3, 5, F, 8B, 8D, 90 ... |  |
| `0300004B` | gQueuedEventBasedEffect | u8 | 1 | changes in play |  |
| `0300004E` | gScreenShakeXOffset | u8 | 1 | always 0 |  |
| `0300004F` | gScreenShakeYOffset | u8 | 1 | always 0 |  |
| `03000050` | gUnk_3000050 | u16 | 2 | 0, 900 |  |
| `03000052` | gSpritesetNumber | u8 | 1 | changes in play | T the spriteset of that list in the ROM (764/764) |
| `03000053` | gCurrentClipdataAffectingAction | u8 | 1 | always 0 |  |
| `03000054` | gSpritesetEntryUsed | u8 | 1 | 0, 1, 2 | T picks which of the room's 3 sprite lists is loaded (764/764) |
| `03000058` | gUseAlternateAnimatedTilesetFlags | u8[5] | 5 |  |  |
| `03000060` | gSoundEventCounter | u16 | 2 | 2, 3, 99 |  |
| `03000062` | gPreviousSoundEvent | u16 | 2 | 1, 2, 98 |  |
| `03000064` | gUnk_3000064 | u8 | 1 | always 0 |  |
| `03000068` | gHazeInfo | struct Haze | 8 |  | T pAffected = the register the haze writes per line (143/143) |
| `03000070` | gIoRegisters | struct IoRegisters | 12 |  | T BG1-3 control = the registers (2292/2292) |
| `03000084` | gBackgroundsData | struct BackgroundsData | 20 |  | CT {ptr, w, h} BG0, BG1, BG2, clip; clip pointer = gDecompClipdataMap, BG1 and clip same size (1528/1528); BG2 pointer = gDecompBg2Map (764/764) |
| `030000A4` | gCurrentRoomEntry | struct RoomEntry | 1C |  | CT tileset, props, map x/y; tileset as the ROM room table (764/764); tileset, props, map x/y, effect, spriteset events as the ROM room table (7628/7628); effect y = ROM value x 64 sub-pixels, or FFFF; 640 more in a draining room once the water is down (764/764) |
| `030000C0` | gCurrentAffectingClipdata | struct CurrentAffectingClipdata | 4 | 0, 10000, 20000, 40000, 50000, 60000 |  |
| `030000C8` | gBackgroundPositions | struct BackgroundPositions | 14 |  | T = scroll registers |
| `030000DC` | gSaXSpawnPosition | struct RawCoordsX | 4 | changes in play |  |
| `030000E8` | gWindow1Border | struct WindowBorder | 5 |  |  |
| `030000F0` | gScreenShakeY | struct ScreenShake | 4 | always 0 |  |
| `030000F4` | gScreenShakeX | struct ScreenShake | 4 | changes in play |  |
| `030000F8` | gCurrentScrolls | struct Scroll[2] | 14 |  |  |
| `03000110` | gCurrentPowerBomb | struct PowerBomb | 14 |  | T animation state: 0, then 3, 4, 5 while it goes off, then 0; semi minor axis: the blast's size, changing as it goes; power bomb placed: set from laying it until it has gone off; x, y where Samus laid it |
| `03000124` | gCamera | struct Camera | E |  | T x, y = gBg1 position (764/764) |
| `03000138` | gInGameTimer | struct InGameTime | 4 | changes in play | CT hours, minutes, seconds, frames: matches the pause screen; hours, minutes, seconds, frames in range (764/764); frames +1 every frame; a game second is 64 frames, not 60 |
| `0300013C` | gMaxInGameTimeFlag | u8 | 1 | always 0 |  |
| `03000140` | gSpriteData | struct SpriteData[MAX_AMOUNT_OF_SPRITES] | 540 |  | T 24 x 0x38 bytes; status bit 0 = exists; x, y in or just outside the room (3723/3723) |
| `03000680` | gSpritesetSpriteIds | u8[MAX_AMOUNT_OF_SPRITE_TYPES] | F |  |  |
| `0300068F` | gSpritesetSpriteGfxSlots | u8[MAX_AMOUNT_OF_SPRITE_TYPES] | F |  |  |
| `030006A0` | gXParasiteTargetYPosition | u16 | 2 | changes in play |  |
| `030006A2` | gXParasiteTargetXPosition | u16 | 2 | changes in play |  |
| `030006A4` | gAbilityRestingYPosition | u16 | 2 | 0, 140, 180, 380, 3C0, 400, 5C0, 640 |  |
| `030006A6` | gAbilityRestingXPosition | u16 | 2 | changes in play |  |
| `030006A8` | gSerrisSpawnYPosition | u16 | 2 | 0, 580 |  |
| `030006AA` | gSerrisSpawnXPosition | u16 | 2 | 0, AE0 |  |
| `030006AC` | gBossFormationSpriteId | u8 | 1 | 0, 3A, 4B |  |
| `030006AD` | gCoreXFormationSpriteId | u8 | 1 | 0, 3F, 44 |  |
| `030006AE` | gAtmosphericStabilizersOnline | u16 | 2 | 0, 1F |  |
| `030006B0` | gMissileGeronsDestroyed | u16 | 2 | 0, 7 |  |
| `030006B2` | gSuperMissileGeronsDestroyed | u16 | 2 | 0, F |  |
| `030006B4` | gPowerBombGeronsDestroyed | u16 | 2 | 0, D00 |  |
| `030006B6` | gGadorasDestroyed | u16 | 2 | 0, 3FF |  |
| `030006B8` | gMissileHatchDestroyed | u8 | 1 | 0, 1 |  |
| `030006B9` | gWaterLowered | u8 | 1 | 0, 1 |  |
| `030006BC` | gCurrentSprite | struct SpriteData | 38 |  |  |
| `030006F4` | gSpriteDebris | struct SpriteDebris[MAX_AMOUNT_OF_SPRITE_DEBRIS] | 80 |  |  |
| `03000774` | gCurrentSpriteDebris | struct SpriteDebris | 10 |  |  |
| `03000784` | gSubSpriteData1 | struct SubSpriteData | 10 |  |  |
| `03000794` | gSubSpriteData2 | struct SubSpriteData | 10 |  |  |
| `030007A4` | gPreviousVerticalCollisionCheck | u8 | 1 | always 0 |  |
| `030007A5` | gPreviousCollisionCheck | u8 | 1 | 0, 11 |  |
| `030007A6` | gIgnoreSamusAndSpriteCollision | u8 | 1 | always 0 |  |
| `030007A7` | gSaXVision | struct SaXVision | 8 |  |  |
| `030007A7` | gSpriteDrawOrder | u8[MAX_AMOUNT_OF_SPRITES] | 18 |  |  |
| `030007C0` | gUnk_30007c0 | u16[24] | 30 |  |  |
| `030007F0` | gSpriteRandomNumber | u8 | 1 | changes in play |  |
| `030007F1` | gBossWork0 | u8 | 1 | always 0 |  |
| `030007F2` | gBossWork1 | u8 | 1 | 0, 1 |  |
| `030007F3` | gBossWork2 | u8 | 1 | 0, E |  |
| `030007F4` | gBossWork3 | u8 | 1 | 0, F, B4 |  |
| `030007F5` | gBossWork4 | u8 | 1 | always 0 |  |
| `030007F6` | gBossWork5 | u16 | 2 | always 0 |  |
| `030007F8` | gParticleEffects | struct ParticleEffect[MAX_AMOUNT_OF_PARTICLES] | C0 |  |  |
| `030008B8` | gCurrentParticle | struct ParticleEffect | C |  |  |
| `030008C4` | gMissileHighlightStatus | u8 | 1 | 0, 1 | T set while R arms missiles |
| `030008C5` | gPowerBombHighlightStatus | u8 | 1 | 0, 1 | T set while R arms power bombs |
| `030008C6` | gMinimapUpdateFlag | u8 | 1 | always 0 |  |
| `030008C7` | gEnergyDigits | struct Digits | 4 | 200, 507, 607, 608, 807, 909, 2000909 | T 9 9 0 2 = 2099; its value's 4 decimal digits (765/765) |
| `030008CB` | gMaxEnergyDigits | struct Digits | 4 | 909, 2000909 | T its value's 4 decimal digits (764/764) |
| `030008CF` | gMissileDigits | struct Digits | 4 | 100, 20409, 20500 | T 0 5 2 0 = 250; its value's 4 decimal digits (383/383) |
| `030008D3` | gPowerBombDigits | struct Digits | 4 | 100, 703, 704 | T 4 7 = 74; its value's 2 decimal digits |
| `030008D7` | gEscapeStatus | u8 | 1 | always 0 | CT 1 while an escape's clock runs |
| `030008D8` | gEscapeTimerCounter | u8 | 1 | always 0 |  |
| `030008D9` | gEscapeTimerDigits | struct EscapeDigits | 6 |  | CT smallest first: hundredths, tenths, seconds, tens, minutes, tens; the game's own clock in all three escapes |
| `030008E0` | gEscapeDigitsOam | u16[OAM_DATA_SIZE(8)] | 32 |  |  |
| `03000912` | gAmmoDigitsGfx | u8[64] | 40 |  |  |
| `03000954` | gCurrentParticleEffectOamFramePointer | u16 * | 4 | 0, 83EA208, 83EA222, 83EA242, 83EABA6, 83EABAE, 83EEAA0, 83EEAB8 ... |  |
| `03000960` | gProjectileData | struct ProjectileData[MAX_AMOUNT_OF_PROJECTILES] | 200 |  | T status bit 0 = exists, after firing; x, y start at her arm cannon; nothing before firing; type (+0F) = power bomb, timer (+1E) runs as its fuse until it goes off |
| `03000B60` | gCurrentProjectile | struct ProjectileData | 20 |  |  |
| `03000B80` | gArmCannonY | u16 | 2 | changes in play | T near Samus, in sub-pixels |
| `03000B82` | gArmCannonX | u16 | 2 | changes in play | T near Samus, in sub-pixels |
| `03000B84` | gPauseScreenFlag | s8 | 1 | 0, 2 | CT 2 on the map screen |
| `03000B85` | gUnk_3000b85 | u8 | 1 | 0, 2 |  |
| `03000B86` | gPreviousArea | u8 | 1 | 0, 1, 2, 3, 4, 5, 6 |  |
| `03000B87` | gEventCounter | u8 | 1 | 0, 63, 65 | CT 0 at new game, 99 on the end-game saves |
| `03000B88` | gPreviousNavigationConversation | u8 | 1 | 1, 35, 36 |  |
| `03000B89` | gPreviousCutscene | u8 | 1 | 0, 7 |  |
| `03000B8A` | gRoomEventTrigger | s8 | 1 | always 0 |  |
| `03000B8B` | gIsLoadingFile | s8 | 1 | always 0 |  |
| `03000B8D` | gMostRecentSaveFile | u8 | 1 | always 0 |  |
| `03000B8F` | gUnk_3000b8f | u8 | 1 | always 0 |  |
| `03000BD0` | gBootDebugOptions | struct BootDebugOptions | C |  |  |
| `03000BDC` | gCurrentCutscene | u8 | 1 | always 0 |  |
| `03000BDE` | gMainGameMode | s16 | 2 | 1, 3 | CT see Game modes |
| `03000BE0` | gSubGameMode1 | s16 | 2 | 0, 1, 2, 3 | CT see Game modes; 2, 3 fade, 1 door transition, 2 again |
| `03000BE2` | gSubGameMode2 | s8 | 1 | always 0 |  |
| `03000BE3` | gUnk_3000be3 | bools8 | 1 | always 1 |  |
| `03000BE4` | gClearedEveryFrame | u8 | 1 | always 0 |  |
| `03000BE5` | gFrameCounter8Bit | u8 | 1 | changes in play | T ticks; +1 every frame |
| `03000BE6` | gVBlankRequestFlag | vu16 | 2 | always 0 |  |
| `03000BE8` | gInterruptCode | u8[512] | 200 |  | T holds the code its pointer jumps to (764/764) |
| `03000DE8` | gOamData | struct OamData[OAM_BUFFER_DATA_SIZE + OAM_BUFFER_AFFINE_SIZE] | 500 |  | T = OAM after DMA |
| `030011E8` | gButtonInput | u16 | 2 | 0, 2, 20, 22, 100, 102 | T 0x10 holding Right; held buttons: 0x20 holding Left, 0 idle |
| `030011EA` | gButtonInputCopy | u16 | 2 | 0, 2, 20, 22, 100, 102 | T the same frame's buttons, walking or idle |
| `030011EC` | gChangedInput | u16 | 2 | 0, 2, 20, 100 | T set on the frame a button goes down, then clear |
| `030011EE` | gNextOamSlot | u8 | 1 | changes in play |  |
| `030011F6` | gSaXElevatorBgCnt | u16[4] | 8 |  |  |
| `0300120C` | gWrittenToMosaic_H | u16 | 2 | always 0 |  |
| `0300120E` | gWrittenToMosaic_L | u16 | 2 | always 0 |  |
| `0300121E` | gWrittenToBldy | u16 | 2 | 0, F |  |
| `03001220` | gWrittenToBldalpha_Eva | u16 | 2 | 0, 7, A, 10 |  |
| `03001222` | gWrittenToBldalpha_Evb | u16 | 2 | 0, 6, 9, 10 |  |
| `03001224` | gBg0XPosition | u16 | 2 | changes in play | T in sub-pixels: /4 = the scroll register, less gBg0Movement (759/759) |
| `03001226` | gBg0YPosition | u16 | 2 | changes in play | T in sub-pixels: /4 = the scroll register, less gBg0Movement (764/764) |
| `03001228` | gBg1XPosition | u16 | 2 | 0, 80, 1C0, 438, 440, 800, BC0, F80 ... | CT world position in sub-pixels; in sub-pixels: /4 = the scroll register (762/762) |
| `0300122A` | gBg1YPosition | u16 | 2 | changes in play | CT in sub-pixels: /4 = the scroll register (764/764) |
| `0300122C` | gBg2XPosition | u16 | 2 | 0, 80, 1C0, 438, 440, 800, BC0, F80 ... | T in sub-pixels: /4 = the scroll register (752/752) |
| `0300122E` | gBg2YPosition | u16 | 2 | changes in play | T in sub-pixels: /4 = the scroll register (764/764) |
| `03001230` | gBg3XPosition | u16 | 2 | changes in play | T in sub-pixels: /4 = the scroll register, less gBg3Movement (621/621) |
| `03001232` | gBg3YPosition | u16 | 2 | changes in play | T in sub-pixels: /4 = the scroll register (764/764) |
| `03001234` | gUnk_3001234 | u16 | 2 | 0, 230 |  |
| `03001236` | gUnk_3001236 | u16 | 2 | 0, FFD8 |  |
| `03001242` | gDemoState | u8 | 1 | always 0 |  |
| `03001243` | gPoseLock | u8 | 1 | always 0 |  |
| `03001244` | gSamusData | struct SamusData | 2C |  | CT x, y (+16, +18 hex) are her feet: her sprite is there on screen (754/754); x falls walking left; x velocity (+1A hex) negative walking left; direction (+12 hex) has the Left bit; new projectile / cooldown timer (+09, +0A hex) move on firing; weapon highlighted (+08 hex) while R is held |
| `03001270` | gSamusDataCopy | struct SamusData | 2C |  |  |
| `0300129C` | gSamusGraphicsInfo | struct SamusGraphicsInfo | 3C |  |  |
| `030012D8` | gSamusAnimationInfo | struct SamusAnimationInfo | C |  |  |
| `030012E4` | gSamusEcho | struct SamusEcho | C |  |  |
| `030012F0` | gSamusEnvironmentalEffects | struct SamusEnvironmentalEffect[2] | 20 |  |  |
| `03001310` | gEquipment | struct Equipment | 10 |  | CT missiles now (+04) -1 on firing one; power bombs now (+08) -1 on laying one; low health flag (+0F) comes on at 20 energy; new game: 10/10 missiles and power bombs held back, no ability bits; weapons (+0B): the HUD shows missiles with bit 01, power bombs with bit 20, neither without; weapons (+0B): the status screen shows missile numbers with bit 01, power bomb numbers with bits 10 and 20 both |
| `03001320` | gSamusCollisionData | struct SamusCollisionData | 10 |  |  |
| `03001330` | gSamusPhysics | struct SamusPhysics | 10 |  | T walking speed cap and acceleration above 0 |
| `03001340` | gPreviousSamusField0 | u8 | 1 | always 0 |  |
| `03001342` | gPreviousXPosition | u16 | 2 | changes in play | T her x a frame ago (765/765) |
| `03001344` | gPreviousYPosition | u16 | 2 | changes in play | T her y a frame ago (764/764) |
| `03001346` | gSamusUnderwaterFlag | u8 | 1 | 0, 1 | T set with Samus under water or acid (56/56) |
| `03001348` | gPreventMovementTimer | u16 | 2 | always 0 |  |
| `0300134A` | gDisableDrawingSamusAndScrollingFlag | u8 | 1 | always 0 |  |
| `0300134C` | gPrevious64Positions | u16[2][64] | 100 |  | T a ring of her recent positions |
| `0300144C` | gPreviousPositionCounter | s16 | 2 | changes in play | T walks through that ring |
| `0300144E` | gUnk_300144e | s8 | 1 | 0, 1 |  |
| `0300144F` | gUnk_300144f | u8 | 1 | always 0 |  |
| `03001450` | gButtonAssignments | struct ButtonAssignments | 8 |  | T arm missiles R, diagonal L, swap Select, pause Start (764/764) |
| `03001458` | gSaXData | struct SaXData | 24 |  |  |
| `0300147C` | gSaXElevatorData | struct SaXElevatorData | 8 |  |  |
| `03001484` | gNonGameplayRam | struct NonGameplayRam | 540 |  | T the pause screen's working memory while paused |
| `030019C4` | gVBlankCallback | Func_T | 4 | 800E11D, 800E2E9, 80768A5 | T a pointer into ROM or IWRAM (764/764) |
| `030019C8` | gHBlankCallback | Func_T | 4 | 0, 3001971 |  |
| `030019CC` | gVCountCallback | Func_T | 4 | always 0 |  |
| `030019D0` | gMusicInfo | struct MusicInfo | 1A60 |  |  |
| `0300343C` | gUnk_300343c | struct PsgSoundData[] | 28 |  |  |
| `03003464` | gPsgSounds | struct PsgSoundData[4] | A0 |  |  |
| `03003504` | gSoundChannelBackup | struct SoundChannelBackup[6] | 150 |  |  |
| `03003654` | gSoundCodeAPointer | SoundCodeAFunc_T | 4 | always 3003659 | T = gSoundCodeA + 1 (Thumb) (764/764) |
| `03003658` | gSoundCodeA | u8[1624] | 658 |  | T holds the code its pointer jumps to (764/764) |
| `03003CB0` | gSoundCodeBPointer | SoundCodeBFunc_T | 4 | always 3003CB5 | T = gSoundCodeB + 1 (Thumb) (764/764) |
| `03003CB4` | gSoundCodeB | u8[164] | A4 |  | T holds the code its pointer jumps to (764/764) |
| `03003D58` | gSoundCodeCPointer | SoundCodeCFunc_T | 4 | always 3003D5D | T = gSoundCodeC + 1 (Thumb) (764/764) |
| `03003D5C` | gSoundCodeC | u8[176] | B0 |  | T holds the code its pointer jumps to (764/764) |
| `03003E10` | gTrack0Variables | struct TrackVariables[10] | 320 |  |  |
| `03004130` | gTrack1Variables | struct TrackVariables[10] | 320 |  |  |
| `03004450` | gTrack2Variables | struct TrackVariables[2] | A0 |  |  |
| `030044F0` | gTrack3Variables | struct TrackVariables[2] | A0 |  |  |
| `03004590` | gTrack4Variables | struct TrackVariables[2] | A0 |  |  |
| `03004630` | gTrack5Variables | struct TrackVariables[2] | A0 |  |  |
| `030046D0` | gTrack6Variables | struct TrackVariables[3] | F0 |  |  |
| `030047C0` | gTrack7Variables | struct TrackVariables[1] | 50 |  |  |
| `03004810` | gSamusUseYVelocityForX | u8 | 1 | always 0 |  |
| `03004812` | gDemoInputs | u16[DEMO_MAX_DURATION] | 200 |  |  |
| `03004A12` | gDemoInputDurations | u16[DEMO_MAX_DURATION] | 200 |  |  |
| `03004C12` | gDemoInputCounter | u16 | 2 | always 0 |  |
| `03004C14` | gDemoInputTimer | u16 | 2 | always 0 |  |
| `03004C16` | gDemoInput | u16 | 2 | always 0 |  |
| `03004C18` | gSaXElevatorSprites | struct SaXElevatorSprite[MAX_AMOUNT_OF_SA_X_ELEVATOR_SPRITES] | DC |  |  |
| `03004D1C` | gNotPressingUp | u8 | 1 | always 1 |  |
| `03004D28` | gSamusPalette | u16[3 * 16] | 60 |  |  |
| `03004D88` | gSamusPaletteLength | u16 | 2 | always 40 |  |
| `03004D8C` | gUnk_3004d8c | s8 | 1 | always 0 |  |
| `03004D90` | gSaXPalette | u16[2 * 16] | 40 |  |  |
| `03004DD4` | gWrittenToWin1H | u16 | 2 | always 0 |  |
| `03004DD6` | gWrittenToWin1V | u16 | 2 | always 0 |  |
| `03004DD8` | gWrittenToBldcnt_Special | u16 | 2 | always 0 |  |
| `03004DDA` | gElevatorDirection | u8 | 1 | always 0 |  |
| `03004DDC` | gTilemapAndClipPointers | struct TilemapAndClipPointers | C |  | CT tile table pointer is in ROM; a pointer into ROM or IWRAM (2292/2292) |
| `03004DE8` | gCurrentMusicTrack | struct MusicTrack | 4 | F, 1E, 1001E | T |
| `03004DEC` | gHatchData | struct HatchData[MAX_AMOUNT_OF_HATCHES] | 18 |  | T exists, x, y: at the ROM door gHatchDoorIds names (1286/1286) |
| `03004E04` | gHatchDoorIds | u8[MAX_AMOUNT_OF_HATCHES] | 6 |  | T door numbers of this room, in the ROM door table (1286/1286) |
| `03004E0C` | gDoorPositionStart | struct RawCoordsX | 4 | changes in play |  |
| `03004E10` | gScreenBlockPadding | struct ScreenBlockPadding | 8 |  | T the camera stops 128 sub-pixels (2 blocks) from a room's left and top (764/764) |
| `03004E18` | gBg3Movement | struct Bg3Movement | 6 |  | T x offset: added to BG3 position in the scroll register (621/621) |
| `03004E20` | gBg0Movement | struct Bg0Movement | 8 |  | T x, y offset: added to BG0 position in the scroll register (water drifting, fog) (1523/1523) |
| `03004E28` | gTilesetTransparentColor | struct TilesetTransparentColor | 6 |  |  |
| `03004E30` | gUnk_3004e30 | struct Unk_3004e30 | 8 |  |  |
| `03004E38` | gSamusDoorPositionOffset | s16 | 2 | always 0 |  |
| `03004E3A` | gUnk_3004e3a | s8 | 1 | always 0 |  |
| `03004E3B` | gLockedHatches | u8 | 1 | 0, 1, 3, 7 |  |
| `03004E3C` | gDestinationRoom | u8 | 1 | 0, 14, 1A, 22, 28, 3C | T the room behind the door taken |
| `03004E3E` | gBg3CntDuringDoorTransition | u16 | 2 | always 0 |  |
| `03004E40` | gBg1CntDuringDoorTransition | u16 | 2 | always 0 |  |
| `03004E42` | gUnk_3004e42 | u8 | 1 | always 0 |  |
| `03004E44` | gUnk_3004e44 | struct Unk_3004e44 | 2 | 0, 151, 361, 661, 761 |  |
| `03004E48` | gUnk_3004e48 | u8[2] | 2 | always 0 |  |
| `03004E4C` | gWaterMovement | struct WaterMovement | A |  | T yOffset, unk_8 add up with effect y to the water line (74/74) |
| `03004E58` | gColorFading | struct ColorFading | 8 |  | T type changes and stage moves through a door |
| `03004E60` | gBrokenReformBlocks | struct BrokenBlock[MAX_AMOUNT_OF_BROKEN_BLOCKS] | 80 |  |  |
| `03004EE0` | gBrokenNonReformBlocks | struct BrokenBlock[MAX_AMOUNT_OF_BROKEN_BLOCKS] | 80 |  |  |
| `03004F60` | gBrokenBlockBg1Values | u16[MAX_AMOUNT_OF_BROKEN_BLOCKS] | 40 |  |  |
| `03004FA0` | gEventBasedEffectInfo | struct EventBasedEffectInfo | 4 | 0, 7E0000, 7F0000 |  |
| `03004FA4` | gLastTankCollected | struct LastTankCollected | 4 | always 0 |  |
| `03004FA8` | gBombChains | struct BombChain[4] | 10 |  |  |
| `03004FB8` | gActiveBombChainTypes | u8 | 1 | always 0 |  |
| `03004FBC` | gDefaultTransparency | struct DefaultTransparency | 6 |  |  |
| `03004FC0` | gAnimatedPaletteTiming | struct AnimatedPaletteTiming | 4 | changes in play |  |
| `03004FC4` | gHatchFlashAnimation | struct AnimatedPaletteTiming | 4 | changes in play |  |
| `03004FC8` | gAnimatedPaletteAndTileset | struct AnimatedPaletteAndTileset | 2 | changes in play |  |
| `03004FCC` | gScrollCounter | u8 | 1 | changes in play |  |
| `03004FD0` | gHorizontalTilemap | struct HorizontalTilemap[3] | 162 |  |  |
| `03005138` | gVerticalTilemap | struct VerticalTilemap[3] | 1DA |  |  |
| `03005318` | gClipdataCodePointer | CollisionFunc_T | 4 | always 3001485 | T a pointer into ROM or IWRAM (764/764) |
| `0300531C` | gAnimatedGraphicsData | struct AnimatedGraphicsInfo[16] | C0 |  |  |
| `030053DC` | gTankAnimations | struct AnimatedTiming[3] | 9 |  |  |
| `030053E8` | gCurrentRoomScrollDataPointer | u8 * | 4 | changes in play | T a pointer into ROM or IWRAM (764/764) |
| `030053EC` | gHazeLoops | struct HazeLoop[3] | C |  |  |
| `030053F8` | gUnk_30053f8 | u8 | 1 | 0, 16, 17, 2E, EF |  |
| `030053F9` | gUnk_30053f9 | u8 | 1 | 0, B |  |
| `030053FC` | gHazeProcessCodePointer | HazeFunc_T | 4 | 0, 3001705 | T points at code while a haze runs (117/117) |
| `03005400` | gMaintainedInput | struct MaintainedInput | 2 | always 0 |  |
| `03005430` | gTrackData3 | struct TrackData | 40 |  |  |
| `03005470` | gTrackData1 | struct TrackData | 40 |  |  |
| `030054B0` | gTrackData6 | struct TrackData | 40 |  |  |
| `030054F0` | gTrackData4 | struct TrackData | 40 |  |  |
| `03005530` | gTrackData0 | struct TrackData | 40 |  |  |
| `03005570` | gTrackData7 | struct TrackData | 40 |  |  |
| `030055B0` | gTrackData2 | struct TrackData | 40 |  |  |
| `030055F0` | gTrackData5 | struct TrackData | 40 |  |  |
| `03007FFC` | gInterruptCodePointer | void * | 4 | always 3000BE8 | T = gInterruptCode (764/764) |

## Gaps between symbols

RAM no symbol claims: the space between the end of one symbol and the start of the next, where the decomp hasn't named anything. **Used** says what these bytes did across the same dumps. Worth a look if you're hunting for something the decomp missed.

| Address | Bytes | After | Used |
|---|---|---|---|
| `030000C4` | 4 | gCurrentAffectingClipdata | always 0 |
| `030000E0` | 8 | gSaXSpawnPosition | always 0 |
| `0300010C` | 4 | gCurrentScrolls | always 0 |
| `03000132` | 6 | gCamera | always 0 |
| `03000958` | 8 | gCurrentParticleEffectOamFramePointer | always 0 |
| `03000B90` | 40 | gUnk_3000b8f | changes in play |
| `030011EF` | 7 | gNextOamSlot | always 0 |
| `030011FE` | E | gSaXElevatorBgCnt | always 0 |
| `03001210` | E | gWrittenToMosaic_L | always 0 |
| `03001238` | A | gUnk_3001236 | always 0 |
| `03003430` | C | gMusicInfo | always 0 |
| `03003E0C` | 4 | gSoundCodeC | always 0 |
| `03004CF4` | 28 | gSaXElevatorSprites | always 0 |
| `03004D1D` | B | gNotPressingUp | always 0 |
| `03004DD0` | 4 | gSaXPalette | always 0 |
| `03005132` | 6 | gHorizontalTilemap | changes in play |
| `03005312` | 6 | gVerticalTilemap | changes in play |
| `03005402` | 2E | gMaintainedInput | changes in play |
| `03005630` | 29CC | gTrackData5 | changes in play |

In the decomp, these are bigger than the space before the next symbol, so they overlap it or its header is off: `gSaXVision` (8 in the headers, 0 to the next symbol), `gOamData` (500 in the headers, 400 to the next symbol), `gDefaultTransparency` (6 in the headers, 4 to the next symbol).

## Struct layouts

From the decomp's headers, with offsets worked out by the ARM ABI the game was built for (`tools/mf_layout.py`). 257 of the 282 IWRAM symbols' sizes fit the linker's layout exactly or to within padding, which is what says these offsets are right. Fields the Checked column names were tested on this ROM; the others come from the decomp.

`struct GameCompletion`, size 2: `gGameCompletion` `03000014`

| Offset | Type | Field |
|---|---|---|
| +00 | s8 | completedGame |
| +01 | s8 | introPlayed |

`struct Haze`, size 8: `gHazeInfo` `03000068`

| Offset | Type | Field |
|---|---|---|
| +00 | void* | pAffected |
| +04 | u16 | unk_4 |
| +06 | u8 | size |
| +07 | u8 | enabled (bits 0-6) |
| +07 | u8 | active (bits 7-7) |

`struct IoRegisters`, size 12: `gIoRegisters` `03000070`

| Offset | Type | Field |
|---|---|---|
| +00 | u16 | dispcnt |
| +02 | u16 | bldcnt |
| +04 | u8 | bldalpha_eva |
| +05 | u8 | bldalpha_evb |
| +06 | u8 | winin_H |
| +07 | u8 | winout_L |
| +08 | u16 | bg0Cnt |
| +0A | u16 | bg1Cnt |
| +0C | u16 | bg2Cnt |
| +0E | u16 | bg3Cnt |
| +10 | u16 | unk_10 |

`struct BackgroundsData`, size 20: `gBackgroundsData` `03000084`

| Offset | Type | Field |
|---|---|---|
| +00 | (nested) | backgrounds |
| +18 | u16* | pClipDecomp |
| +1C | u16 | clipdataWidth |
| +1E | u16 | clipdataHeight |

`struct RoomEntry`, size 1C: `gCurrentRoomEntry` `030000A4`

| Offset | Type | Field |
|---|---|---|
| +00 | u8 | tilesetNumber |
| +01 | u8 | bg0Prop |
| +02 | u8 | bg1Prop |
| +03 | u8 | bg2Prop |
| +04 | u8 | bg3Prop |
| +05 | u8 | scrollsFlag |
| +06 | u8 | bg3Scroll |
| +07 | u8 | transparency |
| +08 | u8* | pEnemyRoomData |
| +0C | u8 | firstSpritesetEvent |
| +0D | u8 | secondSpritesetEvent |
| +0E | u8 | mapX |
| +0F | u8 | mapY |
| +10 | u8 | visualEffect |
| +12 | u16 | effectY |
| +14 | u8 | damagingEffect |
| +16 | u16 | musicTrack |
| +18 | u8 | bg0Size |
| +19 | u8 | bg3Size |
| +1A | u8 | animatedTileset |
| +1B | u8 | animatedPalette |

`struct CurrentAffectingClipdata`, size 4: `gCurrentAffectingClipdata` `030000C0`

| Offset | Type | Field |
|---|---|---|
| +00 | u16 | movement |
| +02 | u16 | hazard |

`struct BackgroundPositions`, size 14: `gBackgroundPositions` `030000C8`

| Offset | Type | Field |
|---|---|---|
| +00 | RawCoordsX[4] | bg |
| +10 | RawCoordsX | doorTransition |

`struct RawCoordsX`, size 4: `gSaXSpawnPosition` `030000DC`, `gDoorPositionStart` `03004E0C`

| Offset | Type | Field |
|---|---|---|
| +00 | u16 | x |
| +02 | u16 | y |

`struct WindowBorder`, size 5: `gWindow1Border` `030000E8`

| Offset | Type | Field |
|---|---|---|
| +00 | u8 | left |
| +01 | u8 | right |
| +02 | u8 | top |
| +03 | u8 | bottom |
| +04 | u8 | timer |

`struct ScreenShake`, size 4: `gScreenShakeY` `030000F0`, `gScreenShakeX` `030000F4`

| Offset | Type | Field |
|---|---|---|
| +00 | u8 | timer |
| +01 | u8 | delay |
| +02 | u8 | intensity |
| +03 | u8 | direction |

`struct Scroll`, size A: `gCurrentScrolls` `030000F8`

| Offset | Type | Field |
|---|---|---|
| +00 | u8 | within |
| +02 | u16 | xEnd |
| +04 | u16 | xStart |
| +06 | u16 | yStart |
| +08 | u16 | yEnd |

`struct PowerBomb`, size 14: `gCurrentPowerBomb` `03000110`

| Offset | Type | Field |
|---|---|---|
| +00 | u8 | animationState |
| +01 | u8 | stage |
| +02 | u8 | semiMinorAxis |
| +03 | u8 | unk_3 |
| +04 | u16 | xPosition |
| +06 | u16 | yPosition |
| +08 | s16 | hitboxLeft |
| +0A | s16 | hitboxRight |
| +0C | s16 | hitboxTop |
| +0E | s16 | hitboxBottom |
| +10 | u8 | powerBombPlaced |
| +11 | boolu8 | ownedBySaX |
| +12 | u8 | unk_12 |

`struct Camera`, size E: `gCamera` `03000124`

| Offset | Type | Field |
|---|---|---|
| +00 | u16 | xPosition |
| +02 | u16 | prevXPosition |
| +04 | u16 | yPosition |
| +06 | s8 | xVelocity |
| +07 | s8 | yVelocity |
| +08 | s8 | frontWideDirection |
| +09 | s8 | ladderFrontWideDirection |
| +0A | s8 | frontWideXVelocity |
| +0C | u16 | frontWideTargetXPosition |

`struct InGameTime`, size 4: `gInGameTimer` `03000138`

| Offset | Type | Field |
|---|---|---|
| +00 | u8 | hours |
| +01 | u8 | minutes |
| +02 | u8 | seconds |
| +03 | u8 | frames |

`struct SpriteData`, size 38: `gSpriteData` `03000140`, `gCurrentSprite` `030006BC`

| Offset | Type | Field |
|---|---|---|
| +00 | u16 | status |
| +02 | u16 | yPosition |
| +04 | u16 | xPosition |
| +06 | u16 | workY |
| +08 | u16 | workX |
| +0A | s16 | hitboxTop |
| +0C | s16 | hitboxBottom |
| +0E | s16 | hitboxLeft |
| +10 | s16 | hitboxRight |
| +12 | u16 | scaling |
| +14 | u16 | health |
| +16 | u16 | currentAnimationFrame |
| +18 | FrameData* | pOam |
| +1C | u8 | animationDurationCounter |
| +1D | u8 | spriteId |
| +1E | u8 | roomSlot |
| +1F | u8 | spritesetGfxSlot |
| +20 | u8 | paletteRow |
| +21 | u8 | bgPriority |
| +22 | u8 | drawOrder |
| +23 | u8 | primarySpriteRamSlot |
| +24 | u8 | pose |
| +25 | u8 | samusCollision |
| +26 | u8 | ignoreSamusCollisionTimer |
| +27 | u8 | drawDistanceTop |
| +28 | u8 | drawDistanceBottom |
| +29 | u8 | drawDistanceHorizontal |
| +2A | u8 | spritesetSlotAndProperties |
| +2B | u8 | rotation |
| +2C | u8 | invincibilityStunFlashTimer |
| +2D | u8 | work0 |
| +2E | u8 | work1 |
| +2F | u8 | work2 |
| +30 | u8 | work3 |
| +31 | u8 | work4 |
| +32 | u8 | freezeTimer |
| +33 | u8 | standingOnSprite |
| +34 | u8 | properties |
| +35 | u8 | frozenPaletteRowOffset |
| +36 | u8 | numberOfXToForm |

`struct SpriteDebris`, size 10: `gSpriteDebris` `030006F4`, `gCurrentSpriteDebris` `03000774`

| Offset | Type | Field |
|---|---|---|
| +00 | FrameData* | pOam |
| +04 | u16 | currentAnimationFrame |
| +06 | u16 | yPosition |
| +08 | u16 | xPosition |
| +0A | u8 | animationDurationCounter |
| +0B | u8 | exists |
| +0C | u8 | type |
| +0D | u8 | fallingTimer |
| +0E | u8 | arrayOffset |

`struct SubSpriteData`, size 10: `gSubSpriteData1` `03000784`, `gSubSpriteData2` `03000794`

| Offset | Type | Field |
|---|---|---|
| +00 | MultiSpriteData* | pMultiOam |
| +04 | u16 | currentAnimationFrame |
| +06 | u8 | animationDurationCounter |
| +08 | u16 | yPosition |
| +0A | u16 | xPosition |
| +0C | u16 | health |
| +0E | u8 | work0 |
| +0F | u8 | work1 |

`struct SaXVision`, size 8: `gSaXVision` `030007A7`

| Offset | Type | Field |
|---|---|---|
| +00 | u8 | diagonalAim |
| +01 | u8 | detectedSamusOnRight |
| +02 | u8 | inYRange |
| +03 | u8 | samusBelow |
| +04 | u8 | samusOnRight |
| +05 | u8 | inXRange |
| +06 | u8 | unk_6 |
| +07 | u8 | unk_7 |

`struct ParticleEffect`, size C: `gParticleEffects` `030007F8`, `gCurrentParticle` `030008B8`

| Offset | Type | Field |
|---|---|---|
| +00 | u8 | status |
| +01 | u8 | animationDurationCounter |
| +02 | u8 | effect |
| +03 | u8 | stage |
| +04 | u8 | frameCounter |
| +06 | u16 | currentAnimationFrame |
| +08 | u16 | yPosition |
| +0A | u16 | xPosition |

`struct Digits`, size 4: `gEnergyDigits` `030008C7`, `gMaxEnergyDigits` `030008CB`, `gMissileDigits` `030008CF`, `gPowerBombDigits` `030008D3`

| Offset | Type | Field |
|---|---|---|
| +00 | u8 | ones |
| +01 | u8 | tens |
| +02 | u8 | hundreds |
| +03 | u8 | thousands |

`struct EscapeDigits`, size 6: `gEscapeTimerDigits` `030008D9`

| Offset | Type | Field |
|---|---|---|
| +00 | u8 | hundredths |
| +01 | u8 | tenths |
| +02 | u8 | secondsOnes |
| +03 | u8 | secondsTens |
| +04 | u8 | minutesOnes |
| +05 | u8 | minutesTens |

`struct ProjectileData`, size 20: `gProjectileData` `03000960`, `gCurrentProjectile` `03000B60`

| Offset | Type | Field |
|---|---|---|
| +00 | u8 | status |
| +04 | FrameData* | pOam |
| +08 | u16 | yPosition |
| +0A | u16 | xPosition |
| +0C | u16 | currentAnimationFrame |
| +0E | u8 | animationDurationCounter |
| +0F | u8 | type |
| +10 | u8 | direction |
| +11 | u8 | palette |
| +12 | u8 | movementStage |
| +13 | u8 | part |
| +14 | u8 | drawDistanceY |
| +15 | u8 | drawDistanceX |
| +16 | s16 | hitboxTop |
| +18 | s16 | hitboxBottom |
| +1A | s16 | hitboxLeft |
| +1C | s16 | hitboxRight |
| +1E | u8 | timer |
| +1F | u8 | primaryProjectileSlot |

`struct BootDebugOptions`, size C: `gBootDebugOptions` `03000BD0`

| Offset | Type | Field |
|---|---|---|
| +00 | (nested) | bld |
| +04 | u8 | bldalpha_evy |
| +05 | u8 | frontWideCamera |
| +06 | u8 | sectionCursor |
| +07 | u8 | sectionSelector |
| +08 | u8 | downloadedMaps |
| +09 | u8 | securityHatchLevel |
| +0A | u8 | mapScanLRAndStereo |

`struct OamData`, size 8: `gOamData` `03000DE8`

| Offset | Type | Field |
|---|---|---|
| +00 | (nested) | split |
| +00 | (nested) | all |

`struct SamusData`, size 2C: `gSamusData` `03001244`, `gSamusDataCopy` `03001270`

| Offset | Type | Field |
|---|---|---|
| +00 | u8 | unk_0 |
| +01 | u8 | pose |
| +02 | u8 | turning |
| +03 | u8 | forcedMovement |
| +04 | u8 | walljumpTimer |
| +05 | u8 | invincibilityTimer |
| +06 | u8 | speedboostingCounter |
| +07 | u8 | armCannonDirection |
| +08 | u8 | weaponHighlighted |
| +09 | u8 | newProjectile |
| +0A | u8 | cooldownTimer |
| +0B | u8 | unk_B |
| +0C | u8 | chargeBeamCounter |
| +0D | u8 | diagonalAim |
| +0E | u8 | armRunningFlag |
| +0F | u8 | counter |
| +10 | u16 | lastWallTouchedMidAir |
| +12 | u16 | direction |
| +14 | u16 | elevatorOrClimbingDirection |
| +16 | u16 | xPosition |
| +18 | u16 | yPosition |
| +1A | s16 | xVelocity |
| +1C | s16 | yVelocity |
| +1E | u16 | slopeType |
| +20 | u8 | standingStatus |
| +21 | u8 | animationDurationCounter |
| +22 | u8 | currentAnimationFrame |
| +23 | u8 | shooting |
| +24 | s16 | drawDistanceLeft |
| +26 | s16 | drawDistanceTop |
| +28 | s16 | drawDistanceRight |
| +2A | s16 | drawDistanceBottom |

`struct SamusGraphicsInfo`, size 3C: `gSamusGraphicsInfo` `0300129C`

| Offset | Type | Field |
|---|---|---|
| +00 | u16* | pSamusOamFrame |
| +04 | u8* | pBodyTopHalfGfx |
| +08 | u16 | bodyTopHalfGfxLength |
| +0C | u8* | pBodyBottomHalfGfx |
| +10 | u16 | bodyBottomHalfGfxLength |
| +14 | u8* | pLegsTopHalfGfx |
| +18 | u16 | legsTopHalfGfxLength |
| +1C | u8* | pLegsBottomHalfGfx |
| +20 | u16 | legsBottomHalfGfxLength |
| +22 | u16 | armCannonXOffset |
| +24 | u16 | armCannonYOffset |
| +26 | u16 | unk_26 |
| +28 | u16* | pArmCannonOamFrame |
| +2C | u8* | pArmCannonTopHalfGfx |
| +30 | u16 | armCannonTopHalfGfxLength |
| +34 | u8* | pArmCannonBottomHalfGfx |
| +38 | u16 | armCannonBottomHalfGfxLength |

`struct SamusAnimationInfo`, size C: `gSamusAnimationInfo` `030012D8`

| Offset | Type | Field |
|---|---|---|
| +00 | u8 | loadingSave |
| +01 | u8 | paletteAnimationCounter |
| +02 | u8 | currentPaletteRow |
| +03 | u8 | spaceJumpSpinCounter |
| +04 | u8 | shinesparkTimer |
| +05 | u8[7] | unk_6 |

`struct SamusEcho`, size C: `gSamusEcho` `030012E4`

| Offset | Type | Field |
|---|---|---|
| +00 | u8 | active |
| +01 | u8 | timer |
| +02 | u8 | position |
| +03 | u8[9] | unk_4 |

`struct SamusEnvironmentalEffect`, size 10: `gSamusEnvironmentalEffects` `030012F0`

| Offset | Type | Field |
|---|---|---|
| +00 | u8 | effect |
| +01 | u8 | animationDurationCounter |
| +02 | u8 | currentAnimationFrame |
| +03 | u8 | externalTimer |
| +04 | u8 | timer1 |
| +05 | u8 | timer2 |
| +06 | u8 | unk_6 |
| +08 | u16 | xPosition |
| +0A | u16 | yPosition |
| +0C | u16* | pOamFrame |

`struct Equipment`, size 10: `gEquipment` `03001310`

| Offset | Type | Field |
|---|---|---|
| +00 | u16 | currentEnergy |
| +02 | u16 | maxEnergy |
| +04 | u16 | currentMissiles |
| +06 | u16 | maxMissiles |
| +08 | u8 | currentPowerBombs |
| +09 | u8 | maxPowerBombs |
| +0A | u8 | beamStatus |
| +0B | u8 | weaponsStatus |
| +0C | u8 | suitMiscStatus |
| +0D | u8 | securityHatchLevel |
| +0E | u8 | downloadedMaps |
| +0F | u8 | lowHealth |

`struct SamusCollisionData`, size 10: `gSamusCollisionData` `03001320`

| Offset | Type | Field |
|---|---|---|
| +00 | u16 | horizontalMovingDirection |
| +02 | u16 | verticalMovingDirection |
| +04 | u8 | unk_4 |
| +05 | u8 | unk_5 |
| +06 | s16 | unk_6 |
| +08 | u8 | standingStatus |
| +09 | u8 | collisionType |
| +0A | u8 | unk_A |
| +0B | u8 | unk_B |
| +0C | u8 | touchingSideBlock |
| +0D | u8 | touchingTopBlock |
| +0E | u8 | unk_E |

`struct SamusPhysics`, size 10: `gSamusPhysics` `03001330`

| Offset | Type | Field |
|---|---|---|
| +00 | u8 | slowed |
| +02 | s16 | yAcceleration |
| +04 | s16 | yVelocityCap |
| +06 | s16 | midAirXAcceleration |
| +08 | s16 | midAirXVelocityCap |
| +0A | s16 | midAirMorphedXVelocityCap |
| +0C | s16 | xAcceleration |
| +0E | s16 | xVelocityCap |

`struct ButtonAssignments`, size 8: `gButtonAssignments` `03001450`

| Offset | Type | Field |
|---|---|---|
| +00 | u16 | armMissiles |
| +02 | u16 | diagonalAim |
| +04 | u16 | swapMissiles |
| +06 | u16 | pause |

`struct SaXData`, size 24: `gSaXData` `03001458`

| Offset | Type | Field |
|---|---|---|
| +00 | u8 | screenFlag |
| +01 | u8 | pose |
| +02 | u8 | turning |
| +03 | u8 | diagonalAim |
| +04 | u8 | missilesArmed |
| +05 | u8 | paletteRow |
| +06 | u8 | mosaic |
| +08 | u16 | direction |
| +0A | u16 | xPosition |
| +0C | u16 | yPosition |
| +0E | s16 | xVelocity |
| +10 | s16 | yVelocity |
| +12 | u8 | animationDurationCounter |
| +13 | u8 | currentAnimationFrame |
| +14 | u8* | pTopGfx |
| +18 | u8* | pBottomGfx |
| +1C | u16 | topGfxLength |
| +1E | u16 | bottomGfxLength |
| +20 | u16* | pOamFrame |

`struct SaXElevatorData`, size 8: `gSaXElevatorData` `0300147C`

| Offset | Type | Field |
|---|---|---|
| +00 | u8 | unk_0 |
| +01 | u8 | unk_1 |
| +02 | u8 | stage |
| +03 | u8 | unk_3 |
| +04 | u8 | unk_4 |
| +05 | u8 | unk_5 |
| +06 | u16 | timer |

`struct NonGameplayRam`, size unknown: `gNonGameplayRam` `03001484`

| Offset | Type | Field |
|---|---|---|
| +00 | PauseScreenData | pauseScreen |
| +00 | InGameData | inGame |
| +00 | TitleScreenData | titleScreen |
| +00 | SaXCloseUpData | saXCloseUp |
| +00 | IntroData | intro |

`struct MusicInfo`, size 1A60: `gMusicInfo` `030019D0`

| Offset | Type | Field |
|---|---|---|
| +00 | u8 | unk_0 |
| +01 | boolu8 | occupied |
| +02 | u16 | unk_2 |
| +04 | u8 | reverb |
| +05 | u8 | maxSoundChannels |
| +06 | u8 | volume |
| +07 | u8 | freqIndex |
| +08 | u8 | unk_8 |
| +09 | u8 | unk_9 |
| +0A | u8 | currentSoundChannel |
| +0B | u8 | volumeDownFlag |
| +0C | u8 | unk_C |
| +0D | u8 | unk_D |
| +0E | u8 | unk_E |
| +0F | u8 | unk_F |
| +10 | u8 | unk_10 |
| +11 | u8 | unk_11 |
| +12 | u16 | sampleRate |
| +14 | u32 | unk_14 |
| +18 | u32 | pitch |
| +1C | u16 | musicTrack |
| +1E | u16 | unk_1E |
| +20 | u8 | unk_20 |
| +21 | u8 | priority |
| +22 | u16 | musicTrackOnTransition |
| +24 | u32[768] | musicRawData |
| +C24 | u8[PCM_DMA_BUF_SIZE * 2] | soundRawData |
| +1824 | SoundChannel[11] | soundChannels |

`struct PsgSoundData`, size 28: `gUnk_300343c` `0300343C`, `gPsgSounds` `03003464`

| Offset | Type | Field |
|---|---|---|
| +00 | u8 | unk_0 |
| +01 | u8 | unk_1 |
| +02 | u8 | unk_2 |
| +03 | u8 | unk_3 |
| +04 | Envelope | envelope |
| +08 | u16 | maybe_noteDelay |
| +0A | u8 | unk_A |
| +0B | u8 | unk_B |
| +0C | u8 | unk_C |
| +0D | u8 | unk_D |
| +0E | u8 | unk_E |
| +0F | u8 | unk_F |
| +10 | u8 | unk_10 |
| +11 | u8 | unk_11 |
| +12 | u8 | unk_12 |
| +13 | u8 | undefined_13 |
| +14 | u16 | unk_14 |
| +16 | u8 | unk_16 |
| +17 | u8 | unk_17 |
| +18 | u8 | unk_18 |
| +19 | s8 | unk_19 |
| +1A | u8 | unk_1A |
| +1B | u8 | unk_1B |
| +1C | u8 | unk_1C |
| +1D | u8 | unk_1D |
| +1E | u8 | unk_1E |
| +1F | u8 | unk_1F |
| +20 | u32* | pSample |
| +24 | TrackVariables* | pVariables |

`struct SoundChannelBackup`, size 38: `gSoundChannelBackup` `03003504`

| Offset | Type | Field |
|---|---|---|
| +00 | SoundChannel* | pChannel |
| +04 | SoundChannel | channel |

`struct TrackVariables`, size 50: `gTrack0Variables` `03003E10`, `gTrack1Variables` `03004130`, `gTrack2Variables` `03004450`, `gTrack3Variables` `030044F0`, `gTrack4Variables` `03004590`, `gTrack5Variables` `03004630`, `gTrack6Variables` `030046D0`, `gTrack7Variables` `030047C0`

| Offset | Type | Field |
|---|---|---|
| +00 | u8 | unk_0 |
| +01 | u8 | unk_1 |
| +02 | u8 | delay |
| +03 | u8 | unk_3 |
| +04 | u8 | volume |
| +05 | u8 | unk_5 |
| +06 | u8 | unk_6 |
| +07 | u8 | unk_7 |
| +08 | u8 | unk_8 |
| +09 | u8 | unk_9 |
| +0A | u8 | repeatCount |
| +0B | u8 | priority |
| +0C | u8 | unk_C |
| +0D | u8 | unk_D |
| +0E | u8 | unk_E |
| +0F | u8 | unk_F |
| +10 | u8 | lfoSpeed |
| +11 | u8 | modulationDepth |
| +12 | u8 | modulationType |
| +13 | s8 | unk_13 |
| +14 | u8 | unk_14 |
| +15 | u8 | unk_15 |
| +16 | s8 | unk_16 |
| +17 | s8 | unk_17 |
| +18 | u8 | unk_18 |
| +19 | s8 | pitchBend |
| +1A | u8 | bendRange |
| +1B | u8 | unk_1B |
| +1C | u8 | keyShift |
| +1D | u8 | unk_1D |
| +1E | u8 | tune |
| +1F | u8 | unk_1F |
| +20 | u32 | unk_20 |
| +24 | u8* | pRawData |
| +28 | u8*[3] | patternStartPointers |
| +34 | u8 | channel |
| +35 | u8 | unk_35 |
| +36 | u8 | unk_36 |
| +37 | u8 | unk_37 |
| +38 | u32* | pSample1 |
| +3C | Envelope | envelope1 |
| +40 | u32* | pSample2 |
| +44 | Envelope | envelope2 |
| +48 | SoundChannel* | pChannel |
| +4C | PsgSoundData* | pSoundPsg |

`struct SaXElevatorSprite`, size 14: `gSaXElevatorSprites` `03004C18`

| Offset | Type | Field |
|---|---|---|
| +00 | u8 | unk_0 |
| +01 | u8 | type |
| +02 | u8 | unk_2 |
| +04 | u16 | xPosition |
| +06 | u16 | yPosition |
| +08 | s16 | xVelocity |
| +0A | s16 | yVelocity |
| +0C | u8 | animationDurationCounter |
| +0D | u8 | currentAnimationFrame |
| +10 | u16* | pOamFrame |

`struct TilemapAndClipPointers`, size C: `gTilemapAndClipPointers` `03004DDC`

| Offset | Type | Field |
|---|---|---|
| +00 | u16* | pTilemap |
| +04 | u8* | pClipCollisions |
| +08 | u16* | pClipBehaviors |

`struct MusicTrack`, size 4: `gCurrentMusicTrack` `03004DE8`

| Offset | Type | Field |
|---|---|---|
| +00 | u16 | number |
| +02 | u8 | lowered |

`struct HatchData`, size 4: `gHatchData` `03004DEC`

| Offset | Type | Field |
|---|---|---|
| +00 | u8 | exists (bits 0-0) |
| +00 | u8 | currentAnimation (bits 1-3) |
| +00 | u8 | facingRight (bits 4-4) |
| +00 | u8 | lockType (bits 5-7) |
| +01 | u8 | state (bits 0-1) |
| +01 | u8 | locked (bits 2-2) |
| +01 | u8 | unk_1_3 (bits 3-7) |
| +02 | u8 | xPosition |
| +03 | u8 | yPosition |

`struct ScreenBlockPadding`, size 8: `gScreenBlockPadding` `03004E10`

| Offset | Type | Field |
|---|---|---|
| +00 | u16 | right |
| +02 | u16 | left |
| +04 | u16 | top |
| +06 | u16 | bottom |

`struct Bg3Movement`, size 6: `gBg3Movement` `03004E18`

| Offset | Type | Field |
|---|---|---|
| +00 | u8 | direction |
| +01 | u8 | timer |
| +02 | u8 | leftToRightStage |
| +04 | u16 | xOffset |

`struct Bg0Movement`, size 8: `gBg0Movement` `03004E20`

| Offset | Type | Field |
|---|---|---|
| +00 | u8 | type |
| +01 | u8 | counter |
| +02 | u16 | unused |
| +04 | u16 | xOffset |
| +06 | u16 | yOffset |

`struct TilesetTransparentColor`, size 6: `gTilesetTransparentColor` `03004E28`

| Offset | Type | Field |
|---|---|---|
| +00 | u16 | transparentColor |
| +02 | u16 | unk_2 |
| +04 | u16 | unk_4 |

`struct Unk_3004e30`, size 8: `gUnk_3004e30` `03004E30`

| Offset | Type | Field |
|---|---|---|
| +00 | u8 | unk_0 |
| +01 | u8 | unk_1 |
| +02 | u8 | unk_2 |
| +03 | u8 | unk_3 |
| +04 | u8 | unk_4 |
| +05 | s8 | unk_5 |
| +06 | u16 | unk_6 |

`struct Unk_3004e44`, size 2: `gUnk_3004e44` `03004E44`

| Offset | Type | Field |
|---|---|---|
| +00 | u8 | unk_0_L (bits 0-3) |
| +00 | u8 | unk_0_H (bits 4-7) |
| +01 | u8 | unk_1 |

`struct WaterMovement`, size A: `gWaterMovement` `03004E4C`

| Offset | Type | Field |
|---|---|---|
| +00 | u8 | moving |
| +01 | u8 | unk_1 |
| +02 | u8 | stage |
| +04 | s16 | yOffset |
| +06 | u16 | unk_6 |
| +08 | s16 | unk_8 |

`struct ColorFading`, size 8: `gColorFading` `03004E58`

| Offset | Type | Field |
|---|---|---|
| +00 | ColorFadingEffect | type |
| +01 | u8 | stage |
| +02 | u8 | fadeTimer |
| +03 | u8 | unk_3 |
| +04 | ColorFadingStatus | status |
| +05 | u8 | usePalette3 (bits 0-3) |
| +05 | u8 | unk_5_4 (bits 4-7) |
| +06 | u16 | workTimer |

`struct BrokenBlock`, size 4: `gBrokenReformBlocks` `03004E60`, `gBrokenNonReformBlocks` `03004EE0`

| Offset | Type | Field |
|---|---|---|
| +00 | u8 | stage (bits 0-3) |
| +00 | BlockType | type (bits 4-7) |
| +01 | u8 | timer |
| +02 | u8 | xPosition |
| +03 | u8 | yPosition |

`struct EventBasedEffectInfo`, size 4: `gEventBasedEffectInfo` `03004FA0`

| Offset | Type | Field |
|---|---|---|
| +00 | u16 | stage |
| +02 | u16 | timer |

`struct LastTankCollected`, size 4: `gLastTankCollected` `03004FA4`

| Offset | Type | Field |
|---|---|---|
| +00 | u16 | behavior |
| +02 | u8 | xPosition |
| +03 | u8 | yPosition |

`struct BombChain`, size 4: `gBombChains` `03004FA8`

| Offset | Type | Field |
|---|---|---|
| +00 | u8 | currentOffset |
| +01 | u8 | srcXPosition |
| +02 | u8 | srcYPosition |
| +03 | u8 | type (bits 0-2) |
| +03 | u8 | padding (bits 3-5) |
| +03 | u8 | negativeActive (bits 6-6) |
| +03 | u8 | positiveActive (bits 7-7) |

`struct DefaultTransparency`, size 6: `gDefaultTransparency` `03004FBC`

| Offset | Type | Field |
|---|---|---|
| +00 | u8 | unk_0 |
| +01 | u8 | evbCoef |
| +02 | u8 | evaCoef |
| +04 | u16 | bldcnt |

`struct AnimatedPaletteTiming`, size 4: `gAnimatedPaletteTiming` `03004FC0`, `gHatchFlashAnimation` `03004FC4`

| Offset | Type | Field |
|---|---|---|
| +00 | u8 | timer1 |
| +01 | s8 | row1 |
| +02 | u8 | timer2 |
| +03 | s8 | row2 |

`struct AnimatedPaletteAndTileset`, size 2: `gAnimatedPaletteAndTileset` `03004FC8`

| Offset | Type | Field |
|---|---|---|
| +00 | u8 | animatedPalette |
| +01 | u8 | animatedTileset |

`struct HorizontalTilemap`, size 76: `gHorizontalTilemap` `03004FD0`

| Offset | Type | Field |
|---|---|---|
| +00 | u8 | tileCount |
| +02 | u16 | blockX |
| +04 | u16 | blockY |
| +06 | u16[56] | unk_6 |

`struct VerticalTilemap`, size 9E: `gVerticalTilemap` `03005138`

| Offset | Type | Field |
|---|---|---|
| +00 | u8 | tileCount |
| +02 | u16 | blockX |
| +04 | u16 | blockY |
| +06 | u16[76] | unk_6 |

`struct AnimatedGraphicsInfo`, size C: `gAnimatedGraphicsData` `0300531C`

| Offset | Type | Field |
|---|---|---|
| +00 | u8 | type |
| +01 | u8 | framesPerState |
| +02 | u8 | animationDurationCounter |
| +03 | u8 | numberOfStates |
| +04 | s8 | currentAnimationFrame |
| +05 | u8 | graphicsEntry |
| +08 | u8* | pGraphics |

`struct AnimatedTiming`, size 3: `gTankAnimations` `030053DC`

| Offset | Type | Field |
|---|---|---|
| +00 | u8 | timer |
| +01 | u8 | frame |
| +02 | u8 | unk_2 |

`struct HazeLoop`, size 4: `gHazeLoops` `030053EC`

| Offset | Type | Field |
|---|---|---|
| +00 | s16 | timer |
| +02 | u8 | unk_2 |
| +03 | u8 | unk_3 |

`struct MaintainedInput`, size 2: `gMaintainedInput` `03005400`

| Offset | Type | Field |
|---|---|---|
| +00 | u8 | delay |
| +01 | u8 | set |

`struct TrackData`, size 40: `gTrackData3` `03005430`, `gTrackData1` `03005470`, `gTrackData6` `030054B0`, `gTrackData4` `030054F0`, `gTrackData0` `03005530`, `gTrackData7` `03005570`, `gTrackData2` `030055B0`, `gTrackData5` `030055F0`

| Offset | Type | Field |
|---|---|---|
| +00 | u8 | flags |
| +01 | u8 | amountOfTracks |
| +02 | u8 | undefined_2 |
| +03 | u8 | unk_3 |
| +04 | u8 | currentTrack |
| +05 | u8 | maxAmountOfTracks |
| +06 | u16 | maybe_volume |
| +08 | u16 | fadingTimer |
| +0A | u16 | unk_A |
| +0C | u16 | unk_C |
| +0E | u16 | unk_E |
| +10 | u8* | pHeader |
| +14 | Voice* | pVoice |
| +18 | TrackVariables* | pVariables |
| +1C | u8 | occupied |
| +1D | u8 | unk_1D |
| +1E | u8 | unk_1E |
| +1F | u8 | priority |
| +20 | u16 | musicTrack |
| +22 | u8 | maxSoundChannels |
| +23 | u8 | unk_23 |
| +24 | u16 | unk_24 |
| +26 | u16 | unk_26 |
| +28 | u8 | queueFlags |
| +29 | u8 | undefined_29 |
| +2A | u8 | undefined_2A |
| +2B | u8 | undefined_2B |
| +2C | u8 | undefined_2C |
| +2D | u8 | undefined_2D |
| +2E | u8 | undefined_2E |
| +2F | u8 | undefined_2F |
| +30 | u8 | undefined_30 |
| +31 | u8 | undefined_31 |
| +32 | u8 | undefined_32 |
| +33 | u8 | unk_33 |
| +34 | u8 | unk_34 |
| +35 | u8 | unk_35 |
| +36 | u8 | undefined_36 |
| +37 | u8 | undefined_37 |
| +38 | u8 | undefined_38 |
| +39 | u8 | undefined_39 |
| +3A | u8 | undefined_3A |
| +3B | u8 | undefined_3B |
| +3C | u8 | undefined_3C |
| +3D | u8 | undefined_3D |
| +3E | u8 | undefined_3E |
| +3F | u8 | undefined_3F |

## All EWRAM symbols

| Address | Symbol | Type | Checked |
|---|---|---|---|
| `0200F800` | gPauseScreenBg0 | u16 [0x400] |  |
| `02010000` | gPauseScreenSleepTilemap | u16 [0x800] |  |
| `0201C000` | gSpriteGfxBackup |  |  |
| `02024000` | gHazeValues | u16 [1280] | T the values copied to the backdrop per line (26/26) |
| `02024A00` | gPreviousHazeValues | u16 [1280] | T the 160 line gradient worked out from palette row 14 (26/26) |
| `02026000` | gDecompClipdataMap |  | C |
| `02029000` | gDecompBg0Map |  | CT |
| `0202C000` | gDecompBg1Map |  | CT block values match the tile map on screen |
| `0202F000` | gDecompBg2Map |  | CT |
| `02032000` | gDecompBg3Map |  |  |
| `02034000` | gMinimapData_Visited | u16 [MINIMAP_SIZE] | T |
| `02034800` | gMinimapData | u16 [MINIMAP_SIZE] |  |
| `02035000` | gBackgroundPalette1 | u16 [COLORS_IN_PAL] | T BG palette as in palette RAM, bar animated colours (764/764) |
| `02035200` | gObjectPalette1 | u16 [COLORS_IN_PAL] | T OBJ palette as in palette RAM, bar animated colours (764/764) |
| `02035400` | gBackgroundPalette2 | u16 [COLORS_IN_PAL] |  |
| `02035600` | gObjectPalette2 | u16 [COLORS_IN_PAL] |  |
| `02035800` | gBackgroundPalette3 | u16 [COLORS_IN_PAL] |  |
| `02035A00` | gObjectPalette3 | u16 [COLORS_IN_PAL] |  |
| `02035C00` | gMinimapHudGfx | u8 [3 * 3 * TILE_SIZE] |  |
| `02035D20` | gMakeSolidBlocks |  |  |
| `02036000` | gNeverReformBlocks | u8 [MAX_AMOUNT_OF_AREAS][NEVER_REFORM_BLOCKS_SIZE] |  |
| `02037200` | gCollectedTanks | u8 [MAX_AMOUNT_OF_AREAS][COLLECTED_TANKS_SIZE] | CT |
| `02037C00` | gVisitedMinimapTiles | u32 [MAX_AMOUNT_OF_AREAS * (MINIMAP_SIZE / 32)] | CT |
