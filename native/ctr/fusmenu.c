/* fusmenu.c - the launcher and pause menu on the bottom screen: assets/menu/menu.js (0.29's: the standard layout of DUAL PLAYBOOK 05), drawn in the game's own font
 * and colours from the player's ROM (fusgfx.c), at 320 x 240, over the pixel scene (fusscene.c). Every page is one centred column of buttons: the logo or the page's
 * name above it, a line on the picked row under it, the version at the foot. The logo comes from the title screen captured on first start (main.c, as
 * native/extract.c), composited and cut out as assets/menu/fuskit.js does. tests/ctr/link_parity.py compares the pages with the JS.
 *
 * What the 3DS does its own way: no CHANGE ROM (the ROM is a file on the card), no SCREEN LAYOUT, WIDE PICTURE, EFFECTS, TOUCH PAD or RETROACHIEVEMENTS; a ZOOM row
 * in 3D VIEW; CONTROLLER BUTTONS shows a combo's own key alone, so its three columns fit; and a tap, not BACK, takes a wait for a button back. */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include "dual3ds.h"

#define W LINK_W
#define H LINK_H
#define LH 8                                                /* a line's step: the 5-pixel letters and 3 between */
enum { P_MAIN, P_STATES, P_CARDS, P_SETTINGS, P_PICTURE, P_3D, P_GAMEPLAY, P_DEV, P_PANEL, P_BUTTONS, N_PAGES };
static const struct { const char *name; int up; } PAGES[N_PAGES] = { { "", 0 }, { "Save states", 0 }, { "Signed cards", 0 }, { "Settings", 0 }, { "Picture", P_SETTINGS },
    { "3D view", P_PICTURE }, { "Gameplay", P_SETTINGS }, { "Playtest codes", P_GAMEPLAY }, { "Link panel", P_SETTINGS }, { "Controller buttons", P_SETTINGS } };
static int isPause, page = P_MAIN, sel = -1, scroll, tick, toastT, dirty = 1, waiting = -1, dragged;
static char toastMsg[48];
static struct { int page, sel; const char *label; } stack[8]; static int nStack;
typedef struct { int x, y, w, h; } Box;
static struct { int sel, armN, armAct, armUntil, msgT; char msg[32]; } st;
static void stOpen(void);
static int stArmedNow(void);
static int jsRound(double v) { return (int)floor(v + 0.5); }
static int imin(int a, int b) { return a < b ? a : b; }
static int imax(int a, int b) { return a > b ? a : b; }

/* ------------------------------------------------------------------ fuskit.js: the captured title screen, composited: BG0-3 and sprites by priority; and its logo */
static Img *kit, *logo, *logoHalf; static int kitFor;
#define K16(o) (b[o] | b[(o) + 1] << 8)
enum { IO = 8, PAL = IO + 0x60, VRAM = PAL + 0x400, OAM = VRAM + 0x18000 };
static void kitLayer(const uint8_t *b, const uint16_t *col, int n, Img *im) {
    int cnt = K16(IO + 8 + n * 2), sb = (cnt >> 8) & 31, cb = (cnt >> 2) & 3, hof = K16(IO + 0x10 + n * 4) & 511, vof = K16(IO + 0x12 + n * 4) & 511, wide = cnt & 0x4000, tall = cnt & 0x8000;
    for (int sy = 0; sy < 160; sy++) for (int sx = 0; sx < 240; sx++) {
        int lx = (sx + hof) & (wide ? 511 : 255), ly = (sy + vof) & (tall ? 511 : 255), tx = lx >> 3, ty = ly >> 3, blk = sb;
        if (tx >= 32) { blk++; tx -= 32; }
        if (ty >= 32) { blk += wide ? 2 : 1; ty -= 32; }
        int mapAt = VRAM + blk * 0x800 + (ty * 32 + tx) * 2; if (mapAt + 1 >= OAM) continue;
        int e = K16(mapAt), px = lx & 7, py = ly & 7, v;
        if (e & 0x400) px = 7 - px;
        if (e & 0x800) py = 7 - py;
        if (cnt & 0x80) v = b[VRAM + cb * 0x4000 + (e & 0x3FF) * 64 + py * 8 + px];
        else { int by = b[VRAM + cb * 0x4000 + (e & 0x3FF) * 32 + py * 4 + (px >> 1)]; v = px & 1 ? by >> 4 : by & 15; if (v) v += (e >> 12) * 16; }
        if (v) { im->px[sy * 240 + sx] = col[v]; if (im->a) im->a[sy * 240 + sx] = 255; }
    }
}
static void kitBuild(const uint8_t *b) {
    if (!kit) kit = img_new(240, 160, 0);
    uint16_t col[512]; for (int i = 0; i < 512; i++) col[i] = rgb565(fg_rgb((unsigned)K16(PAL + i * 2)));
    for (int i = 0; i < 240 * 160; i++) kit->px[i] = col[0];
    int disp = K16(IO);
    static const int SIZES[12][2] = { { 8, 8 }, { 16, 16 }, { 32, 32 }, { 64, 64 }, { 16, 8 }, { 32, 8 }, { 32, 16 }, { 64, 32 }, { 8, 16 }, { 8, 32 }, { 16, 32 }, { 32, 64 } };
    for (int p = 3; p >= 0; p--) {
        for (int n = 3; n >= 0; n--) if ((disp & (0x100 << n)) && (K16(IO + 8 + n * 2) & 3) == p) kitLayer(b, col, n, kit);
        if (!(disp & 0x1000)) continue;
        int map1d = disp & 0x40;
        for (int s = 127; s >= 0; s--) {
            int o = OAM + s * 8, a0 = K16(o), a1 = K16(o + 2), a2 = K16(o + 4);
            if ((a0 & 0x300) == 0x200 || (a0 >> 14) == 3 || ((a2 >> 10) & 3) != p) continue;
            int sw = SIZES[(a0 >> 14) * 4 + (a1 >> 14)][0], sh = SIZES[(a0 >> 14) * 4 + (a1 >> 14)][1], y = a0 & 255, xx = a1 & 511, t0 = a2 & 0x3FF, pal = 16 + (a2 >> 12);
            int hf = !(a0 & 0x100) && (a1 & 0x1000), vf = !(a0 & 0x100) && (a1 & 0x2000);
            if (y >= 160) y -= 256;
            if (xx >= 240) xx -= 512;
            int tw = sw >> 3;
            for (int j = 0; j < sh; j++) for (int i2 = 0; i2 < sw; i2++) {
                int px = hf ? sw - 1 - i2 : i2, py = vf ? sh - 1 - j : j;
                int t = map1d ? t0 + (py >> 3) * tw + (px >> 3) : t0 + (py >> 3) * 32 + (px >> 3);
                int by = b[VRAM + 0x10000 + (t & 0x3FF) * 32 + (py & 7) * 4 + ((px & 7) >> 1)], v = px & 1 ? by >> 4 : by & 15;
                int X = xx + i2, Y = y + j;
                if (v && X >= 0 && Y >= 0 && X < 240 && Y < 160) kit->px[Y * 240 + X] = col[pal * 16 + v];
            }
        }
    }
    /* the logo alone: each shown layer over nothing; the one that covers the least, but some, is it, cut to its ink */
    if (logo) { img_free(logo); logo = NULL; }
    if (logoHalf) { img_free(logoHalf); logoHalf = NULL; }
    Img *t = img_new(240, 160, 1); int best = 0;
    if (!t) return;
    for (int n = 0; n < 4; n++) {
        if (!(disp & (0x100 << n))) continue;
        memset(t->a, 0, 240 * 160);
        kitLayer(b, col, n, t);
        int cnt = 0, x0 = 240, y0 = 160, x1 = -1, y1 = -1;
        for (int y = 0; y < 160; y++) for (int x = 0; x < 240; x++) if (t->a[y * 240 + x]) { cnt++; x0 = imin(x0, x); x1 = imax(x1, x); y0 = imin(y0, y); y1 = imax(y1, y); }
        if (cnt < 400 || cnt >= 240 * 160 * 0.7 || (logo && cnt >= best)) continue;
        if (logo) img_free(logo);
        best = cnt; logo = img_new(x1 - x0 + 1, y1 - y0 + 1, 1);
        if (!logo) break;
        for (int y = 0; y < logo->h; y++) for (int x = 0; x < logo->w; x++) { int s = (y + y0) * 240 + x + x0; logo->px[y * logo->w + x] = t->px[s]; logo->a[y * logo->w + x] = t->a[s]; }
    }
    img_free(t);
    if (logo && (logoHalf = img_new(logo->w >> 1, logo->h >> 1, 1)))                    /* every other pixel, so each keeps the game's own colour */
        for (int y = 0; y < logoHalf->h; y++) for (int x = 0; x < logoHalf->w; x++) { int s = y * 2 * logo->w + x * 2, d = y * logoHalf->w + x; logoHalf->px[d] = logo->px[s]; logoHalf->a[d] = logo->a[s]; }
}
#undef K16
int kit_ok(void) {
    const uint8_t *b = app_kit();
    if (!b) return 0;
    if (kitFor != app_kit_state() || !kit) { kitBuild(b); kitFor = app_kit_state(); }
    return 1;
}
const Img *kit_img(void) { return kit_ok() ? kit : NULL; }
const Img *kit_logo(void) { return kit_ok() ? logo : NULL; }
/* K.backdrop: scaled to cover, centred (the launcher's top screen) */
void kit_title(uint16_t *out, int w, int h) {
    if (!kit_ok()) return;
    double s = (double)w / 240 > (double)h / 160 ? (double)w / 240 : (double)h / 160;
    int dw = (int)(240 * s + 0.5), dh = (int)(160 * s + 0.5);
    cv_target(out, w, h);
    blitScaled(kit->px, 240, 160, (w - dw) >> 1, (h - dh) >> 1, dw, dh);
}

