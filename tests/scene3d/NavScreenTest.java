package com.jack.fusiondual;

import java.nio.file.*;

/** What the playthrough on the Pocket Duo found (0.32). Run after build.sh with the directory holding rom.gba and both sweeps.
 *  In every navigation room: Adam's screen going on or off (secondary sprite 0x09, put into the dump here with its OAM) lies on BG2's wall, and nothing
 *  else does; without that sprite nothing does; the light dimmed by a black BG0 between BG1 and BG2 lies there too, also in a fade, and on the front
 *  plane once it has a colour (water, sand); a sprite behind it is dimmed as the GBA blends it. In every room: BG0 lies on the wall only where it's
 *  that black; BG3 is left out as a door is left, when it holds the copy of the tube, and only then. */
public class NavScreenTest {
    static int n = 0;
    static void ok(boolean b, String what) { if (!b) throw new AssertionError(what); n++; }
    static void w16(byte[] s, int o, int v) { s[o] = (byte) v; s[o + 1] = (byte) (v >> 8); }
    static int u16(byte[] s, int o) { return (s[o] & 255) | (s[o + 1] & 255) << 8; }
    static int iw(int a) { return Scene3D.IW + (a & 0x7FFF); }
    static Scene3D scene(byte[] rom) { Scene3D s = new Scene3D(); s.rom = rom; s.romShift = Gba.romShift(rom); return s; }
    static byte[] snap(Path f) throws Exception { return SceneDump.snap(Files.readAllBytes(f)); }

    /** The screen, over the console: a free place in gSpriteData in both copies of the RAM the scene reads, and its six pieces (32 x 16) last in OAM. */
    static void screen(byte[] s, int id, boolean part, int camX, int camY) {
        int x = 0, y = 0, free = -1, slot = 0;
        for (int i = 0; i < 24; i++) {
            int b = iw(Gba.SPRITES + i * 0x38);
            if ((s[b] & 1) == 0) { if (free < 0) free = i; continue; }
            if (s[b + 0x1D] == 0x19 && (s[b + 0x34] & 0x80) == 0) { x = u16(s, b + 4); y = u16(s, b + 2) - 60 * 4; slot = s[b + 0x1F]; }
        }
        ok(free >= 0 && x > 0, "a console and a free slot");
        for (int base : new int[] { Scene3D.IW, Scene3D.IW0 }) {
            int b = base + ((Gba.SPRITES + free * 0x38) & 0x7FFF);
            for (int i = 0; i < 0x38; i++) s[b + i] = 0;
            w16(s, b, 3); w16(s, b + 2, y); w16(s, b + 4, x);
            s[b + 0x1D] = (byte) id; s[b + 0x1F] = (byte) slot; s[b + 0x22] = 12; s[b + 0x34] = (byte) (part ? 0x81 : 1);
        }
        int k = 122;
        for (int j : new int[] { -20, -4, 4 }) for (int i : new int[] { -32, 0 }) {
            int o = Scene3D.OAM + k++ * 8;
            w16(s, o, 0x4000 | ((y >> 2) - camY + j) & 255); w16(s, o + 2, 0x8000 | ((x >> 2) - camX + i) & 511);
            w16(s, o + 4, 0x200 + slot * 64 + 0x50 | 2 << 10 | 0x8000);
        }
    }
    /** The dimmed light, as Main Deck 32 has it after its talk. */
    static void bg0(byte[] s) {
        w16(s, Scene3D.IO, u16(s, Scene3D.IO) | 0x100); w16(s, Scene3D.IO + 8, 0x4005);
        s[Scene3D.IO + 0xA] &= ~3; w16(s, Scene3D.IO + 0x50, 0x3E41); w16(s, Scene3D.IO + 0x52, 0x0A06);
    }

    /** Palette colours a..b-1 divided by k, or all set to water's blue (k 0). */
    static void pal(byte[] s, int a, int b, int k) {
        for (int i = a; i < b; i++) {
            int o = Scene3D.PAL + i * 2, c = u16(s, o);
            w16(s, o, k == 0 ? 0x7E8C : (c & 31) / k | (c >> 5 & 31) / k << 5 | (c >> 10 & 31) / k << 10);
        }
    }

