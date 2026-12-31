/* fuslink.c - Metroid Fusion's Link screen on the 3DS's bottom screen: assets/link/link.js (0.29) line for line, at 320 x 240: two tabs, MAP and STATUS, each with
 * the whole pane; the quiet screen outside play; the FF tab; the end report; the app tour. Drawn as an extension of the game's own pause computer: its tiles,
 * palettes, font, hologram and map cells from the ROM (fusgfx.c), its numbers from RAM (RAM-MAP.md). tests/ctr/link_parity.py compares it with the JS pixel by pixel
 * from the same dumps. A change to link.js needs making here too.
 *
 * What the 3DS does its own way: a MENU button beside FF, where link.js has BACK (there's no BACK key here), and a tap on the quiet screen opens the menu as well; the
 * pause menu takes this screen, so nothing is dimmed for a pause; the settings are Prefs, and the signed reports hall.c's. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <time.h>
#include "dual3ds.h"

#define W LINK_W
#define H LINK_H
static uint16_t buf[W * H];
static int tickN, romOk;
enum { TAB_MAP, TAB_STATUS, NTABS };
static int tab = TAB_MAP;
static const char *const TAB_NAMES[NTABS] = { "MAP", "STATUS" };
static const char *const AREAS[7] = { "MAIN DECK", "SECTOR 1", "SECTOR 2", "SECTOR 3", "SECTOR 4", "SECTOR 5", "SECTOR 6" }, *const CODES[7] = { "BSL", "SRX", "TRO", "PYR", "AQA", "ARC", "NOC" };
enum { MODE_INGAME = 1, MODE_ENDING = 9, MODE_CREDITS = 11 };
typedef struct { int x, y, w, h; } Box;
static struct { int tabY, tabH, ffW, menuW; Box pane; } L;

/* ------------------------------------------------------------------ RAM: link.js's SPEC. Every address is in RAM-MAP.md */
typedef struct {
    uint8_t done[4], count[2], where[2], cell[2], igt[4], pause[1], ev[1], mode[4], esc[6], sam[32], eq[16], vis[896], tanks[2048], entry[28];
    int main, sub, area, roomN, event, energy, maxEnergy, missiles, maxMissiles, pb, maxPb, beams, weapons, suit, security, maps, low;
} Ram;
static Ram ramS; static Ram *ram;
static void readRam(void) {
    Ram *r = &ramS;
    gba_read(0x3000014, r->done, 4); gba_read(0x300001B, r->count, 2); gba_read(0x300002C, r->where, 2); gba_read(0x3000031, r->cell, 2);
    gba_read(0x3000138, r->igt, 4); gba_read(0x3000B84, r->pause, 1); gba_read(0x3000B87, r->ev, 1); gba_read(0x3000BDE, r->mode, 4);
    gba_read(0x30008D7, r->esc, 6); gba_read(0x3001244, r->sam, 32); gba_read(0x3001310, r->eq, 16); gba_read(0x2037C00, r->vis, 896);
    gba_read(0x2037200, r->tanks, 2048); gba_read(0x30000A4, r->entry, 28);
    r->main = r->mode[0] | r->mode[1] << 8; r->sub = r->mode[2] | r->mode[3] << 8;
    r->area = r->where[0]; r->roomN = r->where[1]; r->event = r->ev[0];
    const uint8_t *e = r->eq;
    r->energy = e[0] | e[1] << 8; r->maxEnergy = e[2] | e[3] << 8; r->missiles = e[4] | e[5] << 8; r->maxMissiles = e[6] | e[7] << 8;
    r->pb = e[8]; r->maxPb = e[9]; r->beams = e[10]; r->weapons = e[11]; r->suit = e[12]; r->security = e[13]; r->maps = e[14]; r->low = e[15];
}

/* ------------------------------------------------------------------ ROM */
typedef struct { int a, r, nav; } Event;
static Event EVENTS[110]; static int nEvents; static int TANKS[8][3];
static void loadRom(void) {
    if (!fg_ok) return;
    romOk = 1;
    const uint8_t *ev = fg_rom(FG_EVENTS), *tk = fg_rom(FG_TANKS);
    nEvents = 0;
    if (ev) for (int i = 0; i < 110; i++) { EVENTS[i].a = ev[i * 12]; EVENTS[i].r = ev[i * 12 + 1]; EVENTS[i].nav = ev[i * 12 + 7]; nEvents++; }
    if (tk) for (int i = 0; i < 8; i++) for (int k = 0; k < 3; k++) TANKS[i][k] = tk[i * 3 + k];
}

/* ------------------------------------------------------------------ buttons: what a tap at a place does; parts: where the tour's parts were drawn (link.js mark) */
enum { B_TAB, B_AREA, B_NEXT, B_FF, B_MENU, B_SIG_CLEAR, B_SIG_SAVE, B_SIG_CLOSE, B_TOUR, B_TOUR_BACK, B_TOUR_NEXT };
typedef struct { int x, y, w, h, kind, arg; } Button;
static Button buttons[32]; static int nButtons;
static void addButton(int x, int y, int w, int h, int kind, int arg) { if (nButtons < 32) { Button *b = &buttons[nButtons++]; b->x = x; b->y = y; b->w = w; b->h = h; b->kind = kind; b->arg = arg; } }
enum { PT_NONE, PT_TABS, PT_TABMAP, PT_TABSTATUS, PT_MAP, PT_SECTORS, PT_NEXT, PT_STATUS, PT_STATS, PT_ABILITIES, PT_FF, PT_MENU, PT_N };
static Box part[PT_N]; static uint32_t partOn;
static void mark(int k, int x, int y, int w, int h) { part[k] = (Box){ x, y, w, h }; partOn |= 1u << k; }
static int jsRound(double v) { return (int)floor(v + 0.5); }
/* FG.textC at a place that can fall between pixels: link.js rounds the left edge (Math.round, half up) */
static void textCf(const char *s, double cx, double y, uint32_t col) { fg_text(s, jsRound(cx - floor(fg_width(s) / 2.0)), jsRound(y), col, 1); }
static int floorDiv(int a, int b) { int q = a / b; if ((a % b != 0) && ((a < 0) != (b < 0))) q--; return q; }
static int imin(int a, int b) { return a < b ? a : b; }
static int imax(int a, int b) { return a > b ? a : b; }

/* resize(): two tabs, the pane above them */
static void layout(void) {
    static const double SZ[3] = { 1, 1.4, 1.8 };
    int h = jsRound(14 * SZ[pf.tabSize < 3 ? pf.tabSize : 0]);
    L.tabH = h; L.tabY = H - h; L.ffW = jsRound(22 * h / 14.0); L.menuW = jsRound(34 * h / 14.0);
    L.pane = (Box){ 2, 2, W - 4, H - h - 4 };
}

/* ------------------------------------------------------------------ the quiet screen: outside play the page is the title's logo, dimmed, on the wall, with the FF tab */
static int quiet = 1, quietRun = 99, ffLit;
/* 0 play (or the player's pause, or the ending's report), 1 a scene, 2 no game, 3 a room load or door */
static int quietKind(void) {
    if (!ram) return 2;
    int m = ram->main;
    if (m == MODE_ENDING || m == MODE_CREDITS) return 0;
    if (ram->area > 6 || !ram->maxEnergy) return 1;             /* the new-game intro's values */
    if (m == MODE_INGAME) return ram->sub == 2 || ram->sub == 6 ? 0 : ram->sub == 4 || ram->sub == 5 ? 1 : 3;
    if (m == 3) return ram->pause[0] == 2 ? 0 : 1;
    return 1;
}
static void stepQuiet(void) {
    int k = quietKind();
    quietRun = k == 0 ? 0 : quietRun < 10000 ? quietRun + 1 : quietRun;
    quiet = k != 0 && (k == 2 || quietRun >= (k == 3 ? 15 : 4) || (quiet && quietRun > 0));
}

