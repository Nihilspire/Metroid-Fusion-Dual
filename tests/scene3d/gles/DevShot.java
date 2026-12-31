package com.jack.fusiondual;

import android.graphics.Bitmap;
import android.opengl.*;
import java.io.*;
import java.lang.reflect.Field;
import java.nio.*;
import java.nio.file.*;

/** Shot's twin on a phone: the app's own Renderer3D and Fx3D on the phone's own graphics chip, off screen, from adb and outside the app (device.sh).
 *  DevShot rom.gba W H job ...      job: dump|out.png or -|cam|effects|clock|more, as Shot's (cam flat: 2D's effects)
 *  more, with commas: lamp, zoom=, keep, time=N (draws N frames as the app does, two under way at once, and gives the milliseconds each takes: the
 *  chip's time where that's the longer, as it is with the effects on) */
public class DevShot {
    static void set(Object o, String f, Object v) throws Exception { Field x = o.getClass().getDeclaredField(f); x.setAccessible(true); x.set(o, v); }
    static boolean has(String l, String k) { for (String s : l.split("[+,]")) if (s.equals(k)) return true; return false; }
    static String val(String l, String k, String d) { for (String s : l.split(",")) if (s.startsWith(k + "=")) return s.substring(k.length() + 1); return d; }

    static void open(int W, int H) {
        EGLDisplay d = EGL14.eglGetDisplay(EGL14.EGL_DEFAULT_DISPLAY);
        int[] v = new int[2], n = new int[1]; EGL14.eglInitialize(d, v, 0, v, 1);
        EGLConfig[] c = new EGLConfig[1];
        EGL14.eglChooseConfig(d, new int[] { EGL14.EGL_SURFACE_TYPE, EGL14.EGL_PBUFFER_BIT, EGL14.EGL_RENDERABLE_TYPE, 0x40, EGL14.EGL_RED_SIZE, 8, EGL14.EGL_GREEN_SIZE, 8, EGL14.EGL_BLUE_SIZE, 8,
                EGL14.EGL_ALPHA_SIZE, 8, EGL14.EGL_DEPTH_SIZE, 24, EGL14.EGL_NONE }, 0, c, 0, 1, n, 0);
        EGLContext x = EGL14.eglCreateContext(d, c[0], EGL14.EGL_NO_CONTEXT, new int[] { EGL14.EGL_CONTEXT_CLIENT_VERSION, 3, EGL14.EGL_NONE }, 0);
        EGLSurface s = EGL14.eglCreatePbufferSurface(d, c[0], new int[] { EGL14.EGL_WIDTH, W, EGL14.EGL_HEIGHT, H, EGL14.EGL_NONE }, 0);
        if (!EGL14.eglMakeCurrent(d, s, s, x)) throw new RuntimeException("no GLES context " + Integer.toHexString(EGL14.eglGetError()));
        System.out.println(GLES20.glGetString(GLES20.GL_RENDERER) + " | " + GLES20.glGetString(GLES20.GL_VERSION) + " | sample_variables " + GLES20.glGetString(GLES20.GL_EXTENSIONS).contains("GL_OES_sample_variables"));
    }

