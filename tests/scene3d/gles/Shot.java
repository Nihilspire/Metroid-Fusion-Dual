package com.jack.fusiondual;

import android.opengl.GLES20;
import java.awt.image.BufferedImage;
import java.io.File;
import java.lang.reflect.Field;
import java.nio.*;
import java.nio.file.*;

/** The app's own Renderer3D and Fx3D on a desktop GLES driver: real pictures of any drive dump (build.sh, then run.sh).
 *  Shot rom.gba W H es job ... (or @file, a job a line)      job: dump|out.png or -|cam|effects|clock|more
 *  es: 3, 2 (the fallback for a GLES 2 driver) or 1 (one without derivatives too)
 *  cam: tilt diorama low far hero, or flat: 2D's effects (0.26), on the picture and classes in the dump's .pic (drive's dump2, after wide)
 *  effects: any of light liquid shadow air clean with + between, or all, or none. clock: seconds, for the ripples.
 *  more, with commas: lamp (LIGHT ON SAMUS), zoom=1.2, depth=1.5, keep (go on in the same renderer), step (and draw just this one frame: a recording's next), again (then everything lost and
 *  sent again, as after a new GL context), bldy=8 (the game's fade to black, of 16)
 *  One line per job: name, mean brightness, share of black and of white, GL errors, whether the effects were refused, flat (2D). */
public class Shot {
    static native int open(int w, int h, int version);
    static void set(Object o, String f, Object v) throws Exception { Field x = o.getClass().getDeclaredField(f); x.setAccessible(true); x.set(o, v); }
    static boolean has(String l, String k) { for (String s : l.split("[+,]")) if (s.equals(k)) return true; return false; }
    static float num(String l, String k, float d) { for (String s : l.split(",")) if (s.startsWith(k + "=")) return Float.parseFloat(s.substring(k.length() + 1)); return d; }

    /** Everything on the driver, gone, as when Android drops the context. Without it each new renderer here leaves its pictures behind: 1 GB after 40. */
    static void wipe() {
        int[] id = new int[4000]; for (int i = 0; i < id.length; i++) id[i] = i + 1;
        GLES20.glBindFramebuffer(GLES20.GL_FRAMEBUFFER, 0);
        GLES20.glDeleteFramebuffers(id.length, id, 0); GLES20.glDeleteRenderbuffers(id.length, id, 0); GLES20.glDeleteTextures(id.length, id, 0); GLES20.glDeleteBuffers(id.length, id, 0);
        while (GLES20.glGetError() != 0) { }
    }

