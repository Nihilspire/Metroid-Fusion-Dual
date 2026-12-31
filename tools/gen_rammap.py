# Writes RAM-MAP.md. Sources: the metroidret/mf decomp (USA symbols, ~/fusion-work/ref/mf), the player's ROM for the Europe offsets, and the desktop driver.
# python3 tools/gen_rammap.py rom.gba /path/to/mf > RAM-MAP.md      (tools/ram_checked.json comes from tests/ramtest.py)
import json, os, re, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mf_layout import Layout
rom = open(sys.argv[1], 'rb').read()
mf = sys.argv[2]
LAY = Layout(mf)
RT = json.load(open(os.path.dirname(os.path.abspath(__file__)) + '/ram_checked.json'))
def checked(n, old=''):
    notes = [f'{note} ({ok}/{tot})' if tot > 1 else note for note, ok, tot in RT['checked'].get(n, [])]
    if notes and not old.startswith(('T', 'CT')): old = ('C' if old.startswith('C') else '') + 'T ' + old.lstrip('C ')
    return ' '.join(x for x in ['; '.join(y for y in [old.strip()] + notes if y and y not in ('T', 'CT', 'C'))] if x) if not old.strip() in ('T', 'CT', 'C') or notes else old
def mark(n, old=''):
    s = checked(n, old)
    if RT['checked'].get(n) and not s.startswith(('T', 'CT')): s = ('CT ' if old.startswith('C') else 'T ') + s
    return s
def seen(n):
    v = RT['seen'].get(n)
    if not v: return ''
    if len(v) == 1: return f'always {v[0]:X}'
    if len(v) >= 12: return 'changes in play'
    return ', '.join(f'{x:X}' for x in v[:8]) + (' ...' if len(v) > 8 else '')
L = open(mf + '/linker.ld').read()
iw_block = L[L.index('iwram (NOLOAD)'):L.index('rom : ALIGN')]
ew_block = L[L.index('ewram (NOLOAD)'):L.index('iwram (NOLOAD)')]
sym = lambda b: [(int(a, 16), n) for a, n in re.findall(r'\. = (0x[0-9a-fA-F]+); (\w+) = \.;', b)]
IW = sym(iw_block); EWL = sym(ew_block)
ewh = {}
for root, _, files in os.walk(mf + '/include'):
    for f in files:
        if not f.endswith('.h'): continue
        for m in re.finditer(r'#define (g\w+) CAST_TO_ARRAY\((\w+), (\[[^\]]*\](?:\[[^\]]*\])*), EWRAM_BASE \+ (0x[0-9a-fA-F]+)\)', open(os.path.join(root, f), encoding='utf-8', errors='replace').read()):
            ewh[m.group(1)] = (int(m.group(4), 16), m.group(2) + ' ' + m.group(3))
USED = {  # symbol -> what we did with it on the Europe ROM. C = read by the Link / 3D / borders; T = checked by a test against what the game showed.
 'gGameCompletion': 'C', 'gAbilityCount': 'CT 17 on the save with 17 abilities', 'gSecurityHatchLevel': 'CT FF at new game, 4 with all locks open', 'gCurrentArea': 'CT 0..6, poked to warp', 'gCurrentRoom': 'CT poked to warp',
 'gLastDoorUsed': 'CT a room loads as doors[this].srcRoom', 'gMinimapX': 'CT', 'gMinimapY': 'CT', 'gLanguage': 'T 2 on the test save', 'gBackgroundsData': 'CT {ptr, w, h} BG0, BG1, BG2, clip', 'gCurrentRoomEntry': 'CT tileset, props, map x/y',
 'gBackgroundPositions': 'T = scroll registers', 'gCamera': 'T', 'gInGameTimer': 'CT hours, minutes, seconds, frames: matches the pause screen', 'gSpriteData': 'T 24 x 0x38 bytes', 'gEnergyDigits': 'T 9 9 0 2 = 2099', 'gMaxEnergyDigits': 'T', 'gMissileDigits': 'T 0 5 2 0 = 250', 'gPowerBombDigits': 'T 4 7 = 74',
 'gEscapeStatus': 'CT 1 while an escape\'s clock runs', 'gEscapeTimerDigits': 'CT smallest first: hundredths, tenths, seconds, tens, minutes, tens; the game\'s own clock in all three escapes', 'gPauseScreenFlag': 'CT 2 on the map screen', 'gEventCounter': 'CT 0 at new game, 99 on the end-game saves', 'gMainGameMode': 'CT see Game modes', 'gSubGameMode1': 'CT see Game modes',
 'gFrameCounter8Bit': 'T ticks', 'gFrameCounter16Bit': 'T ticks', 'gOamData': 'T = OAM after DMA', 'gButtonInput': 'T 0x10 holding Right', 'gBg1XPosition': 'CT world position in sub-pixels', 'gBg1YPosition': 'CT', 'gSamusData': 'CT', 'gEquipment': 'CT',
 'gPreviousXPosition': 'T', 'gTilemapAndClipPointers': 'CT tile table pointer is in ROM', 'gCurrentMusicTrack': 'T', 'gInterruptCodePointer': 'T', 'gVBlankCallback': 'T'}
