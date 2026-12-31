package com.jack.fusiondual;

import java.io.*;
import java.nio.*;
import java.nio.file.*;
import java.util.*;

/** Desktop test: one Scene3D over a sequence of drive dumps, as the app runs it. Prints per-frame cost and what was rebuilt; writes the last frame.
 *  java SceneSeq rom.gba out.s3d dump1 dump2 ... */
public class SceneSeq {
    public static void main(String[] a) throws Exception {
        Scene3D s = new Scene3D();
        s.rom = Files.readAllBytes(Paths.get(a[0]));
        s.setReach(400, 400, 300, 300);
        long max = 0, sum = 0; int n = 0, maxV = 0, flat = 0, rebuilt = 0;
        long[] times = new long[a.length];
        for (int i = 2; i < a.length; i++) {
            byte[] f = SceneDump.snap(Files.readAllBytes(Paths.get(a[i])));
            long t0 = System.nanoTime();
            boolean ok = s.build(f);
            long t = System.nanoTime() - t0;
            if (!ok) flat++;
            int up = 0; for (Scene3D.Chunk c : s.main.chunks.values()) if (c.upload) { up++; c.upload = false; }
            for (Scene3D.Chunk c : s.mid.chunks.values()) if (c.upload) { up++; c.upload = false; }
            for (Scene3D.Chunk c : s.fore.chunks.values()) c.upload = false;
            rebuilt += up;
            int v = SceneDump.count(s.main) + SceneDump.count(s.mid) + SceneDump.count(s.fore) + s.nSprites;
            if (v > maxV) maxV = v;
            if (i > 2) { sum += t; n++; if (t > max) max = t; }
            times[i] = t;
        }
        System.out.printf("frames %d flat %d, build mean %.2f ms, worst %.2f ms, chunks built after the first frame %d, peak vertices %d%n", a.length - 2, flat, sum / 1e6 / Math.max(1, n), max / 1e6, rebuilt, maxV);
        SceneDump.write(s, a[1]);
    }
}
