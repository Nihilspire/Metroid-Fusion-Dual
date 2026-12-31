package com.jack.fusiondual;

import java.nio.file.*;
import java.util.Arrays;

/** Run with the sweep root and chronological SA-X elevator dumps, including the close-up. */
public class RevealTest {
    public static void main(String[] args) throws Exception {
        Path root = Paths.get(args[0]);
        Scene3D s = new Scene3D();
        s.rom = Files.readAllBytes(root.resolve("rom.gba"));
        s.setReach(400,400,400,400);
        for (String room : new String[]{"04","09","13","15","32"}) {
            byte[] f = SceneDump.snap(Files.readAllBytes(root.resolve("sweep_early/1_" + room + ".bin")));
            // Hide all hardware objects as happens outside the original viewport.
            for (int j = 0; j < 128; j++) Arrays.fill(f, Scene3D.OAM+j*8, Scene3D.OAM+j*8+8, (byte)0);
            for (int j = 0; j < 128; j++) f[Scene3D.OAM+j*8+1] = 2;
            if (!s.build(f) || !s.mid.on || s.nWall == 0) throw new AssertionError(room);
        }
        int before = 0, portrait = 0, after = 0, unmapped = 0;
        for (int j = 1; j < args.length; j++) {
            byte[] f = SceneDump.snap(Files.readAllBytes(Paths.get(args[j])));
            if (!s.build(f)) {
                System.out.println("Unmapped " + args[j]);
                unmapped++;
            } else if (s.portrait) {
                if (SceneDump.count(s.main) == 0) throw new AssertionError(args[j]);
                portrait++;
            } else if (s.elevator) {
                if (portrait == 0) before++; else after++;
            }
        }
        System.out.println("5 fans, elevator " + before + ", portrait " + portrait + ", return " + after + ", unmapped " + unmapped);
        if (before * portrait * after == 0) throw new AssertionError("Incomplete reveal");
    }
}
