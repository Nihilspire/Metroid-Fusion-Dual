package com.jack.fusiondual;

import java.nio.file.*;
import java.util.Arrays;

/** Run after build.sh with the directory containing rom.gba and both sweeps.
 * Compare the scene with a copy where only the audited priority-zero objects
 * are removed. Their removal must affect world geometry but leave HUD pixels
 * unchanged. The inverse must hold for location labels, including room 60. */
public class ObjectDepthTest {
    static int u16(byte[] b, int i) { return (b[i] & 255) | ((b[i+1] & 255) << 8); }
    static void check(Scene3D s, Path file, boolean banner) throws Exception {
        byte[] snap = SceneDump.snap(Files.readAllBytes(file));
        if (!s.build(snap)) throw new AssertionError(file);
        int count = s.nSprites;
        byte[] hud = s.hud.clone();
        int removed = 0;
        for (int i = 0; i < 128; i++) {
            int p = Scene3D.OAM + i * 8;
            int y = u16(snap,p), attr = u16(snap,p+4);
            if ((y & 768) == 512 || (attr & 3072) != 0) continue;
            int tile = attr & 1023;
            // In these captures only Main Deck location banners occupy slots 3/7.
            // Sector 5 room 43 has moving objects in slot 4 instead.
            boolean label = s.area == 0 && (tile >> 6 == 11 || tile >> 6 == 15);
            if (tile < 512 || label != banner) continue;
            snap[p+1] = 2;
            removed++;
        }
        if (removed == 0 || !s.build(snap)) throw new AssertionError(file);
        boolean hudDiff = !Arrays.equals(hud, s.hud);
        if (hudDiff != banner || (banner ? count != s.nSprites : count <= s.nSprites))
            throw new AssertionError(file + " banner=" + banner + " HUD changed=" + hudDiff +
                " vertices=" + count + " remaining=" + s.nSprites);
    }
    public static void main(String[] args) throws Exception {
        Path dir = Paths.get(args[0]);
        Scene3D s = new Scene3D();
        s.rom = Files.readAllBytes(dir.resolve("rom.gba"));
        s.setReach(240,240,180,180);
        for (String set : new String[]{"sweep","sweep_early"}) {
            for (int r : new int[]{16,32,56,19,25,26,27,28,29,30,40,37,39,44,58,81,60})
                check(s,dir.resolve(set + "/0_" + r + ".bin"),false);
            for (String name : new String[]{"07","48","60","83"})
                check(s,dir.resolve(set + "/0_" + name + ".bin"),true);
        }
        check(s,dir.resolve("sweep/5_43.bin"),false);
        System.out.println("PASS: 35 in-world and 8 screen-space checks");
    }
}
