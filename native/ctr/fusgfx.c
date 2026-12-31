/* fusgfx.c - Metroid Fusion's own graphics, read from the player's ROM: assets/link/fusgfx.js line for line. The pause computer's tiles, palettes and tile maps,
 * the map tiles and sector maps, and its small capitals. Nothing here ships with the app. */
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
#include "dual3ds.h"

enum { BG_GFX = 0x56A8B0, OBJ_GFX = 0x56FD78, MAP_TILES = 0x562604, MAP_PAL = 0x565E04, BG_PAL = 0x565E64, OUTLINE_MAP = 0x574758, STATUS_MAP = 0x574F08,
       MINIMAPS = 0x79C690, ROOMS = 0x79C0F0, SPRITESETS = 0x79B60C };
int fg_ok;
FgColors C;
uint16_t fg_bgRaw[256];
uint32_t fg_bgRgb[256];
const uint8_t *fg_bgGfx, *fg_mapGfx;
Img *fg_status, *fg_outline, *fg_grid;
static const uint8_t *rom; static size_t romLen;

const uint8_t *fg_rom(uint32_t off) { return rom && off < romLen ? rom + off : NULL; }
/* GBA LZ77 */
uint8_t *fg_lz(uint32_t off, int *len) {
    const uint8_t *s = fg_rom(off);
    if (!s || s[0] != 0x10 || off + 4 > romLen) return NULL;
    size_t avail = romLen - off;
    int n = s[1] | s[2] << 8 | s[3] << 16, o = 0; size_t p = 4;
    uint8_t *out = calloc((size_t)n + 1, 1);
    if (!out) return NULL;
    while (o < n && p < avail) {
        int f = s[p++];
        for (int i = 0; i < 8 && o < n; i++, f <<= 1) {
            if (f & 0x80) {
                if (p + 1 >= avail) break;
                int v = s[p] << 8 | s[p + 1]; p += 2;
                int c = (v >> 12) + 3, d = (v & 0xFFF) + 1;
                for (int k = 0; k < c && o < n; k++, o++) out[o] = o >= d ? out[o - d] : 0;
            } else if (p < avail) out[o++] = s[p++];
        }
    }
    if (len) *len = n;
    return out;
}

/** Draws a 4bpp tile into an image. pal: RGB by colour index; clear pixels are left alone. */
void fg_tile(Img *im, const uint8_t *gfx, int t, int palOff, int x, int y, int hf, int vf, const uint32_t *pal) {
    for (int j = 0; j < 8; j++) {
        int sy = vf ? 7 - j : j, yy = y + j;
        if (yy < 0 || yy >= im->h) continue;
        for (int i = 0; i < 8; i++) {
            int sx = hf ? 7 - i : i, b = gfx[t * 32 + sy * 4 + (sx >> 1)], v = sx & 1 ? b >> 4 : b & 15, xx = x + i;
            if (!v || xx < 0 || xx >= im->w) continue;
            im->px[yy * im->w + xx] = rgb565(pal[palOff + v]);
            if (im->a) im->a[yy * im->w + xx] = 255;
        }
    }
}
/** A 30x20 tile map (u16 entries, 32 wide) as a 240x160 image. */
static Img *mapImg(const uint8_t *map, const uint8_t *gfx, const uint32_t *pal) {
    Img *im = img_new(240, 160, 1);
    for (int ty = 0; ty < 20; ty++) for (int tx = 0; tx < 30; tx++) {
        int e = fg_u16(map, (ty * 32 + tx) * 2), t = e & 0x3FF;
        if (t) fg_tile(im, gfx, t, (e >> 12) * 16, tx * 8, ty * 8, e & 0x400, e & 0x800, pal);
    }
    return im;
}

