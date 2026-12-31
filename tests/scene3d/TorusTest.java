package com.jack.fusiondual;

import java.nio.file.*;
import java.util.*;

/** The world can be wider than the layers' 1024 px textures, so places in them get reused. Drives the camera across a room and back, at the widest
 *  reach, then compares what's built against a new Scene3D built straight at that spot: every chunk's vertices, and its art in the texture.
 *  java TorusTest rom.gba room.bin ...     -Dpad=96 -Dreach=300: with the effects' extra art past the view (0.23, Scene3D.pad) */
public class TorusTest {
    static final int R = Integer.getInteger("reach", 440), PAD = Integer.getInteger("pad", 0);
    static int u16(byte[] s, int o) { return (s[o] & 255) | (s[o + 1] & 255) << 8; }
    static void w16(byte[] s, int o, int v) { s[o] = (byte) v; s[o + 1] = (byte) (v >> 8); }
    /** The snapshot with the camera at x, y, and BG1's on-screen tile map saying so: as the game would have streamed it. */
    static byte[] at(byte[] f, byte[] rom, int x, int y, int w, int h) {
        byte[] s = f.clone();
        w16(s, Scene3D.IO + 0x14, x & 511); w16(s, Scene3D.IO + 0x16, y & 511);
        int iw = Scene3D.IW;
        w16(s, iw + (Gba.BG1_X & 0x7FFF), x << 2); w16(s, iw + (Gba.BG1_Y & 0x7FFF), y << 2);
        int cnt = u16(s, Scene3D.IO + 0xA), sb = (cnt >> 8) & 31, wide = cnt >> 14 & 1;
        int pt = (u16(s, Scene3D.TMAP) | u16(s, Scene3D.TMAP + 2) << 16) - 0x08000000;
        for (int by = y >> 4; by <= (y + 160) >> 4 && by < h; by++) for (int bx = x >> 4; bx <= (x + 240) >> 4 && bx < w; bx++) {
            int v = u16(s, Scene3D.EW + Gba.BG1_MAP - Gba.SNAP_EW + (by * w + bx) * 2);
            int off = (v & 0x8000) != 0 ? Gba.ROM_COMMON_TILEMAP + (v & 0x7FFF) * 8 : pt + v * 8;
            int e = (rom[off] & 255) | (rom[off + 1] & 255) << 8;
            int tx = (bx * 2) & (wide != 0 ? 63 : 31), ty = (by * 2) & 31, blk = sb + (tx >= 32 ? 1 : 0);
            w16(s, Scene3D.VRAM + blk * 0x800 + (ty * 32 + (tx & 31)) * 2, e);
        }
        return s;
    }
    static int compare(Scene3D a, Scene3D b, Scene3D.Layer la, Scene3D.Layer lb, String what) {
        int bad = 0;
        Map<Integer, Scene3D.Chunk> m = new HashMap<>();
        for (Scene3D.Chunk c : lb.active) m.put(c.cy * 4096 + c.cx, c);
        if (la.active.size() != lb.active.size()) { System.out.println("  " + what + ": " + la.active.size() + " chunks, new scene " + lb.active.size()); bad++; }
        for (Scene3D.Chunk c : la.active) {
            Scene3D.Chunk o = m.get(c.cy * 4096 + c.cx);
            if (o == null || o.n != c.n) { bad++; continue; }
            for (int i = 0; i < c.n * Scene3D.STRIDE; i++) if (c.v[i] != o.v[i]) { bad++; break; }
            for (int y = c.cy * 64; y < (c.cy + 1) * 64; y++) {
                int row = (y & 1023) * 1024;
                for (int x = c.cx * 64; x < (c.cx + 1) * 64; x++) if (la.tex[row + (x & 1023)] != lb.tex[row + (x & 1023)]) { bad++; y = 1 << 30; break; }
            }
        }
        return bad;
    }
    public static void main(String[] a) throws Exception {
        byte[] rom = Files.readAllBytes(Paths.get(a[0]));
        int fails = 0;
        for (int k = 1; k < a.length; k++) {
            byte[] f = SceneDump.snap(Files.readAllBytes(Paths.get(a[k])));
            int w = u16(f, Scene3D.IW + ((Gba.BG_DATA + 12) & 0x7FFF)), h = u16(f, Scene3D.IW + ((Gba.BG_DATA + 14) & 0x7FFF));
            int x1 = (w - 2) * 16 - 240, y1 = (h - 2) * 16 - 160;
            Scene3D s = new Scene3D(); s.rom = rom; s.setReach(R, R, R, R); s.pad = PAD;
            int steps = 0, ok = 0, checked = 0, bad = 0;
            long worst = 0;
            // there and back along the room's length, checking on the way back too
            int[][] path = { { 32, 32 }, { Math.max(32, x1), Math.max(32, y1) }, { 32, 32 }, { Math.max(32, x1), 32 }, { 32, Math.max(32, y1) }, { Math.max(32, x1) / 2 + 16, Math.max(32, y1) / 2 + 16 } };
            int x = 32, y = 32;
            for (int[] p : path) {
                while (x != p[0] || y != p[1]) {
                    x += Integer.signum(p[0] - x) * Math.min(16, Math.abs(p[0] - x));
                    y += Integer.signum(p[1] - y) * Math.min(16, Math.abs(p[1] - y));
                    byte[] snap = at(f, rom, x, y, w, h);
                    long t0 = System.nanoTime();
                    boolean built = s.build(snap);
                    worst = Math.max(worst, System.nanoTime() - t0);
                    steps++; if (built) ok++;
                    if (built && steps % 8 == 0) {
                        Scene3D n = new Scene3D(); n.rom = rom; n.setReach(R, R, R, R); n.pad = PAD;
                        if (n.build(snap)) {
                            checked++;
                            bad += compare(s, n, s.main, n.main, "main") + compare(s, n, s.mid, n.mid, "mid") + compare(s, n, s.fore, n.fore, "fore");
                        }
                    }
                }
            }
            System.out.println(a[k].replaceAll(".*/", "") + " " + w + "x" + h + ": " + steps + " steps, " + ok + " built, " + checked + " compared, " + bad + " differences, worst build " + worst / 1000 + " us");
            if (bad > 0 || checked == 0) fails++;
        }
        System.out.println(fails == 0 ? "PASS" : "FAIL " + fails);
        if (fails > 0) System.exit(1);
    }
}