/* ------------------------------------------------------------------ drawing */
static void draw(void);
/** The wall behind everything: the map screen's grid. */
static void wall(void) { pattern(fg_grid, 0, 0, W, H); }
/** A panel in the status screen's style: dark inside, cyan outline with a little bright corner. */
static void panel(int x, int y, int w, int h) {
    rect(x, y, w, h, C.navy);
    rect(x, y, w, 1, C.cyan4); rect(x, y + h - 1, w, 1, C.cyan4); rect(x, y, 1, h, C.cyan4); rect(x + w - 1, y, 1, h, C.cyan4);
    rect(x, y, 3, 1, C.cyan); rect(x, y, 1, 3, C.cyan); rect(x + w - 3, y + h - 1, 3, 1, C.cyan); rect(x + w - 1, y + h - 3, 1, 3, C.cyan);
}
/** The silver frame of the game's map screen, cut from its tiles, round any box. */
static void frameBox(int x, int y, int w, int h) {
    const Img *o = fg_outline; const int t = 8;
    cv_clip(x, y, w, h);
    for (int xx = x + t; xx < x + w - t; xx += 16) {
        blitSub(o, 40, 152, 16, t, xx, y + h - t);
        blitSubFlipV(o, 40, 152, 16, t, xx, y);
    }
    for (int yy = y + t; yy < y + h - t; yy += 16) { blitSub(o, 0, 64, t, 16, x, yy); blitSub(o, 232, 64, t, 16, x + w - t, yy); }
    blitSubFlipV(o, 0, 152, t, t, x, y);
    blitSubFlipV(o, 232, 152, t, t, x + w - t, y);
    blitSub(o, 0, 152, t, t, x, y + h - t); blitSub(o, 232, 152, t, t, x + w - t, y + h - t);
    cv_noclip();
}
static const char *clockOf(const uint8_t *t) { static char b[24]; snprintf(b, sizeof b, "%d:%02d:%02d", t[0], t[1], t[2]); return b; }
static void quietScreen(void) {
    rectA(0, 0, W, H, 0, 115);
    const Img *l = kit_logo();
    if (l) {
        /* the biggest whole scale that leaves 8 pixels each side, up to 3; the cut is the ink, so its middle goes on the page's middle */
        int s = imax(1, imin(3, imin((W - 16) / l->w, (H - 16) / l->h)));
        blitWholeA(l, jsRound((W - l->w * s) / 2.0), jsRound((H - l->h * s) / 2.0), s, 128);
    } else {
        /* no title capture yet: the name in the game's own font */
        fg_textA("METROID FUSION", W / 2 - fg_width("METROID FUSION"), jsRound(H / 2.0 - 5), C.cyan, 2, 128);
    }
}
/* one of the tab row's buttons: the map screen's green ones */
static void tabButton(int x, int y, int w, int h, int lit) {
    uint32_t e = lit ? C.green : C.teal;
    rect(x + 2, y + 2, w - 4, h - 3, lit ? C.green3 : C.navy);
    rect(x + 2, y + 2, w - 4, 1, e); rect(x + 2, y + 2, 1, h - 3, e); rect(x + w - 3, y + 2, 1, h - 3, e);
}
/** FF at the bottom right, lit while on: the same switch as the FAST key and its combo (main.c app_ff). */
static void ffTab(void) {
    int w = L.ffW, h = L.tabH, x = W - w, y = L.tabY;
    rect(x, y, w, h, C.dgrey); rect(x, y, w, 1, C.silver);
    tabButton(x, y, w, h, ffLit);
    textCf("FF", x + w / 2.0, y + 2 + ((h - 7) >> 1), ffLit ? C.yellow : C.pale2);
    addButton(x, y, w, h, B_FF, 0);
    mark(PT_FF, x, y, w, h);
}

/* ------------------------------------------------------------------ STATUS */
static int paused(void) { return ram->main != MODE_INGAME || ram->sub != 2; }
/* The abilities, as the status screen lists them. Owned ones lit. */
enum { F_BEAMS, F_WEAPONS, F_SUIT, F_EVENT };
static int field(int f) { return f == F_BEAMS ? ram->beams : f == F_WEAPONS ? ram->weapons : ram->suit; }
static const struct { const char *name, *longName; int field, bit; } ABILITIES[18] = {
    { "CHARGE", 0, F_BEAMS, 1 }, { "WIDE", 0, F_BEAMS, 2 }, { "PLASMA", 0, F_BEAMS, 4 }, { "WAVE", 0, F_BEAMS, 8 }, { "ICE", 0, F_BEAMS, 16 },
    { "MISSILE", 0, F_WEAPONS, 1 }, { "SUPER", 0, F_WEAPONS, 2 }, { "ICE M", "ICE MISSILE", F_WEAPONS, 4 }, { "DIFF M", "DIFFUSION", F_WEAPONS, 8 },
    { "BOMB", 0, F_WEAPONS, 16 }, { "POWER B", "POWER BOMB", F_WEAPONS, 32 }, { "VARIA", 0, F_SUIT, 16 }, { "GRAVITY", 0, F_SUIT, 32 },
    { "MORPH", "MORPH BALL", F_SUIT, 64 }, { "HI-JUMP", 0, F_SUIT, 1 }, { "SPEED", "SPEED BOOST", F_SUIT, 2 }, { "SPACE", "SPACE JUMP", F_SUIT, 4 }, { "SCREW", "SCREW ATTACK", F_SUIT, 8 } };
typedef struct { int percent, et, mt, pt, here0, here1; } Progress;
/** Tank counts: the game's own formula. Items % = E-tanks + missile tanks + PB tanks (20 + 48 + 32). */
static Progress progress(void) {
    Ram *r = ram; Progress p;
    int et = floorDiv(r->maxEnergy - 99, 100), mt = floorDiv(r->maxMissiles - 10, 5), pt = floorDiv(r->maxPb - 10, 2);
    p.et = et > 0 ? et : 0; p.mt = mt > 0 ? mt : 0; p.pt = pt > 0 ? pt : 0;
    int a = r->area <= 6 ? r->area : 0, base = a == 0 ? 0 : (a + 1) * 256, n = a == 0 ? 128 : 64, got = 0;
    for (int i = 0; i < n; i++) { if (r->tanks[base + i * 4] == 0xFF) break; got++; }
    int tot = TANKS[a][0] + TANKS[a][1] + TANKS[a][2];
    int pc = p.et + p.mt + p.pt; p.percent = pc < 100 ? pc : 100; p.here0 = got; p.here1 = tot;
    return p;
}
/* Only Samus out of the status screen's hologram (52 x 90 at 89, 55): the leader lines bridged from the rows beside them, the grid's colours cleared, and the dark
 * details inside the visor and chest kept. The colours are the GBA's 5-bit ones either way, so link.js's comparisons hold on 5 bits. */
