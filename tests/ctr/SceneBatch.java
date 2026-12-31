package com.jack.fusiondual;

import java.io.*;
import java.nio.file.*;
import java.util.*;

/** SceneDump over a list of dumps in one JVM: a hash of its whole output for each (every vertex and texture byte), for scene_parity.sh and for before/after proofs.
 *  java SceneBatch rom list shard shards tmpfile
 *  A line of the list is a dump's path, or a path, a space and "light". Prints: path hash terrain-vertices sprite-vertices. NO_OUTLINE as SceneDump. */
public class SceneBatch {
    public static void main(String[] a) throws Exception {
        List<String> list = Files.readAllLines(Paths.get(a[1]));
        int shard = Integer.parseInt(a[2]), shards = Integer.parseInt(a[3]);
        PrintStream out = System.out;
        System.setOut(new PrintStream(new OutputStream() { public void write(int b) { } }));
        for (int k = 0; k < list.size(); k++) {
            if (k % shards != shard) continue;
            String[] p = list.get(k).split(" ");
            SceneDump.main(p.length > 1 ? new String[] { a[0], p[0], a[4], p[1] } : new String[] { a[0], p[0], a[4] });
            byte[] b = Files.readAllBytes(Paths.get(a[4]));
            long h = 0xcbf29ce484222325L;
            for (byte v : b) h = (h ^ (v & 255)) * 0x100000001b3L;
            int[] n = new int[4];
            for (int i = 0; i < 4; i++) n[i] = (b[i * 4] & 255) | (b[i * 4 + 1] & 255) << 8 | (b[i * 4 + 2] & 255) << 16 | b[i * 4 + 3] << 24;
            out.println(p[0] + (p.length > 1 ? "+light" : "") + String.format(" %016x %d %d", h, n[0] + n[1] + n[2], n[3])); out.flush();
        }
        new File(a[4]).delete();
    }
}
