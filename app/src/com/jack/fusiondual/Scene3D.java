package com.jack.fusiondual;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.HashSet;

/**
 * Turns one emulated frame of Metroid Fusion into a 3D room, the same look as the Zero Mission renders. No Android code here, so
 * tests/scene3d runs it on the desktop.
 *
 * The game keeps the whole room decoded in EWRAM (one u16 block per 16x16 cell, per layer), the ROM holds the block -> 4 tiles table and
 * VRAM holds the room's tiles, so any part of any layer can be drawn at any time, not just what's on screen.
 *  - BG1 (the walls and floors) is a solid: front face at Z_FRONT, rounded off toward its outline, side faces back to Z_BACK at every
 *    edge between an opaque and a clear pixel, textured with the art folded back.
 *  - BG2 (the wall behind Samus) is a shallower solid further back.
 *  - BG0, when the room has one, is a see-through sheet with the GBA's own blend: on the front plane (cut by the BG1 mask if BG1 is in
 *    front of it), so it tints Samus as in the 2D picture, or behind BG2 when its priority says so. Some rooms keep it as blocks like the
 *    other layers; water, snow, fog and the dark rooms' spotlight keep it only as a VRAM tile map with its own scroll (updateSheet).
 *  - Past the room's edges the walls run on (buildExt): the filler around the room stays solid, door tubes and floors go on as corridors,
 *    the panels and bricks at the edge go on as a mirrored pattern, so no camera sees the room end as a slab in mid-air. Solid chunks are
 *    one quad, so all that wall costs next to nothing.
 *  - BG3 is a far plane with the game's own scroll.
 *  - Sprites are thick cut-outs on the front plane; ones behind BG1 are cut by BG1's own texture (read at the sprite's room position), so
 *    they hide exactly where the 2D picture hides them from any camera. Each is a hair nearer than the one the game draws before it, so overlaps
 *    come out as in 2D. The HUD (hudTile, not all of OAM priority 0) stays flat on top.
 *
 * Geometry is kept per 64x64 chunk and built once when a chunk comes into view, so walking costs almost nothing. Terrain textures hold
 * palette indices (shaded through a palette texture), so palette animation and fades cost nothing either; only tile animation
 * repaints blocks.
 *
 * Coordinates: x right, y up (room pixel row r is at y = -r), z toward the viewer. Vertices: x y z u v shade kind.
 */
final class Scene3D {
    // ---- snapshot layout (MainActivity.capture3d)
    static final int IO = 0, PAL = 0x60, VRAM = PAL + 0x400, OAM = VRAM + 0x18000, IW = OAM + 0x400, TMAP = IW + Gba.SNAP_IW_LEN,
            EW = TMAP + 4, IW0 = EW + Gba.SNAP_EW_LEN, SNAP = IW0 + Gba.SNAP_IW_LEN;      // IW0: the same RAM as it was when the game made the shown OAM
    static final int STRIDE = 7, TEX = 1024, CH = 64, ATLAS = 512, FAR_TEX = 512;

    // ---- the Zero Mission render's numbers (side.py)
    static final float DEPTH = 30, Z_FRONT = DEPTH / 2, Z_BACK = -DEPTH / 2, MID_GAP = 4, MID_DEPTH = 14, FAR_Z = -150, THICK = 4;
    /** Between one sprite and the next in the game's order: many steps of a 24-bit depth buffer, and all of OAM is still under a unit,
     *  short of BG0's front plane (Z_FRONT + 1.5). */
    static final float SPRITE_STEP = 1 / 128f;
    private static final int R_MAIN = 5, RZ_MAIN = 5, FOLD_MAIN = 6, R_MID = 3, RZ_MID = 3, FOLD_MID = 4;

    byte[] rom;
    int romShift;                // Gba.romShift(rom), set with it: the USA ROM's data sits a little further on (0.31)
    int frame;
    /** User depth scale (3D menu): all z values are multiplied by this in the MVP. */
    volatile float depthScale = 1;

    /** One 64x64 piece of a layer's geometry. slot is the renderer's VBO. */
    static final class Chunk {
        int cx, cy, n; long key; float[] v = new float[0]; int slot = -1; boolean upload;
    }
    /** One of the room's layers: its torus texture of palette indices and its chunks. */
    static final class Layer {
        final int bg; final byte[] tex; final HashMap<Integer, Chunk> chunks = new HashMap<Integer, Chunk>();
        final ArrayList<Chunk> active = new ArrayList<Chunk>(), freed = new ArrayList<Chunk>();
        int y0 = TEX, y1 = -1; boolean on, full;      // rows to upload
        /** Which chunk's art each 64x64 place in the torus holds. The world can now be wider than the texture, so places get reused. */
        final int[] owner = new int[16 * 16];
        /** How each row and column runs on past the room's edges (buildExt): first cell | band length << 8. */
        int[] extL, extR, extT, extB;
        Layer(int bg) { this.bg = bg; tex = new byte[TEX * TEX]; Arrays.fill(owner, -1); }
        void mark(int y, int h) { if (y < y0) y0 = y; if (y + h > y1) y1 = y + h; }
    }
    /** main is the room's BG1, or on the way between two rooms the tube (passage). Both use the renderer's one texture for BG1. */
    private final Layer roomMain = new Layer(1), tube = new Layer(1);
    Layer main = roomMain;
    final Layer mid = new Layer(2), fore = new Layer(0);
    /** Every layer there is, for a renderer whose GL context is new. */
    Layer[] layers() { return new Layer[] { roomMain, tube, mid, fore }; }

    // ---- output, per frame
    float[] dyn = new float[1 << 17]; int nDyn, nSprites;          // sprites; floats / STRIDE = vertices
    final float[] farQuad = new float[6 * STRIDE]; boolean farOn;
    final byte[] farTex = new byte[FAR_TEX * FAR_TEX];
    /** BG0 kept as a VRAM tile map (water, snow, fog, dark rooms). sheet holds nSheet vertices on the sheet's plane, then nTop more: the water's top. */
    final byte[] sheetTex = new byte[FAR_TEX * FAR_TEX];
    final float[] sheet = new float[16 * 6 * STRIDE];
    boolean sheetOn, sheetChanged = true;
    int nSheet, nTop;
    /** Rooms whose backdrop is a gradient the game writes line by line: one colour per screen row (buildSky). Otherwise the backdrop is skyRgb. */
    final byte[] skyTex = new byte[256 * 4];
    boolean skyGrad, skyChanged = true;
    /** LIGHT ON SAMUS (3D options): where her light is, in room pixels; how the far plane's distances compare; the backdrop's share of the light. */
    float lightX, lightY, farScale = 1;
    volatile float skyDim = 1;
    /** BG2 as a see-through layer: src, dst factors (GBA EVA/16, EVB/16). */
    float midSrc = 1, midDst;
    final byte[] pal = new byte[256 * 4];                          // BG palette, alpha 0 at index % 16 == 0
    final byte[] atlas = new byte[ATLAS * ATLAS * 4];
    final byte[] hud = new byte[256 * 256 * 4];
    boolean palChanged = true, farChanged = true, atlasChanged = true, hudChanged = true;
    int atlasH;
    boolean mapped;                                                // false: this frame isn't a room, show the flat picture
    int skyRgb;
    int camX, camY, roomW, roomH, area, room;
    /** BG0's place: 0 none, 1 the front plane, 3 behind BG2. Its blend: src, dst factors (GBA EVA/16, EVB/16). */
    int foreSlot; float foreSrc = 1, foreDst;
    /** BG0 lies on BG2's face (0.32, a navigation room's dimmed light): the renderer draws it with the walls' depth, before the sprites on that wall. */
    boolean foreWall;
    /** Sprites the game paints onto BG2's wall (0.16, wallSprite): the first nWall vertices, fronts only, on BG2's face. The renderer draws them by depth
     *  with the terrain, so BG1 hides them where it's in front from any camera. */
    int nWall;
    /** Sprites: from nWall to nDeep behind BG2 (the renderer paints BG2 and BG1 over them), to nBehind behind BG0, the rest (to nSprites) in front of it.
     *  Each group is its sprites' sides, then from fDeep, fBehind or fFront their fronts, in the game's order (0.14): the renderer draws the fronts over
     *  each other in that order, not by depth. On the Pocket Duo, depth alone let a sprite behind show through Samus in dots (the navigation console,
     *  the data room's panels, her ship). */
    int nDeep, nBehind, fDeep, fBehind, fFront;
    /** One group's fronts while its sides go into dyn; flushFaces puts them after the sides. */
    private float[] faceBuf = new float[128 * 6 * STRIDE]; private int nFace;
    float fadeR, fadeG, fadeB, fadeA;                              // BLDY brightness effect over everything
    /** What the fade leaves alone (fadeToTube): left, bottom, right, top in the room, y up. Left past right: nothing. */
    final float[] keep = { 1, 0, 0, 0 };
    float farBlendSrc = 1, farBlendDst;

    // ---- private state
    /** For Fx3D: the room's liquid (0 none, 1 water, 2 and 3 lava, 4 acid) and its surface, a room y. */
    int liquid; float liquidY;
    /** For Fx3D: room pixels of art to paint past the view, so what's just out of it can cast its light and shadow in. 0: only what's seen, as ever. */
    volatile int pad;

    private byte[] s;
    private long roomKey;
    private int reachL = 320, reachR = 320, reachT = 256, reachB = 256;
    private int pt;                                                // ROM file offset of the block -> tiles table
    private final byte[] tilesPrev = new byte[0x8000];
    private final boolean[] tileChanged = new boolean[1024];
    private final byte[] palPrev = new byte[0x400];
    private final byte[] atlasPrev = new byte[ATLAS * ATLAS * 4], hudPrev = new byte[256 * 256 * 4];
    private long farKey;
    private int ax, ay, rowH, allocX, allocY;
    private final int[] rgba = new int[512];
    private final int[] img = new int[64 * 64];

    // ---- snapshot access
    private int u8(int o) { return s[o] & 255; }
    private int u16(int o) { return (s[o] & 255) | (s[o + 1] & 255) << 8; }
    private int iw8(int a) { return u8(IW + (a & 0x7FFF)); }
    private int iw16(int a) { return u16(IW + (a & 0x7FFF)); }
    private int was8(int a) { return u8(IW0 + (a & 0x7FFF)); }
    private int was16(int a) { return u16(IW0 + (a & 0x7FFF)); }
    private int io16(int o) { return u16(IO + o); }
    private int ewb(int a) { return EW + a - Gba.SNAP_EW; }
    private static int abgr(int c, int alpha) {
        int r = c & 31, g = (c >> 5) & 31, b = (c >> 10) & 31;
        return alpha << 24 | (b << 3 | b >> 2) << 16 | (g << 3 | g >> 2) << 8 | (r << 3 | r >> 2);
    }
    private static void put(byte[] d, int k, int v) { d[k] = (byte) v; d[k + 1] = (byte) (v >> 8); d[k + 2] = (byte) (v >> 16); d[k + 3] = (byte) (v >>> 24); }

    /** The most the view may span, in room pixels: a window this wide, plus a chunk and a block's margin each way, still fits in the torus. */
    private static final int MAX_SPAN = 880, REACH_SLACK = 16;
    /** How far the view reaches from the screen's middle, each way. */
    void setReach(int l, int r, int t, int b) {
        if (l + r > MAX_SPAN) { float k = MAX_SPAN / (float) (l + r); l = (int) (l * k); r = (int) (r * k); }
        if (t + b > MAX_SPAN) { float k = MAX_SPAN / (float) (t + b); t = (int) (t * k); b = (int) (b * k); }
        reachL = l; reachR = r; reachT = t; reachB = b;
    }
    int[] reach() { return new int[] { reachL, reachR, reachT, reachB }; }
    /** The same camera as Renderer3D.mvp: where its four corner rays meet the front of BG1 and the back of BG2 is what build has to fill. */
    void setCamera(int w, int h, float pitch, float yaw, float zoom, float depth) {
        double tanY = Math.tan(Math.toRadians(16)), asp = w / (double) h, tanX = tanY * asp;
        double dist = Math.max(80, 120 / asp) / zoom / tanY + 16, p = Math.toRadians(pitch), y = Math.toRadians(yaw);
        double ex = dist * Math.sin(y) * Math.cos(p), ey = dist * Math.sin(p), ez = dist * Math.cos(y) * Math.cos(p);   // from the screen's middle
        double fl = Math.sqrt(ex * ex + ey * ey + ez * ez), fx = -ex / fl, fy = -ey / fl, fz = -ez / fl;
        double rl = Math.sqrt(fz * fz + fx * fx), rx = -fz / rl, rz = fx / rl;                                          // right = forward x up
        double ux = -rz * fy, uy = rz * fx - rx * fz, uz = rx * fy;                                                     // up = right x forward
        double x0 = 0, x1 = 0, y0 = 0, y1 = 0;
        float[] planes = { Z_FRONT * depth, (Z_BACK - MID_GAP - MID_DEPTH) * depth };
        for (int sx = -1; sx <= 1; sx += 2) for (int sy = -1; sy <= 1; sy += 2) for (float z : planes) {
            double dx = fx + rx * sx * tanX + ux * sy * tanY, dy = fy + uy * sy * tanY, dz = fz + rz * sx * tanX + uz * sy * tanY;
            if (dz >= -1e-4) continue;
            double t = (z - ez) / dz, px = ex + t * dx, py = ey + t * dy;
            x0 = Math.min(x0, px); x1 = Math.max(x1, px); y0 = Math.min(y0, py); y1 = Math.max(y1, py);
        }
        setReach((int) -x0 + REACH_SLACK, (int) x1 + REACH_SLACK, (int) y1 + REACH_SLACK, (int) -y0 + REACH_SLACK);
        // where the camera's middle line meets BG3, past the room: updateFar centres BG3 there
        farOx = (float) (FAR_Z * depth * ex / ez); farOy = (float) (FAR_Z * depth * ey / ez);
    }
    /** BG3 is drawn centred where the camera's middle line meets it, not behind the screen's middle, so it lines up with the 2D picture from every camera,
     *  as it always has straight on (where these are 0). Behind the middle, a camera tilted 16 degrees looked about 28 rows lower into BG3 than 2D does, into
     *  rows the game keeps under the floor: Main Deck 46's navy band between its wall and floor. Renderers move BG3's light with it. */
    float farOx, farOy;

    /** Builds this frame. Returns false (and sets mapped false) when the screen isn't a room. */
    boolean build(byte[] snap) {
        s = snap;
        frame++;
        boolean from = mapped;
        mapped = passage = false;
        built = 0;
        main = roomMain;
        keep[0] = 1; keep[2] = 0;
        liquid = 0;
        int mode = iw16(Gba.MAIN_MODE), sub = iw16(Gba.SUB_MODE1);
        elevator = mode == Gba.MODE_IN_GAME && sub == Gba.SUB_SAX_ELEVATOR;
        portrait = mode == 5 && iw8(0x0300147C) == 1 && iw8(0x0300147E) == 3 &&
                io16(8) == 0x1800 && io16(10) == 0x1A01 && (io16(0) & 0x200) != 0;
        if (portrait) return buildReveal();
        if (mode != Gba.MODE_IN_GAME) return false;
        int disp = io16(0);
        if (from && (sub <= 1 || sub == Gba.SUB_DOOR) && (disp & 0xF87) == 0x800) return buildPassage(sub);
        if (sub == 0 || (disp & 7) != 0 || (disp & 0x200) == 0) return false;
        if (!readRoom(disp, false)) return false;
        updateFar(disp);
        buildSheet();
        readLiquid();
        // During the blast BG3 becomes a foreground smoke layer.
        if (elevator && farOn && (io16(14) & 3) == 0) {
            farOn = false;
            sheetOn = true; sheetChanged = true; sheetKey = -1;
            System.arraycopy(farTex, 0, sheetTex, 0, farTex.length);
            foreSlot = 1; foreWall = false; forePrio = 0; foreZ = Z_FRONT + 1; foreKind = 2; foreKey = -1;
            int alpha = io16(0x52);
            boolean blend = (io16(0x50) & 0xC8) == 0x48;
            foreSrc = blend ? Math.min(16, alpha & 31) / 16f : 1;
            foreDst = blend ? Math.min(16, (alpha >> 8) & 31) / 16f : 0;
            nSh = nTop = 0;
            sheetRect(camX - 8, camY, camX + 248, camY + 160, (io16(28) & 511) - 8, io16(30) & 511, 1, 1);
            nSheet = nSh / STRIDE;
        }
        readFade();
        fadeToTube();
        buildSky();
        updateLight();
        buildSprites();
        buildHud();
        tileRepaint = false;
        show();
        mapped = true;
        return true;
    }

    /** The room's size, camera, palette, tiles and layers of blocks. ahead: for the room a door leads to, while the tube is on screen: what there's time
     *  for (updateLayer). False if there's no such room to show. */
    private boolean readRoom(int disp, boolean ahead) {
        int d1 = iw16(Gba.BG_DATA + 12), d2 = iw16(Gba.BG_DATA + 14);
        if (d1 < 15 || d2 < 10 || d1 * d2 > 0x1800) return false;
        roomW = d1; roomH = d2;
        area = iw8(Gba.AREA); room = iw8(Gba.ROOM);
        int tm = u16(TMAP) | u16(TMAP + 2) << 16;
        pt = tm - 0x08000000;
        if (rom == null || pt < 0 || pt + 0x4000 > rom.length) return false;
        // The picture's camera: the scroll registers (RAM already holds the next frame), unwrapped against the RAM position.
        camX = unwrap(io16(0x14) & 511, iw16(Gba.BG1_X) >> 2);
        camY = unwrap(io16(0x16) & 511, iw16(Gba.BG1_Y) >> 2);

        long key = area * 131L + room * 7L + roomW * 977L + roomH * 3L + iw8(Gba.ROOM_ENTRY);
        if (key != roomKey) { roomKey = key; begun = false; resetRoom(); }
        readPalette();
        readTiles();
        if (!selfCheck()) return false;
        if (ahead && !begun) { Arrays.fill(reshaped, false); anyReshaped = false; }

        main.on = true;
        // BG2 the same way: Main Deck room 5 has none and keeps the last room's blocks in the map (tests/doors.py: drawn from room 6, 1032 vertices of them).
        mid.on = (disp & 0x400) != 0 && (iw8(Gba.ROOM_ENTRY + 3) & PROP_RLE) != 0 && (pipeRoom() || mapShown(mid)); // The pipe continues outside the streamed tile map.
        // Blocks only if this room's BG0 is blocks. The pointer alone won't do: the game leaves it set when you walk from such a room into one whose
        // BG0 is a VRAM map, which drew the last room's blocks with this room's tiles (a wall of letters from the font, over the dim rooms).
        fore.on = (disp & 0x100) != 0 && (iw8(Gba.ROOM_ENTRY + 1) & PROP_RLE) != 0 && (iw16(Gba.BG_DATA) != 0 || iw16(Gba.BG_DATA + 2) != 0);
        if (!ahead) { updateSheet(disp); readFore(); }
        readMidBlend();
        // Not in Sector 4's rooms 24 and 41 (0.29): the only cells it finds there are three of coral, which isn't a floor.
        boolean pr = mid.on && midSrc >= 1 && midDst == 0 && ((io16(0xA) >> 2) & 3) == ((io16(0xC) >> 2) & 3) && !(area == 4 && (room == 24 || room == 41));
        if (pr != promote) {
            promote = pr;
            main.extL = null;
            // Neighbouring promoted blocks affect the sides of unchanged chunks too.
            for (Chunk c : main.chunks.values()) c.key = -1;
        }   // BG1's run-on past the edges goes by its blocks
        if (begun && !ahead && anyReshaped) reshape();
        begun = ahead;
        updateLayer(main); if (mid.on) updateLayer(mid); else clearActive(mid);
        if (fore.on) updateLayer(fore); else clearActive(fore);
        return true;
    }