static Img *suit;
static void suitImage(void) {
    if (suit) return;
    suit = img_new(52, 90, 1);
    for (int y = 0; y < 90; y++) for (int x = 0; x < 52; x++) { int k = (y + 55) * 240 + x + 89; suit->px[y * 52 + x] = fg_status->px[k]; suit->a[y * 52 + x] = fg_status->a[k]; }
    static uint16_t rp[52 * 90]; static uint8_t ra[52 * 90]; memcpy(rp, suit->px, sizeof rp); memcpy(ra, suit->a, sizeof ra);
    static const uint8_t Q[6][5] = { { 71, 73, 70, 22, 51 }, { 74, 74, 75, 22, 25 }, { 75, 77, 78, 21, 51 }, { 83, 86, 87, 22, 51 }, { 96, 99, 95, 0, 7 }, { 100, 103, 104, 0, 6 } };
    for (int q = 0; q < 6; q++) for (int y = Q[q][0]; y <= Q[q][1]; y++) for (int x = Q[q][3]; x <= Q[q][4]; x++) {
        int from = (Q[q][2] - 55) * 52 + x, to = (y - 55) * 52 + x; suit->px[to] = rp[from]; suit->a[to] = ra[from];
    }
    for (int i = 0; i < 52 * 90; i++) {
        int r = suit->px[i] >> 11, g = (suit->px[i] >> 6) & 31, b = suit->px[i] & 31;
        if (!suit->a[i] || g < b || g <= r || b == 31) suit->a[i] = 0;
    }
    uint16_t dark = rgb565(fg_bgRgb[0x3F]);
    for (int row = 1; row < 32; row++) {
        int first = -1, last = -1;
        for (int col = 15; col <= 32; col++) if (suit->a[row * 52 + col]) { if (first < 0) first = col; last = col; }
        for (int col = first + 1; col < last; col++) { int k = row * 52 + col; if (!suit->a[k]) { suit->px[k] = dark; suit->a[k] = 255; } }
    }
}
static struct { int x, y, w, top, bot, height, side, cx, cy, gap, scale; } S;      /* STATUS's numbers, shared by its parts */
static void meter(int i, const char *label, int value, int max, int active, uint32_t col) {
    static const int EMB[3] = { 10, 98, 170 }, EW[3] = { 6, 11, 10 };
    int first = imax(85, S.w / 3), split = (S.w + first) / 2, l0[3] = { 0, first, split }, r0[3] = { first, split, S.w };
    int left = S.x + l0[i], right = S.x + r0[i] - 1, top = S.y + 15, n = right - left; char b[16];
    rect(left, top, n, 28, C.dgrey);
    rect(left + 1, top + 1, n - 2, 26, C.navy);
    rect(left + 1, top + 1, n - 2, 8, C.green3);
    rect(left, top, 1, 27, C.silver);
    rect(left, top, n, 1, C.silver);
    blitSub(fg_status, EMB[i], 17, EW[i], 7, left + 8 - (EW[i] >> 1), top + 1);
    fg_text(label, left + 16, top + 3, C.green, 1);
    if (active) { snprintf(b, sizeof b, "%d", value); fg_text(b, left + 5, top + 13, C.yellow, 1); } else fg_text("--", left + 5, top + 13, C.steel, 1);
    if (active) { snprintf(b, sizeof b, "/ %d", max); fg_textR(b, right - 4, top + 13, C.green, 1); } else fg_textR("LOCKED", right - 4, top + 13, C.steel, 1);
    int count = (n - 7) / 4, filled = active && max ? (count * value + max - 1) / max : 0;
    for (int k = 0; k < count; k++) rect(left + 4 + k * 4, top + 21, 3, 3, k < filled ? col : C.blue2);
    if (!i && value <= 30 && (tickN & 4)) rect(left, top, n, 2, C.red);
}
static void lead(int dir, int sy, int offset) {
    int end = S.cx + dir * (S.gap - 1), elbow = S.cx + dir * (S.gap - 6), target = S.cy + offset * S.scale;
    rect(imin(end, elbow), sy, 6, 1, C.cyan2);
    rect(elbow, imin(sy, target), 1, abs(target - sy) + 1, C.cyan2);
    rect(imin(elbow, S.cx), target, abs(S.cx - elbow), 1, C.cyan2);
}
static void group(int left, int start, const char *title, int from, int end) {
    double step = (S.height - 5) / 11.0; int base = S.top + (start ? 5 : 0), yy = base + (int)floor(step * start), rowsN = end - from + 1;
    int gh = (int)floor(step * (start + rowsN)) - (int)floor(step * start);
    panel(left, yy, S.side, gh);
    rect(left + 1, yy, S.side - 2, 8, C.cyan2);
    rect(left + 1, yy, S.side - 2, 1, C.mint);
    rect(left + 1, yy + 7, S.side - 2, 1, C.cyan3);
    fg_text(title, left + 4, yy + 1, C.navy, 1);
    lead(left == S.x ? -1 : 1, yy + 4, from == 0 ? -6 : from == 5 ? 8 : from == 9 ? -22 : 19);
    int total = 0;
    for (int k = from; k < end; k++) {
        int on = (field(ABILITIES[k].field) & ABILITIES[k].bit) != 0, ty = base + (int)floor(step * (start + k - from + 1.45)) - 2;
        rect(left + 3, ty, 5, 5, on ? C.green : C.cyan4);
        if (!on) rect(left + 4, ty + 1, 3, 3, C.navy);
        const char *nm = ABILITIES[k].longName ? ABILITIES[k].longName : ABILITIES[k].name;
        fg_text(fg_width(nm) <= S.side - 14 ? nm : ABILITIES[k].name, left + 12, ty, on ? C.cyan : C.steel, 1);
        total += on;
    }
    char b[16]; snprintf(b, sizeof b, "%d/%d", total, end - from);
    fg_textR(b, left + S.side - 3, yy + 1, C.navy, 1);
}
static void stat(int index, const char *label, const char *value, uint32_t color, int bottom) {
    int center = S.x + (int)floor(S.w * (index + .5) / 3), width = fg_width(label) + 5 + fg_width(value);
    fg_text(label, center - (width >> 1), bottom + 24, C.steel, 1);
    fg_textR(value, center + (width + 1) / 2, bottom + 24, color, 1);
}
static void drawStatus(const Box *p) {
    Ram *r = ram; char b[40];
    frameBox(p->x, p->y, p->w, p->h);
    int w = imin(p->w - 18, 510), h = imin(p->h - 8, 336), x = (W - w) >> 1, y = p->y + ((p->h - h - 8) >> 1), cx = W >> 1;
    int a = r->area <= 6 ? r->area : 0; Progress data = progress();
    S.x = x; S.y = y; S.w = w; S.cx = cx;
    rect(x, y + 3, w, 9, C.green3);
    rect(x, y + 3, w, 1, C.green2);
    snprintf(b, sizeof b, "%s  %s", AREAS[a], CODES[a]); fg_text(b, x + 4, y + 5, C.yellow, 1);
    if (paused()) fg_textC("PAUSE", cx, y + 5, C.white, 1);
    snprintf(b, sizeof b, "TIME %s", clockOf(r->igt)); fg_textR(b, x + w - 4, y + 5, C.white, 1);
    meter(0, "ENERGY", r->energy, r->maxEnergy, 1, r->energy <= 30 ? C.red : C.pink);
    meter(1, "MISSILES", r->missiles, r->maxMissiles, r->weapons & 1, C.yellow);
    meter(2, "P-BOMBS", r->pb, r->maxPb, (r->weapons & 48) == 48, C.cyan);
    mark(PT_STATUS, x, y, w, 43);

    S.top = y + 46; S.bot = y + h - 38; S.height = S.bot - S.top;
    S.side = (int)floor((w - 68) * .4) + 4;
    S.cy = ((S.top + S.bot) >> 1) - 4; S.gap = (w >> 1) - S.side;
    S.scale = S.height >= 190 && S.gap >= 56 ? 2 : 1;
    const char *suitName = r->suit & 32 ? "GRAVITY SUIT" : r->suit & 16 ? "VARIA SUIT" : "FUSION SUIT";
    /* the map grid, as a holographic column; the four leads follow the groups' headers */
    uint32_t BAND[6] = { C.blue3, C.plum, C.purple, C.purple, C.plum, C.blue3 };
    for (int i = -3; i < 3; i++) for (int j = S.top; j < S.bot - 10; j += 8) rect(cx + i * 8 + 1, j, 7, imin(7, S.bot - 10 - j), BAND[i + 3]);
    rect(cx - S.gap + 3, S.bot - 9, S.gap * 2 - 6, 9, C.navy);
    fg_textC(suitName, cx, S.bot - 7, C.green, 1);
    group(x, 0, "BEAM", 0, 5);
    group(x, 6, S.side < 83 ? "AMMO" : "MISSILE", 5, 9);
    group(x + w - S.side, 0, "GEAR", 9, 13);
    group(x + w - S.side, 5, "MOVE", 13, 18);
    suitImage();
    blitWholeA(suit, cx - 26 * S.scale, S.cy - 45 * S.scale, S.scale, 255);
    mark(PT_ABILITIES, x, S.top, w, S.height);
    int bottom = y + h - 35, mid = x + (int)floor(w * .51);
    panel(x, bottom, w, 18);
    panel(x, bottom + 20, w, 13);
    fg_text("E-TANKS", x + 4, bottom + 7, C.pink, 1);
    int tx = x + fg_width("E-TANKS") + 10, tw = floorDiv(mid - tx - 4, 10);
    for (int i = 0; i < 20; i++) {
        int px = tx + (i % 10) * tw, py = bottom + 4 + 6 * (i / 10);
        rect(px, py, tw - 1, 5, i < data.et ? C.pink : C.blue2);
        if (i >= r->energy / 100) rect(px + 1, py + 1, tw - 3, 3, C.navy);
    }
    fg_text("HATCH", mid + 3, bottom + 7, C.cyan, 1);
    int lx = mid + fg_width("HATCH") + 8, lw = floorDiv(x + w - lx - 1, 4); uint32_t LK[4] = { C.cyan2, C.green, C.yellow, C.red };
    for (int i = 0; i < 4; i++) {
        int open = r->security != 255 && r->security > i;
        rect(lx + i * lw, bottom + 4, lw - 2, 11, open ? LK[i] : C.blue2);
        snprintf(b, sizeof b, "L%d", i + 1); fg_textC(b, lx + i * lw + (lw >> 1) - 1, bottom + 7, open ? C.navy : C.steel, 1);
    }
    snprintf(b, sizeof b, "%d%%", data.percent); stat(0, "ITEMS", b, C.white, bottom);
    snprintf(b, sizeof b, "%d/%d", data.here0, data.here1); stat(1, "SECTOR", b, C.white, bottom);
    if (r->esc[0]) { snprintf(b, sizeof b, "%d%d:%d%d", r->esc[2], r->esc[3], r->esc[4], r->esc[5]); stat(2, "ESC", b, tickN & 4 ? C.pink : C.white, bottom); }
    else { snprintf(b, sizeof b, "%d", r->count[0]); stat(2, "SKILLS", b, C.white, bottom); }
    mark(PT_STATS, x, bottom, w, 33);
}

