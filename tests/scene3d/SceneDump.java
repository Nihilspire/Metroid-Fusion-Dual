package com.jack.fusiondual;

import java.io.*;
import java.nio.*;
import java.nio.file.*;

/** Desktop test: runs Scene3D on a drive "dump" (IWRAM | EWRAM | IO | PAL | VRAM | OAM) and writes its output for view.html.
 *  java SceneDump rom.gba in.dump out.s3d
 *  out: ints (30) then vertices of far, mid, main, fore, sprites, sheet (floats) then textures: pal, far, mid, main, fore, atlas, hud, sheet, sky,
 *  then (0.14) 3 ints: where each sprite group's fronts start (fDeep, fBehind, fFront), then (0.16) nWall: the first nWall sprite vertices are on BG2's wall. */
public class SceneDump {
    static byte[] snap(byte[] d) {
        byte[] s = new byte[Scene3D.SNAP];
        int EW = 0x8000, IO = 0x48000, PAL = 0x48400, VR = 0x48800, OAM = 0x60800;
        System.arraycopy(d, IO, s, Scene3D.IO, 0x60);
        System.arraycopy(d, PAL, s, Scene3D.PAL, 0x400);
        System.arraycopy(d, VR, s, Scene3D.VRAM, 0x18000);
        System.arraycopy(d, OAM, s, Scene3D.OAM, 0x400);
        System.arraycopy(d, 0, s, Scene3D.IW, Gba.SNAP_IW_LEN);
        System.arraycopy(d, Gba.TILEMAP_PTRS & 0x7FFF, s, Scene3D.TMAP, 4);
        System.arraycopy(d, EW + (Gba.SNAP_EW & 0x3FFFF), s, Scene3D.EW, Gba.SNAP_EW_LEN);
        // 0.26: the RAM the shown sprites came from, which drive puts at a dump's end. An older dump has only the RAM after the frame, a frame ahead of OAM
        System.arraycopy(d, d.length >= 0x60C00 + Gba.SNAP_IW_LEN ? 0x60C00 : 0, s, Scene3D.IW0, Gba.SNAP_IW_LEN);
        return s;
    }
    static int count(Scene3D.Layer l) { int n = 0; for (Scene3D.Chunk c : l.active) n += c.n; return n; }
    static void verts(ByteBuffer b, Scene3D.Layer l) { for (Scene3D.Chunk c : l.active) for (int i = 0; i < c.n * Scene3D.STRIDE; i++) b.putFloat(c.v[i]); }
    static void write(Scene3D s, String out) throws Exception {
        int nm = count(s.main), nd = count(s.mid), nf = count(s.fore);
        int N = s.TEX * s.TEX;
        int nsh = s.sheetOn ? s.nSheet + s.nTop : 0;
        ByteBuffer b = ByteBuffer.allocate(120 + 1024 + (6 + nm + nd + nf + s.nSprites + nsh) * 28 + 1024 + 2 * s.FAR_TEX * s.FAR_TEX + 3 * N + s.atlas.length + s.hud.length + 16).order(ByteOrder.LITTLE_ENDIAN);
        int[] h = { nd, nm, nf, s.nSprites, s.mapped ? 1 : 0, s.camX, s.camY, s.skyRgb, s.farOn ? 1 : 0, s.foreSlot,
                    Float.floatToIntBits(s.foreSrc), Float.floatToIntBits(s.foreDst), Float.floatToIntBits(s.farBlendSrc), Float.floatToIntBits(s.farBlendDst),
                    Float.floatToIntBits(s.fadeR), Float.floatToIntBits(s.fadeA), s.area, s.room, s.roomW, s.roomH, s.nBehind, s.sheetOn ? s.nSheet : 0, s.sheetOn ? s.nTop : 0, s.skyGrad ? 1 : 0, Float.floatToIntBits(s.midSrc), Float.floatToIntBits(s.midDst), s.nDeep, Float.floatToIntBits(s.lightX), Float.floatToIntBits(s.lightY), Float.floatToIntBits(s.farScale) };
        for (int v : h) b.putInt(v);
        for (int i = 0; i < 6 * Scene3D.STRIDE; i++) b.putFloat(s.farQuad[i]);
        verts(b, s.mid); verts(b, s.main); verts(b, s.fore);
        for (int i = 0; i < s.nSprites * Scene3D.STRIDE; i++) b.putFloat(s.dyn[i]);
        for (int i = 0; i < nsh * Scene3D.STRIDE; i++) b.putFloat(s.sheet[i]);
        b.put(s.pal); b.put(s.farTex); b.put(s.mid.tex); b.put(s.main.tex); b.put(s.fore.tex); b.put(s.atlas); b.put(s.hud); b.put(s.sheetTex); b.put(s.skyTex);
        b.putInt(s.fDeep); b.putInt(s.fBehind); b.putInt(s.fFront); b.putInt(s.nWall);
        Files.write(Paths.get(out), b.array());
    }
    public static void main(String[] a) throws Exception {
        Scene3D s = new Scene3D();
        s.rom = Files.readAllBytes(Paths.get(a[0])); s.romShift = Gba.romShift(s.rom);
        if (a.length > 3 && a[3].equals("light")) s.skyDim = 0.3f;
        if (System.getenv("NO_OUTLINE") != null) s.outlineStrips = false;   // as the 3DS (tests/ctr/scene_parity.sh runs both ways)
        byte[] f = snap(Files.readAllBytes(Paths.get(a[1])));
        // what the widest of the renderer's cameras needs at the screen's shape, so one file serves them all
        int[] box = new int[4];
        for (float[] p : new float[][] { { 16, 0, 1 }, { 30, -24, 0.92f }, { -10, 18, 1.05f }, { 22, 0, 0.62f }, { 20, 30, 0.78f } }) {   // Renderer3D.preset
            s.setCamera(960, 640, p[0], p[1], p[2], 1);
            int[] r = s.reach();
            for (int i = 0; i < 4; i++) box[i] = Math.max(box[i], r[i]);
        }
        s.setReach(box[0], box[1], box[2], box[3]);
        // BG3 as straight on: the file serves every camera, and view.html centres BG3 for each, as Scene3D.setCamera does in the app (farOx, farOy)
        float[] tilt = { 16, 0, 1 }; s.setCamera(960, 640, tilt[0], tilt[1], tilt[2], 1);
        System.out.println(String.format("bg3 shift tilt %.3f,%.3f", s.farOx, s.farOy));
        s.setReach(box[0], box[1], box[2], box[3]); s.farOx = s.farOy = 0;
        long t0 = System.nanoTime();
        boolean ok = s.build(f);
        long t1 = System.nanoTime();
        s.build(f);
        long t2 = System.nanoTime();
        int nm = count(s.main), nd = count(s.mid), nf = count(s.fore);
        write(s, a[2]);
        System.out.println("mapped " + ok + " area " + s.area + " room " + s.room + " " + s.roomW + "x" + s.roomH + " cam " + s.camX + "," + s.camY + " verts mid " + nd + " main " + nm + " fore " + nf + " (slot " + s.foreSlot + ") sprites " + s.nSprites
                + " first " + (t1 - t0) / 1000 + " us, next " + (t2 - t1) / 1000 + " us");
    }
}
