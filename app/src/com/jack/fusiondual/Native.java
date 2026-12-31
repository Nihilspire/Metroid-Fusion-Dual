package com.jack.fusiondual;

import java.nio.ByteBuffer;

/** JNI entry points into libfusiondual.so (mGBA libretro core + glue in native/gbajni.c, gbacore.c). */
public final class Native {
    static { System.loadLibrary("fusiondual"); }
    private Native() {}
    /** The crash report (0.12, Crash.java): where a crash in the library writes, and what the app is doing now. */
    public static native void crashSetup(String path);
    public static native void stage(String what);
    public static native int init(String sysDir, String saveDir);
    /** Where game.sav lives from the next load on (0.31: the USA ROM has its own). Unloads what is loaded first. */
    public static native void saveDir(String dir);
    public static native int load(String romPath);
    public static native void unload();
    public static native void reset();
    public static native double fps();
    public static native double rate();
    public static native void setOverclock(boolean on);
    public static native void setColorCorrection(boolean on);
    public static native void setFrameBlend(boolean on);
    /** Frames since load in which the game never waited for vblank (NO SLOWDOWN meter). */
    public static native int lagFrames();
    /** Writes the cartridge save (EEPROM) to disk if it changed. 1 written, 0 unchanged. */
    public static native int saveFlush();
    /** Runs one frame; returns (w << 16 | h) when a new picture was copied into dst. */
    public static native int runFrame(int pad, ByteBuffer dst);
    /** WIDE (0.26): the 2D picture w pixels wide from the next frame on (240 to 400; rooms only, a menu stays 240); 0: the GBA's own. */
    public static native void setWide(int w);
    /** On: the coming frames aren't shown (fast forward runs three to a refresh), so a wide picture isn't drawn and runFrame gives none. */
    public static native void skipPicture(boolean on);
    /** What each pixel of the last picture is, a byte each (fusionwide.h), for 2D's effects. Returns its width, or 0: not a room. */
    public static native int wideClass(ByteBuffer dst);
    public static native int audio(short[] out);
    /** One byte of the GBA address space (02 EWRAM, 03 IWRAM, 04 IO, 05 palette, 06 VRAM, 07 OAM, 08 ROM). */
    public static native int peek(int addr);
    public static native void poke(int addr, int value);
    /** "3001C40:64,2000000:2400" -> hex string of the bytes, in order. */
    public static native String mem(String spec);
    /** n bytes from addr into out[off..]. */
    public static native void read(int addr, byte[] out, int off, int n);
    /** IWRAM as it was when the game made the sprites now on the screen (0.26), n bytes from its start into out[off..]. */
    public static native void readShown(byte[] out, int off, int n);
    /** Plain mGBA save state files. */
    public static native int stateSave(String path);
    public static native int stateLoad(String path);
    /** REWIND (0.12, native/rewind.c): on/off (off frees it), budget MB, a state every n frames. */
    public static native void rewindSet(boolean on, int mb, int every);
    public static native void rewindEvery(int every);
    /** One step back: 1 back, 0 at the oldest, -1 nothing kept. The next runFrame draws it. */
    public static native int rewindStep();
    /** states, history KB, state bytes, last take us, mean us, mean step bytes, budget MB, on, last step, every */
    public static native void rewindInfo(int[] out10);
    /** RetroAchievements, softcore only (0.12, native/ra.c and rajni.c; Ra.java drives them). Text is UTF-8 bytes. */
    public static native boolean raInit();
    public static native void raLogin(byte[] user, byte[] secret, boolean token);
    public static native void raLogout();
    public static native void raLoad(String romPath);
    public static native void raUnload();
    public static native void raReset();
    public static native void raIdle();
    /** The next request: { id, url, post or null, content type or null }, or null after waitMs. */
    public static native String[] raNext(int waitMs);
    public static native void raReply(int id, int status, byte[] body);
    public static native byte[] raPoll();
    public static native byte[] raUser();
    public static native byte[] raGame();
    public static native byte[] raList();
    public static native String raUserAgent();
    /** First start (native/extract.c): boots rom with an empty save folder tmpDir, captures the title screen
     * into outPath ("FEKT"), unloads, points battery saves back at saveDir. Bytes written, or < 0. */
    public static native int extract(String rom, String tmpDir, String saveDir, String outPath);
    /** The launcher's menu music (native/titlemusic.c): records the ROM's title theme into outPath, a WAV, the way extract boots it.
     *  Blocks for its whole length played as fast as the core goes. Returns its length in ms, or <0; -3: musicStop(true), from any thread. */
    public static native int music(String rom, String tmpDir, String saveDir, String outPath);
    public static native void musicStop(boolean stop);
}