/* ------------------------------------------------------------------ map: the game's sector maps, in its own cells */
typedef struct { uint8_t key[128 + 8]; int have; Img *pic; int x0, y0, x1, y1; uint16_t cells[1024]; } MapPic;
static MapPic pics[7];
static int mapBoxOn; static Box mapBox;
static float mapPanX, mapPanY; static int viewArea = -1, viewUntil; static float followX, followY; static int followOn;
static void cellsFor(int area, uint16_t *out) {
    /* MinimapSetVisitedTiles + MinimapSetCollectedItems, for any sector */
    Ram *r = ram; const uint16_t *raw = fg_minimap(area); int base = area * 128, dl = (r->maps >> area) & 1;
    memcpy(out, raw, 1024 * 2);
    if (!pf.reveal) for (int y = 0; y < 32; y++) {
        uint32_t bits = (uint32_t)r->vis[base + y * 4] | (uint32_t)r->vis[base + y * 4 + 1] << 8 | (uint32_t)r->vis[base + y * 4 + 2] << 16 | (uint32_t)r->vis[base + y * 4 + 3] << 24;
        for (int x = 0; x < 32; x++) {
            int i = y * 32 + x, v = out[i], on = (bits >> x) & 1;
            if (on) { if (!(v & 0x2000)) out[i] = (uint16_t)(v | 0x1000); }
            else if (dl) { if (v & 0x2000) out[i] = 0xA0; }
            else out[i] = 0xA0;
        }
    }
    int tb = area == 0 ? 0 : (area + 1) * 256, n = area == 0 ? 128 : 64;
    for (int i = 0; i < n; i++) {
        int o = tb + i * 4; if (r->tanks[o] == 0xFF) break;
        FgRoom rm = fg_room(area, r->tanks[o]);
        int cx = floorDiv(r->tanks[o + 2] - 2, 15) + rm.mapX, cy = floorDiv(r->tanks[o + 3] - 2, 10) + rm.mapY;
        if (cx >= 0 && cy >= 0 && cx < 32 && cy < 32) out[cy * 32 + cx]++;
    }
}
static MapPic *mapPic(int area) {
    MapPic *m = &pics[area]; uint8_t k[128 + 8];
    memcpy(k, ram->vis + area * 128, 128);
    int tb = area == 0 ? 0 : (area + 1) * 256, nt = 0;
    for (int i = 0; i < 256; i += 4) { if (ram->tanks[tb + i] == 0xFF) break; nt++; }
    k[128] = (uint8_t)pf.reveal; k[129] = (uint8_t)ram->maps; k[130] = (uint8_t)nt; memset(k + 131, 0, 5);
    if (m->have && !memcmp(m->key, k, sizeof k)) return m;
    memcpy(m->key, k, sizeof k); m->have = 1;
    uint16_t *cells = m->cells;
    cellsFor(area, cells);
    if (!m->pic) m->pic = img_new(256, 256, 1);
    memset(m->pic->a, 0, 256 * 256);
    for (int i = 0; i < 1024; i++) { int e = cells[i], t = e & 0x3FF; fg_mapCell(m->pic, t == 0xA0 ? 0xA0 : e, (i % 32) * 8, (i >> 5) * 8); }
    m->x0 = 32; m->y0 = 32; m->x1 = -1; m->y1 = -1;
    for (int i = 0; i < 1024; i++) if ((cells[i] & 0x3FF) != 0xA0 && (cells[i] & 0x3FF) != 0x1F) {
        int cx = i % 32, cy = i >> 5;
        if (cx < m->x0) m->x0 = cx; if (cx > m->x1) m->x1 = cx; if (cy < m->y0) m->y0 = cy; if (cy > m->y1) m->y1 = cy;
    }
    return m;
}
/* Bosses on the map (link.js bossMarks, 0.12): from the ROM's own sprite lists (fg_bosses), where the room's list holds one at this point in the story, lit until
 * beaten, then dim; only on cells the map shows. Beaten: what it leaves behind, or the event the game counts. A Core-X's resting place (0x0E) with no boss beside it
 * is that sector's beam Core-X (Charge in Sector 1, Wide in Sector 3). */