    public static void main(String[] a) throws Exception {
        try { run(a); } catch (Throwable t) { t.printStackTrace(System.out); System.exit(3); }
        System.exit(0);
    }
    static void run(String[] a) throws Exception {
        byte[] rom = Files.readAllBytes(Paths.get(a[0]));
        int W = Integer.parseInt(a[1]), H = Integer.parseInt(a[2]);
        open(W, H);
        ByteBuffer px = ByteBuffer.allocateDirect(W * H * 4).order(ByteOrder.nativeOrder());
        Renderer3D r = null;
        for (int j = 3; j < a.length; j++) {
            String[] f = (a[j] + "| ").split("\\|"); String more = f.length > 5 ? f[5].trim() : "";
            if (r == null || !has(more, "keep")) { r = new Renderer3D(); r.scene.rom = rom; r.scene.romShift = Gba.romShift(rom); r.onSurfaceCreated(null, null); r.onSurfaceChanged(null, W, H); }
            boolean all = f[3].equals("all");
            r.fx.light = all || has(f[3], "light"); r.fx.liquid = all || has(f[3], "liquid"); r.fx.shadow = all || has(f[3], "shadow");
            r.fx.air = all || has(f[3], "air"); r.fx.clean = all || has(f[3], "clean");
            r.fx.testTime = Float.parseFloat(f[4]);
            r.light = has(more, "lamp"); r.userZoom = Float.parseFloat(val(more, "zoom", "1"));
            r.camPreset = f[2]; set(r, "camInit", false);
            byte[] snap = SceneDump.snap(Files.readAllBytes(Paths.get(f[0])));
            // cam "flat": 2D's effects, on the picture beside the dump (tests/wide.py pics)
            r.flat2d = f[2].equals("flat"); ByteBuffer two = null, cls = null; int tw = 240, cw = 0;
            if (r.flat2d) { ByteBuffer b = ByteBuffer.wrap(Files.readAllBytes(Paths.get(f[0].replace(".bin", ".pic")))).order(ByteOrder.LITTLE_ENDIAN); tw = b.getInt(); cw = b.getInt();
                two = ByteBuffer.allocateDirect(tw * 320); cls = ByteBuffer.allocateDirect(cw * 160 + 1); two.put(b.array(), 8, tw * 320); cls.put(b.array(), 8 + tw * 320, cw * 160); }
            for (int k = 0; k < 3; k++) { r.submit(snap, two, tw, cls, cw); r.onDrawFrame(null); }
            int err = GLES20.glGetError(), N = Integer.parseInt(val(more, "time", "0")); String took = "";
            if (N > 0) {
                long[] fence = new long[2]; long t = 0;
                for (int k = -40; k < N; k++) {                          // the first 40 bring the chip up to speed
                    if (k == 0) t = System.nanoTime();
                    r.submit(snap, two, tw, cls, cw); r.onDrawFrame(null);
                    int i = k & 1; if (fence[i] != 0) { GLES30.glClientWaitSync(fence[i], GLES30.GL_SYNC_FLUSH_COMMANDS_BIT, 1000000000L); GLES30.glDeleteSync(fence[i]); }
                    fence[i] = GLES30.glFenceSync(GLES30.GL_SYNC_GPU_COMMANDS_COMPLETE, 0);
                }
                took = String.format(" ms %.2f", (System.nanoTime() - t) / 1e6 / N);
            }
            GLES20.glPixelStorei(GLES20.GL_PACK_ALIGNMENT, 1); px.position(0);
            GLES20.glReadPixels(0, 0, W, H, GLES20.GL_RGBA, GLES20.GL_UNSIGNED_BYTE, px); px.position(0);
            double sum = 0; int dark = 0; int[] im = new int[W * H];
            for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) {
                int o = ((H - 1 - y) * W + x) * 4, R = px.get(o) & 255, G = px.get(o + 1) & 255, B = px.get(o + 2) & 255;
                double l = 0.3 * R + 0.59 * G + 0.11 * B; sum += l; if (l < 3) dark++; im[y * W + x] = 0xFF000000 | R << 16 | G << 8 | B;
            }
            if (!f[1].equals("-")) { OutputStream o = new FileOutputStream(f[1]); Bitmap.createBitmap(im, W, H, Bitmap.Config.ARGB_8888).compress(Bitmap.CompressFormat.PNG, 100, o); o.close(); }
            System.out.println(String.format("%s %s %s %s mean %.2f dark %.4f err %x%s%s %s%s", Paths.get(f[0]).getFileName(), f[2], f[3], more.isEmpty() ? "-" : more, sum / (W * H), dark / (double) (W * H), err,
                    r.fx.broken ? " REFUSED" : "", r.flat ? " flat" : "", r.fx.describe(), took));
        }
    }
}
