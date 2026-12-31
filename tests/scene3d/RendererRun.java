package com.jack.fusiondual;

import android.opengl.GLES20;
import java.nio.*;
import java.nio.file.*;

/** Desktop test: Renderer3D's real code path (build, every upload, every draw) over any number of drive dumps, against a GL that only counts.
 *  It finds exceptions in the renderer (buffer sizes, freed chunks, new contexts), not drawing errors: shot.py is for pictures.
 *  Three passes (0.23): the plain view, every effect, and each effect in turn, with the window's size changing under them and a lost context after each.
 *  Pictures and shaders on a real driver: gles/.
 *  java RendererRun rom.gba dump1 dump2 ... */
public class RendererRun {
    public static void main(String[] a) throws Exception {
        Renderer3D r = new Renderer3D();
        r.scene.rom = Files.readAllBytes(Paths.get(a[0])); r.scene.romShift = Gba.romShift(r.scene.rom);
        r.onSurfaceCreated(null, null);
        r.onSurfaceChanged(null, 1600, 900);
        ByteBuffer pic = ByteBuffer.allocateDirect(240 * 160 * 2);
        int frames = 0, flat = 0, cam = 0;
        String[] cams = { "tilt", "diorama", "low", "far", "hero" };
        for (int pass = 0; pass < 3; pass++) {
            r.fx.light = r.fx.liquid = r.fx.shadow = r.fx.air = r.fx.clean = pass == 1; r.time.on = pass > 0;
            for (int i = 1; i < a.length; i++) {
                r.camPreset = cams[cam++ % cams.length];
                if (i % 50 == 0) r.onSurfaceChanged(null, i % 100 == 0 ? 1600 : 1350, i % 100 == 0 ? 900 : 1000);
                if (pass == 2) { int e = i % 6; r.fx.light = e == 1; r.fx.liquid = e == 2; r.fx.shadow = e == 3; r.fx.air = e == 4; r.fx.clean = e == 5; }
                r.submit(SceneDump.snap(Files.readAllBytes(Paths.get(a[i]))), pic);
                for (int k = 0; k < 4; k++) {                     // the 3D view waits a few frames before it shows
                    r.onDrawFrame(null);
                    frames++; if (r.flat) flat++;
                }
            }
            System.out.println("pass " + pass + ": effects " + (r.fx.broken ? "REFUSED" : "fine") + ", live textures " + GLES20.liveTextures + ", framebuffers " + GLES20.liveFrames + ", renderbuffers " + GLES20.liveRenders + ", shaders " + GLES20.liveShaders + ", " + r.costs());
            GLES20.newContext();
            r.onSurfaceCreated(null, null);                       // a lost context: everything has to be sent again
        }
        System.out.println("frames " + frames + ", flat " + flat + ", GL calls " + GLES20.calls + ", peak VBO bytes " + GLES20.peakBuffer + ", live VBOs " + GLES20.liveBuffers + ", peak " + GLES20.peakBuffers);
    }
}