static int beatenRule(int id, int area, int *f, int *bit) {
    static const uint8_t R[16][3] = { { 0x3F, F_SUIT, 64 }, { 0x44, F_SUIT, 1 }, { 0x45, F_SUIT, 2 }, { 0x46, F_SUIT, 16 }, { 0x47, F_SUIT, 4 }, { 0x48, F_SUIT, 32 }, { 0x49, F_SUIT, 8 },
        { 0x51, F_SUIT, 4 }, { 0x54, F_BEAMS, 4 }, { 0x55, F_BEAMS, 8 }, { 0x62, F_EVENT, 40 }, { 0xA6, F_SUIT, 2 }, { 0xAF, F_SUIT, 16 }, { 0xC0, F_EVENT, 102 }, { 0xC3, F_EVENT, 108 }, { 0xCE, F_SUIT, 32 } };
    if (id == 0x0E) { *f = F_BEAMS; *bit = area == 1 ? 1 : area == 3 ? 2 : 0; return *bit != 0; }
    for (int i = 0; i < 16; i++) if (R[i][0] == id) { *f = R[i][1]; *bit = R[i][2]; return 1; }
    return 0;
}
/* one boss, two room versions: one mark, the later id in each pair */
static int sameAs(int id) { return id == 0x47 ? 0x51 : id == 0xAF ? 0x46 : id == 0x45 ? 0xA6 : id == 0x48 ? 0xCE : 0; }
typedef struct { int k, x, y, id, beaten; } BossMark;
static int bossKey(const BossMark *c) { return c->id == 0x0E ? 1000 + c->k : sameAs(c->id) ? sameAs(c->id) : c->id; }
static void drawBosses(int area, const MapPic *pic, int ox, int oy, int cell) {
    const FgBoss *list; int n = fg_bosses(area, &list), nc = 0; BossMark c[48];
    for (int i = 0; i < n; i++) {
        const FgBoss *b = &list[i]; int f, bit, now = b->ev2 && ram->event >= b->ev2 ? 2 : b->ev1 && ram->event >= b->ev1 ? 1 : 0;
        if (now != b->list || !beatenRule(b->id, area, &f, &bit)) continue;
        int k = b->y * 32 + b->x, at = 0; while (at < nc && c[at].k < k) at++;
        int have = at < nc && c[at].k == k;
        if (have && b->id == 0x0E) continue;                               /* a boss beside a resting place speaks for the cell */
        if (have && c[at].id != 0x0E && sameAs(b->id) == c[at].id) continue;
        if (!have) { if (nc == 48) continue; memmove(c + at + 1, c + at, sizeof c[0] * (size_t)(nc - at)); nc++; }
        c[at] = (BossMark){ k, b->x, b->y, b->id, f == F_EVENT ? ram->event > bit : (field(f) & bit) != 0 };
    }
    for (int i = 0; i < nc; i++) {
        int who = -1, key = bossKey(&c[i]);
        for (int j = 0; j < nc; j++) if (bossKey(&c[j]) == key && (who < 0 || sameAs(c[who].id))) who = j;
        if (who != i) continue;
        const BossMark *b = &c[i];
        if (b->x < 0 || b->y < 0 || b->x > 31 || b->y > 31 || (pic->cells[b->k] & 0x3FF) == 0xA0) continue;      /* not on the map yet */
        int cx = ox + b->x * cell + (cell >> 1), cy = oy + b->y * cell + (cell >> 1), r = cell >= 16 ? 3 : 2;
        /* a Core-X's look: a dark-edged diamond, red with a yellow eye while it's there, grey once beaten */
        for (int dy = -r - 1; dy <= r + 1; dy++) { int w = r + 1 - abs(dy); rect(cx - w, cy + dy, w * 2 + 1, 1, C.navy); }
        for (int dy = -r; dy <= r; dy++) { int w = r - abs(dy); rect(cx - w, cy + dy, w * 2 + 1, 1, b->beaten ? C.dgrey : C.red); }
        rect(cx, cy, 1, 1, b->beaten ? C.grey : (tickN >> 3) % 2 ? C.yellow : C.white);
    }
}
/* What's next: the game's own event list (location + nav room). The words are ours; the game keeps them in cutscene text. */
static int nextShown = -1;                                                 /* the event whose NEXT was tapped open */
static const int NAVROOMS[12][2] = { { 0, 0 }, { 0, 16 }, { 0, 9 }, { 0, 32 }, { 1, 2 }, { 5, 2 }, { 2, 2 }, { 4, 2 }, { 3, 2 }, { 6, 2 }, { 0, 56 }, { 0, 66 } };
static const char *GOALS[110];
static void goalsInit(void) {
    static const struct { int i; const char *s; } G[] = {
        { 1, "TALK TO ADAM" }, { 2, "CLEAR QUARANTINE BAY" }, { 3, "TALK TO ADAM" }, { 4, "TALK TO ADAM" }, { 6, "MISSILE DATA ROOM" }, { 7, "DOWNLOAD MISSILES" }, { 9, "TALK TO ADAM" }, { 10, "RECOVER MORPH BALL" },
        { 11, "TALK TO ADAM" }, { 12, "ELEVATOR TO SECTOR 1" }, { 14, "TALK TO ADAM" }, { 15, "RECOVER CHARGE BEAM" }, { 16, "START THE STABILIZERS" }, { 17, "TALK TO ADAM" }, { 18, "TALK TO ADAM" }, { 19, "UNLOCK LEVEL 1" },
        { 21, "BOMB DATA ROOM" }, { 22, "DOWNLOAD BOMBS" }, { 25, "RECOVER HI-JUMP" }, { 26, "ESCAPE THE SA-X" }, { 27, "TALK TO ADAM" }, { 28, "TALK TO ADAM" }, { 29, "RECOVER SPEED BOOSTER" }, { 31, "PUMP CONTROL UNIT" }, { 32, "LOWER THE WATER" },
        { 33, "TALK TO ADAM" }, { 34, "TALK TO ADAM" }, { 35, "UNLOCK LEVEL 2" }, { 37, "SUPER MISSILE DATA" }, { 38, "DOWNLOAD SUPER MISSILES" }, { 40, "DEFEAT BOX" }, { 41, "TALK TO ADAM" }, { 44, "RETURN TO THE MAIN DECK" }, { 46, "NOC NAVIGATION ROOM" },
        { 47, "TALK TO ADAM" }, { 49, "ESCAPE THE SA-X" }, { 50, "REACH THE DATA ROOM" }, { 51, "RECOVER VARIA SUIT" }, { 53, "TALK TO ADAM" }, { 54, "TALK TO ADAM" }, { 55, "UNLOCK LEVEL 3" }, { 57, "ICE MISSILE DATA" }, { 58, "DOWNLOAD ICE MISSILES" },
        { 59, "TALK TO ADAM" }, { 60, "RECOVER WIDE BEAM" }, { 61, "FIX THE COOLING UNIT" }, { 62, "TALK TO ADAM" }, { 63, "RELEASE THE ANIMALS" }, { 64, "TALK TO ADAM" }, { 65, "TALK TO ADAM" }, { 66, "DOWNLOAD POWER BOMBS" }, { 68, "ESCAPE THE SA-X" },
        { 69, "TALK TO ADAM" }, { 72, "GO DOWN THE SHAFT" }, { 73, "RECOVER SPACE JUMP" }, { 74, "ENGAGE AUX POWER" }, { 75, "TALK TO ADAM" }, { 77, "ESCAPE THE SA-X" }, { 78, "RECOVER PLASMA BEAM" }, { 79, "TALK TO ADAM" }, { 80, "TALK TO ADAM" },
        { 81, "RECOVER GRAVITY SUIT" }, { 82, "LEVEL 4 SECURITY ROOM" }, { 83, "UNLOCK LEVEL 4" }, { 85, "DIFFUSION MISSILE DATA" }, { 86, "DOWNLOAD DIFFUSION" }, { 87, "TALK TO ADAM" }, { 88, "TALK TO ADAM" }, { 91, "RECOVER WAVE BEAM" }, { 93, "ESCAPE THE LABORATORY" },
        { 94, "GET OUT OF THE LABORATORY" }, { 95, "TALK TO ADAM" }, { 96, "RECOVER SCREW ATTACK" }, { 97, "TALK TO ADAM" }, { 99, "TALK TO ADAM" }, { 101, "OPERATIONS DECK" }, { 102, "DEFEAT THE SA-X" }, { 103, "CHANGE THE ORBIT" }, { 105, "RETURN TO THE SHIP" },
        { 107, "RECOVER ICE BEAM" }, { 108, "DEFEAT THE OMEGA METROID" }, { 109, "ESCAPE" } };
    for (size_t k = 0; k < sizeof G / sizeof G[0]; k++) GOALS[G[k].i] = G[k].s;
}
typedef struct { const char *name; int has, area, x, y; } Goal;
static int goal(Goal *g) {
    if (!nEvents) return 0;
    int e = ram->event; const char *name = NULL;
    g->has = 0;
    for (int i = e + 1; i < 110; i++) {
        const Event *ev = &EVENTS[i];
        if (!name && GOALS[i]) name = GOALS[i];
        int a = -1, rn = 0;
        if (ev->nav > 0 && ev->nav <= 12) { a = NAVROOMS[ev->nav - 1][0]; rn = NAVROOMS[ev->nav - 1][1]; }
        else if (ev->a != 255 && ev->r != 255) { a = ev->a; rn = ev->r; }
        if (name && a >= 0) { FgRoom rm = fg_room(a, rn); g->has = 1; g->area = a; g->x = rm.mapX; g->y = rm.mapY; break; }
        if (name && i > e + 3) break;
    }
    g->name = name;
    return name != NULL;
}
static void tinyBtn(int x, int y, const char *ch, int kind, int arg) {
    rect(x, y, 12, 10, C.green3); rect(x, y, 12, 1, C.green); rect(x, y + 9, 12, 1, C.green);
    fg_textC(ch, x + 6, y + 3, C.white, 1);
    addButton(x - 4, y - 2, 20, 14, kind, arg);
}
static void drawMap(const Box *p) {
    int px = p->x, py = p->y, pw = p->w, ph = p->h;
    frameBox(px, py, pw, ph);
    int live = ram->area <= 6 ? ram->area : 0, area = viewArea >= 0 && tickN < viewUntil ? viewArea : live;
    if (tickN >= viewUntil) viewArea = -1;
    int ix = px + 6, iy = py + 14, iw = pw - 12, ih = ph - 14 - 34;
    Goal gd; memset(&gd, 0, sizeof gd); int hasGoal = pf.guide ? goal(&gd) : 0, shown = hasGoal && nextShown == ram->event;   /* NEXT spoils: hidden until tapped, again at each new step */
    int cell = pf.mapZoom == 2 ? 16 : 8; MapPic *pic = mapPic(area);
    /* header: the sector, with arrows to read the other sectors' maps */
    rect(px + 28, py + 3, pw - 56, 9, C.green3);
    char hd[32]; if (area) snprintf(hd, sizeof hd, "%s  %s", AREAS[area], CODES[area]); else snprintf(hd, sizeof hd, "%s", AREAS[area]);
    fg_textC(hd, px + pw / 2, py + 5, area == live ? C.yellow : C.white, 1);
    tinyBtn(px + 10, py + 2, "<", B_AREA, (area + 6) % 7);
    tinyBtn(px + pw - 22, py + 2, ">", B_AREA, (area + 1) % 7);
    mark(PT_SECTORS, px + 10, py + 2, pw - 20, 10);
    /* where the view sits: follows Samus; the whole explored part when it fits */
    float sx = (ram->cell[0] + 0.5f) * cell, sy = (ram->cell[1] + 0.5f) * cell, cx, cy;
    int here = area == live && pic->x1 >= 0;
    if (pic->x1 < 0) { cx = 128; cy = 128; }
    else {
        int bw = (pic->x1 - pic->x0 + 1) * cell, bh = (pic->y1 - pic->y0 + 1) * cell;
        cx = bw <= iw ? (pic->x0 * cell + bw / 2.0f) : here ? sx : (pic->x0 * cell + bw / 2.0f);
        cy = bh <= ih ? (pic->y0 * cell + bh / 2.0f) : here ? sy : (pic->y0 * cell + bh / 2.0f);
    }
    if (!followOn) { followX = cx; followY = cy; followOn = 1; }
    followX += (cx - followX) * 0.25f; followY += (cy - followY) * 0.25f;
    int ox = jsRound(ix + iw / 2.0 - followX + mapPanX), oy = jsRound(iy + ih / 2.0 - followY + mapPanY);
    cv_clip(ix, iy, iw, ih);
    patternAt(fg_grid, ox, oy, cell / 8, ix, iy, iw, ih);
    if (cell == 8) blit(pic->pic, ox, oy); else blitZoom(pic->pic, ox, oy, 32 * cell, 32 * cell);
    drawBosses(area, pic, ox, oy, cell);
    /* the goal */
    if (shown && gd.has && gd.area == area) {
        int tx = ox + gd.x * cell, ty = oy + gd.y * cell;
        if ((tickN >> 3) % 2 == 0) frame(tx - 1, ty - 1, cell + 2, cell + 2, C.yellow);
        if (here) {
            double ax = ox + sx, ay = oy + sy, bx2 = tx + cell / 2.0, by2 = ty + cell / 2.0, dist = hypot(bx2 - ax, by2 - ay); int steps = (int)floor(dist / 3);
            for (int k = 1; k < steps; k++) if ((k + (tickN >> 2)) % 3 == 0) rect(jsRound(ax + (bx2 - ax) * k / steps), jsRound(ay + (by2 - ay) * k / steps), 1, 1, C.yellow);
        }
    }
    /* Samus: the map screen's blinking square */
    if (here) {
        int mx = ox + ram->cell[0] * cell, my = oy + ram->cell[1] * cell;
        if ((tickN >> 2) % 2) frame(mx, my, cell, cell, C.white);
    }
    cv_noclip();
    mapBoxOn = 1; mapBox = (Box){ ix, iy, iw, ih };
    mark(PT_MAP, ix, iy, iw, ih);
    /* under the map */
    int ly = py + ph - 32;
    panel(px + 5, ly, pw - 10, 28);
    if (hasGoal) {
        int nx = fg_text("NEXT", px + 8, ly + 3, C.cyan, 1) + 3;
        addButton(px + 5, ly, pw - 10, 17, B_NEXT, ram->event);
        mark(PT_NEXT, px + 5, ly, pw - 10, 17);
        if (!shown) fg_text("TAP TO SHOW", nx, ly + 3, C.pale2, 1);
        else {
            fg_text(fg_fit(gd.name, px + pw - 8 - nx), nx, ly + 3, C.yellow, 1);
            char dir[32] = "";
            if (gd.has) {
                if (gd.area != live) snprintf(dir, sizeof dir, "IN %s", AREAS[gd.area]);
                else {
                    int dx = gd.x - ram->cell[0], dy = gd.y - ram->cell[1];
                    if (!dx && !dy) snprintf(dir, sizeof dir, "HERE");
                    else {
                        char a[12] = "", b[12] = "";
                        if (dx) snprintf(a, sizeof a, "%c%d", dx > 0 ? '>' : '<', abs(dx));
                        if (dy) snprintf(b, sizeof b, "%c%d", dy > 0 ? 'v' : '^', abs(dy));
                        snprintf(dir, sizeof dir, "%s%s%s", a, dx && dy ? " " : "", b);
                    }
                }
            }
            if (dir[0]) fg_textR(dir, px + pw - 8, ly + 11, C.white, 1);
        }
    }
    int rooms = 0, base = area * 128; for (int i = 0; i < 128; i++) { int v = ram->vis[base + i]; while (v) { rooms += v & 1; v >>= 1; } }
    int mapsOn = (ram->maps >> area) & 1;
    fg_text(mapsOn ? "MAP DATA" : "NO MAP DATA", px + 8, ly + 19, mapsOn ? C.green : C.grey, 1);
    char rb[24]; snprintf(rb, sizeof rb, "%d CELLS", rooms); fg_textR(rb, px + pw - 8, ly + 19, C.pale2, 1);
}