/* ------------------------------------------------------------------ letters: INK, and text with its 5-pixel glyphs' top at y */
enum { INK_SHADE, INK_GOLD, INK_WHITE, INK_GRAY, INK_BLUE, INK_GREEN, INK_RED };
static uint32_t ink(int i) {
    switch (i) { case INK_SHADE: return C.navy; case INK_GOLD: return C.yellow; case INK_GRAY: return C.pale2; case INK_BLUE: return C.cyan; case INK_GREEN: return C.green; case INK_RED: return C.red; }
    return C.white;
}
static void txt(const char *s, int x, int y, int k) { fg_text(s, x, y, ink(k), 1); }
static void txtC(const char *s, double cx, int y, int k) { txt(s, jsRound(cx - fg_width(s) / 2.0), y, k); }
static void txtR(const char *s, int rx, int y, int k) { txt(s, rx - fg_width(s), y, k); }
static void fitW(const char *s, int w, char *o, size_t n) { snprintf(o, n, "%s", s); size_t l = strlen(o); while (l && fg_width(o) > w) o[--l] = 0; }
/* wrapPx: lines at most w wide (a longer word is cut in two), at most max, the last ending "..." if there was more */
static int wrapPx(const char *s, int w, char o[][FG_LINE], int max) {
    char L[10][FG_LINE], line[FG_LINE] = "", t[FG_LINE * 2 + 2]; int n = 0;
    while (*s && n < 9) {
        char wd[FG_LINE]; int l = 0; while (*s == ' ') s++;
        while (*s && *s != ' ' && l < FG_LINE - 1) wd[l++] = *s++;
        wd[l] = 0;
        if (!l) break;
        while (fg_width(wd) > w && n < 9) {
            if (line[0]) { snprintf(L[n++], FG_LINE, "%s", line); line[0] = 0; }
            char part[FG_LINE]; fitW(wd, w, part, sizeof part); size_t k = strlen(part); if (!k) k = 1;
            if (n < 9) snprintf(L[n++], FG_LINE, "%.*s", (int)k, wd);
            memmove(wd, wd + k, strlen(wd + k) + 1);
        }
        snprintf(t, sizeof t, "%s%s%s", line, line[0] ? " " : "", wd);
        if (strlen(t) < FG_LINE && fg_width(t) <= w) snprintf(line, sizeof line, "%s", t);
        else { if (n < 9) snprintf(L[n++], FG_LINE, "%s", line); snprintf(line, sizeof line, "%s", wd); }
    }
    if (line[0]) snprintf(L[n++], FG_LINE, "%s", line);
    if (n > max) {
        n = max; char *l = L[max - 1]; size_t len;
        for (;;) { snprintf(t, sizeof t, "%s...", l); char *sp = strrchr(l, ' '); if (fg_width(t) <= w || !sp || sp == l) break; *sp = 0; }      /* at a word */
        for (len = strlen(l); len; l[--len] = 0) { snprintf(t, sizeof t, "%s...", l); if (fg_width(t) <= w) break; }
        while (len && strchr(" ,.:;-", l[len - 1])) l[--len] = 0;
        if (len < FG_LINE - 4) strcat(l, "...");
    }
    for (int i = 0; i < n; i++) memcpy(o[i], L[i], FG_LINE);
    return n;
}

/* ------------------------------------------------------------------ rows */
typedef struct { const char *label; char value[40]; int act, arg, head, dim, step; const char *ask, *help; } Row;
static Row rows[32]; static int nRows;
enum { A_NONE, A_RESUME, A_GO, A_RESET, A_QUIT, A_CONTINUE, A_START, A_EXIT, A_BACK, A_SET, A_BIND, A_KEYS_RESET, A_DEV, A_KIT, A_TOUR, A_LINK_TOUR };
enum { S_SHAPE, S_SMOOTH, S_INTEGER, S_COLORFIX, S_BLEND, S_BEZELS, S_STATS, S_3D, S_CAM, S_DEPTH, S_ZOOM, S_LIGHT, S_FRAME, S_AUDIO, S_OC, S_SKIP, S_HEALTH, S_REWIND, S_MUSIC, S_TABSIZE, S_GUIDE, S_ROOMS, S_MAPZOOM };
static Row *row(const char *label, int act, int arg) { Row *r = &rows[nRows < 31 ? nRows++ : 31]; memset(r, 0, sizeof *r); r->label = label; r->act = act; r->arg = arg; return r; }
static const char *onoff(int v) { return v ? "On" : "Off"; }
static Row *opt(const char *label, const char *value, int s) { Row *r = row(label, A_SET, s); r->step = 1; snprintf(r->value, sizeof r->value, "%s", value); return r; }
static void sub(const char *label, int p, const char *value) { Row *r = row(label, A_GO, p); snprintf(r->value, sizeof r->value, "%s", value ? value : ""); }
/* the playtest codes: MainActivity.devAction's words */
static const char *const DEV_WHAT[12] = { "refill", "abilities", "tanks", "maps", "security", "warp:0:0", "warp:1:2", "warp:2:2", "warp:3:2", "warp:4:2", "warp:5:2", "warp:6:2" };
static const char *const DEV_LABEL[12] = { "Refill", "All abilities", "More tanks", "All map data", "Open all hatches", "Warp Main Deck", "Warp Sector 1", "Warp Sector 2", "Warp Sector 3", "Warp Sector 4", "Warp Sector 5", "Warp Sector 6" };
/* the line under the column: what the picked row does. The page first where a label means different things */
static const struct { int page; const char *label, *help; } HELP[] = {
    { P_SETTINGS, "Picture", "3D view, shape, borders" }, { P_SETTINGS, "Gameplay", "Speed, rewind, sound" }, { P_SETTINGS, "Link panel", "Tabs, guide, map" },
    { P_SETTINGS, "Controller buttons", "Which button does what" }, { P_SETTINGS, "Signed cards", "The reports you signed" },
    { P_PICTURE, "3D view", "The game in 3D, its camera" }, { -1, "Picture shape", "3:2 as on the GBA, or wide" }, { -1, "Smooth scaling", "Even letters. Off: hard pixels" }, { -1, "Integer scale", "Even pixels, smaller picture" },
    { -1, "GBA LCD colors", "Colors as the GBA showed them" }, { -1, "Frame blend", "Mixes frames, as the GBA did" }, { -1, "Borders", "Frames in the area's style" }, { -1, "Show FPS", "The frame rate, in the corner" },
    { P_3D, "3D view", "The 2D game, or the 3D view" }, { -1, "Camera", "Where the camera looks from" }, { -1, "Depth", "How deep the blocks are" }, { -1, "Zoom", "In play, the C-Stick too" },
    { -1, "Light on Samus", "A lamp that follows Samus" }, { -1, "Frame the picture", "A border round the picture" },
    { -1, "No slowdown", "Extra speed in busy rooms" }, { -1, "Rewind", "Hold REWIND to go back. Costs speed" }, { -1, "Game sound", "The game's music and sound" },
    { -1, "Skip launcher", "Straight into your last game" }, { -1, "App tour", "A short tour of the launcher" }, { -1, "Reset game", "As the GBA off and on" }, { -1, "Capture title again", "Logo and music, from the ROM" },
    { -1, "Playtest codes", "Cheats for testing" }, { -1, "Tab size", "How tall the Link's tabs are" }, { -1, "Guide", "Where to go next, on the map" }, { -1, "All rooms", "The whole map, unseen too" },
    { -1, "Map zoom", "X2: map squares twice as big" }, { -1, "Link tour", "The Link's tour, again" }, { -1, "Infinite energy", "Energy never runs out" }, { -1, "Refill", "Energy and ammo, full" },
    { -1, "All abilities", "Every beam, bomb and suit" }, { -1, "More tanks", "5 E-tanks, 50 missiles, 20 PB" }, { -1, "All map data", "Every sector's map" }, { -1, "Open all hatches", "Security levels 1 to 4" },
    { -1, "Warp Main Deck", "Samus goes there at once" } };
