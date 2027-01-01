package com.jack.fusiondual;

import java.io.*;
import java.nio.file.*;
import java.util.*;

/** Desktop test (0.33): the way between two rooms, frame by frame, as the app's 3D view goes through it. Fed by tests/passage.py.
 *  java PassageTest rom.gba [nanoseconds a frame for the room ahead]     then a folder a line on stdin: 000.bin, 000.ppm ... of one door
 *  For each: frames the app would show flat; how far the tube is from the 2D picture (pixels that differ, worst frame); chunks of the room built ahead that
 *  aren't what a new Scene3D makes of the same frame; the time that frame took, and a new one's. */
public class PassageTest {
    static final float[][] CAMS = { { 16, 0, 1 }, { -10, 18, 1.05f } };        // TILT, LOW
    static Scene3D scene(byte[] rom, int cam) {
        Scene3D s = new Scene3D(); s.rom = rom; s.romShift = Gba.romShift(rom);
        s.setCamera(960, 540, CAMS[cam][0], CAMS[cam][1], CAMS[cam][2], 1); s.pad = PAD; return s;
    }
    static final int PAD = 96;                                                 // Fx3D.PAD
    static byte[] read(String f) throws IOException { return Files.readAllBytes(Paths.get(f)); }
    public static void main(String[] a) throws Exception {
        byte[] rom = read(a[0]); BufferedReader in = new BufferedReader(new InputStreamReader(System.in)); int turn = 0;
        for (String dir; (dir = in.readLine()) != null; turn++) {
            Scene3D s = scene(rom, turn & 1); if (a.length > 1) s.aheadNs = Long.parseLong(a[1]);
            StringBuilder flat = new StringBuilder(); int run = 0, way = 0, worst = 0, worstAt = -1, wrong = 0, chunks = 0; double ahead = 0, fresh = 0; boolean was = false; String what = "";
            for (int i = 0; ; i++) {
                String f = dir + "/" + String.format("%03d", i); if (!Files.exists(Paths.get(f + ".bin"))) break;
                byte[] snap = SceneDump.snap(read(f + ".bin"));
                if (i == 0) for (int k = 0; k < 4; k++) if (s.build(snap)) run++;
                long t = System.nanoTime(); boolean ok = s.build(snap); t = System.nanoTime() - t;
                run = ok ? run + 1 : 0;
                if (!(ok && (run >= 3 || s.elevator || s.portrait || s.passage))) flat.append(flat.length() == 0 ? "" : " ").append(i);
                if (s.passage) { way++; int n = against(s, read(f + ".ppm")); if (n > worst) { worst = n; worstAt = i; } }
                else if (was && ok) {
                    ahead = t / 1e6; Scene3D n = scene(rom, turn & 1); t = System.nanoTime(); n.build(snap); fresh = (System.nanoTime() - t) / 1e6;
                    Scene3D.Layer[] x = { s.main, s.mid, s.fore }, y = { n.main, n.mid, n.fore };
                    for (int l = 0; l < 3; l++) { if (x[l].on != y[l].on) { wrong++; what += " layer " + l; } else if (x[l].on) { int w = differ(x[l], y[l]); chunks += y[l].active.size(); if (w > 0) what += " layer " + l + ":" + w; wrong += w; } }
                }
                was = s.passage;
            }
            System.out.printf("%s|%s|%d|%d|%d|%d|%d|%.1f|%.1f|%s%n", dir, flat, way, worst, worstAt, wrong, chunks, ahead, fresh, what); System.out.flush();
        }
    }
    /** The passage straight on, against the 2D picture under the HUD. */
    static int against(Scene3D s, byte[] ppm) {
        int o = ppm.length - 115200, n = 0, black = 0, tube = 0;
        for (int y = 26; y < 160; y++) for (int x = 0; x < 240; x++) {
            int p = s.main.on ? s.main.tex[(s.camY + y & 1023) * 1024 + (s.camX + x & 1023)] & 255 : 0, c = o + (y * 240 + x) * 3;
            int wx = s.camX + x, wy = s.camY + y; if (wx < 0 || wy < 0 || wx >= 512 || wy >= 256) p = 0;        // the torus: the tube's own place only
            int r = (p & 15) == 0 ? s.skyRgb >> 16 & 255 : s.pal[p * 4] & 255, g = (p & 15) == 0 ? s.skyRgb >> 8 & 255 : s.pal[p * 4 + 1] & 255, b = (p & 15) == 0 ? s.skyRgb & 255 : s.pal[p * 4 + 2] & 255;
            if ((p & 15) != 0) tube++;
            // A creature the game has faded to black can still stand in front of the tube in 2D (Sector 4's doors 64 and 104 in a new game): not an error, a few of them.
            if ((p & 15) != 0 && (ppm[c] & 255) < 13 && (ppm[c + 1] & 255) < 13 && (ppm[c + 2] & 255) < 13) { if (Math.max(r, Math.max(g, b)) > 12) black++; }
            else if (Math.abs(r - (ppm[c] & 255)) > 12 || Math.abs(g - (ppm[c + 1] & 255)) > 12 || Math.abs(b - (ppm[c + 2] & 255)) > 12) n++;
        }
        return black * 2 > tube ? n + black : n;
    }
    static int differ(Scene3D.Layer a, Scene3D.Layer b) {
        Map<Long, Scene3D.Chunk> m = new HashMap<>(); int n = 0;
        for (Scene3D.Chunk c : a.active) m.put((long) c.cy << 32 | c.cx & 0xFFFFFFFFL, c);
        for (Scene3D.Chunk c : b.active) {
            Scene3D.Chunk d = m.remove((long) c.cy << 32 | c.cx & 0xFFFFFFFFL); boolean same = d != null && d.n == c.n;
            for (int i = 0; same && i < c.n * Scene3D.STRIDE; i++) if (c.v[i] != d.v[i]) same = false;
            for (int y = 0; same && y < 64; y++) for (int x = 0; same && x < 64; x++) { int o = (c.cy * 64 + y & 1023) * 1024 + (c.cx * 64 + x & 1023); if (a.tex[o] != b.tex[o]) same = false; }
            if (!same) n++;
        }
        return n + m.size();
    }
}