package com.jack.fusiondual;

import android.webkit.ValueCallback;
import java.io.File;
import java.io.FileOutputStream;
import java.io.PrintStream;
import java.io.RandomAccessFile;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.security.MessageDigest;

/** Test copy only (tests/playthrough): plays a tape of buttons and pokes into the app's own frame loop, from power-on to the credits, checks the
 * game's memory at every piece against the PC's run, looks after the Link page's tabs as a player would, and writes files/play.log. */
final class PlayTape {
    static PlayTape on; static volatile int drawn; int drawnWas; long nowT;
    final MainActivity app; final ByteBuffer t; final int frames; final int[] at, off; final String[] md5; final PrintStream log; final File dir;
    int frame, piece, pos, hold, bits, bad, room = -1; long t0 = System.nanoTime(); boolean ended, ff, begun;

    /** files/play.tape, and files/play.from (a piece's number) to go on from its saved state. */
    static void open(MainActivity a) {
        File f = new File(a.getFilesDir(), "play.tape");
        if (!f.exists()) return;
        try { on = new PlayTape(a, f); } catch (Exception e) { android.util.Log.e("PLAY", "tape", e); }
    }

    PlayTape(MainActivity a, File f) throws Exception {
        app = a; dir = a.getFilesDir();
        byte[] b; RandomAccessFile r = new RandomAccessFile(f, "r");
        try { b = new byte[(int) r.length()]; r.readFully(b); } finally { r.close(); }
        t = ByteBuffer.wrap(b).order(ByteOrder.LITTLE_ENDIAN);
        if (t.getInt() != 0x31545046) throw new Exception("not a tape");
        frames = t.getInt(); int n = t.getInt(); at = new int[n]; off = new int[n]; md5 = new String[n];
        for (int i = 0; i < n; i++) {                                 // first frame, where its frames start in the file, the memory's MD5 at its end
            at[i] = t.getInt(); off[i] = t.getInt(); StringBuilder s = new StringBuilder(); for (int k = 0; k < 16; k++) s.append(String.format("%02x", t.get() & 255)); md5[i] = s.toString();
        }
        pos = off[0];
        log = new PrintStream(new FileOutputStream(new File(dir, "play.log"), true), true, "UTF-8");
    }

    /** On the emulation thread, before the first frame. */
    void begin() {
        begun = true; js("localStorage.setItem('fd.tour','1')"); say("TAPE " + frames + " frames, " + at.length + " pieces");
        File from = new File(dir, "play.from");
        if (!from.exists()) return;
        try {
            RandomAccessFile q = new RandomAccessFile(from, "r"); int k = Integer.parseInt(q.readLine().trim()); q.close();
            if (Native.stateLoad(new File(dir, "play" + k + ".st").getAbsolutePath()) == 0) { piece = k; frame = at[k]; pos = off[k]; say("GOING ON from piece " + k); }
            else say("no state for piece " + k);
        } catch (Exception e) { say("play.from: " + e); }
    }

    void say(String s) { log.println(System.currentTimeMillis() + " f" + frame + " " + s); }

    /** The pad for the frame about to run; its pokes are done here. */
    int next(int pad) {
        if (!begun) begin();
        if (ended) return 0;
        if (hold > 0) { hold--; return bits; }
        int h = t.getShort(pos) & 0xFFFF, n = t.get(pos + 2) & 255; pos += 3; bits = h & 0xFFF;
        if ((h & 0x8000) != 0) { for (int i = 0; i < n; i++, pos += 5) Native.poke(t.getInt(pos), t.get(pos + 4) & 255); }
        else hold = n - 1;
        return bits;
    }