static const char *helpOf(const Row *r) {
    if (r->help) return r->help;
    const char *l = !strncmp(r->label, "Warp Sector", 11) ? "Warp Main Deck" : r->label, *any = "";
    for (size_t i = 0; i < sizeof HELP / sizeof HELP[0]; i++) if (!strcmp(HELP[i].label, l)) { if (HELP[i].page == page) return HELP[i].help; if (HELP[i].page < 0) any = HELP[i].help; }
    return any;
}
/* a function's keys, as "A / X". The page's three columns are 100 pixels each: a long name leaves its key no room, so there a dash is none and SELECT is SEL */
static void keysOf(int f, char *o, size_t n) {
    o[0] = 0;
    for (int k = 0; k < KEY3_N; k++) if (pf.key[k] == f) { size_t l = strlen(o); snprintf(o + l, n - l, "%s%s", l ? " / " : "", k == KEY3_SELECT ? "SEL" : KEY3_NAME[k]); }
    if (!o[0]) snprintf(o, n, "-");
}
/* CONTROLLER BUTTONS' rows, as Keymap's: the functions, then the COMBO KEY, then the combos */
enum { BIND_COMBO = ACT_N, BIND_FIRST = ACT_N + 1, BIND_N = BIND_FIRST + CB_N };
static void bindRow(int i, const char *label) {
    Row *r = row(strcmp(label, "FAST FORWARD") ? label : "FAST FWD", A_BIND, i);
    if (waiting == i) snprintf(r->value, sizeof r->value, "?");
    else if (i < ACT_N) keysOf(i, r->value, sizeof r->value);
    else { int k = i == BIND_COMBO ? pf.comboKey : pf.combo[i - BIND_FIRST]; snprintf(r->value, sizeof r->value, "%s", k < 0 || k >= KEY3_N ? "-" : k == KEY3_SELECT ? "SEL" : KEY3_NAME[k]); }
}
static int firstSelectable(void) { for (int i = 0; i < nRows; i++) if (!rows[i].head && !rows[i].dim) return i; return 0; }
static void build(void) {
    nRows = 0;
    char v[24]; Row *r;
    switch (page) {
    case P_MAIN:
        if (isPause) {
            row("Resume", A_RESUME, 0); row("Save states", A_GO, P_STATES);
            if (hall_count()) row("Signed cards", A_GO, P_CARDS);
            row("Settings", A_GO, P_SETTINGS); row("Quit to title", A_QUIT, 0);
        } else {
            int have = app_have_auto();
            if (have) row("Continue", A_CONTINUE, 0);
            r = row("Start game", A_START, 0); if (have) r->ask = "Press again. Your saves stay";
            row("Save states", A_GO, P_STATES); row("Settings", A_GO, P_SETTINGS); row("Exit", A_EXIT, 0);
        }
        break;
    case P_STATES: case P_CARDS: row("Back", A_BACK, 0); break;         /* drawn and driven by their own pages */
    case P_SETTINGS:
        sub("Picture", P_PICTURE, NULL); sub("Gameplay", P_GAMEPLAY, NULL); sub("Link panel", P_PANEL, NULL); sub("Controller buttons", P_BUTTONS, NULL);
        if (!isPause && hall_count()) row("Signed cards", A_GO, P_CARDS);                /* the pause menu has it on its first page */
        row("Back", A_BACK, 0);
        break;
    case P_PICTURE:
        sub("3D view", P_3D, onoff(pf.view3d));
        opt("Picture shape", pf.scale == 2 ? "Stretch" : "3:2", S_SHAPE); opt("Smooth scaling", onoff(pf.smooth), S_SMOOTH); opt("Integer scale", onoff(pf.integer), S_INTEGER); opt("GBA LCD colors", onoff(pf.colorfix), S_COLORFIX);
        opt("Frame blend", onoff(pf.blend), S_BLEND); opt("Borders", onoff(pf.bezels), S_BEZELS); opt("Show FPS", onoff(pf.stats), S_STATS);
        row("Back", A_BACK, 0);
        break;
    case P_3D:
        opt("3D view", onoff(pf.view3d), S_3D); opt("Camera", CAM_NAME[pf.cam % N_CAMS], S_CAM);
        snprintf(v, sizeof v, "%d%%", pf.depth4 * 25); opt("Depth", v, S_DEPTH);
        snprintf(v, sizeof v, "%d%%", pf.zoom8 * 100 / 8); opt("Zoom", v, S_ZOOM);
        opt("Light on Samus", onoff(pf.light3d), S_LIGHT); opt("Frame the picture", onoff(pf.frame3d), S_FRAME);
        row("Back", A_BACK, 0);
        break;
    case P_GAMEPLAY: {
        int ms = app_music_state(), kitBusy = app_kit_state() == 1;
        opt("No slowdown", onoff(pf.overclock), S_OC); opt("Rewind", onoff(pf.rewind), S_REWIND); opt("Game sound", onoff(pf.audio), S_AUDIO);
        r = opt("Menu music", pf.menuMusic ? "Title theme" : "Off", S_MUSIC);
        r->help = ms == 1 ? "Being recorded from your ROM" : ms == 0 ? (isPause ? "Not recorded" : "Not recorded. Capture again below") : "The title theme, on the launcher";
        opt("Skip launcher", onoff(pf.skipLauncher), S_SKIP);
        if (isPause) { r = row("Reset game", A_RESET, 0); r->ask = "Unsaved play will be lost"; }
        else {
            row("App tour", A_TOUR, 0);
            r = row(kitBusy ? "Capturing the title..." : ms == 1 ? "Recording the music..." : "Capture title again", A_KIT, 0); r->dim = kitBusy || ms == 1; r->ask = "Press again. It takes a moment";
        }
        if (pf.devUnlock) sub("Playtest codes", P_DEV, NULL);
        row("Back", A_BACK, 0);
        break; }
    case P_DEV:
        opt("Infinite energy", onoff(pf.codeHealth), S_HEALTH);
        for (int i = 0; i < 12; i++) row(DEV_LABEL[i], A_DEV, i);
        row("Back", A_BACK, 0);
        break;
    case P_PANEL: {
        static const char *const TS[3] = { "Normal", "Large", "Larger" };
        opt("Tab size", TS[pf.tabSize % 3], S_TABSIZE); opt("Guide", onoff(pf.guide), S_GUIDE); opt("All rooms", onoff(pf.reveal), S_ROOMS); opt("Map zoom", pf.mapZoom == 2 ? "X2" : "X1", S_MAPZOOM);
        if (isPause) row("Link tour", A_LINK_TOUR, 0);                  /* in play only: the Link's page is quiet otherwise */
        row("Back", A_BACK, 0);
        break; }
    case P_BUTTONS:
        for (int f = 0; f < ACT_N; f++) bindRow(f, ACT_NAME[f]);
        r = row("Combos", A_NONE, 0); r->head = 1;
        bindRow(BIND_COMBO, "COMBO KEY");
        for (int c = 0; c < CB_N; c++) bindRow(BIND_FIRST + c, CB_NAME[c]);
        row("Defaults", A_KEYS_RESET, 0); row("Back", A_BACK, 0);
        break;
    }
    if (sel < 0 || sel >= nRows || rows[sel].head) sel = firstSelectable();
}

/* ------------------------------------------------------------------ asking first: the button turns red and reads SURE?, the line under the column says what a second
 * press does; it lets go by itself after 5 s. A double tap is no answer. Ticks are 50 ms */
#define ARM_T 100
#define DOUBLE_T 7
static struct { const char *label, *line; int at, until; } armed;
static int isArmed(void) { return armed.label && tick < armed.until; }
static void disarm(void) { armed.label = NULL; }
static int isLauncher(void) { return page == P_MAIN && !isPause; }
static struct { int at, del, armT, armI, msgT; const char *msg; } card;
static void openPage(int p) {
    if (p == P_STATES) stOpen();
    if (p == P_CARDS) { card.at = card.del = card.armT = card.msgT = 0; }
}
static void go(int p) {
    disarm();
    if (nStack < 8) { stack[nStack].page = page; stack[nStack].sel = sel; stack[nStack++].label = sel >= 0 && sel < nRows ? rows[sel].label : ""; }
    page = p; sel = 0; scroll = 0; build(); openPage(p);
}
static void back(void) {
    if (waiting >= 0) { waiting = -1; build(); return; }
    if (isArmed()) { disarm(); return; }
    if (page == P_STATES && stArmedNow()) { st.armN = 0; return; }        /* BACK clears an armed button first */
    st.armN = 0;
    if (!nStack) { if (isPause) app_resume(); return; }
    nStack--; page = stack[nStack].page; sel = 0; scroll = 0; build();
    /* on the row that opened the page, by its name: rows come and go (the last signed card deleted) */
    int at = -1; for (int i = 0; i < nRows; i++) if (!strcmp(rows[i].label, stack[nStack].label)) { at = i; break; }
    sel = at >= 0 ? at : imax(0, imin(stack[nStack].sel, nRows - 1));
    if (rows[sel].head) sel = firstSelectable();
}
void menu_toast(const char *m) { snprintf(toastMsg, sizeof toastMsg, "%s", m); toastT = tick + 40; dirty = 1; }
void menu_show(int pause) { isPause = pause; page = P_MAIN; sel = -1; scroll = 0; nStack = 0; disarm(); card.armT = 0; waiting = -1; st.armN = 0; build(); dirty = 1; }

static void setting(int s, int dir) {
    switch (s) {
    case S_SHAPE: pf.scale = pf.scale == 2 ? 0 : 2; break;
    case S_SMOOTH: pf.smooth = !pf.smooth; break;
    case S_INTEGER: pf.integer = !pf.integer; break;
    case S_COLORFIX: pf.colorfix = !pf.colorfix; break;
    case S_BLEND: pf.blend = !pf.blend; break;
    case S_BEZELS: pf.bezels = !pf.bezels; break;
    case S_STATS: pf.stats = !pf.stats; break;
    case S_3D: pf.view3d = !pf.view3d; break;
    case S_CAM: pf.cam = (uint8_t)((pf.cam + 1) % N_CAMS); break;
    case S_DEPTH: { int d = pf.depth4 + (dir < 0 ? -1 : 1); pf.depth4 = (uint8_t)(d < 1 ? 1 : d > 10 ? 10 : d); break; }
    case S_ZOOM: { int z = pf.zoom8 + (dir < 0 ? -1 : 1); pf.zoom8 = (uint8_t)(z < 4 ? 4 : z > 16 ? 16 : z); break; }
    case S_LIGHT: pf.light3d = !pf.light3d; break;
    case S_FRAME: pf.frame3d = !pf.frame3d; break;
    case S_AUDIO: pf.audio = !pf.audio; break;
    case S_OC: pf.overclock = !pf.overclock; break;
    case S_SKIP: pf.skipLauncher = !pf.skipLauncher; break;
    case S_HEALTH: pf.codeHealth = !pf.codeHealth; break;
    case S_REWIND: pf.rewind = !pf.rewind; break;
    case S_MUSIC: pf.menuMusic = !pf.menuMusic; break;
    case S_TABSIZE: pf.tabSize = (uint8_t)((pf.tabSize + (dir < 0 ? 2 : 1)) % 3); break;
    case S_GUIDE: pf.guide = !pf.guide; break;
    case S_ROOMS: pf.reveal = !pf.reveal; break;
    case S_MAPZOOM: pf.mapZoom = pf.mapZoom == 2 ? 1 : 2; break;
    }
    if (s >= S_TABSIZE) { link_opts(); app_prefs_touch(); } else if (s == S_MUSIC) app_prefs_touch(); else app_settings_changed();
}
static int tourAsked, tourStep = -1;
static void doRow(const Row *r, int dir) {
    switch (r->act) {
    case A_RESUME: app_resume(); break;
    case A_GO: go(r->arg); break;
    case A_RESET: app_reset(); break;
    case A_QUIT: app_quit(); break;
    case A_CONTINUE: app_start(1); break;
    case A_START: app_start(0); break;
    case A_EXIT: app_exit(); break;
    case A_BACK: back(); break;
    case A_SET: setting(r->arg, dir); break;
    case A_BIND: waiting = r->arg; if (r->arg == BIND_COMBO) menu_toast("Press the new combo key"); else if (r->arg > BIND_COMBO && pf.comboKey >= 0) { char m[48]; snprintf(m, sizeof m, "Press the button to use with %s", KEY3_NAME[pf.comboKey]); menu_toast(m); } break;
    case A_KEYS_RESET: { Prefs keep = pf; prefs_defaults(); memcpy(keep.key, pf.key, sizeof pf.key); memcpy(keep.combo, pf.combo, sizeof pf.combo); keep.comboKey = pf.comboKey; pf = keep; app_prefs_touch(); menu_toast("Defaults restored"); break; }
    case A_DEV: menu_toast(app_dev(DEV_WHAT[r->arg % 12])); break;
    case A_KIT: app_rebuild_kit(); menu_toast("Capturing from the ROM"); break;
    case A_TOUR: nStack = 0; page = P_MAIN; sel = 0; scroll = 0; tourAsked = 1; tourStep = 0; build(); break;      /* back to the launcher, at the first step */
    case A_LINK_TOUR: link_tour(); app_resume(); break;
    }
}
static void pick(int i, int dir) {
    if (i < 0 || i >= nRows || rows[i].head) return;
    Row r = rows[i];
    if (isArmed() && strcmp(armed.label, r.label)) disarm();
    if (isArmed()) { if (tick - armed.at < DOUBLE_T) return; disarm(); doRow(&r, dir); return; }
    if (r.dim) return;
    if (r.ask) { armed.label = r.label; armed.line = r.ask; armed.at = tick; armed.until = tick + ARM_T; return; }
    doRow(&r, dir);
}
/* the button pressed for the row that waits, as Keymap.assignRow: a button already in use swaps with the one it replaces */
int menu_waiting(void) { return waiting >= 0; }
void menu_key(int k) {
    int i = waiting; waiting = -1; dirty = 1;
    if (i < 0 || k < 0 || k >= KEY3_N) { build(); return; }
    if (i < ACT_N) {
        int prev = pf.key[k], old = -1;
        if (prev != i) {
            for (int j = 0; j < KEY3_N; j++) if (pf.key[j] == i) { if (old < 0) old = j; if (prev < 0) pf.key[j] = -1; }
            if (prev >= 0 && old >= 0) pf.key[old] = (int8_t)prev;
            pf.key[k] = (int8_t)i;
        }
    } else if (i == BIND_COMBO) {
        if (k != pf.comboKey) { for (int c = 0; c < CB_N; c++) if (pf.combo[c] == k) pf.combo[c] = pf.comboKey; pf.comboKey = (int8_t)k; }
    } else if (k == pf.comboKey) menu_toast("Not changed: that is the combo key");
    else {
        int c = i - BIND_FIRST, was = pf.combo[c];
        for (int j = 0; j < CB_N; j++) if (j != c && pf.combo[j] == k) pf.combo[j] = (int8_t)was;
        pf.combo[c] = (int8_t)k;
    }
    app_prefs_touch(); build();
}

