package com.jack.fusiondual;

import java.nio.file.*;
import java.util.*;

/** Desktop test: one Scene3D carried through a door, frame by frame, as the app runs it, so whatever the renderer keeps from the last room shows.
 *  java SceneDoor rom.gba jobs.txt
 *  A job is one line of tab-separated frames, each a dump path, or dump>out.s3d to also write the scene at that frame. A new Scene3D per job. */
public class SceneDoor {
    public static void main(String[] a) throws Exception {
        byte[] rom = Files.readAllBytes(Paths.get(a[0]));
        for (String job : Files.readAllLines(Paths.get(a[1]))) {
            if (job.isEmpty()) continue;
            Scene3D s = new Scene3D();
            s.rom = rom;
            int[] box = new int[4];
            for (float[] p : new float[][] { { 16, 0, 1 }, { 30, -24, 0.92f }, { -10, 18, 1.05f }, { 22, 0, 0.62f }, { 20, 30, 0.78f } }) {   // Renderer3D.preset, as SceneDump
                s.setCamera(960, 640, p[0], p[1], p[2], 1);
                int[] r = s.reach();
                for (int i = 0; i < 4; i++) box[i] = Math.max(box[i], r[i]);
            }
            s.setReach(box[0], box[1], box[2], box[3]);
            s.farOx = s.farOy = 0;                                 // BG3 as straight on, as SceneDump: view.html centres it per camera
            for (String f : job.split("\t")) {
                String[] p = f.split(">");
                boolean ok = s.build(SceneDump.snap(Files.readAllBytes(Paths.get(p[0]))));
                if (p.length > 1) {
                    SceneDump.write(s, p[1]);
                    System.out.println("M " + p[1] + " " + (ok ? 1 : 0) + " " + s.area + " " + s.room + " " + SceneDump.count(s.mid) + " " + SceneDump.count(s.main) + " " + SceneDump.count(s.fore) + " " + s.nSprites);
                }
            }
        }
    }
}