    /** After the frame. */
    void after() {
        if (ended) return;
        frame++;
        int m = Gba.u16(Gba.MAIN_MODE);
        if (m == 1) {
            int r = Native.peek(Gba.AREA) << 8 | Native.peek(Gba.ROOM);
            if (r != room && Gba.u16(Gba.SUB_MODE1) == Gba.SUB_PLAYING) { room = r; say("ROOM " + (r >> 8) + ":" + (r & 255) + " event " + Native.peek(0x03000B87)); }
        }
        if (frame == frames || piece + 1 < at.length && frame == at[piece + 1]) {
            String h = hash(); boolean ok = h.equals(md5[piece]); if (!ok) bad++;
            say("PIECE " + piece + (ok ? " SAME" : " DIFFERS " + h) + " event " + Native.peek(0x03000B87) + " " + app.emu.stats);
            piece++;
            if (frame == frames) { ended = true; say("END, pieces that differ: " + bad); return; }
            Native.stateSave(new File(dir, "play" + piece + ".st").getAbsolutePath());
        }
        if (frame % 60 == 0) {
            long w = System.nanoTime(); int g = drawn; double s = (w - nowT) / 1e9; nowT = w;                      // the game's frames and the pictures the 3D view drew, a second
            say("NOW mode " + m + " event " + Native.peek(0x03000B87) + " at " + Native.peek(Gba.AREA) + ":" + Native.peek(Gba.ROOM) + String.format(java.util.Locale.US, " fps %.1f drawn %.1f", 60 / s, (g - drawnWas) / s)); drawnWas = g;
        }
        link();
    }

    static String hash() {
        try {
            byte[] a = new byte[0x7F00], b = new byte[0x40000]; Native.read(0x03000000, a, 0, a.length); Native.read(0x02000000, b, 0, b.length);
            MessageDigest d = MessageDigest.getInstance("MD5"); d.update(a); StringBuilder s = new StringBuilder(); for (byte x : d.digest(b)) s.append(String.format("%02x", x & 255)); return s.toString();
        } catch (Exception e) { return ""; }
    }

    // ---- the Link page, once a minute round: MAP with NEXT open, STATUS, the other sectors' maps, MAP; every tenth minute FF for five seconds
    static final String NEXT = "(function(){var b=__fu.buttons().filter(function(b){return b.label==='NEXT'})[0];if(b&&__fu.quiet().next<0)__fu.tap(b.x+4,b.y+4)})()";
    static final String TELL = "JSON.stringify({tab:__fu.tab(),quiet:__fu.quiet().quiet,report:__fu.quiet().report,next:__fu.quiet().next,goal:__fu.goal(),ram:__fu.seen()})";
    void link() {
        int s = frame % 3600;
        if (s == 0) js("__fu.setTab('map')");
        if (s == 1500) js("__fu.setTab('status')");
        if (s == 2400) js("__fu.setTab('map');__fu.view(" + (frame / 3600 % 7) + ")");
        if (s == 3000) js("__fu.view(-1)");
        if (s % 300 == 60 && s < 1500 || s % 300 == 60 && s >= 3000) js(NEXT);
        if (s % 300 == 150) tell();
        int q = frame % 36000;
        if (q == 20000 || ff && q == 20900) { ff = q == 20000; js("(function(){var b=__fu.buttons().filter(function(b){return b.label==='FF'})[0];if(b)__fu.tap(b.x+2,b.y+2)})()"); say("FF tap"); }
    }
    void js(final String s) { app.evalLink(s); }
    void tell() {
        final String now = "LINK mode " + Gba.u16(Gba.MAIN_MODE) + " event " + Native.peek(0x03000B87) + " at " + Native.peek(Gba.AREA) + ":" + Native.peek(Gba.ROOM) + " cell " + Native.peek(Gba.MAP_X) + "," + Native.peek(Gba.MAP_Y)
                + " energy " + Gba.u16(Gba.EQUIP) + " max " + Gba.u16(Gba.EQUIP + 2) + " missiles " + Gba.u16(Gba.EQUIP + 4) + " ";
        app.ui.post(new Runnable() { public void run() {
            app.link.evaluateJavascript(TELL, new ValueCallback<String>() { public void onReceiveValue(String v) { say(now + v); } });
        } });
    }
}