/* ------------------------------------------------------------------ SAVE STATES: menu.js's page (DUAL PLAYBOOK\12-save-states.md). Four cards, each with the slot's
 * picture, Slot n, its date and Save and Load. Save on an empty slot saves at once; Save on a used slot and every Load first turn into Sure? (the warning colours)
 * for 3 seconds, and the same button again acts. Only one is armed at a time: any other tap clears it and counts as a first tap; Back clears it. On the launcher
 * Save is dim and a load starts the game from that slot. Buttons: 2i Save and 2i+1 Load of slot i+1, 8 Back */
#define ST_ARM 60                                           /* 3 s of 50 ms ticks */
static Box stB[9];
static int stArmedNow(void) { return st.armN && st.armUntil > tick; }
static int stDim(int i) { if (i == 8) return 0; return i & 1 ? !app_slot((i >> 1) + 1)->time : !isPause; }
static const char *stLabel(int i) {
    if (i == 8) return "Back";
    int act = i & 1 ? 2 : 1;
    if (stArmedNow() && st.armN == (i >> 1) + 1 && st.armAct == act) return "Sure?";
    return act == 1 ? "Save" : "Load";
}
static void stOpen(void) { st.armN = 0; st.msg[0] = 0; st.msgT = 0; st.sel = 0; while (st.sel < 8 && stDim(st.sel)) st.sel++; }
static void stSay(const char *m) { snprintf(st.msg, sizeof st.msg, "%s", m); st.msgT = tick + 80; }
static void stPress(int i) {
    int an = stArmedNow() ? st.armN : 0, aa = st.armAct;
    st.armN = 0;
    if (i == 8) { if (!an) back(); return; }
    if (stDim(i)) return;
    int n = (i >> 1) + 1, act = i & 1 ? 2 : 1;
    if ((act == 2 || app_slot(n)->time) && !(an == n && aa == act)) { st.armN = n; st.armAct = act; st.armUntil = tick + ST_ARM; st.msgT = 0; return; }
    if (act == 1) { char m[32]; if (app_save_slot(n)) snprintf(m, sizeof m, "Saved to slot %d", n); else snprintf(m, sizeof m, "Save failed"); stSay(m); }
    else if (!app_load_slot(n)) stSay("Load failed");     /* a load closes the menu; the game says "Loaded slot n" */
}
/* what the second tap will do, else what just happened */
static void stLine(char *b, size_t n) {
    if (stArmedNow()) {
        if (st.armAct == 1) snprintf(b, n, "Tap again to save over slot %d.", st.armN);
        else snprintf(b, n, "Tap again to load slot %d.%s", st.armN, isPause ? " Play since then is lost." : "");
    } else snprintf(b, n, "%s", st.msgT > tick ? st.msg : "");
}
/* the d-pad: the nearest button that way */
static void stMove(int k) {
    const Box *c = &stB[st.sel]; double cx = c->x + c->w / 2.0, cy = c->y + c->h / 2.0, bs = 1e9; int best = -1, hz = k == MP_LEFT || k == MP_RIGHT;
    for (int i = 0; i < 9; i++) {
        if (i == st.sel) continue;
        const Box *b = &stB[i]; double dx = b->x + b->w / 2.0 - cx, dy = b->y + b->h / 2.0 - cy;
        double along = k == MP_LEFT ? -dx : k == MP_RIGHT ? dx : k == MP_UP ? -dy : dy, across = hz ? dy : dx;
        if (across < 0) across = -across;
        if (along <= 0 || (hz && across > (b->h > c->h ? b->h : c->h))) continue;
        if (along + across * 2 < bs) { bs = along + across * 2; best = i; }
    }
    if (best >= 0) st.sel = best;
}
/* Today, Yesterday or Nov 3, and 14:05, in local time */
static void slotWhen(uint32_t t, char *day, size_t dn, char *tm, size_t tn) {
    static const char *const MON[12] = { "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec" };
    time_t tt = (time_t)t, now = time(NULL); struct tm d = app_when(tt), n = app_when(now), y = n;
    y.tm_mday -= 1; y.tm_hour = 12; y.tm_isdst = -1; mktime(&y);
    if (d.tm_year == n.tm_year && d.tm_mon == n.tm_mon && d.tm_mday == n.tm_mday) snprintf(day, dn, "Today");
    else if (d.tm_year == y.tm_year && d.tm_mon == y.tm_mon && d.tm_mday == y.tm_mday) snprintf(day, dn, "Yesterday");
    else snprintf(day, dn, "%s %d", MON[d.tm_mon], d.tm_mday);
    snprintf(tm, tn, "%d:%02d", d.tm_hour, d.tm_min);
}

/* ------------------------------------------------------------------ SIGNED CARDS: the mission reports signed on the Link screen (hall.c), one at a time, newest
 * first. LEFT / RIGHT: the card before or after; UP picks DELETE, DOWN picks BACK. DELETE asks first */
static int cardArmed(void) { return card.armT > tick; }
static void cardStep(int d) { int to = imax(0, imin(hall_count() - 1, card.at + d)); card.armT = 0; card.msgT = 0; card.at = to; }
static void cardDelete(void) {
    int n = hall_count(); if (card.at < 0 || card.at >= n) return;
    card.del = 1;
    if (!cardArmed() || card.armI != card.at) { card.armI = card.at; card.armT = tick + ARM_T; card.msgT = 0; return; }
    if (card.armT - tick > ARM_T - DOUBLE_T) return;
    card.armT = 0; card.del = 0;                            /* BACK picked again: a third press mustn't start on the next card */
    card.msg = hall_delete(n - 1 - card.at) ? "Card deleted" : "Could not delete it";
    card.msgT = tick + 40; card.at = imax(0, imin(card.at, hall_count() - 1));
}
static void cardsPad(int k) {
    if (k == MP_LEFT) cardStep(-1);
    else if (k == MP_RIGHT) cardStep(1);
    else if (k == MP_UP || k == MP_DOWN) { card.del = k == MP_UP && hall_count() > 0; card.armT = 0; }
    else if (k == MP_OK) { if (card.del) cardDelete(); else back(); }
    else if (k == MP_BACK) { if (cardArmed()) card.armT = 0; else back(); }
}

/* ------------------------------------------------------------------ the launcher's app tour: once by itself, then from APP TOUR under SETTINGS > GAMEPLAY */
static int tourOn(void) { return tourStep >= 0 && isLauncher() && !isArmed(); }
static void tourMark(void) { if (!(pf.toursSeen & 2)) { pf.toursSeen |= 2; app_prefs_touch(); } }
static void tourMaybeStart(void) {
    if (tourAsked || tourStep >= 0 || !isLauncher() || isArmed() || app_kit_state() == 1 || (pf.toursSeen & 2)) return;
    tourAsked = 1; tourStep = 0;
}
enum { TF_NONE, TF_ROM, TF_ROW, TF_FOOT };
typedef struct { const char *title, *words, *label; int frame; } Step;       /* label: the row it's about */
static int tourSteps(Step *s) {
    int n = 0, have = app_have_auto();
    s[n++] = (Step){ "WELCOME", "Fusion Dual plays Metroid Fusion on the top screen, with the Link screen under it: the map, Samus's status and fast-forward.", NULL, TF_NONE };
    s[n++] = (Step){ "YOUR ROM", "This line says which ROM is in. The menus draw with its letters and colors.", NULL, TF_ROM };
    if (have) s[n++] = (Step){ "CONTINUE", "Carries on from where you last left the game. The app keeps your place each time you leave.", "Continue", TF_ROW };
    s[n++] = (Step){ "START GAME", have ? "Starts from the game's title screen. It asks first: CONTINUE's old place is lost when you next leave." : "Starts the game from its title screen, where you pick a save file.", "Start game", TF_ROW };
    s[n++] = (Step){ "SAVE STATES", "Your four slots, each with a picture. Pick LOAD twice on one to start from it.", "Save states", TF_ROW };
    s[n++] = (Step){ "SETTINGS", "The picture, the 3D view, the Link panel, the buttons and more. APP TOUR, under GAMEPLAY, shows this tour again.", "Settings", TF_ROW };
    s[n++] = (Step){ "EXIT", "Closes the app.", "Exit", TF_ROW };
    s[n++] = (Step){ "VERSION", "The app's version, its emulator and the license that comes under.", NULL, TF_FOOT };
    s[n++] = (Step){ "IN PLAY", "In play, tap MENU on the Link screen, press SELECT and START together, or press the button set as PAUSE MENU, to open the pause menu. In menus the pad moves and A picks.", NULL, TF_NONE };
    s[n++] = (Step){ "THE LINK SCREEN", "The Link screen has its own tour. It starts by itself the first time you play, and SETTINGS > LINK PANEL in the pause menu shows it again.", NULL, TF_NONE };
    return n;
}
static void tourGo(int n) { Step s[12]; if (n < 0) tourStep = -1; else if (n >= tourSteps(s)) { tourStep = -1; tourMark(); } else tourStep = n; }
static void tourBack(void) { if (tourStep == 0) { tourStep = -1; tourMark(); } else tourGo(tourStep - 1); }