/* ---- font: the pause screen's capitals (tiles 96.. A-Z, 128.. 0-9, 138 -, 38 /). 5 pixels tall, proportional. */
typedef struct { uint8_t rows[5]; int l, w, have; } Glyph;      /* rows: bit x set, x from the glyph's left */
static Glyph glyphs[128];
static void addTile(int ch, const uint8_t *gfx, int t, int top) {
    Glyph *g = &glyphs[ch]; int l = 8, r = -1; uint8_t raw[5] = { 0 };
    for (int y = 0; y < 5; y++) for (int x = 0; x < 8; x++) {
        int b = gfx[t * 32 + (y + top) * 4 + (x >> 1)], v = x & 1 ? b >> 4 : b & 15;
        if (v == 8) { raw[y] |= (uint8_t)(1 << x); if (x < l) l = x; if (x > r) r = x; }
    }
    g->l = r < 0 ? 0 : l; g->w = r < 0 ? 3 : r - l + 1; g->have = 1;
    for (int y = 0; y < 5; y++) g->rows[y] = (uint8_t)(raw[y] >> g->l);
}
/* a few marks the font doesn't have, in its style */
static const char *const HAND[][6] = {
    { "-", "000", "000", "111", "000", "000" }, { ".", "0", "0", "0", "0", "1" }, { ":", "0", "1", "0", "1", "0" }, { "'", "1", "1", "0", "0", "0" },
    { "%", "10001", "00010", "00100", "01000", "10001" }, { "+", "000", "010", "111", "010", "000" }, { "?", "1110", "0001", "0110", "0000", "0100" },
    { ">", "100", "010", "001", "010", "100" }, { "<", "001", "010", "100", "010", "001" }, { "^", "010", "101", "000", "000", "000" }, { "v", "000", "000", "000", "101", "010" },
    { ",", "0", "0", "0", "1", "1" }, { "!", "1", "1", "1", "0", "1" }, { "=", "000", "111", "000", "111", "000" }, { "&", "01100", "10010", "01101", "10010", "01101" } };
static void buildFont(const uint8_t *gfx) {
    memset(glyphs, 0, sizeof glyphs);
    for (int i = 0; i < 26; i++) addTile('A' + i, gfx, 96 + i, 1);
    for (int i = 0; i < 10; i++) addTile('0' + i, gfx, 128 + i, 2);
    addTile('/', gfx, 38, 2);
    for (size_t k = 0; k < sizeof HAND / sizeof HAND[0]; k++) {
        Glyph *g = &glyphs[(unsigned char)HAND[k][0][0]];
        g->l = 0; g->w = (int)strlen(HAND[k][1]); g->have = 1;
        for (int y = 0; y < 5; y++) { g->rows[y] = 0; for (int x = 0; HAND[k][y + 1][x]; x++) if (HAND[k][y + 1][x] == '1') g->rows[y] |= (uint8_t)(1 << x); }
    }
}
/* JS's toUpperCase, then the glyph: 'v' is a glyph of its own, but upper-casing turns it into V, as the page does */
static const Glyph *glyphOf(int c) { c = toupper(c & 127); return glyphs[c].have ? &glyphs[c] : NULL; }
int fg_width(const char *s) {
    int w = 0, n = 0;
    for (; *s; s++, n++) { const Glyph *g = glyphOf((unsigned char)*s); w += (g ? g->w : 3) + 1; }
    return n ? w - 1 : 0;
}
int fg_text(const char *s, int x, int y, uint32_t col, int scale) {
    uint16_t c = rgb565(col);
    if (scale < 1) scale = 1;
    for (; *s; s++) {
        const Glyph *g = glyphOf((unsigned char)*s);
        if (!g) { x += 4 * scale; continue; }
        for (int yy = 0; yy < 5; yy++) for (int xx = 0; xx < g->w; xx++) if (g->rows[yy] >> xx & 1)
            for (int sy = 0; sy < scale; sy++) for (int sx = 0; sx < scale; sx++) cv_plot(x + xx * scale + sx, y + yy * scale + sy, c);
        x += (g->w + 1) * scale;
    }
    return x;
}
void fg_textR(const char *s, int rx, int y, uint32_t col, int scale) { fg_text(s, rx - fg_width(s) * (scale < 1 ? 1 : scale), y, col, scale); }
void fg_textC(const char *s, int cx, int y, uint32_t col, int scale) { int w = fg_width(s) * (scale < 1 ? 1 : scale); fg_text(s, cx - (w >> 1), y, col, scale); }
const char *fg_fit(const char *s, int w) {
    static char buf[4][96]; static int k;
    char *b = buf[k = (k + 1) & 3];
    strncpy(b, s, 95); b[95] = 0;
    size_t n = strlen(b);
    while (n && fg_width(b) > w) b[--n] = 0;
    return b;
}