    // ---- The way between two rooms (0.33). The game turns the room's layers off, loads the next room, and slides the doors' tube across on BG3, copied
    // there from BG1's tiles, everything else black: 50 frames and more in which there was no room to build from, so the flat picture showed. The tube
    // is a solid like BG1's here, where the game has it, so it goes on from the one in the room that's left to the one in the next room. A door without
    // a tube is a moment of black. Every door of the game was looked at: nothing else is on screen in between but the HUD.
    boolean passage;
    private long tubeKey;
    private int tubeX, tubeY, tubeW, tubeH, tubeRgb;               // the tube on BG3's map (W 0: none), and the colour of the rest of it
    /** Time a frame may spend on the room ahead, in nanoseconds. Built in one go when the tube stops, a big room held the picture up. */
    volatile long aheadNs = 5000000;
    private boolean begun, hurry;
    /** Chunks built this frame (for tests). */
    int built;
    private long aheadEnd;
    /** The layer whose art the renderer's BG1 texture was last given. */
    private Layer sent = roomMain;
    private void show() { if (main != sent) { sent = main; main.full = true; } }

    private boolean buildPassage(int sub) {
        int cnt = io16(0xE), mw = (cnt >> 14 & 1) != 0 ? 64 : 32, mh = cnt >> 15 != 0 ? 64 : 32;
        if ((cnt >> 2 & 3) != (io16(0xA) >> 2 & 3) || !readTube(cnt >> 8 & 31, cnt >> 2 & 3, mw, mh)) return false;
        passage = true;
        if (sub == 1 && aheadNs > 0) {
            hurry = true; aheadEnd = System.nanoTime() + aheadNs;
            readRoom(0xF00, true);
            hurry = false;
        }
        readPalette();
        main = tube;
        // The map repeats: the tube is where it comes nearest the middle of the screen.
        camX = nearest(io16(0x1C) & 511, tubeX + tubeW / 2 - 120, mw * 8);
        camY = nearest(io16(0x1E) & 511, tubeY + tubeH / 2 - 80, mh * 8);
        tube.on = tubeW > 0 && tubeX < camX + 240 && tubeX + tubeW > camX && tubeY < camY + 160 && tubeY + tubeH > camY;
        // Past the screen's edge the tube goes on, as it does in both rooms; that end comes in eight times as fast as the tube itself, so it's there when
        // the game shows it. On a wide screen, or from LOW, the tube had an end hanging in the dark where the rooms have none.
        int left = tubeX - camX, right = left + tubeW, l8 = camX + left * 8, r8 = camX + 240 + (right - 240) * 8;
        boolean onL = left <= -4, onR = right >= 244;
        tube.active.clear();
        for (Chunk k : tubeOwn) if (!(onL && k.cx == tubeX / CH || onR && k.cx == (tubeX + tubeW - 1) / CH)) tube.active.add(k);
        if (onL) for (Chunk k : tubeLeft) if (k.cx == tubeX / CH || k.cx * CH + CH > l8) tube.active.add(k);
        if (onR) for (Chunk k : tubeRight) if (k.cx == (tubeX + tubeW - 1) / CH || k.cx * CH < r8) tube.active.add(k);
        mid.on = fore.on = farOn = sheetOn = skyGrad = foreWall = false;
        foreSlot = nSheet = nTop = 0;
        midSrc = 1; midDst = 0;
        readFade();
        if ((io16(0x50) & 8) == 0) fadeA = 0;                      // the game darkens the rest, not BG3
        skyRgb = tubeRgb;
        lightX = tubeX + tubeW / 2f; lightY = -(tubeY + tubeH / 2f); lightSnap = true;      // LIGHT ON SAMUS: she's in there
        nDyn = nSprites = nWall = nDeep = nBehind = fDeep = fBehind = fFront = 0;
        listSprites();
        buildHud();
        tileRepaint = false;
        show();
        mapped = true;
        return true;
    }
    private static int nearest(int v, int to, int every) { return v + Math.round((to - v) / (float) every) * every; }