/* ------------------------------------------------------------------ mission report (ending): the date, the time and the buttons beside the signature; CLOSE holds until the credits are over */
static struct { int on, closed, saved; Card c; uint8_t sig[W * H]; int sw, sh; } report;
static int sigOn; static Box sigBox; static int drawing, drawX, drawY;
static void button(const char *label, int x, int y, int w, int kind) {
    const int h = 12;
    rect(x, y, w, h, C.green3);
    rect(x, y, w, 1, C.green); rect(x, y + h - 1, w, 1, C.green);
    textCf(label, x + w / 2.0, y + (h - 5) / 2, C.white);
    addButton(x, y, w, h, kind, 0);
}
static void missionReport(void) {
    Card *r = &report.c;
    if (!report.on) {
        time_t t = time(NULL); struct tm lt = app_when(t); Progress p = progress();
        memset(&report, 0, sizeof report); report.on = 1;
        snprintf(r->date, sizeof r->date, "%d-%02d-%02d", lt.tm_year + 1900, lt.tm_mon + 1, lt.tm_mday);
        snprintf(r->clock, sizeof r->clock, "%02d:%02d", lt.tm_hour, lt.tm_min);
        snprintf(r->time, sizeof r->time, "%s", clockOf(ram->igt));
        r->t = (uint32_t)t; r->percent = p.percent; r->et = p.et; r->mt = p.mt; r->pt = p.pt;
    }
    r->ab = ram->count[0];
    rect(0, 0, W, H, C.navy);
    int cx = W / 2, y = 6;
    fg_textC("MISSION REPORT", cx, y, C.cyan, 2); y += 18;
    char v[6][16];
    snprintf(v[0], 16, "%s", r->time); snprintf(v[1], 16, "%d%%", r->percent); snprintf(v[2], 16, "%d/20", r->et);
    snprintf(v[3], 16, "%d/48", r->mt); snprintf(v[4], 16, "%d/32", r->pt); snprintf(v[5], 16, "%d", r->ab);
    static const char *const LAB[6] = { "TIME", "ITEMS", "E-TANKS", "MISSILE TANKS", "P-BOMB TANKS", "ABILITIES" };
    uint32_t inks[6] = { C.white, r->percent >= 100 ? C.yellow : C.white, C.green, C.pink, C.cyan, C.yellow };
    int cols = 2, rowW = (W - 16) / cols, per = 3;
    for (int i = 0; i < 6; i++) {
        int c = i / per, rr = i % per, x0 = 8 + c * rowW + (c ? 6 : 0), x1 = 8 + (c + 1) * rowW - (c ? 0 : 6);
        fg_text(LAB[i], x0, y + rr * 10, C.pale2, 1); fg_textR(v[i], x1, y + rr * 10, inks[i], 1);
    }
    y += per * 10 + 2;
    if (app_dev_used()) { fg_textC("DEV CODES USED", cx, y, C.red, 1); y += 10; r->dev = 1; }
    y += 2;
    fg_text(report.saved ? "SIGNED" : "SIGN YOUR NAME", 8, y, report.saved ? C.green : C.yellow, 1);
    y += 9;
    /* the field, and beside it the date, the time and the buttons; above the tab row, which FF keeps */
    int colW = imax(48, fg_width(r->date) + 6), bx = 8, bw = W - 16 - colW - 4, by = y, bh = imax(64, L.tabY - 3 - y), colX = W - 8 - colW;
    if (report.sw != bw || report.sh != bh) { memset(report.sig, 0, sizeof report.sig); report.sw = bw; report.sh = bh; }
    sigOn = !report.saved; sigBox = (Box){ bx, by, bw, bh };
    panel(bx, by, bw, bh);
    rect(bx + 8, by + bh - 10, bw - 16, 1, C.blue3);
    uint16_t wc = rgb565(C.white); const uint8_t *s = report.sig;
    for (int j = 0; j < bh; j++) for (int i = 0; i < bw; i++) if (*s++) cv_plot(bx + i, by + j, wc);
    textCf(r->date, colX + colW / 2.0, by + 2, C.white);
    textCf(r->clock, colX + colW / 2.0, by + 10, C.white);
    int ty = by + 21;
    if (!report.saved) { button("CLEAR", colX, ty, colW, B_SIG_CLEAR); ty += 15; button("SAVE", colX, ty, colW, B_SIG_SAVE); ty += 15; }
    button("CLOSE", colX, ty, colW, B_SIG_CLOSE);
}
static void sigPlot(int x0, int y0, int x1, int y1) {
    if (!report.on || !sigOn) return;
    int dx = abs(x1 - x0), dy = -abs(y1 - y0), sx = x0 < x1 ? 1 : -1, sy = y0 < y1 ? 1 : -1, err = dx + dy;
    for (int n = 0; n < 2000; n++) {
        int px = x0 - sigBox.x, py = y0 - sigBox.y;
        if (px >= 1 && py >= 1 && px < sigBox.w - 1 && py < sigBox.h - 1) report.sig[py * sigBox.w + px] = 1;
        if (x0 == x1 && y0 == y1) break;
        int e2 = 2 * err;
        if (e2 >= dy) { err += dy; x0 += sx; }
        if (e2 <= dx) { err += dx; y0 += sy; }
    }
}
static void saveSignature(void) {
    int any = 0; for (int i = 0; i < report.sw * report.sh; i++) any |= report.sig[i];
    if (any && hall_add(&report.c, report.sig, report.sw, report.sh)) report.saved = 1;
}

