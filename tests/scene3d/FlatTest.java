package com.jack.fusiondual;

import java.nio.*;
import java.nio.file.*;

/** 2D's effects look their light, shadows and liquids up by room position (Fx3D.flat): is each pixel of the picture where Scene3D has it?
 *  FlatTest rom.gba a.bin ...  (each with its .pic beside it, tests/wide.py pics): every pixel the picture says is BG1 or BG2, unblended, against the
 *  colour of that spot in Scene3D's own layer. Frames under a fade or line-by-line palette are left out by the share that fits nowhere. */
public class FlatTest {
    static void grow(int[] b, int x, int y) { b[0] = Math.min(b[0], x); b[1] = Math.min(b[1], y); b[2] = Math.max(b[2], x); b[3] = Math.max(b[3], y); }
    public static void main(String[] a) throws Exception {
        byte[] rom = Files.readAllBytes(Paths.get(a[0])); Scene3D s = new Scene3D(); s.rom = rom;
        long[] seen = new long[2], off = new long[2]; int frames = 0, bad = 0, none = 0;
        for (int i = 1; i < a.length; i++) {
            ByteBuffer b = ByteBuffer.wrap(Files.readAllBytes(Paths.get(a[i].replace(".bin", ".pic")))).order(ByteOrder.LITTLE_ENDIAN);
            int w = b.getInt(), cw = b.getInt(); byte[] p = b.array(); if (cw != w) { none++; continue; }
            s.setCamera(w, 160, 0, 0, 1, 1); s.pad = 96;
            if (!s.build(SceneDump.snap(Files.readAllBytes(Paths.get(a[i])))) || s.portrait) { none++; System.out.println("no scene " + a[i]); continue; }
            if (s.fadeA > 0) continue;
            frames++; int[][] box = { { 999, 999, -1, -1 }, { 999, 999, -1, -1 } }; int[] n = new int[2], m = new int[2], best = { -1, -1 };
            for (int y = 0; y < 160; y++) for (int x = 0; x < w; x++) {
                int c = p[8 + w * 320 + y * w + x] & 255, l = c & 7; if (c == 255 || l < 1 || l > 2 || (c >> 3 & 7) != 7) continue;
                Scene3D.Layer t = l == 1 ? s.main : s.mid; int rx = s.camX + 120 - w / 2 + x, ry = s.camY + y;
                if (!t.on || !s.painted(t, rx >> 6, ry >> 6)) { n[l - 1]++; m[l - 1]++; grow(box[l - 1], x, y); continue; }
                int k = (t.tex[(ry & 1023) * 1024 + (rx & 1023)] & 255) * 4, q = p[8 + (y * w + x) * 2] & 255 | (p[9 + (y * w + x) * 2] & 255) << 8;
                int want = (s.pal[k] & 255) >> 3 << 11 | (s.pal[k + 1] & 255) >> 2 << 5 | (s.pal[k + 2] & 255) >> 3;
                n[l - 1]++; if (Math.abs((want >> 11) - (q >> 11)) > 1 || Math.abs((want >> 5 & 63) - (q >> 5 & 63)) > 2 || Math.abs((want & 31) - (q & 31)) > 1) { m[l - 1]++; grow(box[l - 1], x, y); }
            }
            for (int l = 0; l < 2; l++) { seen[l] += n[l]; off[l] += m[l]; if (n[l] > 400 && m[l] > n[l] / 50) { bad++; System.out.println("off " + a[i].substring(a[i].lastIndexOf('/') + 1) + " BG" + (l + 1) + " " + m[l] + " of " + n[l] + " in " + java.util.Arrays.toString(box[l])); } }
        }
        System.out.println(String.format("%d frames (%d not rooms): BG1 %d pixels, %d elsewhere; BG2 %d, %d elsewhere; frames over 2%% off: %d", frames, none, seen[0], off[0], seen[1], off[1], bad));
        System.out.println("RESULT " + (bad == 0 ? "PASS" : "LOOK"));
    }
}