print("""# Metroid Fusion (Europe) - RAM / ROM map used by Fusion Dual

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
|---|---|---|---|---|---|""")
src = open(mf + '/include/constants/event.h').read()
enum = re.search(r'enum \w*\s*\{(.*?EVENT_END.*?)\}', src, re.S)
names = [x.strip().rstrip(',').split('=')[0].strip() for x in enum.group(1).splitlines() if x.strip().startswith('EVENT_')]
for i, n in enumerate(names[:-1]):
    r = rom[0x5760BC + i * 12:0x5760BC + i * 12 + 12]
    print(f"| {i} | {n[6:]} | {r[0] if r[0] != 255 else ''} | {r[1] if r[1] != 255 else ''} | {r[6] or ''} | {r[7] or ''} |")
print("""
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

**Type** and **Size** come from the decomp's headers (hex bytes). **Seen** is every value the symbol held across {RT['dumps']} dumps (all 382 rooms, mid-game and from a new game) and the scripted play in `tests/ramtest.py`, for symbols of 1, 2 or 4 bytes; a value the tests never saw change may still change elsewhere. **Checked**, with the number of cases that passed: see the top of this file.

| Address | Symbol | Type | Size | Seen | Checked |
|---|---|---|---|---|---|""".replace("{RT['dumps']}", str(RT['dumps'])))
iws = sorted(IW)
for i, (a, n) in enumerate(iws):
    gap = iws[i + 1][0] - a if i + 1 < len(iws) else 0x8000 - a
    ty = LAY.symbol_type(n)
    size = ty[3] if ty and ty[3] is not None else gap
    print(f"| `{0x03000000 + a:08X}` | {n} | {ty[0] if ty else ''} | {size:X} | {seen(n)} | {mark(n, USED.get(n, ''))} |")
print("""
## Gaps between symbols

RAM no symbol claims: the space between the end of one symbol and the start of the next, where the decomp hasn't named anything. **Used** says what these bytes did across the same dumps. Worth a look if you're hunting for something the decomp missed.

| Address | Bytes | After | Used |
|---|---|---|---|""")
for addr, h in sorted(RT['holes'].items()):
    a = int(addr, 16) & 0xFFFF
    after = [n for x, n in iws if x < a][-1]
    print(f"| `{addr}` | {h['size']:X} | {after} | {'changes in play' if h['varies'] else 'holds a value, never changed' if h['used'] else 'always 0'} |")
big = []
for i, (a, n) in enumerate(iws):
    gap = iws[i + 1][0] - a if i + 1 < len(iws) else 0x8000 - a
    ty = LAY.symbol_type(n)
    if ty and ty[3] is not None and ty[3] > gap: big.append(f'`{n}` ({ty[3]:X} in the headers, {gap:X} to the next symbol)')
print('\nIn the decomp, these are bigger than the space before the next symbol, so they overlap it or its header is off: ' + ', '.join(big) + '.')
print("""
## Struct layouts

From the decomp's headers, with offsets worked out by the ARM ABI the game was built for (`tools/mf_layout.py`). 257 of the 282 IWRAM symbols' sizes fit the linker's layout exactly or to within padding, which is what says these offsets are right. Fields the Checked column names were tested on this ROM; the others come from the decomp.""")
done = set()
for a, n in iws:
    ty = LAY.symbol_type(n)
    if not ty: continue
    st = LAY.typedefs.get(ty[1], ty[1])
    if st in done or st not in LAY.structs: continue
    done.add(st)
    f = LAY.fields(st)
    if not f or not f[0]: continue
    users = [m for _, m in iws if LAY.symbol_type(m) and LAY.typedefs.get(LAY.symbol_type(m)[1], LAY.symbol_type(m)[1]) == st]
    print(f"\n`struct {st}`, size {f'{f[1]:X}' if f[1] is not None else 'unknown'}: " + ', '.join(f'`{m}` `{0x03000000 + dict((x, y) for y, x in iws)[m]:08X}`' for m in users))
    print('\n| Offset | Type | Field |\n|---|---|---|')
    for o, t2, fname, s in f[0]:
        if t2.startswith('__anon'): t2 = '(nested)'
        print(f'| +{o:02X} | {t2} | {fname} |')
print("""
## All EWRAM symbols

| Address | Symbol | Type | Checked |
|---|---|---|---|""")
rows = {n: (a, '') for a, n in EWL}
for n, (a, ty) in ewh.items(): rows[n] = (a, ty)
EWU = {'gDecompClipdataMap': 'C', 'gDecompBg0Map': 'CT', 'gDecompBg1Map': 'CT block values match the tile map on screen', 'gDecompBg2Map': 'CT', 'gMinimapData_Visited': 'T', 'gVisitedMinimapTiles': 'CT', 'gCollectedTanks': 'CT'}
for n, (a, ty) in sorted(rows.items(), key=lambda kv: kv[1][0]):
    print(f"| `{0x02000000 + a:08X}` | {n} | {ty} | {mark(n, EWU.get(n, ''))} |")
