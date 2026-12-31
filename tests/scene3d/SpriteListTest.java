package com.jack.fusiondual;

import java.nio.file.*;

/** The sprites Scene3D works out for itself (0.26: the ones the game leaves out of OAM), against OAM where the game did draw them. For every dump: each sprite
 *  gSpriteData says is drawn has to be found in OAM, part for part and in order, and each entry of OAM has to come out once and in OAM's order.
 *  java SpriteListTest rom.gba dump ...      -v lists every dump. The dumps should be drive's of 0.26 or later: older ones hold RAM a frame ahead of OAM. */
public class SpriteListTest {
    public static void main(String[] a) throws Exception {
        byte[] rom = Files.readAllBytes(Paths.get(a[0])); boolean v = a[1].equals("-v");
        int found = 0, lost = 0, far = 0, rooms = 0, bad = 0, most = 0, area = 0;
        Scene3D s = new Scene3D(); s.rom = rom;
        java.lang.reflect.Field fa = Scene3D.class.getDeclaredField("farArea"); fa.setAccessible(true);
        for (int i = v ? 2 : 1; i < a.length; i++) {
            byte[] f = SceneDump.snap(Files.readAllBytes(Paths.get(a[i])));
            s.setCamera(1920, 1080, 22, 0, 0.62f, 1);              // FAR sees the most
            if (!s.build(f)) continue;
            rooms++; found += s.obFound; lost += s.obLost; far += s.obFar; most = Math.max(most, s.nOb); area = Math.max(area, fa.getInt(s));
            // OAM's entries, in order, are a subsequence of the list
            int k = 0, miss = 0;
            for (int o = 0; o < 128; o++) {
                int p = Scene3D.OAM + o * 8, a0 = f[p] & 255 | (f[p + 1] & 255) << 8, a1 = f[p + 2] & 255 | (f[p + 3] & 255) << 8, a2 = f[p + 4] & 255 | (f[p + 5] & 255) << 8;
                if ((a0 & 0x300) == 0x200 || a0 >> 14 == 3 || a0 == 0xFF && a1 == 0xFF) continue;
                int q = k;
                while (q < s.nOb && !(s.ob0[q] == a0 && s.ob1[q] == a1 && s.ob2[q] == a2 && (s.obX[q] - a1 & 511) == 0 && (s.obY[q] - a0 & 255) == 0)) q++;
                if (q == s.nOb) miss++; else k = q + 1;
            }
            if (miss > 0) bad++;
            if (v || miss > 0 || s.obLost > 0) System.out.println(Paths.get(a[i]).getFileName() + " list " + s.nOb + " found " + s.obFound + " lost " + s.obLost + " far parts " + s.obFar + " OAM entries missing " + miss);
        }
        System.out.println("rooms " + rooms + ": sprites found in OAM " + found + ", not found " + lost + "; parts drawn that OAM hasn't " + far + "; longest list " + most + ", most art " + area + "; rooms with OAM entries missing " + bad);
        System.exit(bad > 0 ? 1 : 0);
    }
}