/* ------------------------------------------------------------------ tabs: the map screen's green buttons */
static void drawTabs(void) {
    int y = L.tabY, h = L.tabH, w = (W - L.ffW - L.menuW) / NTABS, ty = y + 2 + ((h - 7) >> 1);
    rect(0, y, W, h, C.dgrey);
    rect(0, y, W, 1, C.silver);
    for (int i = 0; i < NTABS; i++) {
        int sel = i == tab, x = i * w;
        tabButton(x, y, w, h, sel);
        textCf(TAB_NAMES[i], x + w / 2.0, ty, sel ? C.yellow : C.pale2);
        addButton(x, y, w, h, B_TAB, i);
        mark(i == TAB_MAP ? PT_TABMAP : PT_TABSTATUS, x, y, w, h);
    }
    int bx = w * NTABS;
    tabButton(bx, y, L.menuW, h, 0);
    textCf("MENU", bx + L.menuW / 2.0, ty, C.white);
    addButton(bx, y, L.menuW, h, B_MENU, 0);
    mark(PT_MENU, bx, y, L.menuW, h);
    mark(PT_TABS, 0, y, w * NTABS, h);
}

/* ------------------------------------------------------------------ the app tour (link.js, 0.12): starts by itself once a game has played calmly for 3 s, the first
 * time; LINK TOUR in the menus shows it again. Each step shows its tab, frames its part in gold, dims the rest and says what the part does. The game keeps running: a
 * scene, the menu or the ending hides it, and it comes back at the same step. */
typedef struct { const char *title, *words; int tab, parts[2]; } Step;
#define TOUR_CALM 45
static int tourStep = -1, tourAsked, tourCalm, tourShown, tourTab = -1;
static int tourSteps(Step *s) {
    int n = 0;
    s[n++] = (Step){ "THE LINK SCREEN", "THIS SCREEN FOLLOWS THE GAME. TAP MAP OR STATUS AT THE BOTTOM TO SWITCH. THE GAME KEEPS RUNNING DURING THE TOUR.", TAB_MAP, { PT_TABS } };
    s[n++] = (Step){ "THE MAP", "THE SECTOR'S MAP FROM THE GAME. SAMUS IS THE BLINKING SQUARE, AND A RED DIAMOND MARKS EACH BOSS STILL TO BEAT. TAP THE MAP TO SWITCH BETWEEN X1 AND X2, AND DRAG IT TO LOOK AROUND.", TAB_MAP, { PT_MAP, PT_TABMAP } };
    s[n++] = (Step){ "SECTORS", "TAP < OR > TO READ ANOTHER SECTOR'S MAP. AFTER EIGHT SECONDS THE MAP GOES BACK TO SAMUS'S SECTOR.", TAB_MAP, { PT_SECTORS } };
    if (pf.guide) s[n++] = (Step){ "NEXT", "WHERE TO GO NEXT. TAP NEXT TO SHOW IT, WITH THE WAY THERE ON THE MAP, AND AGAIN TO HIDE IT. IT HIDES AGAIN AT EACH NEW STEP, SO IT NEVER SPOILS.", TAB_MAP, { PT_NEXT } };
    s[n++] = (Step){ "STATUS", "TRACK YOUR SECTOR, PLAY TIME, ENERGY, MISSILES AND POWER BOMBS AS YOU PLAY.", TAB_STATUS, { PT_STATUS, PT_TABSTATUS } };
    s[n++] = (Step){ "TANKS AND COUNTS", "HER E-TANKS, THE HATCH LEVELS THAT ARE OPEN, ITEMS COLLECTED AND TANKS FOUND IN THIS SECTOR.", TAB_STATUS, { PT_STATS, PT_TABSTATUS } };
    s[n++] = (Step){ "ABILITIES", "UPGRADES LIGHT UP AS YOU COLLECT THEM. EACH GROUP SHOWS HOW MANY YOU HAVE.", TAB_STATUS, { PT_ABILITIES, PT_TABSTATUS } };
    s[n++] = (Step){ "FAST-FORWARD", "TAP FF TO SPEED THE GAME UP, AND AGAIN FOR NORMAL SPEED. IT LIGHTS WHILE IT IS ON.", TAB_MAP, { PT_FF } };
    s[n++] = (Step){ "THE PAUSE MENU", "SAVE STATES, THE 3D VIEW AND THE MAP'S OPTIONS ARE IN THE PAUSE MENU: TAP MENU, OR PRESS SELECT AND START TOGETHER. SETTINGS > LINK PANEL THERE SHOWS THIS TOUR AGAIN.", TAB_MAP, { PT_MENU } };
    return n;
}
static int tourLive(void) { return tourStep >= 0 && ram && !quiet && !report.on && ram->main != MODE_ENDING && ram->main != MODE_CREDITS; }
static void tourBegin(void) { if (tourTab < 0) tourTab = tab; tourStep = 0; }
static void tourEnd(int seen) {
    tourStep = -1;
    if (tourTab >= 0) { tab = tourTab; tourTab = -1; }
    if (seen && !(pf.toursSeen & 1)) { pf.toursSeen |= 1; app_prefs_touch(); }
}
static void tourGo(int n) { Step s[10]; int k = tourSteps(s); if (n < 0) tourEnd(0); else if (n >= k) tourEnd(1); else tourStep = n; }
static void tourTick(void) {
    tourCalm = ram && ram->main == MODE_INGAME && ram->sub == 2 && !quiet && !report.on ? tourCalm + 1 : 0;
    if (tourStep < 0 && !tourAsked && tourCalm >= TOUR_CALM && !(pf.toursSeen & 1)) { tourAsked = 1; tourBegin(); }
}
#define TOUR_LINES 18
typedef struct { Box b; char lines[TOUR_LINES][FG_LINE]; int n; } TourCard;
/** Where the card goes round part p (NULL: the middle): the bigger space above or below, else the other, else beside, the wider side first */
static int tourPlace(const Box *p, const char *words, TourCard *c) {
    int cw = imin(W - 16, 240); c->n = fg_wrap(words, cw - 20, c->lines, TOUR_LINES); int ch = 29 + c->n * 8 + 11;
    if (!p) { c->b = (Box){ (W - cw) >> 1, (H - ch) >> 1, cw, ch }; return 1; }
    int above = p->y - 4 - 2, below = H - (p->y + p->h + 4) - 2, fa = above >= ch + 2, fb = below >= ch + 2;
    if (fa && (above >= below || !fb)) { c->b = (Box){ (W - cw) >> 1, imax(2, imin(jsRound((p->y - 4 - ch) / 2.0), p->y - 6 - ch)), cw, ch }; return 1; }
    if (fb) { int top = p->y + p->h + 4; c->b = (Box){ (W - cw) >> 1, imax(top + 2, imin(top + jsRound((H - top - ch) / 2.0), H - 2 - ch)), cw, ch }; return 1; }
    int left = p->x - 6, right = W - (p->x + p->w + 4) - 2, onRight = right >= left, room = imin(240, (onRight ? right : left) - 2);
    if (room < 120) return 0;
    c->n = fg_wrap(words, room - 20, c->lines, TOUR_LINES); ch = 29 + c->n * 8 + 11;
    if (ch > H - 4) return 0;
    c->b = (Box){ onRight ? p->x + p->w + 6 : p->x - 6 - room, imax(2, imin(H - 2 - ch, jsRound(p->y + p->h / 2.0 - ch / 2.0))), room, ch };
    return 1;
}
/** Last in the draw: the dim, the frame, the catch-all, the card, its buttons */
static void drawTour(void) {
    static TourCard c; Step s[10]; int k = tourSteps(s);
    if (tourStep >= k) return;
    const Step *st = &s[tourStep]; Box p = { 0, 0, 0, 0 }; int have = 0;
    for (int i = 0; i < 2 && !have; i++) {
        if (!st->parts[i] || !(partOn >> st->parts[i] & 1)) continue;
        const Box *b = &part[st->parts[i]]; int x0 = imax(3, b->x), y0 = imax(3, b->y), x1 = imin(W - 3, b->x + b->w), y1 = imin(H - 3, b->y + b->h);
        if (x1 <= x0 || y1 <= y0) continue;
        p = (Box){ x0, y0, x1 - x0, y1 - y0 };
        have = tourPlace(&p, st->words, &c);
    }
    if (!have) tourPlace(NULL, st->words, &c);                    /* a part not drawn yet: the card in the middle */
    if (have) {
        int hx = p.x - 3, hy = p.y - 3, hw = p.w + 6, hh = p.h + 6;
        rectA(0, 0, W, hy, 0, 153); rectA(0, hy + hh, W, H - hy - hh, 0, 153); rectA(0, hy, hx, hh, 0, 153); rectA(hx + hw, hy, W - hx - hw, hh, 0, 153);
        rect(p.x - 3, p.y - 3, p.w + 6, 2, 0xffd23c); rect(p.x - 3, p.y + p.h + 1, p.w + 6, 2, 0xffd23c);     /* 2 px of gold just outside the part */
        rect(p.x - 3, p.y - 1, 2, p.h + 2, 0xffd23c); rect(p.x + p.w + 1, p.y - 1, 2, p.h + 2, 0xffd23c);
    } else rectA(0, 0, W, H, 0, 153);
    addButton(0, 0, W, H, B_TOUR, 0);                             /* the catch-all, before the card's buttons */
    panel(c.b.x, c.b.y, c.b.w, c.b.h);
    fg_text(st->title, c.b.x + 10, c.b.y + 6, C.yellow, 1);
    char b[12]; snprintf(b, sizeof b, "%d/%d", tourStep + 1, k); fg_textR(b, c.b.x + c.b.w - 10, c.b.y + 6, C.pale2, 1);
    for (int j = 0; j < c.n; j++) fg_text(c.lines[j], c.b.x + 10, c.b.y + 18 + j * 8, C.white, 1);
    const int bh = 11, bw = 44; int by = c.b.y + c.b.h - 7 - bh;
    for (int j = 0; j < 2; j++) {
        int x = j ? c.b.x + c.b.w - 7 - bw : c.b.x + 7; const char *lab = j ? (tourStep == k - 1 ? "DONE" : "NEXT") : tourStep ? "BACK" : "SKIP";
        rect(x, by, bw, bh, j ? 0xffd23c : C.teal);
        rect(x + 1, by + 1, bw - 2, bh - 2, j ? C.green3 : C.navy);
        fg_textC(lab, x + bw / 2, by + 3, j ? C.yellow : C.white, 1);
        addButton(x, by, bw, bh, j ? B_TOUR_NEXT : B_TOUR_BACK, 0);
    }
    tourShown = 1;
}