    public static void main(String[] a) throws Exception {
        Path dir = Paths.get(a[0]);
        byte[] rom = Files.readAllBytes(dir.resolve("rom.gba"));
        int dim = 0, doors = 0, dimmed = 0, holes = 0;
        for (String set : new String[] { "sweep", "sweep_early" }) {
            for (String r : "0_09 0_16 0_32 0_56 0_66 1_02 2_02 3_02 4_02 5_02 6_02".split(" ")) {
                Path f = dir.resolve(set + "/" + r + ".bin");
                Scene3D s = scene(rom);
                ok(s.build(snap(f)) && s.nWall == 0, f + " as it is");
                int camX = s.camX, camY = s.camY;
                for (int q = 0; q < 3; q++) {                              // the screen; another part; a main sprite with the same number
                    byte[] d = snap(f);
                    screen(d, q == 1 ? 0x0A : 9, q != 2, camX, camY);
                    d[Scene3D.IO + 0xA] = (byte) (d[Scene3D.IO + 0xA] & ~3 | 1);
                    s = scene(rom);
                    ok(s.build(d) && s.nWall == (q == 0 ? 36 : 0), f + " case " + q + ": on the wall " + s.nWall);
                }
                byte[] d = snap(f); bg0(d);
                s = scene(rom); s.build(d);
                if (!s.fore.on) continue;                                    // the sectors' own have no blocks on BG0, and never dim
                dim++; ok(s.foreWall, f + " the light on the wall");
                byte[] q = d.clone(); pal(q, 0, 256, 2); s.build(q); ok(s.foreWall, f + " half faded");
                q = d.clone(); pal(q, 0, 256, 99); s.build(q); ok(s.foreWall, f + " faded out: as it was");
                q = d.clone(); pal(q, 0xF0, 0x100, 0); s.build(q); ok(!s.foreWall, f + " a colour: on the front plane");
                q = snap(f); screen(q, 9, true, camX, camY); q[Scene3D.IO + 0xA] &= ~3; s = scene(rom); s.build(q); byte[] lit = s.atlas.clone();
                bg0(q); s = scene(rom); s.build(q); ok(s.foreWall && s.nWall == 36, f + " the screen in the dimmed room");
                int same = 0, less = 0;                                   // its six pieces come first in the atlas
                for (int y = 0; y < 16; y++) for (int x = 0; x < 6 * 32; x++) for (int c = 0; c < 3; c++) {
                    int o = (y * Scene3D.ATLAS + x) * 4 + c, was = lit[o] & 255, is = s.atlas[o] & 255;
                    if (was < 40) continue;
                    if (was == is) same++; else { less++; ok(is >= was * 10 / 16 - 1 && is <= was * 10 / 16 + 33 * 6 / 16 + 1, f + " blended: " + was + " " + is); }
                }
                ok(same + less > 0, f + " the screen has colours"); dimmed += less; holes += same;
            }
            try (DirectoryStream<Path> all = Files.newDirectoryStream(dir.resolve(set), "*.bin")) {
                for (Path f : all) {
                    Scene3D s = scene(rom);
                    byte[] d = snap(f);
                    if (!s.build(d)) continue;
                    ok(!s.foreWall, f + " BG0 as before");                    // none of the sweeps' rooms has its lights out
                    boolean far = s.farOn;
                    ok(far == ((d[Scene3D.IO + 1] & 8) != 0), f + " BG3 as the game has it");
                    w16(d, iw(Gba.SUB_MODE1), Gba.SUB_DOOR);
                    if (!s.build(d)) continue;
                    ok(s.farOn == far, f + " leaving, BG3 still the room's");
                    d[Scene3D.IO + 0xE] = (byte) (d[Scene3D.IO + 0xE] & ~12 | d[Scene3D.IO + 0xA] & 12);
                    s.build(d); ok(!s.farOn, f + " leaving, BG3 the tube's copy"); doors++;
                }
            }
        }
        ok(doors > 700, "rooms to check: " + doors);
        ok(dim == 6 && dimmed > 0, "Main Deck 16, 32 and 56 in both sweeps: " + dim + ", sprites dimmed: " + dimmed);
        System.out.println("PASS: " + n + " checks, " + dim + " dimmed rooms (" + dimmed + " sprite pixels' colours dimmed, " + holes + " not), " + doors + " rooms left by a door");
    }
}