/* ------------------------------------------------------------------ input. Up up down down left right left right B A on the launcher's main screen shows or hides the playtest codes */
static const int KONAMI[10] = { MP_UP, MP_UP, MP_DOWN, MP_DOWN, MP_LEFT, MP_RIGHT, MP_LEFT, MP_RIGHT, MP_BACK, MP_OK };
static int kon;
static int konami(int k) {
    if (!isLauncher() || isArmed()) { kon = 0; return 0; }
    if (k == KONAMI[kon]) kon++; else kon = k == MP_UP ? (kon == 2 ? 2 : 1) : 0;
    if (kon < 10) return 0;
    kon = 0;
    pf.devUnlock = !pf.devUnlock;
    if (!pf.devUnlock) pf.codeHealth = 0;
    app_prefs_touch();
    menu_toast(pf.devUnlock ? "Playtest codes unlocked" : "Playtest codes hidden");
    return 1;
}
static void sideways(int d);
void menu_pad(int k) {
    build();
    dirty = 1;
    if (tourOn()) { if (k == MP_OK || k == MP_RIGHT) tourGo(tourStep + 1); else if (k == MP_LEFT || k == MP_BACK) tourBack(); build(); return; }     /* up and down do nothing */
    if (konami(k)) { build(); return; }                   /* the final A doesn't also pick a menu item */
    if (isArmed() && !(k == MP_OK && sel >= 0 && !strcmp(rows[sel].label, armed.label))) { disarm(); if (k == MP_BACK) return; }      /* anything but A on it lets it go */
    if (waiting >= 0) return;
    if (page == P_CARDS) { cardsPad(k); build(); return; }
    if (page == P_STATES) {
        if (k == MP_OK) stPress(st.sel); else if (k == MP_BACK) back(); else stMove(k);
        build(); return;
    }
    if (k == MP_UP || k == MP_DOWN) {
        int d = k == MP_UP ? -1 : 1, i = sel;
        do { i = (i + d + nRows) % nRows; } while (rows[i].head && i != sel);
        sel = i;
    } else if (k == MP_OK) pick(sel, 1);
    else if (k == MP_LEFT || k == MP_RIGHT) { int d = k == MP_LEFT ? -1 : 1; if (rows[sel].step) { Row r = rows[sel]; doRow(&r, d); } else sideways(d); }
    else if (k == MP_BACK) back();
    build();
}
typedef struct { int x, y, w, h, kind, arg; } Hit;
enum { H_ROW, H_BLOCK, H_ST, H_TOUR_BACK, H_TOUR_NEXT, H_CARD_NEWER, H_CARD_BACK, H_CARD_OLDER, H_CARD_DELETE };
static Hit hit[48]; static int nHit;
static void addHit(int x, int y, int w, int h, int kind, int arg) { if (nHit < 48) { Hit *b = &hit[nHit++]; b->x = x; b->y = y; b->w = w; b->h = h; b->kind = kind; b->arg = arg; } }
/* a finger acts as it lifts, on what was under it as it landed, and not at all once it has moved: a drag scrolls a long page */
static int downWas, startX, startY, dragY, heldDir; static Hit heldHit; static int heldOn;
void menu_touch(int down, int x, int y) {
    if (down && !downWas) {
        downWas = 1; startX = x; startY = dragY = y; heldOn = 0;
        if (waiting >= 0) return;
        for (int i = nHit - 1; i >= 0; i--) {
            const Hit *b = &hit[i];
            if (x < b->x || x >= b->x + b->w || y < b->y || y >= b->y + b->h) continue;
            heldHit = *b; heldOn = 1; heldDir = x - b->x < b->w / 3.0 ? -1 : 1;
            return;
        }
        return;
    }
    if (down) {
        if (abs(x - startX) + abs(y - startY) > 10) heldOn = 0;
        int dy = y - dragY;
        if (!tourOn() && (dy > 12 || dy < -12)) { scroll = imax(0, scroll - (dy > 0 ? 1 : -1)); dragged = 1; dragY = y; dirty = 1; }
        return;
    }
    if (!downWas) return;
    downWas = 0; dirty = 1;
    if (waiting >= 0) { waiting = -1; menu_toast("Not changed"); build(); return; }        /* a tap takes the wait back (Android: BACK) */
    if (!heldOn) return;
    heldOn = 0; build();
    int a = heldHit.arg;
    switch (heldHit.kind) {
    case H_ROW: sel = a; pick(a, heldDir); break;
    case H_ST: st.sel = a; stPress(a); break;
    case H_TOUR_BACK: tourBack(); break;
    case H_TOUR_NEXT: tourGo(tourStep + 1); break;
    case H_CARD_NEWER: card.del = 0; cardStep(-1); break;
    case H_CARD_OLDER: card.del = 0; cardStep(1); break;
    case H_CARD_BACK: card.armT = 0; back(); break;
    case H_CARD_DELETE: cardDelete(); break;
    }
    build();
}
int menu_tick(void) {
    tick++;
    if (tick % 2 == 0 || toastT >= tick) dirty = 1;         /* the scene's pace: 10 a second */
    if (dirty) { dirty = 0; return 1; }
    return 0;
}

/* ------------------------------------------------------------------ the standard layout (menu.js 0.17): a page fits in steps: the buttons closer together, then the logo at
 * half its size, then DUAL given up, then two columns (down past a column's foot goes on at the next one's top), last one column that scrolls */
#define COLGAP 4
static const int STEPS[5][2] = { { 18, 15 }, { 16, 14 }, { 14, 12 }, { 13, 11 }, { 12, 10 } };      /* a row's step, a button's height */
#define NAME "Metroid Fusion"
enum { HK_PAGE, HK_LOGO, HK_HALF, HK_NAME };
typedef struct { int kind, w, h, dual, from, to; } Head;
typedef struct { int cols, pitch, bh, colW, deep, x0, y0, blockW, blockH, headY, dualY, lineY, footY, lines, scroll, visible; Head head; uint8_t at[32][2]; Box box; } Plan;
static int heads(int mainPage, Head *o) {
    if (!mainPage) { o[0] = (Head){ HK_PAGE, 0, 7, 0, 0, 4 }; return 1; }
    if (kit_logo() && logoHalf) {
        o[0] = (Head){ HK_LOGO, logo->w, logo->h, 1, 0, 2 }; o[1] = (Head){ HK_HALF, logoHalf->w, logoHalf->h, 1, 0, 4 }; o[2] = (Head){ HK_HALF, logoHalf->w, logoHalf->h, 0, 2, 4 };
        return 3;
    }
    int w = fg_width(NAME) * 2;
    o[0] = (Head){ HK_NAME, w, 10, 1, 0, 4 }; o[1] = (Head){ HK_NAME, w, 10, 0, 2, 4 };
    return 2;
}
static int planOver(const Head *h) { return 2 + h->h + (h->dual ? LH : 0) + 4; }
static int flow(const Row *items, int n, int cols, int per, Plan *p) {              /* each item's column and row; 0 if they need more than cols */
    int c = 0, r = 0, deep = 0;
    for (int i = 0; i < n; i++) {
        if (r >= per || (cols > 1 && items && items[i].head && r > 0)) { c++; r = 0; }
        if (i < 32) { p->at[i][0] = (uint8_t)c; p->at[i][1] = (uint8_t)r; }
        r++; if (r > deep) deep = r;
    }
    p->cols = c + 1; p->deep = deep;
    return c < cols;
}
static void planMake(Plan *p, const int *step, const Head *h, int colW, int lines, int under, int scrolls, int mainPage) {
    int footY = H - 8, blockW = p->cols * colW + (p->cols - 1) * COLGAP, blockH = p->deep * step[0] - (step[0] - step[1]);
    int spare = imax(0, footY - 2 - (planOver(h) + blockH + under)), headY = 2 + imin(spare >> 2, 16), y0 = headY - 2 + planOver(h);
    if (mainPage) y0 += imin(spare >> 3, 6);                /* a roomy screen: the column a little under its logo */
    p->pitch = step[0]; p->bh = step[1]; p->head = *h; p->colW = colW; p->x0 = (W - blockW) >> 1; p->y0 = y0; p->blockW = blockW; p->blockH = blockH;
    p->headY = headY; p->dualY = headY + h->h + 2; p->lineY = y0 + blockH + 4; p->footY = footY; p->lines = lines; p->scroll = scrolls; p->visible = 0;
}
static void plan(Plan *p, const Row *items, int count, int labW, const Head *hs, int nh, int lines, int most) {
    int n = imax(1, count), footY = H - 8, mainPage = hs[0].kind != HK_PAGE, one = imin(W - 8, imax(mainPage ? 108 : 148, labW + 20)) & ~1, under = lines ? 4 + lines * LH : 2;
    for (int cols = 1; cols <= most; cols++) for (int k = 0; k < nh; k++) for (int s = hs[k].from; s <= hs[k].to; s++) {
        const int *step = STEPS[s]; int colW = cols == 1 ? one : imin(one, (W - 8 - (cols - 1) * COLGAP) / cols) & ~1;
        if (cols > 1 && colW < labW + 8) continue;
        int room = footY - 2 - planOver(&hs[k]) - under + step[0] - step[1], most1 = room < 0 ? 0 : room / step[0];
        for (int per = (n + cols - 1) / cols; per <= most1; per++) if (flow(items, n, cols, per, p)) { planMake(p, step, &hs[k], colW, lines, under, 0, mainPage); return; }
    }
    const Head *last = &hs[nh - 1]; const int *s1 = STEPS[2]; int vis = imax(1, (footY - 2 - planOver(last) - under + s1[0] - s1[1]) / s1[0]);
    p->cols = 1; p->deep = imin(n, vis);
    for (int i = 0; i < n && i < 32; i++) { p->at[i][0] = 0; p->at[i][1] = (uint8_t)i; }
    planMake(p, s1, last, imin(one, W - 24) & ~1, lines, under, 1, mainPage);          /* room at its right for the arrows */
    p->visible = vis;
}
/* the launcher's plan, held for its most rows and widest labels, so nothing moves as CONTINUE comes and goes; the scene's box beside the column or under it */
#define LAUNCH_MOST 5
static const Plan *layout(void) {
    static Plan P; static int made = -1;
    int k = kit_logo() ? kitFor : 0;
    if (made == k) return &P;
    static const char *const LAB[5] = { "Continue", "Start game", "Save states", "Settings", "Exit" };
    int labW = 0; for (int i = 0; i < 5; i++) labW = imax(labW, fg_width(LAB[i]));
    Head hs[3]; int nh = heads(1, hs);
    plan(&P, NULL, LAUNCH_MOST, labW, hs, nh, 1, 2);
    int bx = P.x0 + P.blockW + 6, hx = imax(bx, ((W + P.head.w) >> 1) + 4), by = P.lineY + LH + 2;
    Box b[3] = { { bx, P.y0, W - bx - 4, P.footY - 3 - P.y0 }, { hx, 4, W - hx - 4, P.footY - 7 }, { 4, by, W - 8, P.footY - 3 - by } };
    P.box = b[0];
    for (int i = 1; i < 3; i++) if (imin(b[i].w, b[i].h) > imin(P.box.w, P.box.h)) P.box = b[i];
    if (imin(P.box.w, P.box.h) < 40) P.box = (Box){ W >> 1, 4, (W >> 1) - 4, imax(40, P.footY - 7) };       /* no room: behind the right half */
    made = k;
    return &P;
}
/* the launcher's rows in its fixed plan: the fewest of its columns that hold them, balanced */
static void arrange(Plan *p, int count, const Plan *l) {
    int n = imax(1, count), cols = 1;
    while (cols < l->cols && (n + cols - 1) / cols > l->deep) cols++;
    int per = (n + cols - 1) / cols;
    *p = *l;
    for (int i = 0; i < n && i < 32; i++) { p->at[i][0] = (uint8_t)(i / per); p->at[i][1] = (uint8_t)(i % per); }
    int used = (n + per - 1) / per;
    p->cols = used; p->deep = per; p->blockW = used * l->colW + (used - 1) * COLGAP; p->x0 = (W - p->blockW) >> 1;
    p->blockH = per * l->pitch - (l->pitch - l->bh); p->lineY = l->y0 + p->blockH + 4;
}

