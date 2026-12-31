package com.jack.fusiondual;

import java.nio.*;
import java.nio.file.*;

/** Milliseconds a frame of the app's own library on a phone (core, wide picture, sound), WIDE off and 284, one frame and fast forward's three, from adb
 *  and outside the app: WideTime rom.gba tmpdir state ...  Dex it with WideJniTest, Native, Scene3D and Gba (as scene3d/gles/device.sh does), push it
 *  with the APK's libfusiondual.so and a state, and
 *    LD_LIBRARY_PATH=DIR CLASSPATH=x.jar app_process -Djava.library.path=DIR -Djava.io.tmpdir=DIR/tmp /system/bin com.jack.fusiondual.WideTime ...
 *  Give it a folder of its own as tmpdir, never the app's. */
public class WideTime {
    public static void main(String[] a) {
        try { run(a); } catch (Throwable t) { t.printStackTrace(System.out); System.exit(3); }
        System.exit(0);
    }
    static void run(String[] a) throws Exception {
        Native.init(a[1], a[1]); Native.load(a[0]); Native.setOverclock(true);
        ByteBuffer px = ByteBuffer.allocateDirect(400 * 320).order(ByteOrder.nativeOrder()), cls = ByteBuffer.allocateDirect(400 * 160);
        short[] snd = new short[16384]; byte[] snap = new byte[Scene3D.SNAP];
        for (int i = 0; i < 60; i++) { Native.runFrame(0, px); Native.audio(snd); }
        for (int s = 2; s < a.length; s++) {
            StringBuilder o = new StringBuilder(Paths.get(a[s]).getFileName() + ":");
            for (int round = 0; round < 2; round++) for (int w : new int[] { 0, 284 }) for (int ff = 1; ff <= 3; ff += 2) {
                Native.stateLoad(a[s]); Native.setWide(w); int n = 300; long worst = 0, t = 0; int r = 0;
                for (int k = -30; k < n; k++) {
                    if (k == 0) { t = System.nanoTime(); worst = 0; }
                    long f = System.nanoTime();
                    for (int i = 0; i < ff; i++) { if (w > 0) Native.skipPicture(i < ff - 1); r = Native.runFrame((k / 40 & 1) == 0 ? 0x10 : 0x20, px); }
                    if (w > 0) { Native.skipPicture(false); Native.wideClass(cls); }
                    Native.audio(snd); worst = Math.max(worst, System.nanoTime() - f);
                }
                if (round == 1) o.append(String.format("  %s%s %.2f ms (worst %.1f, %d wide)", w == 0 ? "off" : "284", ff == 3 ? " x3" : "", (System.nanoTime() - t) / 1e6 / n, worst / 1e6, r >> 16));
            }
            System.out.println(o);
        }
    }
}