    public static void main(String[] a) throws Exception {
        if (a[4].startsWith("@")) { java.util.List<String> l = new java.util.ArrayList<String>(java.util.Arrays.asList(a).subList(0, 4)); l.addAll(Files.readAllLines(Paths.get(a[4].substring(1)))); a = l.toArray(new String[0]); }
        byte[] rom = Files.readAllBytes(Paths.get(a[0]));
        int W = Integer.parseInt(a[1]), H = Integer.parseInt(a[2]), es = Integer.parseInt(a[3]), bad = 0;
        GLES20.glGetIntegerv(0, new int[1], 0);                          // loads the bridge
        int r0 = open(W, H, Math.max(2, es));
        if (r0 != 0) { System.out.println("no GLES context, step " + r0); System.exit(2); }
        while (GLES20.glGetError() != 0) { }
        ByteBuffer px = ByteBuffer.allocateDirect(W * H * 4).order(ByteOrder.nativeOrder());
        Renderer3D r = null; String lastDump = "", lastAt = ""; byte[] snap = null;
        for (int j = 4; j < a.length; j++) {
            String[] f = (a[j] + "| ").split("\\|"); String more = f.length > 5 ? f[5].trim() : "";
            if (r == null || !has(more, "keep")) {
                wipe(); r = new Renderer3D(); r.scene.rom = rom; r.scene.romShift = Gba.romShift(rom);
                r.onSurfaceCreated(null, null); r.onSurfaceChanged(null, W, H);
            }
            boolean all = f[3].equals("all");
            r.fx.light = all || has(f[3], "light"); r.fx.liquid = all || has(f[3], "liquid"); r.fx.shadow = all || has(f[3], "shadow");
            r.fx.air = all || has(f[3], "air"); r.fx.clean = all || has(f[3], "clean");
            r.fx.testGles = es;
            r.fx.testTime = Float.parseFloat(f[4]);
            r.light = has(more, "lamp"); r.userZoom = num(more, "zoom", 1); r.userDepth = num(more, "depth", 1);
            r.camPreset = f[2]; set(r, "camInit", false);
            if (!f[0].equals(lastDump)) { snap = SceneDump.snap(Files.readAllBytes(Paths.get(f[0]))); lastDump = f[0]; }
            if (num(more, "bldy", 0) > 0) { snap = snap.clone(); lastDump = ""; int y = (int) num(more, "bldy", 0); snap[0x50] = (byte) 0xFF; snap[0x51] = 0; snap[0x54] = (byte) y; }      // the game's fade to black, y of 16
            // the 3D view waits a few frames before it shows; the same place again in the same renderer needs just one
            String at = f[0] + f[2] + num(more, "zoom", 1) + num(more, "depth", 1); int frames = has(more, "step") || has(more, "keep") && at.equals(lastAt) ? 1 : 3; lastAt = at;
            r.flat2d = f[2].equals("flat"); ByteBuffer two = null, cls = null; int tw = 240, cw = 0;
            if (r.flat2d) { ByteBuffer b = ByteBuffer.wrap(Files.readAllBytes(Paths.get(f[0].replace(".bin", ".pic")))).order(ByteOrder.LITTLE_ENDIAN); tw = b.getInt(); cw = b.getInt();
                two = ByteBuffer.allocateDirect(tw * 320); cls = ByteBuffer.allocateDirect(cw * 160 + 1); two.put(b.array(), 8, tw * 320); cls.put(b.array(), 8 + tw * 320, cw * 160); }
            for (int k = 0; k < frames; k++) { if (r.flat2d) r.submit(snap, two, tw, cls, cw); else r.submit(snap, null); r.onDrawFrame(null); }
            if (has(more, "again")) { wipe(); r.onSurfaceCreated(null, null); r.onSurfaceChanged(null, W, H); r.submit(snap, null); r.onDrawFrame(null); }
            int err = GLES20.glGetError();
            GLES20.glPixelStorei(0x0D05 /* PACK_ALIGNMENT */, 1);
            GLES20.glReadPixels(0, 0, W, H, GLES20.GL_RGBA, GLES20.GL_UNSIGNED_BYTE, px);
            if (err == 0) err = GLES20.glGetError();
            java.util.zip.CRC32 crc = new java.util.zip.CRC32(); px.position(0); crc.update(px); px.position(0);
            int shots = 0; for (int v = 0; v < r.scene.nSprites; v++) if (r.scene.dyn[v * 7 + 6] == 3) shots++;
            double sum = 0; int dark = 0, white = 0;
            BufferedImage im = f[1].equals("-") ? null : new BufferedImage(W, H, BufferedImage.TYPE_INT_RGB);
            for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) {
                int o = ((H - 1 - y) * W + x) * 4, R = px.get(o) & 255, G = px.get(o + 1) & 255, B = px.get(o + 2) & 255;
                double l = 0.3 * R + 0.59 * G + 0.11 * B; sum += l; if (l < 3) dark++; if (l > 250) white++;
                if (im != null) im.setRGB(x, y, R << 16 | G << 8 | B);
            }
            if (im != null) javax.imageio.ImageIO.write(im, "png", new File(f[1]));
            boolean wrong = err != 0 || r.fx.broken; if (wrong) bad++;
            System.out.println(String.format("%s %s %s %s mean %.2f dark %.4f white %.4f err %x%s%s liquid %d %s shots %d share %.3f %.3f %.3f crc %08x", Paths.get(f[0]).getFileName(), f[2], f[3], more.isEmpty() ? "-" : more, sum / (W * H),
                    dark / (double) (W * H), white / (double) (W * H), err, r.fx.broken ? " REFUSED" : "", r.flat ? " flat" : "", r.scene.liquid, r.fx.describe(), shots, r.fx.share[0], r.fx.share[1], r.fx.share[2], crc.getValue()));
        }
        System.exit(bad > 0 ? 1 : 0);
    }
}