/* ------------------------------------------------------------------ drawing */
static Plan lastPlan; static int havePlan;
static Box tourRow[32], tourRom, tourFoot; static int tourRomOn;
static void panelM(int x, int y, int w, int h) {
    rect(x, y, w, h, C.navy);
    rect(x, y, w, 1, C.cyan4); rect(x, y + h - 1, w, 1, C.cyan4); rect(x, y, 1, h, C.cyan4); rect(x + w - 1, y, 1, h, C.cyan4);
    rect(x, y, 4, 1, C.cyan); rect(x, y, 1, 4, C.cyan); rect(x + w - 4, y + h - 1, 4, 1, C.cyan); rect(x + w - 1, y + h - 4, 1, 4, C.cyan);
}
static void heading(int p, char *o, size_t n) {
    o[0] = 0;
    for (int q = p; q; q = PAGES[q].up) { char t[96]; snprintf(t, sizeof t, "%s%s%s", PAGES[q].name, o[0] ? " - " : "", o); if (o[0] && fg_width(t) > W - 8) break; snprintf(o, n, "%s", t); }
}
/* how wide a row's button needs to be */
static int buttonW(const Row *r) {
    if (r->head) return fg_width(r->label);
    if (page == P_BUTTONS) return 0;                       /* its names and one key fit its three columns; more keys are cut */
    return fg_width(r->label) + (r->value[0] ? fg_width(":") + 4 + fg_width(r->value) : 0);
}
static int valueInk(const char *v, int hot) { return hot ? ((tick >> 3) & 1 ? INK_GOLD : INK_WHITE) : !strcmp(v, "Off") ? INK_GRAY : !strcmp(v, "On") ? INK_GREEN : INK_BLUE; }
/* a button's glass: the pause computer's navy with a cyan edge, bright round the cursor's, red when a press asks first, dark when there's nothing to do */
enum { BS_NONE, BS_DIM, BS_ARMED };
static void box(int x, int y, int w, int h, int on, int state) {
    rect(x, y, w, h, state == BS_ARMED ? C.pink : on ? C.cyan : state == BS_DIM ? C.blue3 : C.cyan4);
    rect(x + 1, y + 1, w - 2, h - 2, state == BS_ARMED ? C.plum : C.navy);
    if (on && state != BS_ARMED) { rect(x + 1, y + 1, 2, h - 2, C.green); rect(x + w - 3, y + 1, 2, h - 2, C.green); rectA(x + 3, y + 1, w - 6, h - 2, 0x10f880, 51); }
}
static void drawButton(int x, int y, int w, int h, const Row *r, int on, int state) {
    box(x, y, w, h, on, state);
    int ty = y + ((h - 5) >> 1), k = state == BS_DIM ? INK_GRAY : on ? INK_GOLD : INK_WHITE, lw = fg_width(r->label), hot = r->act == A_BIND && waiting == r->arg; char v[40];
    if (state == BS_ARMED) { txtC("Sure?", x + w / 2.0, ty, INK_WHITE); return; }
    if (!r->value[0]) { fitW(r->label, w - 8, v, sizeof v); txtC(v, x + w / 2.0, ty, k); return; }
    if (page == P_BUTTONS) {                               /* the function at the left, its key at the right */
        txt(r->label, x + 5, ty, k);
        fitW(r->value, w - 12 - lw, v, sizeof v); txtR(v, x + w - 5, ty, valueInk(v, hot));
        return;
    }
    int cw = fg_width(":"); fitW(r->value, w - 8 - lw - cw - 4, v, sizeof v);
    int tw = lw + 1 + cw + 4 + fg_width(v), tx = jsRound(x + (w - tw) / 2.0);
    txt(r->label, tx, ty, k); txt(":", tx + lw + 1, ty, k);
    txt(v, tx + lw + 1 + cw + 4, ty, state == BS_DIM ? INK_GRAY : valueInk(v, hot));
}
static void drawHead(const Plan *p) {
    const Head *h = &p->head; int x = (W - h->w) >> 1;
    if (h->kind == HK_PAGE) { char t[96]; heading(page, t, sizeof t); txtC(t, W / 2.0, p->headY + 1, INK_GOLD); return; }
    if (h->kind == HK_NAME) { fg_text(NAME, x + 1, p->headY + 1, C.navy, 2); fg_text(NAME, x, p->headY, C.yellow, 2); }
    else blit(h->kind == HK_HALF ? logoHalf : logo, x, p->headY);
    if (h->dual) { txtC("D U A L", W / 2.0 + 1, p->dualY + 1, INK_SHADE); txtC("D U A L", W / 2.0, p->dualY, INK_BLUE); }
}
static void footText(char *o, size_t n) {
    static const char *const CORE[3] = { "mGBA core, MPL 2.0", "mGBA, MPL 2.0", "mGBA" };
    for (int t = 0; t < 3; t++) { snprintf(o, n, "v%s - %s - Dual screen", VERSION_3DS, CORE[t]); if (fg_width(o) <= W - 8) return; }
    snprintf(o, n, "v%s", VERSION_3DS);
}
/* every page but SAVE STATES and SIGNED CARDS: the header, the column of buttons, the lines under it, the foot */
static void columnPage(void) {
    int launcher = isLauncher(), labW = 0, lineW = imin(W - 12, 320), hold = 0, nl = 0, lk[3] = { INK_GRAY, INK_GRAY, INK_GRAY }; static char L[3][FG_LINE];
    for (int i = 0; i < nRows; i++) labW = imax(labW, buttonW(&rows[i]));
    if (launcher) {
        if (app_kit_state() == 1) { snprintf(L[0], FG_LINE, "Preparing the title%.*s", (tick >> 3) % 4, "..."); lk[0] = INK_WHITE; } else snprintf(L[0], FG_LINE, "ROM: Metroid Fusion, Europe");
        nl = hold = 1;
    } else if (page == P_BUTTONS) {
        const Row *r = sel >= 0 && sel < nRows && rows[sel].act == A_BIND ? &rows[sel] : NULL;
        if (waiting < 0 && r && fg_width(r->label) + fg_width(r->value) > 88) snprintf(L[0], FG_LINE, "%s: %s", r->label, r->value);       /* more keys than its button shows */
        else snprintf(L[0], FG_LINE, "%s", waiting >= 0 ? "Press it now. Tap to cancel" : "Pick one, press its new button");
        nl = hold = 1;
    }
    else {                                                 /* what the picked row does; as many lines as the page's longest words need, so nothing moves */
        for (int i = 0; i < nRows; i++) if (!rows[i].head) hold = imax(hold, imax(wrapPx(helpOf(&rows[i]), lineW, L, 2), rows[i].ask ? 1 : 0));
        nl = sel >= 0 && !rows[sel].head ? wrapPx(helpOf(&rows[sel]), lineW, L, 2) : 0;
    }
    Plan p;
    const Plan *l = launcher ? layout() : NULL;
    if (l && !l->scroll) arrange(&p, nRows, l);
    else {
        Head hs[3]; int nh = heads(page == P_MAIN, hs);
        for (;;) { plan(&p, rows, nRows, labW, hs, nh, hold, page == P_BUTTONS ? 3 : 2); if (!p.scroll || hold <= 1 || page == P_BUTTONS) break; hold--; }
    }
    if (isArmed()) { snprintf(L[0], FG_LINE, "%s", armed.line); lk[0] = INK_GOLD; nl = 1; }
    if (nl > p.lines) nl = p.lines;
    drawHead(&p);
    if (launcher && tourOn()) { Step s[12]; int k = tourSteps(s); if (tourStep < k && s[tourStep].label) for (int i = 0; i < nRows; i++) if (!strcmp(rows[i].label, s[tourStep].label)) sel = i; }
    int first = 0;
    if (p.scroll) {
        if (!dragged) { if (sel < scroll) scroll = sel; if (sel >= scroll + p.visible) scroll = sel - p.visible + 1; if (scroll > 0 && rows[scroll - 1].head && sel == scroll) scroll--; }
        first = scroll = imax(0, imin(scroll, imax(0, nRows - p.visible)));
        if (dragged) {                                     /* the cursor comes along, so the next draw doesn't scroll back to it */
            sel = imax(first, imin(first + p.visible - 1, sel));
            if (rows[sel].head) sel += sel + 1 < first + p.visible ? 1 : -1;
        }
    }
    dragged = 0;
    for (int i = 0; i < nRows; i++) {
        int ro = p.at[i][1] - first; const Row *r = &rows[i];
        if (p.scroll && (ro < 0 || ro >= p.visible)) continue;
        int x = p.x0 + p.at[i][0] * (p.colW + COLGAP), y = p.y0 + ro * p.pitch;
        if (r->head) { txtC(r->label, x + p.colW / 2.0, y + ((p.bh - 5) >> 1), INK_GOLD); continue; }
        drawButton(x, y, p.colW, p.bh, r, i == sel, r->dim ? BS_DIM : isArmed() && !strcmp(armed.label, r->label) ? BS_ARMED : BS_NONE);
        if (launcher) tourRow[i] = (Box){ x, y, p.colW, p.bh };
        addHit(x, y - ((p.pitch - p.bh) >> 1), p.colW, p.pitch, H_ROW, i);
    }
    if (p.scroll) {                                        /* more above or below: arrows at the column's right */
        if (first > 0) txt("^", p.x0 + p.colW + 4, p.y0 + 3, INK_GOLD);
        if (first + p.visible < nRows) txt("v", p.x0 + p.colW + 4, p.y0 + (p.visible - 1) * p.pitch + 4, INK_GOLD);
    }
    tourRomOn = 0;
    for (int k = 0; k < nl; k++) {
        char s[FG_LINE]; fitW(L[k], lineW, s, sizeof s); if (!s[0]) continue;
        int w = fg_width(s), x = jsRound(W / 2.0 - w / 2.0), y = p.lineY + k * LH;
        txt(s, x, y, lk[k]);
        if (!tourRomOn) { tourRomOn = 1; tourRom = (Box){ x - 2, p.lineY - 2, w + 4, 9 }; }
    }
    char ft[96]; footText(ft, sizeof ft); int fw = fg_width(ft), fx = jsRound((W - fw) / 2.0);
    txt(ft, fx, p.footY + 1, INK_GRAY);
    tourFoot = (Box){ fx - 2, p.footY - 1, fw + 4, 8 };
    lastPlan = p; havePlan = 1;
}
/* left or right where there are columns: the same row in the next column over, or its last */
static void sideways(int d) {
    if (!havePlan || lastPlan.cols < 2 || sel < 0 || sel >= 32) return;
    int c = lastPlan.at[sel][0] + d, r = lastPlan.at[sel][1], best = -1;
    if (c < 0 || c >= lastPlan.cols) return;
    for (int j = 0; j < nRows; j++) {
        if (lastPlan.at[j][0] != c || rows[j].head) continue;
        if (best < 0 || lastPlan.at[j][1] <= r) best = j;
    }
    if (best >= 0) sel = best;
}
/* the slot's picture; Empty; or for a used slot with no picture, the title screen dimmed (the status screen until there's a title capture) */
static void stPicture(const AppSlot *sl, int x, int y, int w, int h) {
    rect(x, y, w, h, 0);
    if (!sl->time) { rect(x, y, w, h, 0x181c30); txtC("Empty", x + w / 2.0, y + ((h - 5) >> 1), INK_GRAY); return; }
    if (sl->thumb) { blitCentre(sl->thumb, THUMB_W, THUMB_H, x, y, w, h); return; }
    const Img *im = kit_img(); if (!im) im = fg_status;
    if (im) { blitCentre(im->px, im->w, im->h, x, y, w, h); rectA(x, y, w, h, 0x080820, 153); }
    else txtC("No picture", x + w / 2.0, y + ((h - 5) >> 1), INK_GRAY);
}
static void stButton(int i, int x, int y, int w, int h) {
    stB[i] = (Box){ x, y, w, h };
    int on = st.sel == i, dim = stDim(i); const char *lab = stLabel(i); int hot = !strcmp(lab, "Sure?");
    rect(x, y, w, h, on ? C.cyan : hot ? C.pink : dim ? C.blue3 : C.cyan4);
    rect(x + 1, y + 1, w - 2, h - 2, hot ? C.plum : C.navy);
    txtC(lab, x + w / 2.0, y + ((h - 5) >> 1), on ? INK_GOLD : dim ? INK_GRAY : INK_WHITE);
    addHit(x, y, w, h, H_ST, i);
}
/* 2 x 2 here (menu.js: one row on a pane over 3:1, one column on a narrow portrait one). A card puts its words and buttons beside the picture or under it, whichever
 * leaves the bigger picture */