static int quietKey = -1;                                          /* what the quiet screen in buf was drawn with: it holds still, so it's drawn once */
static void draw(void) {
    int ending = ram && (ram->main == MODE_ENDING || ram->main == MODE_CREDITS);
    if (!ending) { report.on = 0; report.closed = 0; }
    int report1 = ending && !report.closed, quiet1 = !report1 && (quiet || ending);
    if (quiet1 && romOk) {
        int key = ffLit | (kit_logo() ? 2 : 0) | L.tabH << 2;
        if (key == quietKey) return;
        quietKey = key;
    } else quietKey = -1;
    cv_target(buf, W, H);
    nButtons = 0; mapBoxOn = 0; sigOn = 0; partOn = 0; tourShown = 0;
    if (!romOk) { rect(0, 0, W, H, 0); return; }
    if (report1) missionReport();
    else if (quiet1) { wall(); addButton(0, 0, W, H, B_MENU, 0); quietScreen(); }      /* a report closed: quiet until the credits are over */
    else {
        wall();
        if (tourLive()) { Step s[10]; int k = tourSteps(s); if (tourStep >= k) tourEnd(1); else tab = s[tourStep].tab; }
        if (tab == TAB_MAP) drawMap(&L.pane); else drawStatus(&L.pane);
        drawTabs();
    }
    ffTab();
    if (tourLive()) drawTour();
}

/* ------------------------------------------------------------------ input, as link.js's pointer handlers */
static void press(const Button *b) {
    switch (b->kind) {
    case B_TAB: tab = b->arg; break;
    case B_AREA: viewArea = b->arg; viewUntil = tickN + 120; mapPanX = mapPanY = 0; followOn = 0; break;
    case B_NEXT: nextShown = nextShown == b->arg ? -1 : b->arg; break;
    case B_FF: ffLit = app_ff(2); break;
    case B_MENU: app_pause(); break;
    case B_SIG_CLEAR: memset(report.sig, 0, sizeof report.sig); break;
    case B_SIG_SAVE: saveSignature(); break;
    case B_SIG_CLOSE: report.closed = 1; break;
    case B_TOUR_BACK: if (tourStep == 0) tourEnd(1); else tourGo(tourStep - 1); break;
    case B_TOUR_NEXT: tourGo(tourStep + 1); break;
    }
}
static int in(const Box *b, int x, int y) { return x >= b->x && x < b->x + b->w && y >= b->y && y < b->y + b->h; }
static int tapAt(int x, int y) {
    for (int i = nButtons - 1; i >= 0; i--) {
        Button b = buttons[i];
        if (x >= b.x && x < b.x + b.w && y >= b.y && y < b.y + b.h) { press(&b); draw(); return 1; }
    }
    return 0;
}
static int downWas, mapDrag, mdX, mdY, mdMoved; static float mdPX, mdPY;
void link_touch_cancel(void) { downWas = 0; mapDrag = 0; drawing = 0; }
int link_touch(int down, int x, int y) {
    if (down && !downWas) {                    /* pointerdown */
        downWas = 1;
        if (tourShown) return tapAt(x, y);     /* the tour's card takes every tap: no drags under it */
        if (report.on && sigOn && in(&sigBox, x, y)) { drawing = 1; drawX = x; drawY = y; sigPlot(x, y, x, y); draw(); return 1; }
        if (!report.on && mapBoxOn && in(&mapBox, x, y)) { mapDrag = 1; mdX = x; mdY = y; mdPX = mapPanX; mdPY = mapPanY; mdMoved = 0; return 0; }
        return tapAt(x, y);
    }
    if (down && downWas) {                     /* pointermove */
        if (drawing) { if (x != drawX || y != drawY) { sigPlot(drawX, drawY, x, y); drawX = x; drawY = y; draw(); return 1; } return 0; }
        if (mapDrag) { int dx = x - mdX, dy = y - mdY; if (!mdMoved && abs(dx) + abs(dy) > 5) mdMoved = 1; if (mdMoved) { mapPanX = mdPX + dx; mapPanY = mdPY + dy; draw(); return 1; } }
        return 0;
    }
    if (!down && downWas) {                    /* pointerup */
        downWas = 0; drawing = 0;
        if (mapDrag) { mapDrag = 0; if (!mdMoved) { pf.mapZoom = pf.mapZoom == 2 ? 1 : 2; mapPanX = mapPanY = 0; followOn = 0; app_prefs_touch(); draw(); return 1; } }
    }
    return 0;
}
const uint16_t *link_buffer(void) { return buf; }
void link_redraw(void) { quietKey = -1; draw(); }
void link_session(void) { followOn = 0; mapPanX = mapPanY = 0; viewArea = -1; for (int i = 0; i < 7; i++) pics[i].have = 0; }
void link_opts(void) { layout(); link_session(); quietKey = -1; }
void link_tour(void) { tourAsked = 1; tourBegin(); }
void link_init(void) {
    layout();
    goalsInit();
    loadRom();
    draw();
}
void link_tick(void) {
    tickN++;
    if (!romOk && tickN % 15 == 1) loadRom();
    if (app_running()) { readRam(); ram = &ramS; } else ram = NULL;
    stepQuiet();
    ffLit = app_ff(-1);
    tourTick();
    draw();
}
