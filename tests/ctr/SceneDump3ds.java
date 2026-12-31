package com.jack.fusiondual;

import java.nio.file.*;

/** SceneDump with the 3DS's own camera reach: the top screen is 400 x 240, and the 3DS build sets the scene up for the one camera it draws with
 *  (top3d.cpp: setCamera(400, 240, pitch, yaw, zoom, depth)), so the same vertices go to both renderers. java SceneDump3ds rom dump out.s3d [cam] */
public class SceneDump3ds {
    public static void main(String[] a) throws Exception {
        Scene3D s = new Scene3D();
        s.rom = Files.readAllBytes(Paths.get(a[0]));
        s.outlineStrips = false;                                   // as top3d.cpp
        float[] p = Renderer3D_preset(a.length > 3 ? a[3] : "tilt");
        s.setCamera(400, 240, p[0], p[1], p[2], 1);
        s.farOx = s.farOy = 0;                                     // BG3 as straight on, as SceneDump: view.html centres it for the camera
        byte[] f = SceneDump.snap(Files.readAllBytes(Paths.get(a[1])));
        boolean ok = s.build(f);
        s.build(f);
        SceneDump.write(s, a[2]);
        System.out.println("mapped " + ok + " area " + s.area + " room " + s.room);
    }
    /** Renderer3D.preset, without loading Renderer3D (it needs Android's GL classes) */
    static float[] Renderer3D_preset(String n) {
        switch (n) {
            case "diorama": return new float[] { 30, -24, 0.92f };
            case "low": return new float[] { -10, 18, 1.05f };
            case "far": return new float[] { 22, 0, 0.62f };
            case "hero": return new float[] { 20, 30, 0.78f };
            default: return new float[] { 16, 0, 1 };
        }
    }
}