static void statesPage(void) {
    int cols = 2, nr = 2, m = 4, gap = 3, top = 11, lh = 8, bh = 11;
    int colW = imax(44, fg_width("Yesterday") + 2), backW = 40, lineW = W - 2 * m - backW - 6;
    char L[4][FG_LINE]; int foot = imax(18, fg_wrap("Tap again to load slot 4. Play since then is lost.", lineW, L, 4) * 7 + 4);
    int cw = (W - 2 * m - gap * (cols - 1)) / cols, ch = (H - top - foot - 2 - gap * (nr - 1)) / nr;
    int cap2 = fg_width("Slot 4 Yesterday 23:59") + 6 > cw - 6;      /* under the picture: Slot n and the date on one line, or Slot n and the time, then the day */
    int under = imin(ch - 4 - (cap2 ? 2 : 1) * lh - bh - 3, (cw - 4) * 2 / 3), beside = imin(ch - 4, (cw - colW - 6) * 2 / 3);
    int side = beside > under && ch - 4 >= 3 * lh + 2 * bh + 2, ph = imax(8, side ? beside : under), pw = (ph * 3 + 1) / 2;
    txtC("Save states", W / 2.0, 3, INK_GOLD);
    int x0 = (W - cols * cw - (cols - 1) * gap) >> 1;
    for (int i = 0; i < 4; i++) {
        const AppSlot *sl = app_slot(i + 1); int x = x0 + (i % cols) * (cw + gap), y = top + (i / cols) * (ch + gap);
        char nm[12], day[16] = "", tm[8] = ""; snprintf(nm, sizeof nm, "Slot %d", i + 1);
        if (sl->time) slotWhen(sl->time, day, sizeof day, tm, sizeof tm);
        rect(x, y, cw, ch, (st.sel >> 1) == i && st.sel < 8 ? C.cyan : C.cyan4);
        rect(x + 1, y + 1, cw - 2, ch - 2, C.navy);
        if (side) {
            int px = x + 2, tx = px + pw + 4, tw = x + cw - 2 - tx;
            stPicture(sl, px, y + 2, pw, ph);
            txt(nm, tx, y + 3, INK_WHITE);
            if (sl->time) { txt(fg_fit(day, tw), tx, y + 3 + lh, INK_BLUE); txt(tm, tx, y + 3 + 2 * lh, INK_BLUE); }
            else txt("Empty", tx, y + 3 + lh, INK_GRAY);
            int by = y + ch - 2 - 2 * bh - 2;
            stButton(2 * i, tx, by, tw, bh); stButton(2 * i + 1, tx, by + bh + 2, tw, bh);
        } else {
            stPicture(sl, x + ((cw - pw) >> 1), y + 2, pw, ph);
            int ly = y + 2 + ph + 2;
            txt(nm, x + 3, ly, INK_WHITE);
            if (cap2) {
                if (sl->time) txtR(tm, x + cw - 3, ly, INK_BLUE);
                txt(fg_fit(sl->time ? day : "Empty", cw - 6), x + 3, ly + lh, sl->time ? INK_BLUE : INK_GRAY);
            } else {
                char both[32]; snprintf(both, sizeof both, "%s %s", day, tm);
                txtR(sl->time ? fg_fit(both, cw - 10 - fg_width(nm)) : "Empty", x + cw - 3, ly, sl->time ? INK_BLUE : INK_GRAY);
            }
            int bw = (cw - 6) >> 1, by = y + ch - 2 - bh;
            stButton(2 * i, x + 2, by, bw, bh); stButton(2 * i + 1, x + cw - 2 - bw, by, bw, bh);
        }
    }
    /* under the cards: what the second tap will do, or what just happened; Back at the bottom right */
    char lb[64]; stLine(lb, sizeof lb);
    int k = stArmedNow() || strstr(st.msg, "failed") ? INK_RED : INK_GREEN, nl = fg_wrap(lb, lineW, L, 4);
    for (int j = 0; j < nl; j++) if (L[j][0]) txt(L[j], m + 2, H - foot + 4 + j * 7, k);
    stButton(8, W - m - backW, H - foot + 3, backW, 13);
}
static void cardButton(const char *label, int x, int y, int w, int on, int dim, int hot, int kind) {
    box(x, y, w, 13, on, dim ? BS_DIM : hot ? BS_ARMED : BS_NONE);
    txtC(hot ? "Sure?" : label, x + w / 2.0, y + 4, dim ? INK_GRAY : on && !hot ? INK_GOLD : INK_WHITE);
    addHit(x, y, w, 13, dim ? H_BLOCK : kind, 0);
}
static void cardsPage(void) {
    int n = hall_count(), cx = W / 2, bh = 13, by = H - 3 - bh, my = by - 9, top = 12; char b[64];
    card.at = imax(0, imin(card.at, n - 1));
    if (n) snprintf(b, sizeof b, "Signed card %d of %d", card.at + 1, n); else snprintf(b, sizeof b, "Signed cards");
    txtC(b, cx, 4, INK_GOLD);
    if (cardArmed()) snprintf(b, sizeof b, "Press again to delete for good"); else if (card.msgT > tick) snprintf(b, sizeof b, "%s", card.msg);
    else if (!n) snprintf(b, sizeof b, "No signed cards"); else snprintf(b, sizeof b, "Up: delete%s", n > 1 ? " - Left, right: more" : "");
    txtC(b, cx, my, cardArmed() ? INK_GOLD : INK_GRAY);
    int bb = 52, gap = 5, bx = jsRound(cx - bb / 2.0);
    if (n > 1) cardButton("Newer", bx - bb - gap, by, bb, 0, card.at == 0, 0, H_CARD_NEWER);
    cardButton("Back", bx, by, bb, !card.del, 0, 0, H_CARD_BACK);
    if (n > 1) cardButton("Older", bx + bb + gap, by, bb, 0, card.at == n - 1, 0, H_CARD_OLDER);
    if (!n) return;
    const Card *c = hall_card(n - 1 - card.at); if (!c) return;
    int w = imin(W - 8, 340), x = (W - w) >> 1, h = imin(my - 4 - top, jsRound(w * 0.8)), y = top + ((my - 4 - top - h) >> 1);
    panelM(x, y, w, h);
    static const char *const LAB[6] = { "Time", "Items", "E-tanks", "Missiles", "P-bombs", "Abilities" }; char v[6][16]; int nc = c->et >= 0 ? 6 : 2, colW = (w - 22) >> 1;
    snprintf(v[0], 16, "%s", c->time); snprintf(v[1], 16, "%d%%", c->percent); snprintf(v[2], 16, "%d/20", c->et); snprintf(v[3], 16, "%d/48", c->mt); snprintf(v[4], 16, "%d/32", c->pt); snprintf(v[5], 16, "%d", c->ab);
    for (int i = 0; i < nc; i++) { int sx = x + 6 + (i & 1) * (colW + 10), sy = y + 6 + (i >> 1) * LH; txt(LAB[i], sx, sy, INK_GRAY); txtR(v[i], sx + colW, sy, INK_WHITE); }
    int side = imax(imax(fg_width(c->date), fg_width("Delete") + 12), 48) + 2, fx = x + 6, fy = y + 6 + (nc + 1) / 2 * LH + 2, fw = w - 12 - side - 5, fh = y + h - 6 - fy, rx = x + w - 6 - side;
    rect(fx, fy, fw, fh, C.cyan4); rect(fx + 1, fy + 1, fw - 2, fh - 2, 0x080818);
    rect(fx + 8, fy + fh - 10, fw - 16, 1, C.blue3);       /* the signing line */
    txtC(c->date, rx + side / 2.0, fy + 1, INK_WHITE); txtC(c->clock, rx + side / 2.0, fy + 1 + LH, INK_WHITE);
    if (c->dev) { char l[2][FG_LINE]; int k = wrapPx("Dev codes", side, l, 2); for (int i = 0; i < k; i++) txtC(l[i], rx + side / 2.0, fy + 1 + LH * (2 + i), INK_RED); }
    const Img *im = hall_ink(n - 1 - card.at);
    if (im && im->w && im->h) {                            /* the ink, whole, as big as it was written or smaller, on the line */
        double k = fmin(1, fmin((fw - 4) / (double)im->w, (fh - 4) / (double)im->h)); int iw = jsRound(im->w * k), ih = jsRound(im->h * k), ix = jsRound(fx + (fw - iw) / 2.0), iy = fy + fh - 2 - ih;
        if (iw == im->w && ih == im->h) blit(im, ix, iy);
        else for (int j = 0; j < im->h; j++) for (int i = 0; i < im->w; i++) if (im->a[j * im->w + i]) cv_plot(ix + (int)(i * k), iy + (int)(j * k), im->px[j * im->w + i]);     /* smaller: every stroke still there */
    }
    cardButton("Delete", rx, fy + fh - bh, side, card.del, 0, cardArmed(), H_CARD_DELETE);
}
/* last in the draw: the dim, the gold frame, the catch-all, the card where it fits, then its two buttons */
static void drawTour(void) {
    Step s[12]; int k = tourSteps(s), have = 0; Box fr = { 0, 0, 0, 0 };
    if (tourStep >= k) { tourStep = -1; return; }
    const Step *t = &s[tourStep];
    if (t->frame == TF_ROM && tourRomOn) { fr = tourRom; have = 1; }
    if (t->frame == TF_FOOT) { fr = tourFoot; have = 1; }
    if (t->frame == TF_ROW) for (int i = 0; i < nRows; i++) if (!strcmp(rows[i].label, t->label)) { fr = tourRow[i]; have = 1; }
    if (have) {
        int x0 = imax(3, fr.x), y0 = imax(3, fr.y), x1 = imin(W - 3, fr.x + fr.w), y1 = imin(H - 3, fr.y + fr.h); fr = (Box){ x0, y0, x1 - x0, y1 - y0 };
        int hx = fr.x - 3, hy = fr.y - 3, hw = fr.w + 6, hh = fr.h + 6;
        rectA(0, 0, W, hy, 0, 153); rectA(0, hy + hh, W, H - hy - hh, 0, 153); rectA(0, hy, hx, hh, 0, 153); rectA(hx + hw, hy, W - hx - hw, hh, 0, 153);
        rect(fr.x - 3, fr.y - 3, fr.w + 6, 2, 0xffd23c); rect(fr.x - 3, fr.y + fr.h + 1, fr.w + 6, 2, 0xffd23c);
        rect(fr.x - 3, fr.y - 1, 2, fr.h + 2, 0xffd23c); rect(fr.x + fr.w + 1, fr.y - 1, 2, fr.h + 2, 0xffd23c);
    } else rectA(0, 0, W, H, 0, 153);
    addHit(0, 0, W, H, H_BLOCK, 0);                        /* taps reach only the card's buttons */
    static char L[16][FG_LINE]; const int bh = 11;
    int cw = imin(W - 16, 240), n = fg_wrap(t->words, cw - 20, L, 16), ch = 39 + n * 8, cx = (W - cw) >> 1, cy;
    if (!have) cy = (H - ch) >> 1;
    else {
        int above = fr.y - 4 - 2, below = H - (fr.y + fr.h + 4) - 2, fa = above >= ch + 2, fb = below >= ch + 2;
        if (fa && (above >= below || !fb)) cy = imax(2, imin(jsRound((fr.y - 4 - ch) / 2.0), fr.y - 6 - ch));
        else if (fb) { int top = fr.y + fr.h + 4; cy = imax(top + 2, imin(top + jsRound((H - top - ch) / 2.0), H - 2 - ch)); }
        else {                                             /* beside, the wider side first, level with the part's middle */
            int left = fr.x - 4 - 2, right = W - (fr.x + fr.w + 4) - 2, onRight = right >= left, room = imin(240, (onRight ? right : left) - 2);
            if (room < 120) cy = above >= below ? 2 : imax(2, H - 2 - ch);
            else { cw = room; n = fg_wrap(t->words, cw - 20, L, 16); ch = 39 + n * 8; cx = onRight ? fr.x + fr.w + 6 : fr.x - 6 - cw; cy = imax(2, imin(H - 2 - ch, jsRound(fr.y + fr.h / 2.0 - ch / 2.0))); }
        }
    }
    panelM(cx, cy, cw, ch);
    txt(t->title, cx + 10, cy + 6, INK_GOLD);
    char b[12]; snprintf(b, sizeof b, "%d/%d", tourStep + 1, k); txtR(b, cx + cw - 10, cy + 6, INK_GRAY);
    for (int i = 0; i < n; i++) txt(L[i], cx + 10, cy + 18 + i * 8, INK_WHITE);
    int bw = imax(44, fg_width("BACK") + 16), by = cy + ch - 7 - bh;
    for (int i = 0; i < 2; i++) {
        int x = i ? cx + cw - 7 - bw : cx + 7;
        rect(x, by, bw, bh, i ? 0xffd23c : C.cyan4); rect(x + 1, by + 1, bw - 2, bh - 2, i ? C.green3 : C.navy);
        txtC(i ? (tourStep == k - 1 ? "DONE" : "NEXT") : tourStep ? "BACK" : "SKIP", x + bw / 2.0, by + 3, i ? INK_GOLD : INK_WHITE);
        addHit(x, by, bw, bh, i ? H_TOUR_NEXT : H_TOUR_BACK, 0);
    }
}
void menu_draw(uint16_t *fb) {
    nHit = 0;
    cv_target(fb, W, H);
    if (!fg_ok) { rect(0, 0, W, H, 0x10102c); return; }
    if (armed.label && !isArmed()) disarm();
    build();
    if (isLauncher()) tourMaybeStart();
    const Box *sb = &layout()->box;
    cv_target(fb, W, H);                                   /* kit_ok may have drawn elsewhere */
    scene_draw(tick, sb->x, sb->y, sb->w, sb->h);
    if (!isLauncher()) rectA(0, 0, W, H, 0x060614, 159);   /* 10/16 of a dark layer, a GBA blend */
    if (page == P_STATES) statesPage(); else if (page == P_CARDS) cardsPage(); else columnPage();
    if (tourOn()) drawTour();
    if (toastT > tick) {
        int tw = (fg_width(toastMsg) + 22) & ~7, x = (W - tw) >> 1;
        rect(x, H - 34, tw, 24, C.cyan4); rect(x + 1, H - 33, tw - 2, 22, C.navy);
        txtC(toastMsg, W / 2.0, H - 25, INK_WHITE);
    }
}
