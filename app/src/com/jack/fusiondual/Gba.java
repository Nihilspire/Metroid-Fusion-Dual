package com.jack.fusiondual;

/** GBA constants: libretro joypad bits, Metroid Fusion (Europe, AMTP, and since 0.31 USA, AMTE) RAM/ROM addresses. See RAM-MAP.md. */
final class Gba {
    private Gba() {}
    /** GBA BGR555 -> ARGB */
    static int color(int c) {
        int r = c & 31, g = (c >> 5) & 31, b = (c >> 10) & 31;
        return 0xFF000000 | ((r << 3 | r >> 2) << 16) | ((g << 3 | g >> 2) << 8) | (b << 3 | b >> 2);
    }

    // RETRO_DEVICE_ID_JOYPAD_* bits
    static final int B = 1, Y = 1 << 1, SELECT = 1 << 2, START = 1 << 3, UP = 1 << 4, DOWN = 1 << 5,
            LEFT = 1 << 6, RIGHT = 1 << 7, A = 1 << 8, X = 1 << 9, L = 1 << 10, R = 1 << 11;
    /** Bindable functions, by Keymap's index (stored, so new ones go at the end): 8..16 are the app's (turbo, menu, fast,
     *  quick save/load, 3D), 17/18 the shoulders, 19 the 3D camera, 20 the Link panel, 21 REWIND (0.12, held). */
    static final String[] BUTTON_NAMES = { "UP", "DOWN", "LEFT", "RIGHT", "B", "A", "SELECT", "START", "TURBO B", "TURBO A",
            "PAUSE MENU", "FAST FORWARD", "QUICK SAVE", "QUICK LOAD", "3D VIEW", "3D ZOOM +", "3D ZOOM -", "L", "R", "3D CAMERA",
            "LINK PANEL", "REWIND" };
    static final int[] BUTTON_BITS = { UP, DOWN, LEFT, RIGHT, B, A, SELECT, START, 0, 0, 0, 0, 0, 0, 0, 0, 0, L, R, 0, 0, 0 };
    static int bit(int btn) { return btn >= 0 && btn < BUTTON_BITS.length ? BUTTON_BITS[btn] : 0; }
    /** The turbo buttons' bits in specialBits (held). */
    static int special(int btn) { return btn == 8 || btn == 9 ? 1 << (btn - 8) : 0; }

    // ---- IWRAM (the decomp's USA symbols, every one used here checked on this ROM)
    static final int GAME_COMPLETION = 0x03000014, ABILITY_COUNT = 0x0300001B, SECURITY = 0x0300001C;
    static final int AREA = 0x0300002C, ROOM = 0x0300002D, LAST_DOOR = 0x0300002E, MAP_X = 0x03000031, MAP_Y = 0x03000032;
    static final int TANKS = 0x0300003B;          // u8[8] collected tanks per area
    static final int BG_DATA = 0x03000084;        // gBackgroundsData: {u32 ptr, u16 w, u16 h} BG0, BG1, BG2, clipdata
    static final int ROOM_ENTRY = 0x030000A4;     // gCurrentRoomEntry
    static final int CAMERA = 0x03000124;
    static final int IGT = 0x03000138;            // gInGameTimer: hours, minutes, seconds, frames
    static final int SPRITES = 0x03000140;        // gSpriteData[24], 0x38 bytes each
    /** gProjectileData (16 x 0x20), gSamusOnTopOfBackgrounds, BG1's control in gIoRegisters. */
    static final int SHOTS = 0x03000960, SAMUS_ON_TOP = 0x0300001A, BG1_CNT = 0x0300007A;
    static final int PAUSE_FLAG = 0x03000B84, EVENT = 0x03000B87;
    static final int ESCAPE_STATUS = 0x030008D7, ESCAPE_DIGITS = 0x030008D9;
    static final int MAIN_MODE = 0x03000BDE, SUB_MODE1 = 0x03000BE0;
    static final int BG1_X = 0x03001228, BG1_Y = 0x0300122A;
    static final int SAMUS = 0x03001244;          // gSamusData: +0x01 pose, +0x16 x, +0x18 y (her feet; sub-pixels: 4 per pixel)
    static final int EQUIP = 0x03001310;          // gEquipment: energy, max, missiles, max (u16), PB, max, beams, weapons, suit, security, maps. See RAM-MAP.md: missiles and PBs read 10 before they're owned
    static final int TILEMAP_PTRS = 0x03004DDC;   // gTilemapAndClipPointers: u32 tilemap, collisions, behaviors (all ROM)
    // ---- EWRAM
    static final int CLIP_MAP = 0x02026000, BG0_MAP = 0x02029000, BG1_MAP = 0x0202C000, BG2_MAP = 0x0202F000, BG3_MAP = 0x02032000;
    static final int MINIMAP_VISITED = 0x02034000, MINIMAP = 0x02034800, VISITED_TILES = 0x02037C00;
    // ---- game modes
    static final int MODE_IN_GAME = 1, SUB_PLAYING = 2, SUB_DOOR = 3, SUB_SAX_ELEVATOR = 4;
    // Everything the 3D view needs lies in these windows.
    static final int SNAP_EW = CLIP_MAP, SNAP_EW_LEN = 0xC000, SNAP_IW_LEN = 0x1484;

    // ---- ROM (file offsets)
    static final long FUSION_CRC = 0x974E46ABL;   // whole 8 MB file, game code AMTP
    static final long USA_CRC = 0x6C75479CL;      // the USA ROM (0.31), game code AMTE. Its RAM is the same; its ROM holds the same data as below, ROM_USA further on
    static final int ROM_USA = -0x65C;            // (fusgfx.js has the same shift, and another for its pointer tables)
    static boolean known(long crc) { return crc == FUSION_CRC || crc == USA_CRC; }
    /** What to add to the ROM addresses below for this ROM: 0, or ROM_USA for the USA one. */
    static int romShift(byte[] rom) { return rom != null && rom.length > 0xB0 && rom[0xAF] == 'E' ? ROM_USA : 0; }
    static final int ROM_COMMON_TILEMAP = 0x3BED9C;  // the block -> tiles table for block values with bit 15 set: hatches, tanks, breakable blocks
    static final int ROM_CLIP_TYPES = 0x3F0E90, CLIP_TYPES_N = 176;   // sClipdataCollisionTypes: u8 per clip value (0 air, 1 solid, 2-7 floor slopes, 11 door)
    static final int ROM_PAUSE_BG_GFX = 0x56A8B0; // LZ77, the pause screen's background tiles (holds the small capitals)
    static final int[] ROM_DOORS = { 0x3C068C, 0x3C1034, 0x3C15A4, 0x3C1C88, 0x3C26A8, 0x3C20CC, 0x3C2C3C };   // 12-byte rows per area

    static final double FPS = 59.7275;

    static int u16(int a) { return Native.peek(a) | Native.peek(a + 1) << 8; }
    static int s16(int a) { return (short) u16(a); }
    static int u32(int a) { return u16(a) | u16(a + 2) << 16; }

    /** True while the game is in a room (not paused, not a menu or a cutscene). */
    static boolean inGame() { return u16(MAIN_MODE) == MODE_IN_GAME; }
}