    /** Finds the tube on BG3's map, and builds it: whatever isn't the tile the map is filled with. False if that's too big for a tube. */
    private boolean readTube(int sb, int cb, int mw, int mh) {
        long key = mapKey(sb, cb, mw, mh) * 31 + 1;
        int fill = mapEntry(sb, mw, mw - 1, mh - 1), px = s[VRAM + cb * 0x4000 + (fill & 0x3FF) * 32] & 15, c = u16(PAL + (px == 0 ? 0 : (fill >> 12 & 15) * 16 + px) * 2);
        tubeRgb = (c & 31) << 19 | ((c >> 5) & 31) << 11 | ((c >> 10) & 31) << 3;
        if (key == tubeKey) return true;
        int x0 = mw, y0 = mh, x1 = -1, y1 = -1;
        for (int y = 0; y < mh; y++) for (int x = 0; x < mw; x++) if (mapEntry(sb, mw, x, y) != fill) { x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); }
        tubeKey = 0;
        if (x1 - x0 > 15 || y1 - y0 > 15) return false;
        tubeKey = key;
        for (Chunk k : tube.chunks.values()) if (k.slot >= 0) tube.freed.add(k);
        tube.chunks.clear(); tube.active.clear(); tube.full = true;
        Arrays.fill(tube.tex, (byte) 0); Arrays.fill(tube.owner, -1);
        tubeX = x0 * 8; tubeY = y0 * 8; tubeW = tubeH = 0;
        if (x1 < 0) return true;
        tubeW = (x1 - x0 + 1) * 8; tubeH = (y1 - y0 + 1) * 8;
        for (int y = y0; y <= y1; y++) for (int x = x0; x <= x1; x++) { int e = mapEntry(sb, mw, x, y); if (e != fill) paintTile(tube.tex, TEX, x * 8, y * 8, e, cb); }
        // Its own chunks; then, further down the texture, with the outer block repeated as the rooms do it (extFold): mirrored, straight, mirrored
        tubeOwn.clear(); tubeLeft.clear(); tubeRight.clear();
        int c0 = tubeX + 15 & ~15, c1 = (tubeX + tubeW & ~15) - 16, xl = tubeX / CH, xr = (tubeX + tubeW - 1) / CH, end = tubeX + tubeW;
        for (int y = tubeY; y < tubeY + tubeH; y++) {
            int o = y * TEX, l = (y + ON_LEFT) * TEX, r = (y + ON_RIGHT) * TEX;
            for (int x = tubeX; x < end; x++) tube.tex[l + x] = tube.tex[r + x] = tube.tex[o + x];
            for (int x = (xl - ON_CHUNKS) * CH - MARGIN; x < tubeX; x++) tube.tex[l + (x & (TEX - 1))] = tube.tex[o + c0 + ((c0 - 1 - x >> 4 & 1) == 0 ? 15 - (x & 15) : x & 15)];
            for (int x = end; x < (xr + ON_CHUNKS + 1) * CH + MARGIN; x++) tube.tex[r + x] = tube.tex[o + c1 + ((x - c1 - 16 >> 4 & 1) == 0 ? 15 - (x & 15) : x & 15)];
        }
        for (int cy = tubeY / CH; cy * CH < tubeY + tubeH; cy++) {
            for (int cx = xl; cx <= xr; cx++) { tubeOwn.add(tubeChunk(cx, cy, 0)); tube.owner[place(cx, cy)] = chunkId(cx, cy); }
            for (int i = 0; i <= ON_CHUNKS; i++) { tubeLeft.add(tubeChunk(xl - i, cy, ON_LEFT)); tubeRight.add(tubeChunk(xr + i, cy, ON_RIGHT)); }
        }
        return true;
    }
    private static final int ON_LEFT = 256, ON_RIGHT = 512, ON_CHUNKS = 5;
    private final ArrayList<Chunk> tubeOwn = new ArrayList<Chunk>(), tubeLeft = new ArrayList<Chunk>(), tubeRight = new ArrayList<Chunk>();
    /** A chunk of the tube, its art so many rows down the texture (0: its own place). The part that runs on is solid in whole blocks, as past a room's edges. */
    private Chunk tubeChunk(int cx, int cy, int down) {
        Chunk k = new Chunk(); k.cx = cx; k.cy = cy;
        for (int j = 0; j < WIN; j++) for (int i = 0; i < WIN; i++) {
            int x = cx * CH - MARGIN + i, y = cy * CH - MARGIN + j;
            boolean more = y >= tubeY && y < tubeY + tubeH && (down == ON_LEFT && x < tubeX || down == ON_RIGHT && x >= tubeX + tubeW);
            a[j * WIN + i] = more || (tube.tex[(y + down & (TEX - 1)) * TEX + (x & (TEX - 1))] & 15) != 0;
        }
        out = buildBuf; on = 0;
        relief(cx * CH, cy * CH + down, Z_FRONT, Z_BACK, R_MAIN, RZ_MAIN, FOLD_MAIN, false);
        buildBuf = out;
        for (int n = 1; n < on; n += STRIDE) out[n] += down;
        k.v = Arrays.copyOf(out, on); k.n = on / STRIDE; k.upload = true;
        tube.chunks.put(chunkId(cx, cy) + down * 4096, k);
        return k;
    }
    /** Leaving by a door with a tube, the game blends from the room to BG3, the tube alone on black. What isn't the tube fades here: the door's rim, and any
     *  other tube in view, which the palette's own fade leaves bright. */
    private void fadeToTube() {
        int cnt = io16(0xE), mw = (cnt >> 14 & 1) != 0 ? 64 : 32, mh = cnt >> 15 != 0 ? 64 : 32;
        if (iw16(Gba.SUB_MODE1) != Gba.SUB_DOOR || (io16(0) & 0x800) == 0 || (io16(0x50) & 0xC8) != 0x48 || (cnt >> 2 & 3) != (io16(0xA) >> 2 & 3)) return;
        if (!readTube(cnt >> 8 & 31, cnt >> 2 & 3, mw, mh) || tubeW == 0) return;
        int x = tubeX - nearest(io16(0x1C) & 511, tubeX + tubeW / 2 - 120, mw * 8), y = tubeY - nearest(io16(0x1E) & 511, tubeY + tubeH / 2 - 80, mh * 8);
        keep[0] = x < 0 ? -1e6f : camX + x; keep[2] = x + tubeW > 240 ? 1e6f : camX + x + tubeW;
        keep[1] = -(camY + y + tubeH); keep[3] = -(camY + y);
        fadeA = Math.min(16, io16(0x52) & 31) / 16f; fadeR = fadeG = fadeB = 0;
    }
    /** Tiles whose outline has changed since the room ahead was begun: animated ones, or any that came late. */
    private final boolean[] reshaped = new boolean[1024];
    private boolean anyReshaped;
    /** What was built ahead with such a tile in it, or next to it, is built again: a room starts out as if it had been built just now. */
    private void reshape() {
        Arrays.fill(artOf, (byte) 0);
        roomMain.extL = mid.extL = fore.extL = null;
        for (Layer l : new Layer[] { roomMain, mid, fore }) for (Chunk c : l.chunks.values()) if (c.key != -1 && (usesReshaped(l, c, 1) || l == mid && usesReshaped(roomMain, c, 2))) c.key = -1;
    }
    private boolean usesReshaped(Layer l, Chunk c, int round) {
        for (int by = -round; by < 4 + round; by++) for (int bx = -round; bx < 4 + round; bx++) {
            int v = blockAt(l, c.cx * 4 + bx, c.cy * 4 + by);
            if (v != 0) for (int q = 0; q < 4; q++) if (reshaped[u16rom(blockOff(v) + q * 2) & 0x3FF]) return true;
        }
        return false;
    }

    boolean elevator, portrait;

    // The cutaway switches to two dedicated text backgrounds. Rebuild them
    // as independent relief meshes, retaining the original palette crossfade.
    private boolean buildReveal() {
        if (roomKey != -2) {
            resetRoom(); roomKey = -2;
            revealLayer(main, 26, false);
            revealLayer(fore, 24, true);
            Arrays.fill(hud, (byte) 0); Arrays.fill(hudPrev, (byte) 0); hudChanged = true;
        }
        readPalette(); readFade();
        camX = camY = 0; roomW = 15; roomH = 10;
        farOn = skyGrad = sheetOn = mid.on = false;
        nWall = nDeep = nBehind = nSprites = fDeep = fFront = fBehind = nSheet = nTop = 0;
        midSrc = 1; midDst = 0;
        main.on = true;
        fore.on = (io16(0) & 0x100) != 0;
        readFore();
        show();
        mapped = true;
        return true;
    }

    private void revealLayer(Layer layer, int screen, boolean suit) {
        paintMap(sheetTex, screen, 0, 32, 32);
        for (int y = 0; y < 160; y++)
            System.arraycopy(sheetTex, y * FAR_TEX, layer.tex, y * TEX, 240);
        Chunk c = new Chunk();
        out = buildBuf; on = 0;
        for (int y = 0; y < 160; y += 4) for (int x = 0; x < 240; x += 4) {
            revealCorner(x, y + 4, suit); revealCorner(x + 4, y + 4, suit); revealCorner(x + 4, y, suit);
            revealCorner(x, y + 4, suit); revealCorner(x + 4, y, suit); revealCorner(x, y, suit);
        }
        buildBuf = out;
        c.v = Arrays.copyOf(out, on); c.n = on / STRIDE; c.upload = true;
        layer.chunks.put(0, c); layer.active.add(c);
    }

    private float dome(float x, float y, float rx, float ry) {
        float d = Math.max(0, 1 - x * x / (rx * rx) - y * y / (ry * ry));
        return d * d;
    }
    private void revealCorner(int x, int y, boolean suit) {
        float z = suit ? 3 + 19 * dome(x - 120, y - 70, 52, 70)
                + 13 * dome(Math.abs(x - 120) - 79, y - 105, 46, 59)
                : -11 + 13 * dome(x - 120, y - 74, 115, 115);
        vtx(x, -y, z, x * IT, y * IT, 1, 2);
    }

    private static int unwrap(int io, int ram) {
        int v = (ram & ~511) | io, d = v - ram;
        if (d > 256) v -= 512; else if (d < -256) v += 512;
        return v;
    }
    private void resetRoom() {
        foreCover = foreCols = -1; foreDark = false;
        for (Layer l : new Layer[] { main, mid, fore }) {
            for (Chunk c : l.chunks.values()) if (c.slot >= 0) l.freed.add(c);
            l.chunks.clear(); l.active.clear(); l.full = true;
            Arrays.fill(l.tex, (byte) 0);
            Arrays.fill(l.owner, -1);
            l.extL = null;
        }
        Arrays.fill(artOf, (byte) 0);
        farKey = 0; sheetKey = 0; palChanged = true; lightSnap = true;
    }
    private void clearActive(Layer l) { l.active.clear(); }

    // ---- palette and tile animation
    private boolean tileRepaint;
    private void readPalette() {
        for (int i = 0; i < 512; i++) rgba[i] = abgr(u16(PAL + i * 2), i % 16 == 0 ? 0 : 255);
        int c = u16(PAL);
        skyRgb = (c & 31) << 19 | ((c >> 5) & 31) << 11 | ((c >> 10) & 31) << 3;
        boolean same = true;
        for (int i = 0; i < 0x400; i++) if (s[PAL + i] != palPrev[i]) { same = false; break; }
        if (same) return;
        System.arraycopy(s, PAL, palPrev, 0, 0x400);
        for (int i = 0; i < 256; i++) put(pal, i * 4, rgba[i]);
        palChanged = true;
    }
    private void readTiles() {
        // BG0-2 share char block 1 (0x4000); what's changed since the last frame gets repainted where it's used
        int base = VRAM + 0x4000;
        boolean any = false;
        for (int t = 0; t < 1024; t++) {
            int o = base + t * 32, p = t * 32; boolean ch = false;
            for (int i = 0; i < 32; i++) if (s[o + i] != tilesPrev[p + i]) { ch = true; break; }
            if (ch && begun) for (int i = 0; i < 32; i++) {
                int x = s[o + i], y = tilesPrev[p + i];
                if ((x & 15) == 0 != ((y & 15) == 0) || (x & 0xF0) == 0 != ((y & 0xF0) == 0)) { reshaped[t] = anyReshaped = true; break; }
            }
            tileChanged[t] = ch;
            if (ch) { System.arraycopy(s, o, tilesPrev, p, 32); any = true; }
        }
        tileRepaint = any;
    }

    /** BG1's tile map must show what the block map says, or this is a cutscene / a room still loading. */
    private boolean selfCheck() {
        checkMap(main, false);
        return checkTried > 0 && checkOk * 10 >= checkTried * 7;
    }
    /** The same for BG2, on its blocks with art. A room can change that layer's tile map behind the block map's back (a cutscene can hide its
     *  art so), and then the 2D picture doesn't have what the block map says. */
    private boolean mapShown(Layer l) {
        checkMap(l, true);
        return checkTried < 4 || checkOk * 10 >= checkTried * 7;
    }
    private int checkTried, checkOk;
    private void checkMap(Layer l, boolean artOnly) {
        int cnt = io16(8 + l.bg * 2), sb = (cnt >> 8) & 31, wide = cnt >> 14 & 1;
        checkTried = checkOk = 0;
        for (int sy = 12; sy < 150; sy += 28) for (int sx = 12; sx < 230; sx += 28) {
            int wx = sx + camX, wy = sy + camY, bx = wx >> 4, by = wy >> 4;
            if (bx < 0 || by < 0 || bx >= roomW || by >= roomH) continue;
            int v = u16(ewb(mapBase(l.bg)) + (by * roomW + bx) * 2);
            if (artOnly && v == 0) continue;
            int tx = (bx * 2) & (wide != 0 ? 63 : 31), ty = (by * 2) & 31, blk = sb + (tx >= 32 ? 1 : 0);
            int e = u16(VRAM + blk * 0x800 + (ty * 32 + (tx & 31)) * 2);
            int want = u16rom(blockOff(v));
            checkTried++;
            if ((e & 0x3FF) == (want & 0x3FF)) checkOk++;
        }
    }
    /** Where a block value's 4 tile entries are: bit 15 set, the table every room shares (hatches, tanks, breakable blocks); else the tileset's. */
    private int blockOff(int v) { return (v & 0x8000) != 0 ? Gba.ROM_COMMON_TILEMAP + romShift + (v & 0x7FFF) * 8 : pt + v * 8; }
    private int u16rom(int o) { return o >= 0 && o + 1 < rom.length ? (rom[o] & 255) | (rom[o + 1] & 255) << 8 : 0; }

    // ---- layers
    private int mapBase(int bg) { return bg == 0 ? Gba.BG0_MAP : bg == 1 ? Gba.BG1_MAP : Gba.BG2_MAP; }
    private int rawBlock(Layer l, int bx, int by) { return u16(ewb(mapBase(l.bg)) + (by * roomW + bx) * 2); }
    private int clipAt(int bx, int by) { return u16(ewb(Gba.CLIP_MAP) + (by * roomW + bx) * 2); }
    /** A layer's block as the 3D view builds it: BG1's is mainBlock's. */
    private boolean pipeRoom() {
        return area == 1 && (room == 4 || room == 9 || room == 13 || room == 15 || room == 32);
    }

    // BG2 stops where the 2D foreground hides a pipe. Carry its three-tile
    // cross section into the rock so a turned camera cannot see the open end.
    private int layerBlock(Layer l, int bx, int by) {
        if (l == main) return mainBlock(bx, by);
        int block = rawBlock(l, bx, by);
        if (l != mid || !pipeRoom()) return block;
        if (room == 4 && bx >= 13 && bx <= 15 && by >= 9 && by <= 12)
            return 0x1B0 + bx - 13;
        int row = -1;
        if (room == 4 && bx >= 10 && bx <= 12) row = by - 18;
        if (room == 13 && bx >= 2 && bx <= 4) row = by - 9;
        if (room == 15 && bx >= 29 && bx <= 31) row = by - 12;
        if (room == 32 && bx >= 31 && bx <= 33) row = by - 16;
        return row >= 0 && row <= 2 ? 0x195 + row * 16 : block;
    }

    // ---- Solid with nothing on BG1 (0.13). The docking bay (Main Deck room 0, and 63) paints its whole hangar on BG2: the floor Samus stands on,
    // the ceiling and the far wall are solid in the clip map but BG1 is empty there, so the 3D view put the floor 19 units behind her and she
    // floated over it. A solid cell with no BG1 art takes BG2's block as BG1's: the solid is where
    // the game says it is. BG2 keeps the block too (paintMainAround), so it has no hole behind. Straight on the picture is the same. Not where
    // BG2 is see-through, or drawn from other tiles than BG1.
    private boolean promote;
    /** Per block value and layer (BG1, BG2): 0 not looked at yet this room, 1 all clear, 2 has art. */
    private final byte[] artOf = new byte[2 << 16];
    private boolean hasArt(int bg, int v) {
        if (v == 0) return false;
        int k = (bg - 1) << 16 | v;
        if (artOf[k] == 0) {
            int src = VRAM + ((io16(8 + bg * 2) >> 2) & 3) * 0x4000;
            boolean any = false;
            for (int q = 0; q < 4 && !any; q++) {
                int t = src + (u16rom(blockOff(v) + q * 2) & 0x3FF) * 32;
                for (int i = 0; i < 32 && !any; i++) any = t + i < VRAM + 0x18000 && s[t + i] != 0;
            }
            artOf[k] = (byte) (any ? 2 : 1);
        }
        return artOf[k] == 2;
    }
    private int mainBlock(int bx, int by) {
        int v = rawBlock(main, bx, by);
        if (!promote || clipAt(bx, by) != CLIP_SOLID || hasArt(1, v)) return v;
        int m = rawBlock(mid, bx, by);
        return hasArt(2, m) ? m : v;
    }

    // ---- Past the room's edges. The game's camera stops 2 blocks short of them, and those 2 are mostly one filler block (black, dark brown ...) that
    // is never seen, so a panel or a brick wall ends in a straight line right where the screen would. Each row and column has its own way on:
    // from its first cell that isn't filler (door tubes and floors reach the edge; a wall's panels stop 2 short), a band of up to 4 cells of that
    // wall, not its hollow or the trim beside it, mirrored over and over with the art flipped, so it meets itself without a seam. Filler runs on as
    // filler. A cell that isn't plain wall (a door's tube, a gap) just goes straight on.
    private static final int EXT_PAD = 3, EXT_BAND = 6, CLIP_SOLID = 0x10;
    private void buildExt(Layer l) {
        HashMap<Integer, int[]> count = new HashMap<Integer, int[]>();
        int filler = 0, best = -1;
        for (int i = 0; i < 2 * (roomW + roomH); i++) {
            int v = i < roomW ? layerBlock(l, i, 0) : i < 2 * roomW ? layerBlock(l, i - roomW, roomH - 1) : i < 2 * roomW + roomH ? layerBlock(l, 0, i - 2 * roomW) : layerBlock(l, roomW - 1, i - 2 * roomW - roomH);
            int[] c = count.get(v);
            if (c == null) { c = new int[1]; count.put(v, c); }
            if (++c[0] > best) { best = c[0]; filler = v; }
        }
        l.extL = new int[roomH]; l.extR = new int[roomH]; l.extT = new int[roomW]; l.extB = new int[roomW];
        for (int y = 0; y < roomH; y++) { l.extL[y] = extLine(l, filler, 0, y, 1, 0, roomW); l.extR[y] = extLine(l, filler, roomW - 1, y, -1, 0, roomW); }
        for (int x = 0; x < roomW; x++) { l.extT[x] = extLine(l, filler, x, 0, 0, 1, roomH); l.extB[x] = extLine(l, filler, x, roomH - 1, 0, -1, roomH); }
    }
    private int extLine(Layer l, int filler, int x, int y, int dx, int dy, int len) {
        int s = -1;
        for (int i = 0; i < EXT_PAD; i++) if (layerBlock(l, x + dx * i, y + dy * i) != filler) { s = i; break; }
        if (s < 0) return 1 << 8;                                 // filler
        int n = 0;
        if (l.bg == 1) {
            if (clipAt(x + dx * s, y + dy * s) != CLIP_SOLID) return s | 1 << 8;
            while (n < EXT_BAND && s + n < len && clipAt(x + dx * (s + n), y + dy * (s + n)) == CLIP_SOLID) n++;
            if (n < EXT_BAND && s + n < len) {                    // it stops at the hollow: leave the trim out. All trim: nothing of the wall to carry on
                if (n <= 2) return 1 << 8;
                n = n >= 4 ? n - 2 : n - 1;
            }
        } else {
            while (n < EXT_BAND && s + n < len && layerBlock(l, x + dx * (s + n), y + dy * (s + n)) != 0) n++;
        }
        n = n >= 4 ? 4 : n >= 2 ? 2 : 1;
        return s | n << 8;
    }
    /** i cells out from a line's first cell: how far in that is. Odd folds are the mirror image (extFlip). */
    private boolean extFlip;
    private int extFold(int e, int i) {
        int s = e & 255, n = e >> 8, t = i % (2 * n);
        extFlip = t < n;
        return s + (t < n ? t : 2 * n - 1 - t);
    }
    private boolean flipX, flipY;
    /** The block for any cell, in the room or past its edges (flipX, flipY say how its art is turned). What's on the GBA's screen is always the real block. */
    private int blockAt(Layer l, int bx, int by) {
        flipX = flipY = false;
        if (bx >= 0 && by >= 0 && bx < roomW && by < roomH && bx * 16 + 16 > camX && bx * 16 < camX + 240 && by * 16 + 16 > camY && by * 16 < camY + 160) return layerBlock(l, bx, by);
        if (l.extL == null) buildExt(l);
        if (by < 2 || by >= roomH - 2) {
            int cx = bx < 0 ? 0 : bx >= roomW ? roomW - 1 : bx;
            if (by < 2) { int e = l.extT[cx], s = e & 255; if (by < s) { by = extFold(e, s - 1 - by); flipY = extFlip; } }
            else { int e = l.extB[cx], s = e & 255, m = roomH - 1 - by; if (m < s) { by = roomH - 1 - extFold(e, s - 1 - m); flipY = extFlip; } }
        }
        if (bx < 2 || bx >= roomW - 2) {
            int cy = by < 0 ? 0 : by >= roomH ? roomH - 1 : by;
            if (bx < 2) { int e = l.extL[cy], s = e & 255; if (bx < s) { bx = extFold(e, s - 1 - bx); flipX = extFlip; } }
            else { int e = l.extR[cy], s = e & 255, m = roomW - 1 - bx; if (m < s) { bx = roomW - 1 - extFold(e, s - 1 - m); flipX = extFlip; } }
        }
        return layerBlock(l, bx, by);
    }
    private void paintBlock(Layer l, int bx, int by) {
        int v = blockAt(l, bx, by);
        int fx = flipX ? 1 : 0, fy = flipY ? 1 : 0;
        int cb = (io16(8 + l.bg * 2) >> 2) & 3;
        int tx0 = (bx * 16) & (TEX - 1), ty0 = (by * 16) & (TEX - 1);
        byte[] d = l.tex;
        if (v == 0) { for (int y = 0; y < 16; y++) Arrays.fill(d, ((ty0 + y) & (TEX - 1)) * TEX + tx0, ((ty0 + y) & (TEX - 1)) * TEX + tx0 + 16, (byte) 0); }
        else for (int q = 0; q < 4; q++) {
            int e = u16rom(blockOff(v) + q * 2);
            int t = e & 0x3FF, pb = (e >> 12) & 15, ox = tx0 + ((q & 1) ^ fx) * 8, oy = ty0 + ((q >> 1) ^ fy) * 8;
            boolean hf = ((e & 0x400) != 0) != flipX, vf = ((e & 0x800) != 0) != flipY;
            int src = VRAM + cb * 0x4000 + t * 32;
            for (int y = 0; y < 8; y++) {
                int sy = vf ? 7 - y : y, row = ((oy + y) & (TEX - 1)) * TEX + ox;
                for (int x = 0; x < 8; x++) {
                    int sx = hf ? 7 - x : x;
                    int b = src + sy * 4 + (sx >> 1);
                    int px = b < VRAM + 0x18000 ? (s[b] >> ((sx & 1) * 4)) & 15 : 0;
                    d[row + x] = (byte) (px == 0 ? 0 : pb * 16 + px);
                }
            }
        }
        l.mark(ty0, 16);
    }

    private void updateLayer(Layer l) {
        int vx0 = (camX + 120 - reachL) >> 6, vx1 = (camX + 120 + reachR) >> 6, vy0 = (camY + 80 - reachT) >> 6, vy1 = (camY + 80 + reachB) >> 6;   // in view
        int px = Math.max(0, Math.min(pad, (MAX_SPAN - reachL - reachR) / 2)), py = Math.max(0, Math.min(pad, (MAX_SPAN - reachT - reachB) / 2));
        int cx0 = (camX + 120 - reachL - px) >> 6, cx1 = (camX + 120 + reachR + px) >> 6, cy0 = (camY + 80 - reachT - py) >> 6, cy1 = (camY + 80 + reachB + py) >> 6;
        l.active.clear();
        for (int cy = cy0; cy <= cy1; cy++) for (int cx = cx0; cx <= cx1; cx++) {
            int k = chunkId(cx, cy);
            Chunk c = l.chunks.get(k);
            if (c == null) { c = new Chunk(); c.cx = cx; c.cy = cy; c.key = -1; l.chunks.put(k, c); }
            long key = 17;
            for (int by = 0; by < 4; by++) for (int bx = 0; bx < 4; bx++) key = key * 31 + blockAt(l, cx * 4 + bx, cy * 4 + by);
            // BG2 leaves out what BG1 hides (paintMainAround), so a BG1 block changing changes it too: shoot a hatch open and there's a wall behind it, not a hole.
            // Two blocks out: whether a block is left out depends on the blocks round it (0.15).
            if (l == mid) for (int by = -2; by <= 5; by++) for (int bx = -2; bx <= 5; bx++) key = key * 31 + blockAt(main, cx * 4 + bx, cy * 4 + by);
            if (key != c.key || l.owner[place(cx, cy)] != k) {
                if (hurry && System.nanoTime() > aheadEnd) continue;                              // the room ahead: the next frame goes on from here
                // new or changed (a block was shot), or another chunk has had its place in the torus: paint it and the blocks round it (the rounding
                // looks past the chunk's edge). That margin spoils the neighbouring places if they hold another chunk's art, far off round the torus.
                for (int by = -1; by <= 4; by++) for (int bx = -1; bx <= 4; bx++) paintBlock(l, cx * 4 + bx, cy * 4 + by);
                l.owner[place(cx, cy)] = k;
                for (int dy = -1; dy <= 1; dy++) for (int dx = -1; dx <= 1; dx++) {
                    int np = place(cx + dx, cy + dy);
                    if (l.owner[np] != chunkId(cx + dx, cy + dy)) l.owner[np] = -1;
                }
                if (key != c.key) {
                    c.key = key;
                    buildChunk(l, c); built++;
                    c.upload = true;
                }
            } else if (tileRepaint) {
                for (int by = 0; by < 4; by++) for (int bx = 0; bx < 4; bx++) {
                    int v = blockAt(l, cx * 4 + bx, cy * 4 + by);
                    if (v == 0) continue;
                    for (int q = 0; q < 4; q++) {
                        int e = u16rom(blockOff(v) + q * 2) & 0x3FF;
                        if (tileChanged[e]) { paintBlock(l, cx * 4 + bx, cy * 4 + by); break; }
                    }
                }
            }
            if (c.n > 0 && cx >= vx0 && cx <= vx1 && cy >= vy0 && cy <= vy1) l.active.add(c);
        }
        // chunks far from the view let their memory go
        if (l.chunks.size() > 480) {
            java.util.Iterator<Chunk> it = l.chunks.values().iterator();
            while (it.hasNext()) {
                Chunk c = it.next();
                if (c.cx < cx0 - 2 || c.cx > cx1 + 2 || c.cy < cy0 - 2 || c.cy > cy1 + 2) { if (c.slot >= 0) l.freed.add(c); it.remove(); }
            }
        }
    }

    private static int chunkId(int cx, int cy) { return (cy + 128) * 1024 + cx + 128; }
    private static int place(int cx, int cy) { return (cy & 15) * 16 + (cx & 15); }
    /** Whether the layer's texture holds this 64x64 piece of it just now. */
    boolean painted(Layer l, int cx, int cy) { return l.owner[place(cx, cy)] == chunkId(cx, cy); }

    // ---- solids (scene.py relief) in one chunk
    private static final float LX = -0.3f, LY = 0.55f, LZ = 0.78f;
    private static final float LN = 1f / (0.42f + 0.58f * LZ);
    private static float shadeN(float nx, float ny, float nz) {
        float l = (float) Math.sqrt(nx * nx + ny * ny + nz * nz);
        float d = Math.max(0, (nx * LX + ny * LY + nz * LZ) / (l == 0 ? 1 : l));
        return Math.max(0.4f, (0.42f + 0.58f * d) * LN);
    }
    private static final int MARGIN = 8, WIN = CH + 2 * MARGIN;
    private final boolean[] a = new boolean[WIN * WIN];
    private final float[] dist = new float[WIN * WIN], prof = new float[WIN * WIN], vf = new float[(CH + 1) * (CH + 1)];
    private static final float SQ2 = 1.41421356f;

    private float[] out; private int on;
    private void vtx(float x, float y, float z, float u, float v, float sh, float kind) {
        if (on + STRIDE > out.length) out = Arrays.copyOf(out, out.length * 2);
        float[] t = out; int n = on;
        t[n] = x; t[n + 1] = y; t[n + 2] = z; t[n + 3] = u; t[n + 4] = v; t[n + 5] = sh; t[n + 6] = kind;
        on = n + STRIDE;
    }
    private static final float IT = 1f / TEX;
    /** Quad with corners in the order bottom-left, bottom-right, top-right, top-left. */
    private void quad(float x0, float y0, float z0, float u0, float v0, float s0,
                      float x1, float y1, float z1, float u1, float v1, float s1,
                      float x2, float y2, float z2, float u2, float v2, float s2,
                      float x3, float y3, float z3, float u3, float v3, float s3, float kind) {
        vtx(x0, y0, z0, u0, v0, s0, kind); vtx(x1, y1, z1, u1, v1, s1, kind); vtx(x2, y2, z2, u2, v2, s2, kind);
        vtx(x0, y0, z0, u0, v0, s0, kind); vtx(x2, y2, z2, u2, v2, s2, kind); vtx(x3, y3, z3, u3, v3, s3, kind);
    }
    private float[] buildBuf = new float[1 << 16];

    private int outBx, outBy; private boolean outOpaque;
    private void buildChunk(Layer l, Chunk c) {
        outBx = Integer.MIN_VALUE;
        int wx0 = c.cx * CH, wy0 = c.cy * CH;
        // opacity with a margin
        if (l.bg == 2) paintMainAround(c);
        boolean any = false;
        for (int j = 0; j < WIN; j++) {
            int wy = wy0 - MARGIN + j, row = (wy & (TEX - 1)) * TEX;
            for (int i = 0; i < WIN; i++) {
                int wx = wx0 - MARGIN + i;
                boolean o;
                // The two border blocks are visible at oblique angles. Their real
                // texel boundaries need side faces too. Only simplify past the room.
                if (wx >= 0 && wx < roomW * 16 && wy >= 0 && wy < roomH * 16) o = (l.tex[row + (wx & (TEX - 1))] & 15) != 0;
                else {
                    // Where the camera never goes straight on, the outline goes by whole blocks: seen from afar, and a wall of panels with a few
                    // clear pixels would otherwise cost relief for every one. The clear pixels still show through.
                    int bx = wx >> 4, by = wy >> 4;
                    if (bx != outBx || by != outBy) { outBx = bx; outBy = by; outOpaque = blockAt(l, bx, by) != 0; }
                    o = outOpaque;
                }
                if (o && l.bg == 2 && !pipeRoom() && hiddenBlock(wx >> 4, wy >> 4)) o = false;
                a[j * WIN + i] = o;
                if (o && i >= MARGIN && i < MARGIN + CH && j >= MARGIN && j < MARGIN + CH) any = true;
            }
        }
        out = buildBuf; on = 0;
        if (any) {
            if (l.bg == 0) flatChunk(l, wx0, wy0);
            else {
                float zf = l.bg == 1 ? Z_FRONT : Z_BACK - MID_GAP, zb = l.bg == 1 ? Z_BACK : zf - MID_DEPTH;
                int R = l.bg == 1 ? R_MAIN : R_MID, rz = l.bg == 1 ? RZ_MAIN : RZ_MID, fold = l.bg == 1 ? FOLD_MAIN : FOLD_MID;
                if (thinRails && splitThin(l, wx0, wy0)) {
                    // the walls and floors as before, with the thin art left out of them (so a floor has its top under a railing's post), then the thin art
                    boolean rest = false;
                    for (int k = 0; k < WIN * WIN; k++) { a[k] = a[k] && !thinA[k]; rest |= a[k]; }
                    if (rest) relief(wx0, wy0, zf, zb, R, rz, fold, true);
                    boolean thin = false;
                    for (int k = 0; k < WIN * WIN; k++) thin |= a[k] = thinA[k] && !ropeA[k];
                    if (thin) relief(wx0, wy0, zf, zf - THIN, 1, 1, 2, false);
                    if (anyRope) { System.arraycopy(ropeA, 0, a, 0, WIN * WIN); relief(wx0, wy0, zf, zf - ROPE, 3, 3, 3, false); }
                }
                else relief(wx0, wy0, zf, zb, R, rz, fold, false);
            }
        }
        buildBuf = out;
        if (c.v.length < on) c.v = new float[on + 256];
        System.arraycopy(out, 0, c.v, 0, on);
        c.n = on / STRIDE;
    }

    // ---- Thin art (BG1 0.15, BG2 0.29). A stair's railing, a post, a fence's wires: built to BG1's full depth they were slabs 30 units deep, so from TILT
    // a stair with its railing was one thick block, its steps and rails not to be made out. Art narrower than
    // THIN_W * 2 + 1 pixels everywhere goes on a slab THIN deep at the layer's front instead. On BG1 only what Samus walks in front of (over air or a
    // slope in the clip map): a wall or floor keeps its depth whatever its art, and so do the steps (solid bands, not thin), hatches, tanks and
    // breakable blocks. On BG2 all of it (0.29): 14 deep, the holes of a chain-link fence, a coral fan or a truss closed up from a turned camera
    // and hid the wall you see through them in 2D.
    static final float THIN = 3, ROPE = 8;
    private static final int THIN_W = 2;
    boolean thinRails = true;
    private final boolean[] thinA = new boolean[WIN * WIN], ropeA = new boolean[WIN * WIN];
    private boolean anyRope;
    /** The nets of roots and vines Samus walks on and through are solid in the clip map, and still nets (0.29). Other solid thin art, such as Sector 4's
     *  glass boxes, is the edge of something as deep as BG1. */
    private boolean rootRoom() {
        return area == 0 && (room == 49 || room == 55) || area == 2 && (room == 20 || room == 24 || room == 32 || room == 56 || room == 57);
    }
    /** Sector 2's thick curled roots (0.29): too wide for thin art, and as deep as a wall they were blocks of wood. A block of BG1 that is nearly all
     *  root (palette 3's colours 7 to 12, with a few leaves) goes on a slab ROPE deep. One with the wall's colours in it is the floor they grow from. */
    private boolean ropeBlock(int bx, int by) {
        if (area != 2) return false;
        int x0 = bx * 16 & (TEX - 1), y0 = by * 16 & (TEX - 1), root = 0, leaf = 0;
        for (int y = 0; y < 16; y++) for (int x = 0; x < 16; x++) {
            int c = main.tex[(y0 + y) * TEX + x0 + x] & 255;
            if ((c & 15) == 0) continue;
            if (c >= 0x37 && c <= 0x3C) root++; else if (c >= 0x33 && c <= 0x36) leaf++; else return false;
        }
        return root > 0 && leaf * 4 <= root;
    }
    /** The window's rows as bits, pixel 0 the lowest of [0]: art, core, thin. */
    private final long[][] art = new long[2][WIN], core = new long[2][WIN];
    /** Fills thinA for this chunk's window; true if any of it is thin. Core: no clear pixel within THIN_W (a 5 x 5 without its corners). Thick: a core
     *  pixel as near. Past the window counts as neither clear nor core. A row at a time in bits: with a distance field per chunk it nearly tripled a
     *  room's build time. */
    private boolean splitThin(Layer l, int wx0, int wy0) {
        final int hi = WIN - 64; final long top = (1L << hi) - 1;
        for (int j = 0; j < WIN; j++) {
            long lo = 0, h = 0; int o = j * WIN;
            for (int i = 0; i < 64; i++) if (a[o + i]) lo |= 1L << i;
            for (int i = 0; i < hi; i++) if (a[o + 64 + i]) h |= 1L << i;
            art[0][j] = lo; art[1][j] = h;
        }
        boolean anyCore = grow(art, core, true, hi, top), any = false;
        if (anyCore) grow(core, thick, false, hi, top);
        int ox = wx0 - MARGIN, oy = wy0 - MARGIN, cbx = Integer.MIN_VALUE, cby = 0; boolean ok = false, roots = l.bg == 1 && rootRoom();
        anyRope = false;
        // BG1's border is wall. BG2's art goes on into it (a coral behind the tube, Sector 4 room 18), and a turned camera sees it there.
        int edge = l.bg == 1 ? 32 : 0, xEnd = roomW * 16 - edge, yEnd = roomH * 16 - edge;
        for (int j = 0; j < WIN; j++) {
            int wy = oy + j, o = j * WIN;
            long lo = art[0][j] & ~(anyCore ? thick[0][j] : 0), h = art[1][j] & ~(anyCore ? thick[1][j] : 0);
            if ((lo | h) == 0 || wy < edge || wy >= yEnd) { Arrays.fill(thinA, o, o + WIN, false); continue; }
            for (int i = 0; i < WIN; i++) {
                int wx = ox + i;
                boolean t = (i < 64 ? lo >>> i & 1 : h >>> i - 64 & 1) != 0 && wx >= edge && wx < xEnd;
                if (t && l.bg == 1) {
                    int bx = wx >> 4, by = wy >> 4;
                    if (bx != cbx || by != cby) { cbx = bx; cby = by; ok = roots || walkThrough(clipAt(bx, by)); }
                    t = ok;
                }
                thinA[o + i] = t;
                any |= t;
            }
        }
        if (roots) for (int by = oy >> 4; by <= (oy + WIN - 1) >> 4; by++) for (int bx = ox >> 4; bx <= (ox + WIN - 1) >> 4; bx++) {
            boolean rope = bx >= 2 && by >= 2 && bx < roomW - 2 && by < roomH - 2 && ropeBlock(bx, by);
            for (int j = Math.max(0, by * 16 - oy); j < Math.min(WIN, by * 16 + 16 - oy); j++) for (int i = Math.max(0, bx * 16 - ox); i < Math.min(WIN, bx * 16 + 16 - ox); i++) {
                int k = j * WIN + i;
                ropeA[k] = rope && a[k];
                if (ropeA[k]) { thinA[k] = true; any = anyRope = true; }
            }
        }
        else if (ropeOld) Arrays.fill(ropeA, false);
        ropeOld = roots;
        return any;
    }
    private boolean ropeOld;
    private final long[][] thick = new long[2][WIN];
    private static final int[] REACH = { 1, 2, 2, 2, 1 };          // how far along a row, two rows up to two rows down
    /** out: in's pixels with nothing clear within reach (shrink), or every pixel within reach of one of in's. True if any. */
    private static boolean grow(long[][] in, long[][] out, boolean shrink, int hi, long top) {
        long any = 0, flip = shrink ? -1L : 0;                       // shrinking the art is growing what's clear
        for (int j = 0; j < WIN; j++) {
            long lo = 0, h = 0;
            for (int d = -2; d <= 2; d++) {
                if (j + d < 0 || j + d >= WIN) continue;
                long a0 = in[0][j + d] ^ flip, a1 = (in[1][j + d] ^ flip) & top;
                for (int s = 0; s <= REACH[d + 2]; s++) {
                    lo |= a0 << s | (s == 0 ? 0 : a0 >>> s | a1 << 64 - s);
                    h |= a1 >>> s | (s == 0 ? 0 : a1 << s | a0 >>> 64 - s);
                }
            }
            out[0][j] = lo ^ flip; out[1][j] = (h ^ flip) & top;
            any |= out[0][j] | out[1][j];
        }
        return any != 0;
    }
    /** Air or a floor slope: what Samus can stand in front of. Not solid, hatches, tanks, breakable blocks (bit 15) or platforms. */
    private boolean walkThrough(int clip) {
        if ((clip & 0x8000) != 0 || clip >= Gba.CLIP_TYPES_N) return false;
        int t = rom[Gba.ROM_CLIP_TYPES + romShift + clip] & 255;
        return t == 0 || (t >= 2 && t <= 7);
    }

    /** BG2 behind BG1: a BG2 block that shows through BG1 by almost nothing is left out. Saves a lot of geometry, and the art a door or a wall
     *  hides (never meant to be seen, it would come out from behind them as soon as the camera turns) stays hidden. */
    private void paintMainAround(Chunk c) {
        for (int by = -1; by <= 4; by++) for (int bx = -1; bx <= 4; bx++) paintBlock(main, c.cx * 4 + bx, c.cy * 4 + by);
        // How much of each BG2 block shows past BG1, a block further out than the chunk's margin too (from the art, not the textures, which
        // only hold the chunks painted so far).
        for (int by = -2; by <= 5; by++) for (int bx = -2; bx <= 5; bx++) {
            int X = c.cx * 4 + bx, Y = c.cy * 4 + by;
            blockMask(mid, X, Y, maskMid);
            blockMask(main, X, Y, maskMain);
            // Open: BG1 has a gap here a camera can look through (0.16; 0.15 asked whether BG2 showed through it, so a floor with only the far
            // plane above it still lost the BG2 behind its top edge, and DIORAMA, HERO, FAR and LOW saw a strip of far plane there).
            int open = 0;
            for (int p = 0; p < 256; p++) if (!maskMain[p]) open++;
            // A block mainBlock moved to BG1 stays on BG2 too: cut out, it left a hole whose edges showed what's behind BG2 (BG0 or the far
            // plane: a bright seam along the docking bay's floor from HERO), and kept, BG2 stays one slab, so it costs less.
            shown[((Y + 2) & 7) * 8 + ((X + 2) & 7)] = open >= 6 || promotedCell(X, Y);
        }
        // Left out only if every block round it is shut too (0.15, 0.16). Cut out next to an open one, the hole showed past BG1's edge from a turned
        // camera: a strip of the far plane behind every floor's top edge from TILT, and beside doors.
        for (int by = -1; by <= 4; by++) for (int bx = -1; bx <= 4; bx++) {
            int X = c.cx * 4 + bx, Y = c.cy * 4 + by;
            boolean near = false;
            for (int dy = -1; dy <= 1; dy++) for (int dx = -1; dx <= 1; dx++) if (shown[((Y + dy + 2) & 7) * 8 + ((X + dx + 2) & 7)]) near = true;
            int k = ((Y + 1) & 7) * 8 + ((X + 1) & 7);
            hidden[k] = !near;
            hiddenAt[k] = (Y + 1) * 4096 + X + 1;
        }
    }
    private final boolean[] shown = new boolean[64], maskMid = new boolean[256], maskMain = new boolean[256];
    /** A block's opaque pixels as paintBlock would paint them (16 x 16, row by row), without touching the layer's texture. */
    private void blockMask(Layer l, int bx, int by, boolean[] m) {
        int v = blockAt(l, bx, by);
        if (v == 0) { Arrays.fill(m, false); return; }
        int fx = flipX ? 1 : 0, fy = flipY ? 1 : 0;
        int cb = (io16(8 + l.bg * 2) >> 2) & 3;
        for (int q = 0; q < 4; q++) {
            int e = u16rom(blockOff(v) + q * 2);
            int t = e & 0x3FF, ox = ((q & 1) ^ fx) * 8, oy = ((q >> 1) ^ fy) * 8;
            boolean hflip = ((e & 0x400) != 0) != flipX, vflip = ((e & 0x800) != 0) != flipY;
            int src = VRAM + cb * 0x4000 + t * 32;
            for (int y = 0; y < 8; y++) {
                int sy = vflip ? 7 - y : y;
                for (int x = 0; x < 8; x++) {
                    int sx = hflip ? 7 - x : x, b = src + sy * 4 + (sx >> 1);
                    m[(oy + y) * 16 + ox + x] = b < VRAM + 0x18000 && ((s[b] >> ((sx & 1) * 4)) & 15) != 0;
                }
            }
        }
    }
    private final boolean[] hidden = new boolean[64];
    private final int[] hiddenAt = new int[64];
    private boolean hiddenBlock(int X, int Y) {
        int k = ((Y + 1) & 7) * 8 + ((X + 1) & 7);
        return hiddenAt[k] == (Y + 1) * 4096 + X + 1 && hidden[k];
    }

    /** BG0: flat sheets where it has anything. Depth and mask come from its priority (readFore). */
    private float foreZ, foreKind = 2;
    private void flatChunk(Layer l, int wx0, int wy0) {
        for (int by = 0; by < 4; by++) for (int bx = 0; bx < 4; bx++) {
            if (blockAt(l, (wx0 >> 4) + bx, (wy0 >> 4) + by) == 0) continue;
            float x0 = wx0 + bx * 16, x1 = x0 + 16, y0 = wy0 + by * 16, y1 = y0 + 16;
            quad(x0, -y1, foreZ, x0 * IT, y1 * IT, 1, x1, -y1, foreZ, x1 * IT, y1 * IT, 1, x1, -y0, foreZ, x1 * IT, y0 * IT, 1, x0, -y0, foreZ, x0 * IT, y0 * IT, 1, foreKind);
        }
    }

    // Side strips meet many small front triangles. Seal their subpixel cracks with
    // recessed, alpha-tested faces. Keep the same openings as the source art.
    // Only split a quad where a shallow railing shares a chunk with full-depth
    // terrain. Otherwise the backing would create a second rail behind it.
    private void seal(int wx, int wy, int i, int j, int size, float near, float back, boolean split) {
        if (split) {
            boolean rail = false;
            for (int y = j; y < j + size && !rail; y++) {
                int k = (y + MARGIN) * WIN + i + MARGIN;
                for (int x = 0; x < size; x++) if (thinA[k + x]) { rail = true; break; }
            }
            if (rail) {
                if (size <= 4) return;
                int h = size / 2;
                for (int y = j; y < j + size; y += h) for (int x = i; x < i + size; x += h)
                    seal(wx, wy, x, y, h, near, back, true);
                return;
            }
        }
        float x = wx + i, y = wy + j, u = x + size, v = y + size;
        for (int face = 0; face < 2; face++) {
            float z = face == 0 ? near : back;
            quad(x, -v, z, x * IT, v * IT, .8f, u, -v, z, u * IT, v * IT, .8f,
                 u, -y, z, u * IT, y * IT, .8f, x, -y, z, x * IT, y * IT, .8f, 2);
        }
    }

    private void relief(int wx0, int wy0, float zf, float zb, int R, int rz, int fold, boolean split) {
        // solid to past its edges (most of the wall round a room): nothing to round off, one quad
        boolean solid = true;
        for (int k = 0; k < WIN * WIN; k++) if (!a[k]) { solid = false; break; }
        if (solid) {
            float X0 = wx0, X1 = wx0 + CH, Y0 = wy0, Y1 = wy0 + CH;
            quad(X0, -Y1, zf, X0 * IT, Y1 * IT, 1, X1, -Y1, zf, X1 * IT, Y1 * IT, 1, X1, -Y0, zf, X1 * IT, Y0 * IT, 1, X0, -Y0, zf, X0 * IT, Y0 * IT, 1, 2);
            return;
        }
        if (zf - zb > ROPE) seal(wx0, wy0, 0, 0, CH, zf - rz - 0.25f, zb + OUTLINE, split);
        // distance to the nearest clear pixel: two chamfer passes over the window
        float[] d = dist;
        final float INF = 1e6f;
        for (int k = 0; k < WIN * WIN; k++) d[k] = a[k] ? INF : 0;
        for (int j = 0; j < WIN; j++) for (int i = 0; i < WIN; i++) {
            int k = j * WIN + i; if (!a[k]) continue;
            float m = d[k];
            if (i > 0) m = Math.min(m, d[k - 1] + 1);
            if (j > 0) { m = Math.min(m, d[k - WIN] + 1);
                if (i > 0) m = Math.min(m, d[k - WIN - 1] + SQ2);
                if (i < WIN - 1) m = Math.min(m, d[k - WIN + 1] + SQ2); }
            d[k] = m;
        }
        for (int j = WIN - 1; j >= 0; j--) for (int i = WIN - 1; i >= 0; i--) {
            int k = j * WIN + i; if (!a[k]) continue;
            float m = d[k];
            if (i < WIN - 1) m = Math.min(m, d[k + 1] + 1);
            if (j < WIN - 1) { m = Math.min(m, d[k + WIN] + 1);
                if (i < WIN - 1) m = Math.min(m, d[k + WIN + 1] + SQ2);
                if (i > 0) m = Math.min(m, d[k + WIN - 1] + SQ2); }
            d[k] = m;
        }
        // the profile: 0 at the outline, 1 from R pixels in (a quarter circle)
        for (int k = 0; k < WIN * WIN; k++) {
            if (!a[k]) { prof[k] = 0; continue; }
            float t = (d[k] - 0.5f) / R; if (t > 1) t = 1; if (t < 0) t = 0;
            float u = 1 - t;
            prof[k] = (float) Math.sqrt(Math.max(0, 1 - u * u));
        }
        int V = CH + 1;
        for (int j = 0; j < V; j++) for (int i = 0; i < V; i++) {
            int k = (j + MARGIN) * WIN + i + MARGIN;            // the pixel to the lower right of this corner
            boolean edge = !a[k] || !a[k - 1] || !a[k - WIN] || !a[k - WIN - 1];
            vf[j * V + i] = edge ? 0 : (prof[k] + prof[k - 1] + prof[k - WIN] + prof[k - WIN - 1]) / 4;
        }
        // A 2x2 piece the outline crosses in its middle (the art's edge on an odd pixel) had its corners partway up the rounding, so its edge was
        // in front of where the side face starts (zf - rz): a slot between the two, seen from above as a line of the far plane along the top of a
        // pipe or a ledge (0.16). Such a piece goes down to zf - rz at all four corners, so its edge meets the side face. Its neighbours share
        // those corners: no cracks between them. The pieces just outside the chunk count too (from the margin): a corner on the chunk's edge is
        // the next chunk's as well, and both must put it at the same depth (left to each chunk's own pieces, a crack opened along chunk edges,
        // a band of far plane under a ceiling from LOW).
        for (int j = -2; j <= CH; j += 2) for (int i = -2; i <= CH; i += 2) {
            int k = (j + MARGIN) * WIN + i + MARGIN;
            boolean p0 = a[k], p1 = a[k + 1], p2 = a[k + WIN], p3 = a[k + WIN + 1];
            if (!(p0 || p1 || p2 || p3) || (p0 && p1 && p2 && p3)) continue;
            for (int cj = Math.max(j, 0); cj <= Math.min(j + 2, CH); cj += 2) for (int ci = Math.max(i, 0); ci <= Math.min(i + 2, CH); ci += 2) vf[cj * V + ci] = 0;
        }
        // front faces, 8x8 cells: flat ones are one quad, ones near an edge go to 2x2 pieces
        for (int by = 0; by < CH; by += 8) for (int bx = 0; bx < CH; bx += 8) {
            boolean some = false, all = true;
            for (int j = by; j < by + 8; j++) for (int i = bx; i < bx + 8; i++) {
                if (a[(j + MARGIN) * WIN + i + MARGIN]) some = true; else all = false;
            }
            if (!some) continue;
            if (all) for (int j = by; j <= by + 8 && all; j += 2) for (int i = bx; i <= bx + 8; i += 2) if (vf[j * V + i] < 1) { all = false; break; }
            float X0 = wx0 + bx, X1 = X0 + 8, Y0 = wy0 + by, Y1 = Y0 + 8;
            if (all) {
                quad(X0, -Y1, zf, X0 * IT, Y1 * IT, 1, X1, -Y1, zf, X1 * IT, Y1 * IT, 1, X1, -Y0, zf, X1 * IT, Y0 * IT, 1, X0, -Y0, zf, X0 * IT, Y0 * IT, 1, 2);
                continue;
            }
            for (int sy = by; sy < by + 8; sy += 2) for (int sx = bx; sx < bx + 8; sx += 2) {
                boolean an = a[(sy + MARGIN) * WIN + sx + MARGIN] || a[(sy + MARGIN) * WIN + sx + 1 + MARGIN]
                        || a[(sy + 1 + MARGIN) * WIN + sx + MARGIN] || a[(sy + 1 + MARGIN) * WIN + sx + 1 + MARGIN];
                if (!an) continue;
                float x0 = wx0 + sx, x1 = x0 + 2, y0 = wy0 + sy, y1 = y0 + 2;
                int k00 = sy * V + sx, k10 = k00 + 2, k01 = k00 + 2 * V, k11 = k01 + 2;
                quad(x0, -y1, zf - rz * (1 - vf[k01]), x0 * IT, y1 * IT, sh(sx, sy + 2, rz, V),
                     x1, -y1, zf - rz * (1 - vf[k11]), x1 * IT, y1 * IT, sh(sx + 2, sy + 2, rz, V),
                     x1, -y0, zf - rz * (1 - vf[k10]), x1 * IT, y0 * IT, sh(sx + 2, sy, rz, V),
                     x0, -y0, zf - rz * (1 - vf[k00]), x0 * IT, y0 * IT, sh(sx, sy, rz, V), 2);
            }
        }
        // side faces, merged along straight edges, the art folded back from the edge. The edge's own pixel (the art's outline) isn't folded: stretched over the
        // depth it made a dark red stripe across the top of every block, where 2D has a 1-pixel line. It goes on a strip OUTLINE deep at the back instead, where the
        // solid's edge is once it's turned (Zero Mission Dual 0.3's fix, the same code). With outlineStrips off the fold alone goes to the back.
        // A thin slab (0.29) is the outline strip alone, from front to back: folded, a wire a pixel or two wide had only clear pixels to fold (near black).
        // That goes with outlineStrips off too (the 3DS): the strip takes the fold's place there, so it costs no vertices.
        boolean thin = zf - zb <= THIN, strip = outlineStrips || thin;
        float zs = zf - rz, zo = thin ? zs : outlineStrips ? zb + OUTLINE : zb;
        for (int j = 0; j < CH; j++) {
            int i = 0;
            while (i < CH) {       // clear above
                if (!(a[(j + MARGIN) * WIN + i + MARGIN] && !a[(j + MARGIN - 1) * WIN + i + MARGIN])) { i++; continue; }
                int e = i; while (e + 1 < CH && a[(j + MARGIN) * WIN + e + 1 + MARGIN] && !a[(j + MARGIN - 1) * WIN + e + 1 + MARGIN]) e++;
                float X0 = wx0 + i, X1 = wx0 + e + 1, Y = wy0 + j, V0 = (Y + 1) * IT, V1 = (Y + 1 + fold) * IT, VO = (Y + 0.5f) * IT;
                if (!thin) quad(X0, -Y, zs, X0 * IT, V0, 0.86f, X1, -Y, zs, X1 * IT, V0, 0.86f, X1, -Y, zo, X1 * IT, V1, 0.86f, X0, -Y, zo, X0 * IT, V1, 0.86f, 0);
                if (strip) quad(X0, -Y, zo, X0 * IT, VO, 0.86f, X1, -Y, zo, X1 * IT, VO, 0.86f, X1, -Y, zb, X1 * IT, VO, 0.86f, X0, -Y, zb, X0 * IT, VO, 0.86f, 0);
                i = e + 1;
            }
            i = 0;
            while (i < CH) {       // clear below
                if (!(a[(j + MARGIN) * WIN + i + MARGIN] && !a[(j + MARGIN + 1) * WIN + i + MARGIN])) { i++; continue; }
                int e = i; while (e + 1 < CH && a[(j + MARGIN) * WIN + e + 1 + MARGIN] && !a[(j + MARGIN + 1) * WIN + e + 1 + MARGIN]) e++;
                float X0 = wx0 + i, X1 = wx0 + e + 1, Y = wy0 + j + 1, V1 = (Y - 1) * IT, V0 = (Y - 1 - fold) * IT, VO = (Y - 0.5f) * IT;
                if (!thin) quad(X0, -Y, zo, X0 * IT, V0, 0.45f, X1, -Y, zo, X1 * IT, V0, 0.45f, X1, -Y, zs, X1 * IT, V1, 0.45f, X0, -Y, zs, X0 * IT, V1, 0.45f, 0);
                if (strip) quad(X0, -Y, zb, X0 * IT, VO, 0.45f, X1, -Y, zb, X1 * IT, VO, 0.45f, X1, -Y, zo, X1 * IT, VO, 0.45f, X0, -Y, zo, X0 * IT, VO, 0.45f, 0);
                i = e + 1;
            }
        }
        for (int i = 0; i < CH; i++) {
            int j = 0;
            while (j < CH) {       // clear to the left
                if (!(a[(j + MARGIN) * WIN + i + MARGIN] && !a[(j + MARGIN) * WIN + i + MARGIN - 1])) { j++; continue; }
                int e = j; while (e + 1 < CH && a[(e + 1 + MARGIN) * WIN + i + MARGIN] && !a[(e + 1 + MARGIN) * WIN + i + MARGIN - 1]) e++;
                float X = wx0 + i, Y0 = wy0 + j, Y1 = wy0 + e + 1, U0 = (X + 1) * IT, U1 = (X + 1 + fold) * IT, UO = (X + 0.5f) * IT;
                if (!thin) quad(X, -Y1, zo, U1, Y1 * IT, 0.66f, X, -Y1, zs, U0, Y1 * IT, 0.66f, X, -Y0, zs, U0, Y0 * IT, 0.66f, X, -Y0, zo, U1, Y0 * IT, 0.66f, 0);
                if (strip) quad(X, -Y1, zb, UO, Y1 * IT, 0.66f, X, -Y1, zo, UO, Y1 * IT, 0.66f, X, -Y0, zo, UO, Y0 * IT, 0.66f, X, -Y0, zb, UO, Y0 * IT, 0.66f, 0);
                j = e + 1;
            }
            j = 0;
            while (j < CH) {       // clear to the right
                if (!(a[(j + MARGIN) * WIN + i + MARGIN] && !a[(j + MARGIN) * WIN + i + MARGIN + 1])) { j++; continue; }
                int e = j; while (e + 1 < CH && a[(e + 1 + MARGIN) * WIN + i + MARGIN] && !a[(e + 1 + MARGIN) * WIN + i + MARGIN + 1]) e++;
                float X = wx0 + i + 1, Y0 = wy0 + j, Y1 = wy0 + e + 1, U0 = (X - 1) * IT, U1 = (X - 1 - fold) * IT, UO = (X - 0.5f) * IT;
                if (!thin) quad(X, -Y1, zs, U0, Y1 * IT, 0.66f, X, -Y1, zo, U1, Y1 * IT, 0.66f, X, -Y0, zo, U1, Y0 * IT, 0.66f, X, -Y0, zs, U0, Y0 * IT, 0.66f, 0);
                if (strip) quad(X, -Y1, zo, UO, Y1 * IT, 0.66f, X, -Y1, zb, UO, Y1 * IT, 0.66f, X, -Y0, zb, UO, Y0 * IT, 0.66f, X, -Y0, zo, UO, Y0 * IT, 0.66f, 0);
                j = e + 1;
            }
        }
    }
    /** How deep the art's outline strip is, at the back of a solid's side faces */
    private static final float OUTLINE = 1.5f;
    /** Off: no outline strips but on thin slabs, only the fold, which still leaves the outline pixel out (so no red stripe either) and costs no more vertices than 0.10.
     *  The 3DS turns it off (top3d.cpp): its GPU is the limit in big rooms, and the strips cost it up to 62% more there (Main Deck 3 in TILT, 123k to 199k). */
    boolean outlineStrips = true;
    private float sh(int i, int j, int rz, int V) {
        int i0 = Math.max(0, i - 1), i1 = Math.min(CH, i + 1), j0 = Math.max(0, j - 1), j1 = Math.min(CH, j + 1);
        float dx = rz * (vf[j * V + i1] - vf[j * V + i0]) / 2, dy = rz * (vf[j1 * V + i] - vf[j0 * V + i]) / 2;
        return shadeN(-dx, dy, 1);
    }

    // ---- BG0: where it sits among the other layers, and its blend
    private int foreKey = -1, forePrio;
    private void readFore() {
        int p0 = io16(8) & 3, p1 = io16(0xA) & 3, p2 = io16(0xC) & 3;
        int slot = !(fore.on || sheetOn) ? 0 : p0 <= p2 ? 1 : 3;
        boolean behindMain = p0 > p1;
        foreSlot = slot;
        forePrio = p0;
        int bld = io16(0x50), alpha = io16(0x52);
        foreSrc = 1; foreDst = 0;
        if (((bld >> 6) & 3) == 1 && (bld & 1) != 0) {
            foreSrc = Math.min(16, alpha & 31) / 16f; foreDst = Math.min(16, (alpha >> 8) & 31) / 16f;
        }
        float z = slot == 1 ? Z_FRONT + 1.5f : Z_BACK - MID_GAP - MID_DEPTH - 2;
        // Black between BG1 and BG2 is a room with its lights out (a navigation room after its talk, the Main Deck's halls while the power is off), with
        // holes for what still shines: Adam's screen, the windows. On the front plane the holes sat beside those from TILT and LOW (0.32). It dims BG2
        // alone, so it goes on BG2's face, just under the sprites painted there; dimSprite sees to the sprites behind it.
        foreWall = slot == 1 && behindMain && mid.on && fore.on && foreDst > 0 && foreDst < 1 && foreDark();
        if (foreWall) z = Z_WALL - 0.25f;
        int k = slot * 2 + (behindMain ? 1 : 0) + (foreWall ? 8 : 0);
        if (k != foreKey) {                                       // a new depth: its chunks need new geometry
            foreKey = k; foreZ = z; foreKind = slot == 1 && behindMain && !foreWall ? 5 : 2;
            for (Chunk c : fore.chunks.values()) c.key = -1;
        }
    }

    /** Which of the palette's 256 colours this room's BG0 blocks use; foreCols: how many, -1 not counted yet in this room. */
    private final boolean[] foreUses = new boolean[256]; private int foreCols = -1;
    private boolean foreDark;
    /** Whether those are all (nearly) black next to the room's other colours, which a fade scales with them. In the black itself: as it was. */
    private boolean foreDark() {
        if (foreCols < 0) {
            Arrays.fill(foreUses, false); foreCols = 0;
            HashSet<Integer> seen = new HashSet<Integer>();
            for (int by = 0; by < roomH; by++) for (int bx = 0; bx < roomW; bx++) {
                int v = rawBlock(fore, bx, by);
                if (v == 0 || !seen.add(v)) continue;
                int src = VRAM + ((io16(8) >> 2) & 3) * 0x4000;
                for (int q = 0; q < 4; q++) {
                    int m = u16rom(blockOff(v) + q * 2), e = src + (m & 0x3FF) * 32, row = (m >> 12) * 16;
                    for (int i = 0; i < 32 && e + i < VRAM + 0x18000; i++) for (int c = s[e + i] & 255, k = 0; k < 2; k++, c >>= 4)
                        if ((c & 15) != 0 && !foreUses[row + (c & 15)]) { foreUses[row + (c & 15)] = true; foreCols++; }
                }
            }
        }
        int hi = 0, all = 0;
        for (int i = 0; i < 256; i++) {
            if (i % 16 == 0) continue;
            int c = u16(PAL + i * 2), l = (c & 31) + (c >> 5 & 31) + (c >> 10 & 31);
            if (foreUses[i]) hi = Math.max(hi, l); else all = Math.max(all, l);
        }
        if (all >= 24) foreDark = foreCols > 0 && hi * 8 <= all;
        return foreDark;
    }
    /** A sprite the game keeps behind that black, in the light BG0 leaves it: img's pixels under BG0's own, blended as on the GBA. */
    private void dimSprite(int w, int h, int wx, int wy) {
        int a = Math.round(foreSrc * 16), b = Math.round(foreDst * 16);
        for (int j = 0; j < h; j++) for (int i = 0; i < w; i++) {
            int c = img[j * w + i];
            if ((c >>> 24) == 0) continue;
            int rx = (int) Math.floor(px(i + 0.5f, j + 0.5f, w, h, wx)), ry = (int) Math.floor(py(i + 0.5f, j + 0.5f, w, h, wy));
            int k = fore.tex[(ry & (TEX - 1)) * TEX + (rx & (TEX - 1))] & 255;
            if ((k & 15) == 0) continue;
            int d = rgba[k], v = c & 0xFF000000;
            for (int q = 0; q < 24; q += 8) v |= Math.min(255, ((c >> q & 255) * b + (d >> q & 255) * a) >> 4) << q;
            img[j * w + i] = v;
        }
    }

    /** How much of the room a BG0 of blocks covers, in % of its open cells' pixels (BG1 clear); -1: not counted yet in this room. */
    int foreCover = -1;
    private boolean foreCovers() {
        if (foreCover < 0) {
            HashMap<Integer, Integer> seen = new HashMap<Integer, Integer>();
            long full = 0, cells = 0;
            for (int by = 2; by < roomH - 2; by++) for (int bx = 2; bx < roomW - 2; bx++) {
                if (clipAt(bx, by) == CLIP_SOLID) continue;
                int v = rawBlock(fore, bx, by);
                Integer n = seen.get(v);
                if (n == null) {
                    n = 0;
                    if (v != 0) {
                        int src = VRAM + ((io16(8) >> 2) & 3) * 0x4000;
                        for (int q = 0; q < 4; q++) {
                            int e = src + (u16rom(blockOff(v) + q * 2) & 0x3FF) * 32;
                            for (int i = 0; i < 32 && e + i < VRAM + 0x18000; i++) n += ((s[e + i] & 15) != 0 ? 1 : 0) + ((s[e + i] & 0xF0) != 0 ? 1 : 0);
                        }
                    }
                    seen.put(v, n);
                }
                full += n; cells++;
            }
            foreCover = cells == 0 ? 0 : (int) (full * 100 / (cells * 256));
        }
        return foreCover > 50;
    }

    // ---- BG3
    private void updateFar(int disp) {
        farOn = (disp & 0x800) != 0;
        // Leaving by a door, the game puts a copy of the door's tube on BG3 (from BG1's tiles), right behind the real one for the slide that follows. That far
        // back, a sliver of it stood beside the tube from TILT and LOW (0.32).
        if (iw16(Gba.SUB_MODE1) == Gba.SUB_DOOR && ((io16(0xE) >> 2) & 3) == ((io16(0xA) >> 2) & 3)) farOn = false;
        int bld = io16(0x50), alpha = io16(0x52);
        farBlendSrc = 1; farBlendDst = 0;
        // Blended with the backdrop, unless a BG0 lies on top: then BG3 is what BG0 blends with, as it is. That goes for a BG0 that covers the room
        // (water, fog, the labs' red light). One that covers a few spots leaves BG3 blended everywhere else (0.29: the roots in front of the reactor, Main
        // Deck 49, had taken away the red glow behind the whole room).
        if (((bld >> 6) & 3) == 1 && (bld & 8) != 0 && (bld & 0x2000) != 0 && !((sheetOn || fore.on && foreCovers()) && (bld & 1) != 0)) {
            farBlendSrc = Math.min(16, alpha & 31) / 16f; farBlendDst = Math.min(16, (alpha >> 8) & 31) / 16f;
        }
        if (!farOn) return;
        int cnt = io16(0xE), sb = (cnt >> 8) & 31, cb = (cnt >> 2) & 3, size = cnt >> 14;
        int mw = (size & 1) != 0 ? 64 : 32, mh = (size & 2) != 0 ? 64 : 32;
        long key = mapKey(sb, cb, mw, mh);
        if (key != farKey) {
            farKey = key;
            paintMap(farTex, sb, cb, mw, mh);
            farChanged = true;
        }
        // One texel = one screen pixel seen from the straight-on camera, however far back it is: it stays locked to the 2D picture's BG3
        float camD = (float) (80 / Math.tan(Math.toRadians(16))) + Z_FRONT;
        float k = (camD - FAR_Z) / camD;
        farScale = k;
        float span = 2048;                                        // far past anything a camera can see; the texture repeats
        float cx = camX + 120 + farOx, cy = -(camY + 80) + farOy;
        float hw = span / 2 * k;
        float h = (io16(0x1C) & 511) + 120, v = (io16(0x1E) & 511) + 80, IF = 1f / FAR_TEX;
        float u0 = (h - span / 2) * IF, u1 = (h + span / 2) * IF, v0 = (v - span / 2) * IF, v1 = (v + span / 2) * IF;
        // The original scroll register already includes 2D camera parallax.
        // In perspective the plane distance supplies that parallax instead.
        // Subtract only the camera component, preserving authored auto-scroll.
        int scroll = iw8(Gba.ROOM_ENTRY + 6);
        if (!elevator && area <= 6 && scroll != 0) {
            int dx = scroll == 1 || scroll == 3 || scroll == 5 ? 2 : scroll == 9 ? 4 : scroll == 2 ? 0 : 1;
            int dy = scroll == 2 || scroll == 3 || scroll == 4 ? 2 :
                     scroll == 5 || scroll == 6 || scroll == 10 ? 1 : 0;
            if (dx != 0) {
                int auto = ((io16(0x1C) - (iw16(0x03001230) >> 2) + 256) & 511) - 256;
                float anchor = (roomW * 16 - 240) * .5f;
                float center = anchor / dx + (camX - anchor) / k + 120 + auto;
                u0 = (center - span / 2) * IF; u1 = (center + span / 2) * IF;
            }
            if (dy != 0) {
                // BG3 is where 2D has it when the camera is at the room's middle. Main Deck 69's windows are all on its top floor (camera at 32): lined up
                // at the middle of its three floors, BG3 sat 54 rows off there, and the jungle's plain green foot filled the glass (0.29).
                float anchor = area == 0 && room == 69 ? 32 : (roomH * 16 - 160) * .5f;
                float center = anchor / dy + (camY - anchor) / k + 80 - 32;
                v0 = (center - span / 2) * IF; v1 = (center + span / 2) * IF;
            }
        }
        int n = 0; float[] q = farQuad;
        float[][] c = { { cx - hw, cy - hw, u0, v1 }, { cx + hw, cy - hw, u1, v1 }, { cx + hw, cy + hw, u1, v0 },
                        { cx - hw, cy - hw, u0, v1 }, { cx + hw, cy + hw, u1, v0 }, { cx - hw, cy + hw, u0, v0 } };
        for (float[] p : c) { q[n] = p[0]; q[n + 1] = p[1]; q[n + 2] = FAR_Z; q[n + 3] = p[2]; q[n + 4] = p[3]; q[n + 5] = 1; q[n + 6] = 2; n += 7; }
    }

    /** Changes when the map or any tile it uses does. Tiles run on past their char block (the dim rooms' dark tile is 0x1BC0 into the next one), so
     *  sampling the char block would miss them. */
    private final int[] tileSeen = new int[1024];
    private int tileStamp;
    private long mapKey(int sb, int cb, int mw, int mh) {
        long key = sb * 4L + cb * 131L + mw * 977L + mh * 7919L;
        tileStamp++;
        int base = VRAM + sb * 0x800, end = Math.min(base + mw * mh * 2, VRAM + 0x10000);
        for (int o = base; o < end; o += 2) {
            int e = u16(o), t = e & 0x3FF;
            key = key * 31 + e;
            if (tileSeen[t] != tileStamp) {
                tileSeen[t] = tileStamp;
                int src = VRAM + cb * 0x4000 + t * 32;
                if (src + 32 <= VRAM + 0x18000) for (int i = 0; i < 32; i++) key = key * 131 + s[src + i];
            }
        }
        return key;
    }

    /** A tile map in VRAM into a FAR_TEX square, repeated to fill it. True if any of it is opaque. */
    private boolean paintMap(byte[] d, int sb, int cb, int mw, int mh) {
        boolean any = false;
        for (int ty = 0; ty < FAR_TEX / 8; ty++) for (int tx = 0; tx < FAR_TEX / 8; tx++) {
            any |= paintTile(d, FAR_TEX, tx * 8, ty * 8, mapEntry(sb, mw, tx % mw, ty % mh), cb);
        }
        return any;
    }
    /** A cell of a tile map mw cells wide in VRAM, from screen block sb on. */
    private int mapEntry(int sb, int mw, int mx, int my) {
        int blk = sb;
        if (mx >= 32) { blk += 1; mx -= 32; }
        if (my >= 32) { blk += mw == 64 ? 2 : 1; my -= 32; }
        return u16(VRAM + blk * 0x800 + (my * 32 + mx) * 2);
    }
    /** The tile a map's cell e names, into d (size pixels wide) at ox, oy. True if any of it is opaque. */
    private boolean paintTile(byte[] d, int size, int ox, int oy, int e, int cb) {
        boolean any = false;
        int t = e & 0x3FF, pb = (e >> 12) & 15, src = VRAM + cb * 0x4000 + t * 32;
        boolean hf = (e & 0x400) != 0, vf2 = (e & 0x800) != 0;
        for (int y = 0; y < 8; y++) {
            int sy = vf2 ? 7 - y : y, row = (oy + y) * size + ox;
            for (int x = 0; x < 8; x++) {
                int sx = hf ? 7 - x : x, b = src + sy * 4 + (sx >> 1);
                int px = b < VRAM + 0x18000 ? (s[b] >> ((sx & 1) * 4)) & 15 : 0;
                if (px != 0) any = true;
                d[row + x] = (byte) (px == 0 ? 0 : pb * 16 + px);
            }
        }
        return any;
    }

    // ---- BG0 as a tile map in VRAM (Room's LZ77 BG0: water, snow, fog, the dark rooms' mask). It has its own scroll and repeats, which is right on
    // the GBA's screen but not past it, so each kind goes on in its own way.
    private static final int PROP_RLE = 0x10, PROP_LZ77 = 0x40, PROP_DARK = 0x43, PROP_SA_X = 0x44, PROP_DIM = 0x45;
    private long sheetKey;
    private boolean sheetAny, sheetWater, sheetTall;
    private int sheetProp, sheetW, sheetH;
    private void updateSheet(int disp) {
        sheetOn = false;
        if ((disp & 0x100) == 0 || fore.on) return;
        int cnt = io16(8), sb = (cnt >> 8) & 31, cb = (cnt >> 2) & 3, size = cnt >> 14;
        sheetProp = iw8(Gba.ROOM_ENTRY + 1);
        // Water: the game turns the map's height off while the surface is off the top of the screen, but the map is still there
        sheetWater = (sheetProp & PROP_LZ77) != 0 && iw16(Gba.ROOM_ENTRY + 18) != 0xFFFF;
        if (sheetWater) size = iw8(Gba.ROOM_ENTRY + 24) & 3;
        sheetTall = (size & 2) != 0;
        int mw = (size & 1) != 0 ? 64 : 32, mh = sheetTall ? 64 : 32;
        long key = mapKey(sb, cb, mw, mh);
        if (key != sheetKey) {
            sheetKey = key;
            sheetAny = paintMap(sheetTex, sb, cb, mw, mh);
            sheetChanged = true;
        }
        sheetW = mw * 8; sheetH = mh * 8;
        sheetOn = sheetAny;
    }
    /** The room's liquid, by the game's own effect and height (Fx3D). A tile map's surface goes up and down with its scroll; one of blocks stays put. */
    private float waterY;
    private void readLiquid() {
        int fx = iw8(Gba.ROOM_ENTRY + 16), ey = iw16(Gba.ROOM_ENTRY + 18);
        if (fx < 1 || fx > 4 || ey == 0xFFFF || ey < 4 || foreSlot != 1 || !(fore.on || sheetOn && sheetWater)) return;
        liquid = fx;
        liquidY = sheetOn ? -waterY : -(ey / 4 + 2);
    }
    private int nSh;
    /** x0..x1, y0..y1 in room pixels (y down) on the sheet's plane; texels u0, v0 at the corner, tu, tv per pixel. */
    private void sheetRect(float x0, float y0, float x1, float y1, float u0, float v0, float tu, float tv) {
        if (x1 <= x0 || y1 <= y0 || nSh + 6 * STRIDE > sheet.length) return;
        float u1 = u0 + (x1 - x0) * tu, v1 = v0 + (y1 - y0) * tv, I = 1f / FAR_TEX, z = foreZ, k = foreKind;
        float[][] c = { { x0, y1, u0, v1 }, { x1, y1, u1, v1 }, { x1, y0, u1, v0 }, { x0, y1, u0, v1 }, { x1, y0, u1, v0 }, { x0, y0, u0, v0 } };
        for (float[] p : c) { float[] q = sheet; int n = nSh; q[n] = p[0]; q[n + 1] = -p[1]; q[n + 2] = z; q[n + 3] = p[2] * I; q[n + 4] = p[3] * I; q[n + 5] = 1; q[n + 6] = k; nSh = n + STRIDE; }
    }
    private void buildSheet() {
        nSh = 0; nSheet = nTop = 0;
        if (!sheetOn) return;
        float xa = camX + 120 - reachL - 64, xb = camX + 120 + reachR + 64, ya = camY + 80 - reachT - 64, yb = camY + 80 + reachB + 64;
        int h = io16(0x10) & 511, v = io16(0x12) & 511;
        if (sheetWater) {
            // The surface line is the map's last row and the body its first 32, which repeat without a seam. Under that it's water all the way down.
            int ey = iw16(Gba.ROOM_ENTRY + 18) / 4, S = camY - v, period = sheetTall ? 512 : 256;
            S += period * Math.round((ey - S) / (float) period);
            if (ey - camY > 256) S = ey;                          // the game stops following it this far down
            waterY = S - 6;
            float u0 = xa - camX + h;
            if (sheetTall) sheetRect(xa, Math.max(ya, S - 8), xb, Math.min(yb, S), u0, Math.max(ya, S - 8) - S + FAR_TEX, 1, 1);
            for (int y = S; y < yb; y += 256) {
                float y0 = Math.max(y, ya), y1 = Math.min(y + 256, yb);
                sheetRect(xa, y0, xb, y1, u0, y0 - y, 1, 1);
            }
            nSheet = nSh / STRIDE;
            // its top, back to the far side of the walls, for the cameras that look down on it
            if (foreSlot == 1 && S - 8 > ya && S - 8 < yb) {
                float y = S - 6, z0 = foreZ, z1 = Z_BACK - MID_GAP - MID_DEPTH, I = 1f / FAR_TEX, a0 = u0 * I, a1 = (u0 + xb - xa) * I, b0 = 0, b1 = 64 * I;
                float[][] c = { { xa, z0, a0, b1 }, { xb, z0, a1, b1 }, { xb, z1, a1, b0 }, { xa, z0, a0, b1 }, { xb, z1, a1, b0 }, { xa, z1, a0, b0 } };
                for (float[] p : c) { float[] q = sheet; int n = nSh; q[n] = p[0]; q[n + 1] = -y; q[n + 2] = p[1]; q[n + 3] = p[2]; q[n + 4] = p[3]; q[n + 5] = 1; q[n + 6] = 2; nSh = n + STRIDE; }
                nTop = 6;
            }
            return;
        }
        if (sheetProp == PROP_DARK || sheetProp == PROP_SA_X || sheetProp == PROP_DIM) {
            // A mask with the spotlight at the map's corner: one spotlight, nearest the screen, and past it the mask's own darkness
            float ox = camX - h, oy = camY - v;
            ox += sheetW * Math.round((camX + 120 - ox) / sheetW);
            oy += sheetH * Math.round((camY + 80 - oy) / sheetH);
            float wx0 = ox - sheetW / 2f, wx1 = ox + sheetW / 2f, wy0 = oy - sheetH / 2f, wy1 = oy + sheetH / 2f;
            float cu = sheetW / 2f + 0.5f, cv = sheetH / 2f + 0.5f;
            sheetRect(Math.max(xa, wx0), Math.max(ya, wy0), Math.min(xb, wx1), Math.min(yb, wy1), Math.max(xa, wx0) - ox + FAR_TEX, Math.max(ya, wy0) - oy + FAR_TEX, 1, 1);
            sheetRect(xa, ya, xb, Math.min(yb, wy0), cu, cv, 0, 0);
            sheetRect(xa, Math.max(ya, wy1), xb, yb, cu, cv, 0, 0);
            sheetRect(xa, Math.max(ya, wy0), Math.min(xb, wx0), Math.min(yb, wy1), cu, cv, 0, 0);
            sheetRect(Math.max(xa, wx1), Math.max(ya, wy0), xb, Math.min(yb, wy1), cu, cv, 0, 0);
        } else {
            sheetRect(xa, ya, xb, yb, xa - camX + h, ya - camY + v, 1, 1);    // snow, fog: as the GBA repeats it
        }
        nSheet = nSh / STRIDE;
    }

    /** BG2 first in the blend (BLDCNT): see-through over what's behind it. */
    private void readMidBlend() {
        int bld = io16(0x50), alpha = io16(0x52);
        midSrc = 1; midDst = 0;
        if (((bld >> 6) & 3) == 1 && (bld & 4) != 0) {
            midSrc = Math.min(16, alpha & 31) / 16f; midDst = Math.min(16, (alpha >> 8) & 31) / 16f;
        }
    }

    // ---- The gradient rooms (HazeCalculateGradient): palette row 14 is spread over the screen's rows and written to the backdrop on every line, so
    // what palette RAM holds at the end of a frame is only the last line's. Taken as the backdrop's one colour, it flooded these rooms bright red.
    private final byte[] skyPrev = new byte[256 * 4];
    private void buildSky() {
        int fx = iw8(Gba.ROOM_ENTRY + 16);
        skyGrad = fx == 9 || fx == 10 || fx == 16;
        if (!skyGrad) return;
        int row = PAL + 14 * 32;
        for (int i = 0; i < 256; i++) {
            int c;
            if (i < 5) c = u16(row);
            else if (i >= 155) c = u16(row + 30);
            else {
                int seg = (i - 5) / 10, j = (i - 5) % 10, a0 = u16(row + seg * 2), a1 = u16(row + seg * 2 + 2);
                c = gradStep(a0 & 31, a1 & 31, j) | gradStep((a0 >> 5) & 31, (a1 >> 5) & 31, j) << 5 | gradStep((a0 >> 10) & 31, (a1 >> 10) & 31, j) << 10;
            }
            int v = abgr(c, 255);
            if (skyDim < 1) {
                int r = (int) ((v & 255) * skyDim), g = (int) (((v >> 8) & 255) * skyDim), b = (int) (((v >> 16) & 255) * skyDim);
                v = 255 << 24 | b << 16 | g << 8 | r;
            }
            if (fadeA > 0) {
                float f = fadeR * 255, A = fadeA;
                int r = (int) ((v & 255) + (f - (v & 255)) * A), g = (int) (((v >> 8) & 255) + (f - ((v >> 8) & 255)) * A), b = (int) (((v >> 16) & 255) + (f - ((v >> 16) & 255)) * A);
                v = 255 << 24 | b << 16 | g << 8 | r;
            }
            put(skyTex, i * 4, v);
        }
        if (!Arrays.equals(skyTex, skyPrev)) { System.arraycopy(skyTex, 0, skyPrev, 0, skyTex.length); skyChanged = true; }
    }
    private static int gradStep(int base, int next, int j) {
        int d = next - base;
        return (j * (d / 10) + base + (d % 10 * j) / 10 + (d % 100 * j) / 100) & 31;
    }

    // From the game's own RAM, her middle (the position is her feet), eased so a door or a morph doesn't jerk the light about.
    private boolean lightSnap = true;
    private void updateLight() {
        float tx = iw16(Gba.SAMUS + 22) >> 2, ty = -((iw16(Gba.SAMUS + 24) >> 2) - 20);
        float k = lightSnap ? 1 : 0.35f;
        lightX += (tx - lightX) * k; lightY += (ty - lightY) * k;
        lightSnap = false;
    }

    private void readFade() {
        int bld = io16(0x50), mode = (bld >> 6) & 3, y = Math.min(16, io16(0x54) & 31);
        fadeA = 0;
        if ((mode == 2 || mode == 3) && y > 0 && (bld & 2) != 0) {
            fadeA = y / 16f; fadeR = fadeG = fadeB = mode == 2 ? 1 : 0;
        }
    }

    // ---- sprites
    private void dv(float x, float y, float z, float u, float v, float sh, float kind) {
        if (nDyn + STRIDE > dyn.length) dyn = Arrays.copyOf(dyn, dyn.length * 2);
        float[] t = dyn; int n = nDyn;
        t[n] = x; t[n + 1] = y; t[n + 2] = z; t[n + 3] = u; t[n + 4] = v; t[n + 5] = sh; t[n + 6] = kind;
        nDyn = n + STRIDE;
    }
    /** A sprite's front: into faceBuf, kept apart from the sides until the group ends. */
    private void fv(float x, float y, float z, float u, float v, float sh, float kind) {
        if (nFace + STRIDE > faceBuf.length) faceBuf = Arrays.copyOf(faceBuf, faceBuf.length * 2);
        float[] t = faceBuf; int n = nFace;
        t[n] = x; t[n + 1] = y; t[n + 2] = z; t[n + 3] = u; t[n + 4] = v; t[n + 5] = sh; t[n + 6] = kind;
        nFace = n + STRIDE;
    }
    /** Ends a group: its fronts go after its sides. Returns the vertex where the fronts start. */
    private int flushFaces() {
        int start = nDyn / STRIDE;
        while (nDyn + nFace > dyn.length) dyn = Arrays.copyOf(dyn, dyn.length * 2);
        System.arraycopy(faceBuf, 0, dyn, nDyn, nFace);
        nDyn += nFace; nFace = 0;
        return start;
    }
    private static final float AS = 1f / ATLAS;
    private boolean alloc(int iw, int ih) {
        if (ax + iw + 1 > ATLAS) { ax = 0; ay += rowH + 1; rowH = 0; }
        if (ay + ih + 1 > ATLAS) return false;
        allocX = ax; allocY = ay;
        ax += iw + 1; if (ih > rowH) rowH = ih;
        return true;
    }
    private static final int[][] OBJ_SIZES = { {8, 8}, {16, 16}, {32, 32}, {64, 64}, {16, 8}, {32, 8}, {32, 16}, {64, 32}, {8, 16}, {8, 32}, {16, 32}, {32, 64} };

    /** RGBA of one OAM entry (no flips when affine) into img; stride w. */
    private void spriteImg(int w, int h, int tile, int palBank, boolean bpp8, boolean hf, boolean vf2, boolean map1d) {
        int tw = w / 8;
        for (int yy = 0; yy < h; yy++) for (int xx = 0; xx < w; xx++) {
            int px = hf ? w - 1 - xx : xx, py = vf2 ? h - 1 - yy : yy, c;
            if (bpp8) {
                int t = map1d ? tile + (py >> 3) * tw * 2 + (px >> 3) * 2 : (tile & ~1) + (py >> 3) * 32 + (px >> 3) * 2;
                int o = VRAM + 0x10000 + (t & 0x3FF) * 32 + (py & 7) * 8 + (px & 7);
                int v = o < VRAM + 0x18000 ? s[o] & 255 : 0;
                c = v == 0 ? 0 : rgba[256 + v] | 0xFF000000;
            } else {
                int t = map1d ? tile + (py >> 3) * tw + (px >> 3) : tile + (py >> 3) * 32 + (px >> 3);
                int o = VRAM + 0x10000 + (t & 0x3FF) * 32 + (py & 7) * 4 + ((px & 7) >> 1);
                int v = o < VRAM + 0x18000 ? (s[o] >> ((px & 1) * 4)) & 15 : 0;
                c = v == 0 ? 0 : rgba[256 + palBank * 16 + v];
            }
            img[yy * w + xx] = c;
        }
    }
    private float ma, mb, mc, md, mcx, mcy; private boolean aff;
    private float px(float i, float j, int w, int h, int x) { return aff ? mcx + ma * (i - w / 2f) + mb * (j - h / 2f) : x + i; }
    private float py(float i, float j, int w, int h, int y) { return aff ? mcy + mc * (i - w / 2f) + md * (j - h / 2f) : y + j; }

    /** The sprites the game paints onto BG2's wall: the elevator rooms' flashing sector numbers (PSPRITE_BIG_FLASHING_NUMBER, PSPRITE_FLASHING_NUMBER),
     *  each a glow over a number in BG2's art. On the front plane like every other sprite, they floated 34 units in front of the number they light
     *  up, seen as it pulsates in an elevator room. Found by sprite id in gSpriteData,
     *  then their OAM by the gfx slot their tiles come from (a spriteset slot is one sprite's: 64 tiles from 0x200 + slot * 64).
     *  And a navigation room's screen as it goes on and off (0.32, secondary sprite 0x09: a dark panel and a white line over BG2's screen, 64 x 40 round its place). It
     *  shares its slot with the console in front of it, so it's told by lying wholly on the screen. */
    private static final int SPR_BIG_NUMBER = 0xB0, SPR_NUMBER = 0xB1, SPR_CONSOLE = 0x19, SPR_SCREEN = 0x09;
    private static final float Z_WALL = Z_BACK - MID_GAP + 0.5f;
    private int wallSlots, screenX, screenY, screenSlot;             // screenSlot: -1 when no screen is going on or off
    /** The first live sprite with this id, as its address, or -1. Secondary sprites (parts of another) have ids of their own. */
    private int spriteLive(int id, boolean part) {
        for (int i = 0; i < 24; i++) { int b = Gba.SPRITES + i * 0x38; if ((iw16(b) & 1) != 0 && (iw8(b + 0x34) & 0x80) != 0 == part && iw8(b + 0x1D) == id) return b; }
        return -1;
    }
    private void findSpriteSlots() {
        int scr = spriteLive(SPR_SCREEN, true);
        screenSlot = scr < 0 ? -1 : iw8(scr + 0x1F) & 7;
        if (scr >= 0) { screenX = iw16(scr + 4) >> 2; screenY = iw16(scr + 2) >> 2; }
        wallSlots = 0;
        for (int i = 0; i < 24; i++) {
            int b = Gba.SPRITES + i * 0x38;
            if ((iw16(b) & 1) == 0) continue;
            int id = iw8(b + 0x1D);
            if (id == SPR_BIG_NUMBER || id == SPR_NUMBER) wallSlots |= 1 << (iw8(b + 0x1F) & 7);
        }
    }
    private boolean wallTile(int tile) { int g = tile - 0x200; return g >= 0 && ((wallSlots >> (g >> 6)) & 1) != 0; }
    /** Part of the screen going on or off: x, y, w, h in room pixels. Its art runs on into the next slot. */
    private boolean onScreen(int tile, int x, int y, int w, int h) {
        int g = (tile - 0x200 >> 6) - screenSlot;
        return screenSlot >= 0 && (g == 0 || g == 1) && x >= screenX - 32 && x + w <= screenX + 32 && y >= screenY - 20 && y + h <= screenY + 20;
    }

    // A fan remains live in gSpriteData even after the GBA culls its OAM.
    // Use its current ROM frame and linked parts at the pipe face. Never cache
    // an on-screen picture: players can enter from the opposite side.
    private int fanSlot = -1, fanX, fanY;
    private void drawFan(boolean map1d) {
        fanSlot = -1;
        if (!pipeRoom() || !mid.on) return;
        int owner = -1;
        for (int i = 0; i < 24; i++) {
            int b = Gba.SPRITES + i * 56, id = iw8(b + 29);
            if ((iw16(b) & 1) == 0 || (iw8(b + 52) & 128) != 0 || id < 0x2C || id > 0x30) continue;
            owner = i;
            fanX = iw16(b + 4) >> 2; fanY = iw16(b + 2) >> 2;
            break;
        }
        if (owner < 0) return;
        aff = false;
        // SpriteDraw submits the lowest draw order first. Back-to-front here.
        for (int order = 12; order >= 1; order--) for (int i = 23; i >= 0; i--) {
            int b = Gba.SPRITES + i * 56, status = iw16(b);
            if ((status & 5) != 1 || iw8(b + 34) != order) continue;
            if (i != owner && (iw8(b + 35) != owner ||
                    ((iw8(b + 52) & 128) == 0 && iw8(b + 29) != 0x2B))) continue;
            int table = (iw16(b + 24) | iw16(b + 26) << 16) - 0x08000000;
            int entry = table + 8 * iw16(b + 22);
            if (table < 0 || entry < 0 || entry > rom.length - 8) continue;
            int framePtr = (u16rom(entry) | u16rom(entry + 2) << 16) - 0x08000000;
            int parts = u16rom(framePtr);
            if (parts < 1 || parts > 64 || framePtr < 0 || framePtr > rom.length - 2 - parts * 6) continue;
            int slot = iw8(b + 31) & 7;
            if (i == owner) fanSlot = slot;
            boolean flipH = (status & 64) != 0, flipV = (status & 256) != 0;
            for (int j = parts - 1; j >= 0; j--) {
                int off = framePtr + 2 + j * 6;
                int a0 = u16rom(off), a1 = u16rom(off + 2), a2 = u16rom(off + 4);
                if ((a0 >> 14) == 3) continue;
                int[] sz = OBJ_SIZES[(a0 >> 14) * 4 + (a1 >> 14)];
                int w = sz[0], h = sz[1], dx = (a1 << 23) >> 23, dy = (byte) a0;
                int x = (iw16(b + 4) >> 2) + (flipH ? -dx - w : dx);
                int y = (iw16(b + 2) >> 2) + (flipV ? -dy - h : dy);
                int tile = (a2 + slot * 64) & 1023, bank = ((a2 >> 12) + slot + iw8(b + 32)) & 15;
                if (!alloc(w, h)) continue;
                spriteImg(w, h, tile, bank, false, flipH ^ ((a1 & 4096) != 0), flipV ^ ((a1 & 8192) != 0), map1d);
                for (int v = 0; v < h; v++) for (int u = 0; u < w; u++)
                    put(atlas, ((allocY + v) * ATLAS + allocX + u) * 4, img[v * w + u]);
                flat(w, h, x, y, Z_WALL);
            }
        }
    }
    private boolean fanPart(int tile, int x, int y) {
        int local = tile - 512 - fanSlot * 64;
        return fanSlot >= 0 && local >= 0 && local < 192 &&
               Math.abs(camX + x - fanX) <= 48 && Math.abs(camY + y - fanY) <= 48;
    }

    // ---- the frame's sprites, in the game's order (0.26)
    /** OAM with true places, and among them the sprites the game left out of it. Fusion draws a sprite only within its own few pixels of the GBA's 240x160
     *  (SpriteCheckOnScreen: 16 at the sides for the eye on an eye door), so in this wider view enemies and eyes came in at the old screen's edge. A sprite
     *  that's left out still lives in gSpriteData, with its place, frame and tiles, so it's drawn here as SpriteDraw would. OAM's own places wrap at 512
     *  and 256: everything past x 240 used to be taken for the left side, and big sprites lost their right-hand parts there.
     *  obX, obY are from the picture's corner; obM is a turned sprite's pa, pb, pc, pd. obHud: on the flat HUD, not in the room. That was once every entry of
     *  priority 0 but a list of known fronts. Where BG1 has priority 0 the enemies and the eyes have it too, so they were flat, out of place from any
     *  camera but TILT and cut at 240x160. Now it's by owner: the game's own HUD entries, sprites at a fixed place (area names, messages), the escape clock. */
    private static final int MAX_OB = 640, FAR_AREA = 100000;
    /** For the tests (SpriteListTest): sprites found in OAM, sprites that should be there and aren't, and parts drawn that OAM doesn't have. */
    int obFound, obLost, obFar;
    int nOb; private int obUsed, farArea, obNext;
    final int[] obX = new int[MAX_OB], obY = new int[MAX_OB], ob0 = new int[MAX_OB], ob1 = new int[MAX_OB], ob2 = new int[MAX_OB];
    private final float[] obM = new float[MAX_OB * 4];
    final boolean[] obHud = new boolean[MAX_OB];
    /** HudDrawOam's tiles, and the escape clock's digits. */
    private boolean hudTile(int a2) {
        int t = a2 & 0x3FF, p = a2 >> 12;
        return !elevator && (p == 3 && t >= 0x50 && t < 0x60 || p == 6 && (t == 0xC5 || t == 0xC6 || t == 0xDC) || p == 15 && t >= 0x3C0);
    }
    private int seeL, seeR, seeT, seeB;                            // what a sprite has to touch to be drawn, from the picture's corner
    /** One sprite's parts as SpriteDraw or ProjectileDraw makes them. */
    private int nSim; private final int[] siX = new int[64], siY = new int[64], si0 = new int[64], si1 = new int[64], si2 = new int[64];
    private final float[] siM = new float[4];

    private int was32(int a) { return was16(a) | was16(a + 2) << 16; }
    /** The frame an animation table is at: the place of its part count in the ROM, or -1. */
    private int romFrame(int table, int frame) {
        int e = table - 0x08000000 + frame * 8;
        if (table < 0x08000000 || e < 0 || e > rom.length - 8) return -1;
        int f = (u16rom(e) | u16rom(e + 2) << 16) - 0x08000000;
        if (f < 0 || f > rom.length - 2) return -1;
        int n = u16rom(f);
        return n < 1 || n > 64 || f + 2 + n * 6 > rom.length ? -1 : f;
    }
    /** SpriteDraw for slot i of gSpriteData. False if it has nothing to draw. */
    private boolean simSprite(int i) {
        int b = Gba.SPRITES + i * 0x38, st = was16(b), f = romFrame(was32(b + 0x18), was16(b + 0x16));
        if (f < 0) return false;
        int px = (was16(b + 4) >> 2) - (was16(Gba.BG1_X) >> 2), py = (was16(b + 2) >> 2) - (was16(Gba.BG1_Y) >> 2);
        if ((was8(b + 0x34) & 0x20) != 0) { px = (short) was16(b + 4); py = (short) was16(b + 2); }
        int gfx = was8(b + 0x1F), row = gfx + was8(b + 0x20), prio = was8(b + 0x21) & 3;
        if (was8(Gba.SAMUS_ON_TOP) != 0 && prio != 0) prio--;
        boolean hf = (st & 0x40) != 0, vf = (st & 0x100) != 0, whole = (st & 8) != 0, single = (st & 0x80) != 0, dbl = (st & 0x4000) != 0, mos = (st & 0x20) != 0;
        int scale = (short) was16(b + 0x12), rot = was8(b + 0x2B);
        double an = rot * Math.PI / 128;
        int cos = (int) Math.round(Math.cos(an) * 256), sin = (int) Math.round(Math.sin(an) * 256);
        nSim = u16rom(f);
        for (int j = 0; j < nSim; j++) {
            int a0 = u16rom(f + 2 + j * 6), a1 = u16rom(f + 4 + j * 6), a2 = u16rom(f + 6 + j * 6), x, y;
            if ((a0 >> 14) == 3) return false;
            int[] sz = OBJ_SIZES[(a0 >> 14) * 4 + (a1 >> 14)];
            int w = sz[0], h = sz[1], dx = (a1 << 23) >> 23, dy = (byte) a0;
            a2 = (a2 + gfx * 64) & 0x3FF | prio << 10 | ((a2 >> 12) + row & 15) << 12;
            if (!whole) {
                x = hf ? px - dx - w : px + dx; y = vf ? py - dy - h : py + dy;
                if (hf) a1 ^= 0x1000;
                if (vf) a1 ^= 0x2000;
                if (single) { a0 = a0 & ~0x300 | (dbl ? 0x300 : 0x100); a1 = a1 & ~0x3E00 | i << 9; }
                if (mos) a0 |= 0x1000;
            } else {
                int cx = (dx + w / 2) * scale >> 8, cy = (dy + h / 2) * scale >> 8;
                x = px + (cx * cos - cy * sin >> 8) - (dbl ? w : w / 2); y = py + (cx * sin + cy * cos >> 8) - (dbl ? h : h / 2);
                boolean pf = (a1 & 0x1000) != 0;
                if (pf) x--;
                a0 = a0 & ~0x300 | (dbl ? 0x300 : 0x100); a1 = a1 & ~0x3E00 | ((mos ? 28 : 30) + (pf ? 1 : 0)) << 9;
            }
            siX[j] = x; siY[j] = y; si0[j] = a0 & 0xFF00 | y & 255; si1[j] = a1 & 0xFE00 | x & 511; si2[j] = a2;
        }
        float inv = scale == 0 ? 1 : 256f / scale;
        siM[0] = cos / 256f * inv; siM[1] = sin / 256f * inv; siM[2] = -sin / 256f * inv; siM[3] = cos / 256f * inv;
        if (!whole && hf) { siM[0] = -siM[0]; siM[1] = -siM[1]; }
        return true;
    }
    /** ProjectileDraw for slot i of gProjectileData. */
    private boolean simShot(int i) {
        int b = Gba.SHOTS + i * 0x20, st = was8(b), f = romFrame(was32(b + 4), was16(b + 12));
        if (f < 0) return false;
        int px = (was16(b + 10) >> 2) - (was16(Gba.BG1_X) >> 2), py = (was16(b + 8) >> 2) - (was16(Gba.BG1_Y) >> 2);
        int prio = (was16(Gba.BG1_CNT) & 3) + ((st & 8) == 0 ? 1 : 0) & 3;
        boolean hf = (st & 0x40) != 0, vf = (st & 0x20) != 0;
        nSim = u16rom(f);
        for (int j = 0; j < nSim; j++) {
            int a0 = u16rom(f + 2 + j * 6), a1 = u16rom(f + 4 + j * 6), a2 = u16rom(f + 6 + j * 6);
            if ((a0 >> 14) == 3) return false;
            int[] sz = OBJ_SIZES[(a0 >> 14) * 4 + (a1 >> 14)];
            int dx = (a1 << 23) >> 23, dy = (byte) a0, x = hf ? px - dx - sz[0] : px + dx, y = vf ? py - dy - sz[1] : py + dy;
            if (hf) a1 ^= 0x1000;
            if (vf) a1 ^= 0x2000;
            siX[j] = x; siY[j] = y; si0[j] = a0 & 0xFF00 | y & 255; si1[j] = a1 & 0xFE00 | x & 511;
            si2[j] = a2 & 0x3FF | prio << 10 | ((a2 >> 12) + was8(b + 0x11) & 15) << 12;
        }
        return true;
    }
    private static int away(int d, int wrap) { d &= wrap - 1; return Math.min(d, wrap - d); }
    /** Where in OAM, from entry k on, the game put the sprite just worked out: same tiles and shapes, within a few pixels. -1: nowhere. */
    private int findSim(int k) {
        for (; k + nSim <= 128; k++) {
            int j = 0;
            for (; j < nSim; j++) {
                int o = OAM + (k + j) * 8, a0 = u16(o), a1 = u16(o + 2);
                if (u16(o + 4) != si2[j] || ((a0 ^ si0[j]) & 0xC300) != 0 || ((a1 ^ si1[j]) & 0xC000) != 0 || away(a1 - siX[j], 512) > 6 || away(a0 - siY[j], 256) > 6) break;
            }
            if (j == nSim) return k;
        }
        return -1;
    }
    private void emit(int x, int y, int a0, int a1, int a2, boolean flat) {
        if (nOb == MAX_OB) return;
        obX[nOb] = x; obY[nOb] = y; ob0[nOb] = a0; ob1[nOb] = a1; ob2[nOb] = a2; obHud[nOb] = flat && (a2 & 0xC00) == 0;
        if ((a0 & 0x300) != 0x200) obUsed++;
        nOb++;
    }
    /** OAM's own entries up to k, by the nearest reading of their places. */
    private void emitRaw(int k) {
        for (; obNext < k; obNext++) {
            int o = OAM + obNext * 8, a0 = u16(o), a1 = u16(o + 2), y = a0 & 255, x = a1 & 511;
            if ((a0 & 0x300) == 0x200 || (a0 >> 14) == 3 || a0 == 0xFF && x == 255) continue;       // the last is how the game clears an entry
            int bh = OBJ_SIZES[(a0 >> 14) * 4 + (a1 >> 14)][1] * ((a0 & 0x300) == 0x300 ? 2 : 1);
            if (x >= 376) x -= 512;
            if (y >= 208 || y + bh > 256) y -= 256;
            emit(x, y, a0, a1, u16(o + 4), hudTile(u16(o + 4)));
            if ((a0 & 0x100) != 0) oamMatrix(nOb - 1, a1);
        }
    }
    private void oamMatrix(int k, int a1) {
        int po = OAM + ((a1 >> 9) & 31) * 32;
        for (int q = 0; q < 4; q++) obM[k * 4 + q] = (short) u16(po + 6 + q * 8) / 256f;
    }
    /** The sprite just worked out: from OAM if the game drew it, else as worked out, if the view can see it and there's room in the atlas. */
    private void place(boolean drawn, boolean pfMatrix, boolean fixed) {
        if (drawn) {
            int k = findSim(obNext);
            if (k < 0) { obLost++; return; }                        // not where it should be: OAM's entries are read on their own
            obFound++;
            emitRaw(k);
            for (int j = 0; j < nSim; j++, obNext++) {
                int o = OAM + obNext * 8, a0 = u16(o), a1 = u16(o + 2);
                int x = siX[j] + (((a1 - siX[j]) << 23) >> 23), y = siY[j] + (byte) (a0 - siY[j]);
                emit(x, y, a0, a1, u16(o + 4), fixed);
                if ((a0 & 0x100) != 0) oamMatrix(nOb - 1, a1);
            }
            return;
        }
        for (int j = 0; j < nSim; j++) {
            int[] sz = OBJ_SIZES[(si0[j] >> 14) * 4 + (si1[j] >> 14)];
            int d = (si0[j] & 0x300) == 0x300 ? 2 : 1;
            if (siX[j] + sz[0] * d <= seeL || siX[j] >= seeR || siY[j] + sz[1] * d <= seeT || siY[j] >= seeB) continue;
            if (farArea + sz[0] * sz[1] > FAR_AREA) return;
            farArea += sz[0] * sz[1]; obFar++;
            emit(siX[j], siY[j], si0[j], si1[j], si2[j], false);
            boolean flip = pfMatrix && (si1[j] >> 9 & 1) != 0;       // matrix 29 or 31: the turned sprite's mirrored parts
            for (int q = 0; q < 4 && nOb > 0; q++) obM[(nOb - 1) * 4 + q] = flip && q < 2 ? -siM[q] : siM[q];
        }
    }
    /** The sprites of gSpriteData with draw orders first..last, high (HIGH_PRIORITY) or not, as unk_eb04, SpriteDrawAll and unk_ec38 go through them. */
    private void placeSprites(int first, int last, int high) {
        for (int order = first; order <= last; order++) for (int i = 0; i < 24; i++) {
            int b = Gba.SPRITES + i * 0x38, st = was16(b);
            if (was8(b + 0x22) != order || (st & 0x2015) != (1 | high)) continue;                      // exists, not NOT_DRAWN, not HIDDEN
            boolean drawn = (st & 2) != 0;
            if (!drawn && ((was8(b + 0x34) & 0x20) != 0 || was8(b + 0x24) == 0                          // kept off on purpose; not set up yet
                    || was16(b + 4) >> 6 >= roomW || was16(b + 2) >> 6 >= roomH)) continue;            // waiting outside the room
            if (simSprite(i)) place(drawn, (st & 8) != 0, (was8(b + 0x34) & 0x20) != 0);
        }
    }
    private void placeShots(int low) {
        for (int i = 0; i < 16; i++) {
            int st = was8(Gba.SHOTS + i * 0x20);
            if ((st & 0x85) == (1 | low) && simShot(i)) place((st & 2) != 0, false, false);
        }
    }
    private void listSprites() {
        nOb = obUsed = farArea = obNext = obFound = obLost = obFar = 0;
        seeL = Math.min(-48, 120 - reachL); seeR = Math.max(288, 120 + reachR); seeT = Math.min(-48, 80 - reachT); seeB = Math.max(208, 80 + reachB);
        int sub = was16(Gba.SUB_MODE1);
        // the sub modes that draw them (InGameMainLoop), and no SA-X elevator scene
        if (rom != null && !passage && was16(Gba.MAIN_MODE) == Gba.MODE_IN_GAME && (sub >= 1 && sub <= 3 || sub == 6) && was8(0x0300147C) == 0) {
            if (sub == Gba.SUB_PLAYING) { placeSprites(1, 8, 0x10); placeShots(0); }
            placeSprites(1, 8, 0);
            // Samus is next. Everything of hers goes ahead of what the game draws after her
            int after = 128;
            find:
            for (int order = 9; order <= 16; order++) for (int i = 0; i < 24; i++) {
                int b = Gba.SPRITES + i * 0x38;
                if (was8(b + 0x22) == order && (was16(b) & 0x2017) == 3 && simSprite(i)) { int k = findSim(obNext); if (k >= 0) { after = k; break find; } }
            }
            if (after == 128 && sub == Gba.SUB_PLAYING) for (int i = 0; i < 16; i++)
                if ((was8(Gba.SHOTS + i * 0x20) & 0x87) == 0x83 && simShot(i)) { int k = findSim(obNext); if (k >= 0) { after = k; break; } }
            emitRaw(after);
            placeSprites(9, 16, 0);
            if (sub == Gba.SUB_PLAYING) placeShots(0x80);
        }
        emitRaw(128);
    }

    private void buildSprites() {
        nDyn = 0; ax = ay = rowH = 0;
        Arrays.fill(atlas, 0, Math.min(atlas.length, (atlasH + 2) * ATLAS * 4), (byte) 0);
        int disp = io16(0); boolean map1d = (disp & 0x40) != 0;
        int mainPrio = io16(0xA) & 3, midPrio = mid.on ? io16(0xC) & 3 : 4;
        findSpriteSlots();
        // In the game's order, back to front: priority, then OAM index. Each sprite a little nearer than the last: on one plane, which of two
        // overlapping sprites won came down to rounding once the camera turned (Zero Mission Dual 0.4: Deorem's eye showed through its eyelids).
        listSprites();
        float zs = Z_FRONT + 0.05f, step = obUsed <= 128 ? SPRITE_STEP : 1f / obUsed;
        nWall = nDeep = nBehind = 0; nFace = 0;
        drawFan(map1d);
        for (int pass = -2; pass < 2; pass++) {
        if (pass == -1) nWall = nDyn / STRIDE;
        if (pass == 0) { fDeep = flushFaces(); nDeep = nDyn / STRIDE; if (foreSlot != 1) continue; }
        if (pass == 1) { fBehind = flushFaces(); nBehind = nDyn / STRIDE; }
        if (pass == -2 && wallSlots == 0 && screenSlot < 0) continue;
        for (int pr = 3; pr >= 0; pr--)
        for (int k = nOb - 1; k >= 0; k--) {
            int a0 = ob0[k], a1 = ob1[k], a2 = ob2[k];
            int prio = (a2 >> 10) & 3, mode = (a0 >> 10) & 3;
            if (prio != pr || mode == 2 || obHud[k]) continue;
            int[] sz = OBJ_SIZES[(a0 >> 14) * 4 + (a1 >> 14)];
            int w = sz[0], h = sz[1], y = obY[k], x = obX[k];
            // on BG2's wall: behind BG1 and in front of BG2, as the game layers it
            boolean wallCand = mid.on && prio > mainPrio && prio <= midPrio && (wallTile(a2 & 0x3FF) || onScreen(a2 & 0x3FF, x + camX, y + camY, w, h));
            if (pass == -2 ? !wallCand : (prio > midPrio) != (pass == -1)) continue;
            if (pass >= 0 && foreSlot == 1 && (prio > forePrio) != (pass == 0)) continue;
            if (fanPart(a2 & 1023, x, y)) continue;
            aff = (a0 & 0x100) != 0;
            boolean dbl = aff && (a0 & 0x200) != 0;
            int bw = dbl ? w * 2 : w, bh = dbl ? h * 2 : h;
            if (x + bw <= seeL || y + bh <= seeT || x >= seeR || y >= seeB) continue;
            int tile = a2 & 0x3FF, pb = (a2 >> 12) & 15;
            boolean bpp8 = (a0 & 0x2000) != 0;
            spriteImg(w, h, tile, pb, bpp8, !aff && (a1 & 0x1000) != 0, !aff && (a1 & 0x2000) != 0, map1d);
            if (aff) {
                float pa = obM[k * 4], pB = obM[k * 4 + 1], pc = obM[k * 4 + 2], pd = obM[k * 4 + 3];
                float det = pa * pd - pB * pc;
                if (Math.abs(det) < 1e-4f) continue;
                ma = pd / det; mb = -pB / det; mc = -pc / det; md = pa / det;
                mcx = camX + x + bw / 2f; mcy = camY + y + bh / 2f;
            }
            if (foreWall && prio > forePrio) dimSprite(w, h, x + camX, y + camY);
            if (wallCand) {
                // Over a cell whose BG2 art BG1 holds (mainBlock), the number is on BG1's face: drawn as before.
                boolean onWall = !(promote && overPromoted(w, h, bw, bh, x + camX, y + camY));
                if (onWall != (pass == -2)) continue;
                if (onWall) {
                    if (!alloc(w, h)) continue;
                    for (int j = 0; j < h; j++) for (int i = 0; i < w; i++) put(atlas, ((allocY + j) * ATLAS + allocX + i) * 4, img[j * w + i]);
                    flat(w, h, x + camX, y + camY, Z_WALL);
                    continue;
                }
            }
            float kind = prio > mainPrio ? 5 : tile >= 0x80 && tile < 0xC0 ? 3 : 2;      // 3: her shots' tiles. Drawn as 2; Fx3D has them give light
            // In front of BG2 but behind BG1: the shader cuts it by BG1's texture, and that now holds the cells mainBlock took from BG2, which
            // the 2D picture draws behind it (Samus's feet on the hangar floor). Over such a cell, cut it here by BG1's own art instead.
            if (kind == 5 && promote && prio <= midPrio && cutByOwnBg1(w, h, bw, bh, x + camX, y + camY)) kind = 2;
            if (!alloc(w, h)) continue;
            for (int j = 0; j < h; j++) for (int i = 0; i < w; i++) put(atlas, ((allocY + j) * ATLAS + allocX + i) * 4, img[j * w + i]);
            thick(w, h, x + camX, y + camY, zs, kind);
            zs += step;
        }
        }
        fFront = flushFaces();
        nSprites = nDyn / STRIDE;
        atlasH = Math.min(ATLAS, ay + rowH + 2);
        int bytes = atlasH * ATLAS * 4;
        boolean same = true;
        for (int i = 0; i < bytes; i++) if (atlas[i] != atlasPrev[i]) { same = false; break; }
        if (!same) { System.arraycopy(atlas, 0, atlasPrev, 0, bytes); atlasChanged = true; }
    }
    /** A cell whose BG1 block mainBlock took from BG2. */
    private boolean promotedCell(int bx, int by) {
        return bx >= 0 && by >= 0 && bx < roomW && by < roomH && mainBlock(bx, by) != rawBlock(main, bx, by);
    }
    /** If the sprite (img, w x h, drawn bw x bh at wx, wy) is over a promoted cell: clears its pixels where BG1's own art is, as the shader's
     *  cut would, and says so (the caller then draws it uncut). Otherwise leaves it to the shader. */
    private boolean cutByOwnBg1(int w, int h, int bw, int bh, int wx, int wy) {
        if (!overPromoted(w, h, bw, bh, wx, wy)) return false;
        for (int j = 0; j < h; j++) for (int i = 0; i < w; i++) {
            if ((img[j * w + i] >>> 24) == 0) continue;
            int rx = (int) Math.floor(px(i + 0.5f, j + 0.5f, w, h, wx)), ry = (int) Math.floor(py(i + 0.5f, j + 0.5f, w, h, wy));
            if ((main.tex[(ry & (TEX - 1)) * TEX + (rx & (TEX - 1))] & 15) != 0 && !promotedCell(rx >> 4, ry >> 4)) img[j * w + i] = 0;
        }
        return true;
    }
    /** Whether the sprite's box (w x h drawn bw x bh at wx, wy) touches a promoted cell. */
    private boolean overPromoted(int w, int h, int bw, int bh, int wx, int wy) {
        int x0 = aff ? (int) Math.floor(mcx - bw / 2f) : wx, y0 = aff ? (int) Math.floor(mcy - bh / 2f) : wy;
        int x1 = x0 + (aff ? bw : w) - 1, y1 = y0 + (aff ? bh : h) - 1;
        for (int by = y0 >> 4; by <= y1 >> 4; by++) for (int bx = x0 >> 4; bx <= x1 >> 4; bx++) if (promotedCell(bx, by)) return true;
        return false;
    }
    /** A sprite painted on a wall: its front alone, straight into dyn (no sides, no fronts' group). */
    private void flat(int w, int h, int wx, int wy, float z) {
        float ox = allocX, oy = allocY;
        float[][] cs = { { 0, h }, { w, h }, { w, 0 }, { 0, 0 } };
        int[] ord = { 0, 1, 2, 0, 2, 3 };
        for (int q : ord) {
            float i = cs[q][0], j = cs[q][1];
            dv(px(i, j, w, h, wx), -py(i, j, w, h, wy), z, (ox + i) * AS, (oy + j) * AS, 1, 2);
        }
    }
    private void thick(int w, int h, int wx, int wy, float zs, float kind) {
        float ox = allocX, oy = allocY;
        float[][] cs = { { 0, h }, { w, h }, { w, 0 }, { 0, 0 } };
        int[] ord = { 0, 1, 2, 0, 2, 3 };
        for (int q : ord) {
            float i = cs[q][0], j = cs[q][1];
            fv(px(i, j, w, h, wx), -py(i, j, w, h, wy), zs, (ox + i) * AS, (oy + j) * AS, 1, kind);
        }
        float T = THICK;
        for (int j = 0; j < h; j++) for (int i = 0; i < w; i++) {
            if ((img[j * w + i] >>> 24) == 0) continue;
            float uu = (ox + i + 0.5f) * AS, vv = (oy + j + 0.5f) * AS;
            if (j == 0 || (img[(j - 1) * w + i] >>> 24) == 0) wall(i, j, i + 1, j, w, h, wx, wy, zs, T, uu, vv, 0.86f, kind);
            if (j == h - 1 || (img[(j + 1) * w + i] >>> 24) == 0) wall(i + 1, j + 1, i, j + 1, w, h, wx, wy, zs, T, uu, vv, 0.45f, kind);
            if (i == 0 || (img[j * w + i - 1] >>> 24) == 0) wall(i, j + 1, i, j, w, h, wx, wy, zs, T, uu, vv, 0.66f, kind);
            if (i == w - 1 || (img[j * w + i + 1] >>> 24) == 0) wall(i + 1, j, i + 1, j + 1, w, h, wx, wy, zs, T, uu, vv, 0.66f, kind);
        }
    }
    private void wall(float i0, float j0, float i1, float j1, int w, int h, int wx, int wy, float zs, float T, float u, float v, float sh, float kind) {
        float x0 = px(i0, j0, w, h, wx), y0 = -py(i0, j0, w, h, wy), x1 = px(i1, j1, w, h, wx), y1 = -py(i1, j1, w, h, wy);
        dv(x0, y0, zs, u, v, sh, kind); dv(x1, y1, zs, u, v, sh, kind); dv(x1, y1, zs - T, u, v, sh, kind);
        dv(x0, y0, zs, u, v, sh, kind); dv(x1, y1, zs - T, u, v, sh, kind); dv(x0, y0, zs - T, u, v, sh, kind);
    }

    // ---- HUD: obHud's entries, flat
    private void buildHud() {
        Arrays.fill(hud, (byte) 0);
        int disp = io16(0); boolean map1d = (disp & 0x40) != 0;
        for (int k = nOb - 1; k >= 0; k--) {
            int a0 = ob0[k], a1 = ob1[k], a2 = ob2[k];
            if (!obHud[k] || ((a0 >> 10) & 3) == 2 || (a0 & 0x100) != 0) continue;
            int[] sz = OBJ_SIZES[(a0 >> 14) * 4 + (a1 >> 14)];
            int w = sz[0], h = sz[1], y = obY[k], x = obX[k];
            if (x + w <= 0 || y + h <= 0 || x >= 240 || y >= 160) continue;
            spriteImg(w, h, a2 & 0x3FF, (a2 >> 12) & 15, (a0 & 0x2000) != 0, (a1 & 0x1000) != 0, (a1 & 0x2000) != 0, map1d);
            for (int j = 0; j < h; j++) { int sy = y + j; if (sy < 0 || sy >= 160) continue;
                for (int i = 0; i < w; i++) { int sx = x + i; if (sx < 0 || sx >= 240) continue;
                    int c = img[j * w + i]; if ((c >>> 24) != 0) put(hud, (sy * 256 + sx) * 4, c); } }
        }
        boolean same = true;
        for (int i = 0; i < hud.length; i += 4) if (hud[i] != hudPrev[i] || hud[i + 1] != hudPrev[i + 1] || hud[i + 2] != hudPrev[i + 2] || hud[i + 3] != hudPrev[i + 3]) { same = false; break; }
        if (!same) { System.arraycopy(hud, 0, hudPrev, 0, hud.length); hudChanged = true; }
    }
}
