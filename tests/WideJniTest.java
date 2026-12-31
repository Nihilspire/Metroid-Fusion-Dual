package com.jack.fusiondual;

import java.nio.*;
import java.nio.file.*;

/** The app's own calls for WIDE and 2D's effects (0.26) through the real library on the PC's JVM (widejni.sh): Native.java over gbajni.c, gbacore.c,
 *  fusionwide.c and the core. WideJniTest rom.gba state out.pic: 284 wide with classes; 240 with classes; off; a wrong-sized buffer; three frames to a
 *  refresh with the first two not shown; leaving in the middle of one. out.pic is laid out as drive's dump2, for a byte for byte comparison. */
public class WideJniTest {
    static int fails;
    static void check(String what, boolean ok) { System.out.println((ok ? "PASS " : "FAIL ") + what); if (!ok) fails++; }
    static byte[] bytes(ByteBuffer b, int n) { byte[] o = new byte[n]; b.position(0); b.get(o); b.position(0); return o; }
    public static void main(String[] a) throws Exception {
        String tmp = Files.createTempDirectory("widejni").toString();
        Native.init(tmp, tmp); check("the game loads", Native.load(a[0]) == 0 || Native.fps() > 59); Native.setOverclock(true);
        ByteBuffer px = ByteBuffer.allocateDirect(400 * 160 * 2).order(ByteOrder.nativeOrder()), cls = ByteBuffer.allocateDirect(400 * 160);
        short[] snd = new short[8192]; int r = 0;
        for (int i = 0; i < 30; i++) { r = Native.runFrame(0, px); Native.audio(snd); }
        check("the title is 240 wide with WIDE asked for", r >> 16 == 240); Native.setWide(284); r = Native.runFrame(0, px); check("and has no classes", r >> 16 == 240 && Native.wideClass(cls) == 0);
        Native.setWide(0); Native.stateLoad(a[1]); for (int i = 0; i < 10; i++) r = Native.runFrame(0, px); check("off: 240 x 160", r == (240 << 16 | 160) && Native.wideClass(cls) == 0); byte[] plain = bytes(px, 240 * 320);
        Native.stateLoad(a[1]); Native.setWide(284); for (int i = 0; i < 10; i++) r = Native.runFrame(0, px);
        check("284 x 160 in a room, with classes", r == (284 << 16 | 160) && Native.wideClass(cls) == 284);
        ByteBuffer out = ByteBuffer.allocate(8 + 284 * 480).order(ByteOrder.LITTLE_ENDIAN); out.putInt(284).putInt(284).put(bytes(px, 284 * 320)).put(bytes(cls, 284 * 160)); Files.write(Paths.get(a[2]), out.array());
        check("a buffer too small for the classes is refused", Native.wideClass(ByteBuffer.allocateDirect(1000)) == 0);
        Native.stateLoad(a[1]); Native.setWide(240); for (int i = 0; i < 10; i++) r = Native.runFrame(0, px);
        check("240 with classes is the GBA's own picture", r == (240 << 16 | 160) && Native.wideClass(cls) == 240 && java.util.Arrays.equals(plain, bytes(px, 240 * 320)));
        // the app's loop: only a refresh's last frame is shown
        byte[][] end = new byte[2][];
        for (int skip = 0; skip < 2; skip++) {
            Native.stateLoad(a[1]); Native.setWide(284); int shown = 0;
            for (int k = 0; k < 40; k++) for (int i = 0; i < 3; i++) { if (skip == 1) Native.skipPicture(i < 2); r = Native.runFrame(k % 3 == 0 ? 0x80 : 0, px); if (r != 0) shown++; }
            end[skip] = bytes(px, 284 * 320); if (skip == 1) check("two of three not drawn", shown == 40);
        }
        check("and the last is the same picture", java.util.Arrays.equals(end[0], end[1]));
        Native.skipPicture(true); Native.setWide(0); r = Native.runFrame(0, px); check("WIDE off in the middle of a skip: the next frame shows", r == (240 << 16 | 160));
        Native.setWide(356); Native.skipPicture(true); Native.runFrame(0, px); Native.skipPicture(false); r = Native.runFrame(0, px); check("a new width shows at once", r == (356 << 16 | 160));
        long t = System.nanoTime(); for (int i = 0; i < 20000; i++) Native.wideClass(cls); System.out.println(String.format("wideClass %.3f ms", (System.nanoTime() - t) / 2e10));
        System.out.println("RESULT " + (fails == 0 ? "PASS" : "FAIL " + fails)); System.exit(fails == 0 ? 0 : 1);
    }
}