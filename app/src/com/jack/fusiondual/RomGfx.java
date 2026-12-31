package com.jack.fusiondual;

import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Rect;

import java.io.File;
import java.io.FileInputStream;

/** Graphics read from the player's own ROM at runtime (nothing from the game ships in the APK): here, the pause screen's small capitals. */
final class RomGfx {
    byte[] rom;
    private final Bitmap[] glyphs = new Bitmap[128];
    private final int[] widths = new int[128];
    private final Paint paint = new Paint();
    private final Rect src = new Rect(), dst = new Rect();

    boolean load(File f) {
        try {
            if (!f.exists()) return false;
            byte[] b = new byte[(int) f.length()];
            FileInputStream in = new FileInputStream(f);
            int n = 0; while (n < b.length) { int r = in.read(b, n, b.length - n); if (r < 0) break; n += r; }
            in.close();
            if (b.length != 0x800000) return false;
            rom = b;
            byte[] gfx = lz(Gba.ROM_PAUSE_BG_GFX + Gba.romShift(rom));
            if (gfx == null) { rom = null; return false; }
            for (int i = 0; i < 26; i++) glyph(65 + i, gfx, 96 + i, 1);
            for (int i = 0; i < 10; i++) glyph(48 + i, gfx, 128 + i, 2);
            glyph('/', gfx, 38, 2);
            for (int i = 0; i < HAND.length; i += 2) hand(HAND[i].charAt(0), HAND[i + 1]);
            paint.setFilterBitmap(false);
            return true;
        } catch (Exception e) { return false; }
    }
    boolean ready() { return rom != null; }

    /** GBA BIOS LZ77 */
    private byte[] lz(int off) {
        if (off < 0 || off + 4 >= rom.length || rom[off] != 0x10) return null;
        int n = (rom[off + 1] & 255) | (rom[off + 2] & 255) << 8 | (rom[off + 3] & 255) << 16, o = 0, p = off + 4;
        byte[] out = new byte[n];
        while (o < n && p < rom.length) {
            int fl = rom[p++] & 255;
            for (int i = 0; i < 8 && o < n; i++, fl <<= 1) {
                if ((fl & 0x80) != 0) {
                    int v = (rom[p] & 255) << 8 | (rom[p + 1] & 255); p += 2;
                    int c = (v >> 12) + 3, d = (v & 0xFFF) + 1;
                    for (int k = 0; k < c && o < n; k++, o++) out[o] = o - d >= 0 ? out[o - d] : 0;
                } else out[o++] = rom[p++];
            }
        }
        return out;
    }
    private void glyph(int c, byte[] gfx, int tile, int top) {
        int l = 8, r = -1;
        boolean[][] on = new boolean[5][8];
        for (int y = 0; y < 5; y++) for (int x = 0; x < 8; x++) {
            int b = gfx[tile * 32 + (y + top) * 4 + (x >> 1)] & 255, v = (x & 1) != 0 ? b >> 4 : b & 15;
            on[y][x] = v == 8;
            if (on[y][x]) { if (x < l) l = x; if (x > r) r = x; }
        }
        if (r < 0) { widths[c] = 3; return; }
        Bitmap bm = Bitmap.createBitmap(r - l + 1, 5, Bitmap.Config.ARGB_8888);
        for (int y = 0; y < 5; y++) for (int x = l; x <= r; x++) if (on[y][x]) bm.setPixel(x - l, y, 0xFFFFFFFF);
        glyphs[c] = bm;
        widths[c] = r - l + 1;
    }

    /** 0.12: the marks the font doesn't have, in its style, the same as the menus' (fusgfx.js), so RetroAchievements'
     *  cards can say "ACHIEVEMENT UNLOCKED: 5 POINTS". Five rows each, split by '|'. */
    static final String[] HAND = {
        "-", "000|000|111|000|000", ".", "0|0|0|0|1", ":", "0|1|0|1|0", "'", "1|1|0|0|0",
        "%", "10001|00010|00100|01000|10001", "+", "000|010|111|010|000", "?", "1110|0001|0110|0000|0100",
        ">", "100|010|001|010|100", "<", "001|010|100|010|001", ",", "0|0|0|1|1", "!", "1|1|1|0|1",
        "=", "000|111|000|111|000", "&", "01100|10010|01101|10010|01101" };
    private void hand(char c, String rows) {
        String[] r = rows.split("\\|");
        int w = r[0].length();
        Bitmap bm = Bitmap.createBitmap(w, 5, Bitmap.Config.ARGB_8888);
        for (int y = 0; y < 5; y++) for (int x = 0; x < w; x++) if (r[y].charAt(x) == '1') bm.setPixel(x, y, 0xFFFFFFFF);
        glyphs[c] = bm;
        widths[c] = w;
    }

    /** Width of a string in GBA pixels. */
    int width(String s) {
        int w = 0;
        s = s.toUpperCase();
        for (int i = 0; i < s.length(); i++) { char ch = s.charAt(i); w += (ch < 128 && widths[ch] > 0 ? widths[ch] : 3) + 1; }
        return Math.max(0, w - 1);
    }

    /** Draws text; px is the size of one GBA pixel on screen. */
    void text(Canvas c, String s, float x, float y, float px, int color) {
        if (!ready()) return;
        s = s.toUpperCase();
        paint.setColorFilter(new android.graphics.PorterDuffColorFilter(color, android.graphics.PorterDuff.Mode.MULTIPLY));
        float bx = x;
        for (int i = 0; i < s.length(); i++) {
            char ch = s.charAt(i);
            if (ch >= 128 || glyphs[ch] == null) { bx += 4 * px; continue; }
            src.set(0, 0, widths[ch], 5);
            dst.set(Math.round(bx), Math.round(y), Math.round(bx + widths[ch] * px), Math.round(y + 5 * px));
            c.drawBitmap(glyphs[ch], src, dst, paint);
            bx += (widths[ch] + 1) * px;
        }
        paint.setColorFilter(null);
    }
}
