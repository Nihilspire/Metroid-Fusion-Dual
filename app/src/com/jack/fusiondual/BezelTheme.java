package com.jack.fusiondual;

import android.graphics.Bitmap;

/**
 * Builds the side-border texture from the room itself: its most common wall block, drawn with the room's live tiles and palette. Pink
 * hull on the Main Deck, ice in Sector 5, vines in Sector 2, with no art shipped in the APK. Keyed per sector + tileset.
 */
final class BezelTheme {
    Bitmap block;          // 16x16
    int accent = 0xFF10F8F8, shade = 0xFF202048, key = -1;

    /** Live data for one sample (MainActivity.Emu.sampleTheme). */
    static final class Snap {
        final byte[] pal = new byte[0x200], vram = new byte[0xC000], map = new byte[0x3000];
        int w, h, cb, tilemap;
    }

    static BezelTheme build(Snap s, byte[] rom, int key) {
        if (s.w < 15 || s.h < 10 || rom == null) return null;
        int pt = s.tilemap - 0x08000000;
        if (pt < 0 || pt + 0x4000 > rom.length) return null;
        int[] counts = new int[0x1000];
        int best = -1, bestN = 0, n = Math.min(s.w * s.h, 0x1800);
        for (int i = 0; i < n; i++) {
            int v = (s.map[i * 2] & 255) | (s.map[i * 2 + 1] & 255) << 8;
            if (v == 0 || v >= 0x1000) continue;                 // bit 15: hatches and such, never the wall
            if (++counts[v] > bestN) { bestN = counts[v]; best = v; }
        }
        if (best < 0) return null;
        BezelTheme th = new BezelTheme();
        th.block = Bitmap.createBitmap(16, 16, Bitmap.Config.ARGB_8888);
        int[] seen = new int[256]; int seenN = 0;
        for (int i = 0; i < 4; i++) {
            int o = pt + best * 8 + i * 2;
            int e = (rom[o] & 255) | (rom[o + 1] & 255) << 8;
            int t = e & 0x3FF, p = (e >> 12) & 15;
            boolean hf = (e & 0x400) != 0, vf = (e & 0x800) != 0;
            for (int y = 0; y < 8; y++) for (int x = 0; x < 8; x++) {
                int sx = hf ? 7 - x : x, sy = vf ? 7 - y : y;
                int b = s.cb * 0x4000 + t * 32 + sy * 4 + (sx >> 1);
                int v = b < s.vram.length ? (s.vram[b] >> ((sx & 1) * 4)) & 15 : 0;
                int ci = v == 0 ? 0 : p * 16 + v;
                int col = Gba.color((s.pal[ci * 2] & 255) | (s.pal[ci * 2 + 1] & 255) << 8);
                th.block.setPixel((i & 1) * 8 + x, (i >> 1) * 8 + y, col);
                if (v != 0 && seenN < seen.length) seen[seenN++] = col;
            }
        }
        th.shade = pick(seen, seenN, false);
        th.accent = pick(seen, seenN, true);
        th.key = key;
        return th;
    }

    private static int lum(int c) { return ((c >> 16) & 255) * 3 + ((c >> 8) & 255) * 6 + (c & 255); }
    private static int pick(int[] c, int n, boolean bright) {
        int best = bright ? 0xFF10F8F8 : 0xFF202048, bl = bright ? -1 : 1 << 30;
        for (int i = 0; i < n; i++) {
            int l = lum(c[i]);
            if (bright ? l > bl : l < bl) { bl = l; best = c[i]; }
        }
        return best;
    }
}