/* the same at alpha 0-255, for the quiet screen's name */
void fg_textA(const char *s, int x, int y, uint32_t col, int scale, int alpha) {
    for (; *s; s++) {
        const Glyph *g = glyphOf((unsigned char)*s);
        if (!g) { x += 4 * scale; continue; }
        for (int yy = 0; yy < 5; yy++) for (int xx = 0; xx < g->w; xx++) if (g->rows[yy] >> xx & 1) rectA(x + xx * scale, y + yy * scale, scale, scale, col, alpha);
        x += (g->w + 1) * scale;
    }
}
/* words on as many lines of width w as they need, at most max (the last keeps the rest); a word longer than a line is cut. Returns the lines */
int fg_wrap(const char *s, int w, char out[][FG_LINE], int max) {
    int n = 1; out[0][0] = 0;
    for (const char *p = s;;) {
        const char *e = strchr(p, ' '); int len = e ? (int)(e - p) : (int)strlen(p);
        char wd[FG_LINE], tmp[FG_LINE * 2]; if (len > FG_LINE - 1) len = FG_LINE - 1;
        memcpy(wd, p, (size_t)len); wd[len] = 0;
        while (wd[0] && fg_width(wd) > w) wd[strlen(wd) - 1] = 0;
        char *t = out[n - 1];
        strcpy(tmp, t); if (t[0]) strcat(tmp, " "); strcat(tmp, wd);
        if (t[0] && fg_width(tmp) > w && n < max) strcpy(out[n++], wd);
        else { tmp[FG_LINE - 1] = 0; strcpy(t, tmp); }
        if (!e) break;
        p = e + 1;
    }
    return n;
}

/* ---- maps */
static uint16_t *mini[7];
const uint16_t *fg_minimap(int area) {
    if (area < 0 || area > 6) area = 0;
    if (mini[area]) return mini[area];
    const uint8_t *pp = fg_rom(MINIMAPS + area * 4);
    uint16_t *a = calloc(1024, 2);
    if (pp) {
        int n = 0; uint8_t *d = fg_lz(fg_u32(pp, 0) - 0x08000000, &n);
        if (d) { for (int i = 0; i < 1024 && i * 2 + 1 < n; i++) a[i] = (uint16_t)fg_u16(d, i * 2); free(d); }
    }
    return mini[area] = a;
}
FgRoom fg_room(int area, int n) {
    FgRoom r = { 0, 0, 0 };
    const uint8_t *pp = fg_rom(ROOMS + (area & 7) * 4);
    if (!pp) return r;
    const uint8_t *b = fg_rom(fg_u32(pp, 0) - 0x08000000 + n * 60);
    if (b) { r.tileset = b[0]; r.mapX = b[53]; r.mapY = b[54]; }
    return r;
}
/* ---- bosses (fusgfx.js bossRooms, 0.12): every room whose sprite lists hold a boss, an ability's Core-X or a Core-X's resting place, from the room's own data as
   the game loads it (y, x, slot; a slot over 0x10 is the spriteset's entry (slot - 1) % 16, else sprite id slot - 1). Read once a sector. */
#define BOSS_MAX 48
static FgBoss bosses[7][BOSS_MAX]; static int nBosses[7]; static uint8_t bossesRead[7];
static int roomCount(int area) {
    const uint8_t *t = fg_rom(ROOMS); if (!t) return 0;
    uint32_t v = fg_u32(t, area * 4), next = 0;                     /* the room tables sit back to back: the next one up is where this one ends */
    for (int i = 0; i < 8; i++) { uint32_t o = fg_u32(t, i * 4); if (o > v && (!next || o < next)) next = o; }
    int n = next ? (int)((next - v) / 60) : 0;
    return n > 160 ? 160 : n;
}
static int fdiv(int a, int b) { return a >= 0 ? a / b : -((-a + b - 1) / b); }
int fg_bosses(int area, const FgBoss **out) {
    static const uint8_t IDS[17] = { 0x0E, 0x3F, 0x44, 0x45, 0x46, 0x47, 0x48, 0x49, 0x51, 0x54, 0x55, 0x62, 0xA6, 0xAF, 0xC0, 0xC3, 0xCE };
    if (area < 0 || area > 6) area = 0;
    *out = bosses[area];
    if (bossesRead[area]) return nBosses[area];
    bossesRead[area] = 1;
    int n = roomCount(area), k0 = 0; const uint8_t *pp = fg_rom(ROOMS + area * 4);
    if (!pp) return 0;
    uint32_t base = fg_u32(pp, 0) - 0x08000000;
    for (int r = 0; r < n; r++) {
        const uint8_t *e = fg_rom(base + r * 60); if (!e || base + r * 60 + 60 > romLen) break;
        static const uint8_t EV[3] = { 0, 37, 45 }, PTR[3] = { 32, 40, 48 }, SET[3] = { 36, 44, 52 };
        for (int k = 0; k < 3; k++) {
            uint32_t p = fg_u32(e, PTR[k]);
            if ((k && !e[EV[k]]) || p < 0x08000000 || p - 0x08000000 + 72 > romLen) continue;
            const uint8_t *d = rom + (p - 0x08000000), *sp = fg_rom(SPRITESETS + (e[SET[k]] < 129 ? e[SET[k]] : 129) * 4), *ss = sp ? fg_rom(fg_u32(sp, 0) - 0x08000000) : NULL;
            for (int i = 0; i < 24 && d[i * 3] != 0xFF; i++) {
                int sl = d[i * 3 + 2] & 0x7F, id = sl > 0x10 ? (ss ? ss[((sl - 1) % 16) * 2] : 0) : sl - 1;
                if (id <= 0 || !memchr(IDS, id, sizeof IDS) || k0 >= BOSS_MAX) continue;
                FgBoss *b = &bosses[area][k0++];
                b->list = (uint8_t)k; b->ev1 = e[37]; b->ev2 = e[45]; b->id = (uint8_t)id;
                b->x = (short)(e[53] + fdiv(d[i * 3 + 1] - 2, 15)); b->y = (short)(e[54] + fdiv(d[i * 3] - 2, 10));
            }
        }
    }
    return nBosses[area] = k0;
}

/** Draws map cell e (tile | flips | palette row << 12) at x, y. */
void fg_mapCell(Img *im, int e, int x, int y) { fg_tile(im, fg_mapGfx, e & 0x3FF, (e >> 12) * 16, x, y, e & 0x400, e & 0x800, fg_bgRgb); }

int fg_init(const uint8_t *r, size_t n) {
    rom = r; romLen = n; fg_ok = 0;
    int nb = 0, no = 0;
    uint8_t *bg = fg_lz(BG_GFX, &nb), *obj = fg_lz(OBJ_GFX, &no);
    const uint8_t *mp = fg_rom(MAP_PAL), *bp = fg_rom(BG_PAL);
    free(obj);
    if (!bg || nb != 0x8000 || no != 0x8000 || !mp || !bp || !fg_rom(MAP_TILES + 0x3800)) { free(bg); return 0; }
    fg_bgGfx = bg;
    fg_mapGfx = fg_rom(MAP_TILES);
    for (int i = 0; i < 48; i++) fg_bgRaw[i] = (uint16_t)fg_u16(mp, i * 2);
    for (int i = 48; i < 256; i++) fg_bgRaw[i] = (uint16_t)fg_u16(bp, (i - 48) * 2);
    for (int i = 0; i < 256; i++) fg_bgRgb[i] = fg_rgb(fg_bgRaw[i]);
    buildFont(bg);
    uint8_t *sm = fg_lz(STATUS_MAP, NULL), *om = fg_lz(OUTLINE_MAP, NULL);
    if (!sm || !om) { free(sm); free(om); return 0; }
    fg_status = mapImg(sm, bg, fg_bgRgb); fg_outline = mapImg(om, bg, fg_bgRgb);
    free(sm); free(om);
    /* the map screen's background cell */
    fg_grid = img_new(8, 8, 0);
    for (int i = 0; i < 64; i++) fg_grid->px[i] = rgb565(fg_bgRgb[0]);
    fg_tile(fg_grid, fg_mapGfx, 0xA0, 0, 0, 0, 0, 0, fg_bgRgb);
#define COL(n) fg_bgRgb[n]
    C.white = COL(0x51); C.yellow = COL(0x32); C.gold = COL(0x33); C.red = COL(0x34); C.pink = COL(0x35); C.purple = COL(0x36); C.plum = COL(0x37);
    C.green = COL(0x38); C.green2 = COL(0x39); C.green3 = COL(0x3A); C.silver = COL(0x3B); C.grey = COL(0x3C); C.dgrey = COL(0x3D); C.navy = COL(0x3E); C.teal = COL(0x3F);
    C.cyan = COL(0xB8); C.cyan2 = COL(0xB9); C.cyan3 = COL(0xBB); C.cyan4 = COL(0xBC); C.blue = COL(0xB6); C.blue2 = COL(0xB7); C.blue3 = COL(0xB5);
    C.pale = COL(0x88); C.pale2 = COL(0x89); C.steel = COL(0x8A); C.mint = COL(0xBF); C.ink = 0;
#undef COL
    fg_ok = 1;
    return 1;
}
