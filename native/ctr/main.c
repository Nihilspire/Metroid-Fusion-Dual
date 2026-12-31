/* main.c - Fusion Dual 3DS (alpha): the patched mGBA core on the top screen, flat or as the live 3D room (top3d.cpp), and the Link screen (fuslink.c) or the menus
 * (fusmenu.c) on the bottom touch screen. From Fire Emblem Dual 3DS's main.c.
 *
 * The player's ROM (Metroid Fusion, Europe, AMTP, CRC32 974E46AB) goes in the same folder as the .3dsx, or in sdmc:/3ds/fusion-dual (a .cia looks there, then in
 * sdmc:/3ds): any .gba name. The battery save, the states, the settings and the title capture go in sdmc:/3ds/fusion-dual. Nothing from the game ships in the .3dsx
 * or the .cia. Sound needs sdmc:/3ds/dspfirm.cdc. New 3DS and New 2DS.
 *
 * Buttons, all changeable in SETTINGS > CONTROLLER BUTTONS: A, B, L and R as on the GBA, START, SELECT, X the 3D camera, Y fast-forward on or off, ZL 3D on or
 * off, ZR the pause menu; with L held (the COMBO KEY) X quick save, Y quick load, ZL rewind, ZR fast-forward. Always: Circle Pad as the D-pad, C-Stick up and down
 * the 3D zoom, SELECT+START the pause menu. */
#include <3ds.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <stdarg.h>
#include <dirent.h>
#include <time.h>
#include <sys/stat.h>
#include <unistd.h>
#include <malloc.h>
#include <math.h>
#include "dual3ds.h"
#include "gbacore.h"
#include "top3d.h"
#include "pace.h"
#ifdef CTR_TEST
#include "test_script.h"     /* written by tests/ctr/build_test.sh: #define TEST_SCRIPT {...}, {...} and maybe TEST_STATE, TEST_QUIT, TEST_PREFS */
#endif

#define BASE_DIR "sdmc:/3ds/fusion-dual"
#define SCREEN_HZ 59.83
#define GBA_FPS 59.7275
#define BTN(x) (1u << (x))
#define CRC_FUSION 0x974E46ABu
enum { J_B = 0, J_SELECT = 2, J_START = 3, J_UP = 4, J_DOWN = 5, J_LEFT = 6, J_RIGHT = 7, J_A = 8, J_L = 10, J_R = 11 };
static const u32 KEY3[KEY3_N] = { KEY_DUP, KEY_DDOWN, KEY_DLEFT, KEY_DRIGHT, KEY_A, KEY_B, KEY_X, KEY_Y, KEY_L, KEY_R, KEY_ZL, KEY_ZR, KEY_START, KEY_SELECT };
const char *const KEY3_NAME[KEY3_N] = { "UP", "DOWN", "LEFT", "RIGHT", "A", "B", "X", "Y", "L", "R", "ZL", "ZR", "START", "SELECT" };
const char *const ACT_NAME[ACT_N] = { "UP", "DOWN", "LEFT", "RIGHT", "B", "A", "SELECT", "START", "L", "R", "TURBO B", "TURBO A", "PAUSE MENU", "FAST FORWARD", "QUICK SAVE", "QUICK LOAD", "3D VIEW", "3D CAMERA", "REWIND" };
const char *const CB_NAME[CB_N] = { "QUICK SAVE", "QUICK LOAD", "REWIND", "FAST FORWARD" };
const char *const CAM_NAME[N_CAMS] = { "Tilt", "Low" };

Prefs pf;
static u8 *rom; static size_t romLen;
static char ROMDIR[256], ROMPATH[320], DATA_DIR[300] = BASE_DIR;
static bool n3ds; static int onEmulator, core2ok, threadedNow, noPic;
enum { ST_LAUNCHER, ST_GAME, ST_PAUSE };
static int state = ST_LAUNCHER, started, exitFlag, prefsDirty, topDirty, touchBlock, devUsed;
static uint16_t menuBuf[LINK_W * LINK_H];
static uint16_t border[400 * 240];

void gba_log(const char *m) { (void)m; }
FS_Archive sdmcArchive;      /* mGBA's config code expects it, and never reads a file here */

/* ------------------------------------------------------------------ the log: read it after a run on the real machine */
static FILE *logFile; static int logLines;
static void logp(const char *fmt, ...) {
    if (!logFile || logLines > 3000) return;
    va_list ap; va_start(ap, fmt); vfprintf(logFile, fmt, ap); va_end(ap); fputc('\n', logFile); fflush(logFile); logLines++;
}
void app_log(const char *m) { logp("%s", m); }

/* ------------------------------------------------------------------ settings */
void prefs_defaults(void) {
    memset(&pf, 0, sizeof pf);
    pf.audio = 1; pf.overclock = 1; pf.view3d = 1; pf.depth4 = 4; pf.zoom8 = 8; pf.guide = 1; pf.mapZoom = 1;
    pf.bezels = 1;                                  /* Android's default: the room's own wall in the borders */
    static const int8_t K[KEY3_N] = { ACT_UP, ACT_DOWN, ACT_LEFT, ACT_RIGHT, ACT_A, ACT_B, ACT_CAM, ACT_FAST, ACT_L, ACT_R, ACT_3D, ACT_MENU, ACT_START, ACT_SELECT };
    memcpy(pf.key, K, sizeof K);
    pf.smooth = 1;
    pf.menuMusic = 1;                               /* rewind off: what it costs on a real New 3DS isn't measured yet */
    pf.comboKey = KEY3_L; pf.combo[CB_SAVE] = KEY3_X; pf.combo[CB_LOAD] = KEY3_Y; pf.combo[CB_REWIND] = KEY3_ZL; pf.combo[CB_FAST] = KEY3_ZR;
}
#define CFG BASE_DIR "/fusion-dual.cfg"
#define PREFS_MIN 35u                               /* 0.6's: everything up to the buttons */
static void prefsLoad(void) {
    sd_recover(CFG);
    FILE *f = fopen(CFG, "rb"); if (!f) return;
    uint32_t h[2];
    if (fread(h, 4, 2, f) == 2 && h[0] == 0x31445546 && h[1] >= PREFS_MIN) {      /* an older version's file is shorter: what it hasn't got keeps its default */
        Prefs t = pf; if (fread(&t, h[1] < sizeof t ? h[1] : sizeof t, 1, f) == 1) pf = t;
    }
    fclose(f);
    for (int k = 0; k < KEY3_N; k++) if (pf.key[k] < -1 || pf.key[k] >= ACT_N) pf.key[k] = -1;
    for (int c = 0; c < CB_N; c++) if (pf.combo[c] < -1 || pf.combo[c] >= KEY3_N) pf.combo[c] = -1;
    if (pf.comboKey < 0 || pf.comboKey >= KEY3_N) pf.comboKey = KEY3_L;
    if (pf.tabSize > 2) pf.tabSize = 0;
}
static void prefsSave(void) {
    uint32_t h[2] = { 0x31445546, sizeof pf }; uint8_t *b = malloc(sizeof h + sizeof pf); if (!b) return;
    memcpy(b, h, sizeof h); memcpy(b + sizeof h, &pf, sizeof pf);
    sd_write_later(CFG, b, sizeof h + sizeof pf);
    prefsDirty = 0;
}
static void buildBorder(void);
static void applySettings(void) {
    osSetSpeedupEnable(true);
    gba_set_overclock(pf.overclock ? 1 : 0);
    gba_set_color_correction(pf.colorfix);
    gba_set_frame_blend(pf.blend);
    rw_set(pf.rewind, 8, 4);                                  /* REWIND: 8 MB of history, a state every fourth frame */
    if (!pf.depth4) pf.depth4 = 4;
    if (pf.cam >= N_CAMS) pf.cam = 0;
    if (pf.scale == 1) { pf.scale = 0; pf.integer = 1; }     /* 0.2-alpha's 1:1 shape is Android's INTEGER SCALE */
    if (!pf.zoom8) pf.zoom8 = 8;
    buildBorder();
    topDirty = 2;
}
void app_settings_changed(void) { prefsDirty = 1; applySettings(); }
void app_prefs_touch(void) { prefsDirty = 1; }

/* ------------------------------------------------------------------ screens */
static int gx, gy, gw, gh;
static uint16_t *gameLin[3];
/* GameView.layoutGame: stretch, or the 3:2 picture as big as fits, in whole steps with INTEGER SCALE (on 400 x 240 that's 1:1) */
static void topLayout(void) {
    if (pf.scale == 2) { gx = 0; gy = 0; gw = 400; gh = 240; }
    else if (pf.integer || pf.scale == 1) { gx = 80; gy = 40; gw = 240; gh = 160; }
    else { gx = 20; gy = 0; gw = 360; gh = 240; }
}
static void drawBottom(const uint16_t *link) {
    uint16_t *fb = (uint16_t *)gfxGetFramebuffer(GFX_BOTTOM, GFX_LEFT, NULL, NULL);
    for (int x = 0; x < LINK_W; x++) {
        const uint16_t *s = link + x; uint16_t *dst = fb + x * 240 + 239;
        for (int y = 0; y < LINK_H; y++) dst[-y] = s[y * LINK_W];
    }
}
static void noThread(void *a) { (void)a; }
static int canUseCore2(void) {
    Thread t = threadCreate(noThread, NULL, 0x1000, 0x18, 2, false);
    if (!t) return 0;
    threadJoin(t, U64_MAX); threadFree(t);
    return 1;
}
/* BezelTheme: the room's most common wall block (BG1, not the shared hatch table), drawn with the room's live tiles and palette, and the darkest and brightest
   colours in it for the frame. Pink hull on the Main Deck, ice in Sector 5, vines in Sector 2. Sampled as MainActivity.sampleTheme: every 20 frames in a room,
   built on the 4th sample after the room changes, once its tiles are up. */
static struct { int valid; uint16_t block[256]; uint32_t accent, shade; } theme;
static int themeKey = -1, themeAge;
static int lum(uint32_t c) { return (int)((c >> 16) & 255) * 3 + (int)((c >> 8) & 255) * 6 + (int)(c & 255); }
static int io16(uint32_t a);
static void themeReset(void) { theme.valid = 0; themeKey = -1; }
static void sampleTheme(void) {
    if (io16(0x03000BDE) != 1 || io16(0x03000BE0) != 2) return;
    int key = gba_peek(0x0300002C) * 256 + gba_peek(0x030000A4);
    if (key != themeKey) { themeKey = key; themeAge = 0; }
    if (++themeAge != 4) return;
    int w = io16(0x03000084 + 12), h = io16(0x03000084 + 14), cb = (io16(0x0400000A) >> 2) & 3;
    uint32_t tilemap = (uint32_t)io16(0x03004DDC) | (uint32_t)io16(0x03004DDE) << 16;
    if (w < 15 || h < 10) return;
    uint32_t pt = tilemap - 0x08000000;
    if (pt + 0x4000 > romLen) return;
    static uint8_t map[0x3000], vram[0xC000], pal[0x200]; static uint16_t counts[0x1000];
    gba_read(0x0202C000, map, sizeof map); gba_read(0x06000000, vram, sizeof vram); gba_read(0x05000000, pal, sizeof pal);
    memset(counts, 0, sizeof counts);
    int best = -1, bestN = 0, n = w * h < 0x1800 ? w * h : 0x1800;
    for (int i = 0; i < n; i++) {
        int v = map[i * 2] | map[i * 2 + 1] << 8;
        if (v == 0 || v >= 0x1000) continue;                /* bit 15: hatches and such, never the wall */
        if (++counts[v] > bestN) { bestN = counts[v]; best = v; }
    }
    if (best < 0) return;
    uint32_t accent = 0x10F8F8; int la = -1; uint32_t shade = 0x202048; int ls = 1 << 30;
    for (int i = 0; i < 4; i++) {
        uint32_t o = pt + best * 8 + i * 2; int e = rom[o] | rom[o + 1] << 8, t = e & 0x3FF, p = (e >> 12) & 15, hf = e & 0x400, vf = e & 0x800;
        for (int y = 0; y < 8; y++) for (int x = 0; x < 8; x++) {
            int sx = hf ? 7 - x : x, sy = vf ? 7 - y : y, b = cb * 0x4000 + t * 32 + sy * 4 + (sx >> 1);
            int v = b < (int)sizeof vram ? (vram[b] >> ((sx & 1) * 4)) & 15 : 0, ci = v == 0 ? 0 : p * 16 + v;
            uint32_t col = fg_rgb(pal[ci * 2] | pal[ci * 2 + 1] << 8);
            theme.block[((i >> 1) * 8 + y) * 16 + (i & 1) * 8 + x] = rgb565(col);
            if (v) { int l = lum(col); if (l > la) { la = l; accent = col; } if (l < ls) { ls = l; shade = col; } }
        }
    }
    theme.accent = accent; theme.shade = shade; theme.valid = 1;
    buildBorder(); topDirty = 2;
}
/* GameView.drawBezels: black; with BORDERS and room beside the picture, the theme's block tiled at the picture's scale and darkened, and a frame of shade,
   accent and black round the picture (4, 3 and 1 GBA pixels out). No status in the borders: that's only when no Link screen shows, and here one always does. */
static void frameRect(double l, double t, double r, double b, uint32_t c) {       /* Android's unsmoothed rect: the pixels whose centres fall inside */
    int x0 = (int)ceil(l - 0.5), x1 = (int)ceil(r - 0.5), y0 = (int)ceil(t - 0.5), y1 = (int)ceil(b - 0.5);
    rect(x0, y0, x1 - x0, y1 - y0, c);
}
static void buildBorder(void) {
    cv_target(border, 400, 240);
    rect(0, 0, 400, 240, 0);
    topLayout();
    double px = gh / 160.0;
    if (!pf.bezels || !(gx > 2 * px || gy > 2 * px)) return;
    if (theme.valid) {
        double ox = fmod(gx, 16 * px), oy = fmod(gy, 16 * px);
        for (int y = 0; y < 240; y++) {
            int by = ((int)floor((y - oy) / px)) & 15;
            for (int x = 0; x < 400; x++) border[y * 400 + x] = theme.block[by * 16 + (((int)floor((x - ox) / px)) & 15)];
        }
        rectA(0, 0, 400, 240, 0, 0x9C);
    }
    uint32_t accent = theme.valid ? theme.accent : 0xE8C860, shade = theme.valid ? theme.shade : 0x283868;
    frameRect(gx - 4 * px, gy - 4 * px, gx + gw + 4 * px, gy + gh + 4 * px, shade);
    frameRect(gx - 3 * px, gy - 3 * px, gx + gw + 3 * px, gy + gh + 3 * px, accent);
    frameRect(gx - 1 * px, gy - 1 * px, gx + gw + 1 * px, gy + gh + 1 * px, 0);
}
static void drawLauncherTop(void) {
    static uint16_t t[400 * 240];
    memcpy(t, border, sizeof t);
    cv_target(t, 400, 240);
    if (kit_ok()) { static uint16_t k[360 * 240]; kit_title(k, 360, 240); cv_target(t, 400, 240); blitRaw(k, 360, 360, 240, 20, 0); }
    else if (fg_ok) { blitZoom(fg_status, 20, 0, 360, 240); rectA(20, 0, 360, 240, 0x080820, 120); fg_textC("METROID FUSION", 200, 100, C.cyan, 3); }
    tg_border(t);
    TgFrame f; memset(&f, 0, sizeof f);
    for (int i = 0; i < 100 && !tg_present(&f); i++) svcSleepThread(1000000);
}
static void clearTop(void) {
    tg_border(border);
    topDirty = 0;
}

/* ------------------------------------------------------------------ sound (NDSP; silent when the DSP firmware is missing) */
#define NBUF 8
#define BUFSAMP 1024
#define SOUND_RATE (32768.0 * SCREEN_HZ / GBA_FPS)
static ndspWaveBuf wb[NBUF];
static int16_t *sbuf; static int sfill, scur, haveSound, soundHeld, queued;
static float rateNow;
static void soundInit(void) {
    if (R_FAILED(ndspInit())) { logp("no sound: ndspInit failed (dspfirm.cdc?)"); return; }
    ndspSetOutputMode(NDSP_OUTPUT_STEREO);
    ndspChnSetInterp(0, NDSP_INTERP_LINEAR);
    rateNow = (float)SOUND_RATE;
    ndspChnSetRate(0, rateNow);
    ndspChnSetFormat(0, NDSP_FORMAT_STEREO_PCM16);
    sbuf = (int16_t *)linearAlloc(NBUF * BUFSAMP * 4);
    if (!sbuf) { ndspExit(); return; }
    memset(wb, 0, sizeof wb);
    for (int i = 0; i < NBUF; i++) { wb[i].data_vaddr = sbuf + i * BUFSAMP * 2; wb[i].nsamples = BUFSAMP; wb[i].status = NDSP_WBUF_DONE; }
    haveSound = 1; soundHeld = 1;
    ndspChnSetPaused(0, true);
}
static void soundFlush(void) {
    if (!haveSound) return;
    ndspChnWaveBufClear(0);
    for (int i = 0; i < NBUF; i++) wb[i].status = NDSP_WBUF_DONE;
    scur = 0; sfill = 0; soundHeld = 1;
    ndspChnSetPaused(0, true);
}
static void soundPush(const int16_t *s, int frames) {
    if (!haveSound) return;
    for (int i = 0; i < frames; i++) {
        if (wb[scur].status != NDSP_WBUF_DONE && wb[scur].status != NDSP_WBUF_FREE) return;
        int16_t *d = (int16_t *)wb[scur].data_vaddr;
        d[sfill * 2] = s[i * 2]; d[sfill * 2 + 1] = s[i * 2 + 1];
        if (++sfill == BUFSAMP) {
            DSP_FlushDataCache(d, BUFSAMP * 4);
            ndspChnWaveBufAdd(0, &wb[scur]);
            scur = (scur + 1) % NBUF; sfill = 0;
            int q = 0;
            for (int k = 0; k < NBUF; k++) if (wb[k].status != NDSP_WBUF_DONE && wb[k].status != NDSP_WBUF_FREE) q++;
            queued = q;
            if (soundHeld && q >= 3) { soundHeld = 0; ndspChnSetPaused(0, false); }
            float want = (float)SOUND_RATE * (q > 4 ? 1.003f : q < 2 ? 0.997f : 1.0f);
            if (want != rateNow) { rateNow = want; ndspChnSetRate(0, want); }
        }
    }
}

/* ------------------------------------------------------------------ states: plain mGBA states, as on Android, each with a picture of the top screen */
static AppSlot slots[APP_SLOTS]; static uint16_t thumbs[APP_SLOTS][THUMB_W * THUMB_H], thumbNow[THUMB_W * THUMB_H];
/* What the top screen shows, flat or 3D: the game's 3:2 middle of its framebuffer (240 x 400, turned, BGR), a third the size */
static void grabThumb(void) {
    const uint8_t *fb = gfxGetFramebuffer(GFX_TOP, GFX_LEFT, NULL, NULL);
    if (!fb) return;
    for (int j = 0; j < THUMB_H; j++) for (int i = 0; i < THUMB_W; i++) {
        int x = 20 + i * 3 + 1, y = j * 3 + 1; const uint8_t *p = fb + (x * 240 + 239 - y) * 3;
        thumbNow[j * THUMB_W + i] = (uint16_t)((p[2] >> 3) << 11 | (p[1] >> 2) << 5 | (p[0] >> 3));
    }
}
/* taken now, written on sdwrite.c's thread; a write that fails there comes back through cardPoll */
static int saveStateFile(const char *p) {
    size_t n = gba_state_size(); if (!n) return 0;
    void *b = malloc(n);
    if (!b || !gba_state_save(b, n)) { free(b); return 0; }
    sd_write_later(p, b, n);
    return 1;
}
static int loadStateFile(const char *p) {
    sd_wait();                                  /* it may still be on its way to the card */
    FILE *f = fopen(p, "rb"); if (!f) return 0;
    fseek(f, 0, SEEK_END); long n = ftell(f); fseek(f, 0, SEEK_SET);
    if (n <= 0) { fclose(f); return 0; }
    uint8_t *b = malloc((size_t)n); int ok = 0;
    if (b && fread(b, 1, (size_t)n, f) == (size_t)n) ok = gba_state_load(b, (size_t)n);
    free(b); fclose(f);
    return ok;
}
static void slotPath(char *p, size_t n, const char *ext, int slot) { snprintf(p, n, "%s/slot%d.%s", DATA_DIR, slot, ext); }
static void readSlots(void) {
    for (int i = 0; i < APP_SLOTS; i++) {
        char p[340]; slotPath(p, sizeof p, "th", i + 1);
        slots[i].time = 0; slots[i].thumb = NULL;
        FILE *f = fopen(p, "rb"); if (!f) continue;
        uint32_t h[2];
        if (fread(h, 4, 2, f) == 2 && h[0] == 0x31544D53 && fread(thumbs[i], 2, THUMB_W * THUMB_H, f) == THUMB_W * THUMB_H) { slots[i].time = h[1] ? h[1] : 1; slots[i].thumb = thumbs[i]; }
        fclose(f);
    }
}
const AppSlot *app_slot(int n) { return &slots[n < 1 ? 0 : n > APP_SLOTS ? APP_SLOTS - 1 : n - 1]; }
int app_save_slot(int n) {
    if (!started || n < 1 || n > APP_SLOTS) return 0;
    char p[340]; slotPath(p, sizeof p, "st", n);
    if (!saveStateFile(p)) return 0;
    if (state == ST_GAME) grabThumb();          /* from the Link screen during play; from the pause menu it's the picture taken when it opened */
    slotPath(p, sizeof p, "th", n);
    uint32_t hd[2] = { 0x31544D53, (uint32_t)time(NULL) }; uint8_t *b = malloc(sizeof hd + sizeof thumbNow);
    if (b) { memcpy(b, hd, sizeof hd); memcpy(b + sizeof hd, thumbNow, sizeof thumbNow); sd_write_later(p, b, sizeof hd + sizeof thumbNow); }
    memcpy(thumbs[n - 1], thumbNow, sizeof thumbNow); slots[n - 1].time = hd[1] ? hd[1] : 1; slots[n - 1].thumb = thumbs[n - 1];
    gba_save_flush();
    return 1;
}
static void startCore(void);
static void afterLoad(void) { link_session(); t3_reset(); soundFlush(); }
static void musicStop(void);
static void changeScreen(int st) { if (st != ST_LAUNCHER) musicStop(); state = st; touchBlock = 1; link_touch_cancel(); if (st == ST_GAME) topDirty = 2; }
static void showOsd(const char *m);
int app_load_slot(int n) {
    char p[340]; slotPath(p, sizeof p, "st", n);
    if (!started) startCore();
    if (!loadStateFile(p)) return 0;
    afterLoad();
    changeScreen(ST_GAME);
    char m[24]; snprintf(m, sizeof m, "Loaded slot %d", n); showOsd(m);    /* the menu has closed: the game says it (DUAL PLAYBOOK 12) */
    return 1;
}
static int haveAuto = -1;
int app_have_auto(void) {
    if (haveAuto < 0) { char p[340]; snprintf(p, sizeof p, "%s/auto.st", DATA_DIR); sd_wait(); FILE *f = fopen(p, "rb"); haveAuto = f != NULL; if (f) fclose(f); }
    return haveAuto;
}
static int saveAuto(void) {
    char p[340]; snprintf(p, sizeof p, "%s/auto.st", DATA_DIR);
    int ok = saveStateFile(p); if (ok) haveAuto = 1;
    gba_save_flush();
    return ok;
}
/* what the power cut short last time, before anything is read (the settings, the battery save and the signed cards see to their own) */
static void recoverAll(void) {
    char p[340]; static const char *const F[] = { "auto.st", "quick.st", "slot1.st", "slot1.th", "slot2.st", "slot2.th", "slot3.st", "slot3.th", "slot4.st", "slot4.th" };
    for (size_t i = 0; i < sizeof F / sizeof F[0]; i++) { snprintf(p, sizeof p, "%s/%s", DATA_DIR, F[i]); sd_recover(p); }
}

static char osd[32]; static int osdT;
static void showOsd(const char *m) { snprintf(osd, sizeof osd, "%s", m); osdT = 180; }
/* a write the card refused: said, and tried again (the old file is still whole) */
static void cardPoll(void) {
    static int times;
    if (!sd_failed()) return;
    logp("a write to the SD card failed");
    gba_save_again();
    if (++times <= 3) prefsDirty = 1;
    if (state == ST_GAME) showOsd("SD card write failed"); else menu_toast("SD card write failed");
}
/* fast forward: x3, no sound; the FAST FORWARD key, its combo and the Link screen's FF share it */
static int ffOn;
int app_ff(int v) {
    if (!started) return 0;
    int on = v < 0 ? ffOn : v == 2 ? !ffOn : v != 0;
    if (on != ffOn) { ffOn = on; soundFlush(); showOsd(on ? "Fast forward" : "Normal speed"); }
    return ffOn;
}

/* ------------------------------------------------------------------ the title screen, captured on first start (native/extract.c, as Android): the ROM booted with a
   throwaway save folder, START pressed to the title, its video memory kept once it holds still. The real game.sav is never opened. "FUKT" u32 1, then IO | PAL | VRAM | OAM.
   0.7: the core goes on through the title theme, once, for the menus' music (native/titlemusic.c, Android 0.27): from the first sound after the last silence before the
   title, 44 seconds and a fade. Its 65,536 Hz come down to a third here as they're made, so the whole theme is under 2 MB; it's kept as an ordinary WAV. */
#define KIT_SIZE (8 + 0x60 + 0x400 + 0x18000 + 0x400)
#define KIT_TMP BASE_DIR "/kit-tmp"
#define MUS_RATE 21845
#define MUS_WANT ((size_t)MUS_RATE * 44)
#define MUS_FILE BASE_DIR "/title-1.wav"
static uint8_t *kitBuf; static int kitState, kitFrame, kitTitle, kitGen;
static int capOn, recOn, recSeen, recQuiet, musicHave, musicWriting; static uint8_t *recFile; static size_t recN, recEnd;
int app_music_state(void) { return recOn || musicWriting ? 1 : musicHave ? 2 : 0; }
static void kitPath(char *p, size_t n) { snprintf(p, n, "%s/kit-1-%08lx.bin", BASE_DIR, (unsigned long)CRC_FUSION); }
const uint8_t *app_kit(void) { return kitState == 2 ? kitBuf : NULL; }
int app_kit_state(void) { return kitState == 2 ? 2 + kitGen : kitState; }
static void kitLoad(void) {
    char p[340]; kitPath(p, sizeof p);
    sd_recover(p); sd_recover(MUS_FILE);
    FILE *m = fopen(MUS_FILE, "rb"); if (m) { musicHave = 1; fclose(m); }
    FILE *f = fopen(p, "rb"); if (!f) return;
    if (!kitBuf) kitBuf = malloc(KIT_SIZE);
    if (kitBuf && fread(kitBuf, 1, KIT_SIZE, f) == KIT_SIZE && !memcmp(kitBuf, "FUKT", 4)) { kitState = 2; kitGen++; }
    fclose(f);
}
static int io16(uint32_t a) { return gba_peek(a) | gba_peek(a + 1) << 8; }
static void kitStart(void) {
    if (started || capOn || (kitState == 2 && (musicHave || musicWriting))) return;
    mkdir(KIT_TMP, 0777); remove(KIT_TMP "/game.sav");
    gba_set_savedir(KIT_TMP);
    gba_set_threaded(0);
    if (gba_load_mem(rom, romLen, ROMPATH)) { logp("title capture: the core would not load"); kitState = 0; return; }
    gba_set_overclock(0); rw_set(0, 8, 4);          /* kitStop's applySettings puts both back */
    capOn = 1; kitFrame = 0; kitTitle = 0;
    if (kitState != 2) kitState = 1;
    recSeen = recQuiet = 0; recN = recEnd = 0; recOn = 0;
    if (!musicHave && !musicWriting) { recFile = malloc(44 + MUS_WANT * 2); recOn = recFile != NULL; if (!recOn) logp("title music: no memory to record it"); }
    logp("title capture started:%s%s", kitState == 1 ? " picture" : "", recOn ? " music" : "");
}
static void kitStop(void) {
    gba_unload(); sd_wait(); remove(KIT_TMP "/game.sav"); rmdir(KIT_TMP); gba_set_savedir(DATA_DIR); applySettings();
    capOn = 0; recOn = 0; free(recFile); recFile = NULL;
    if (kitState == 1) { kitState = 0; kitLoad(); }                /* cut short: the last one, if there was one, is still on the card */
    else if (!musicHave && !musicWriting) { FILE *m = fopen(MUS_FILE, "rb"); if (m) { musicHave = 1; fclose(m); } }
}
static void recPut(const int16_t *s, int n) {               /* stereo at 65,536 Hz to mono at a third of it, through a 1 2 3 2 1 filter */
    static int h[5], ph; int16_t *o = (int16_t *)(recFile + 44);
    for (int i = 0; i + 1 < n; i += 2) {
        h[0] = h[1]; h[1] = h[2]; h[2] = h[3]; h[3] = h[4]; h[4] = (s[i] + s[i + 1]) / 2;
        if (++ph < 3) continue;
        ph = 0; if (recN < MUS_WANT) o[recN++] = (int16_t)((h[0] + 2 * h[1] + 3 * h[2] + 2 * h[3] + h[4]) / 9);
    }
}
static void recDone(void) {
    int16_t *o = (int16_t *)(recFile + 44); size_t tail = recEnd + MUS_RATE / 4, n = recN < tail ? recN : tail, in = MUS_RATE / 10, out = MUS_RATE * 2;
    recOn = 0;
    if (n < (size_t)MUS_RATE * 8) { logp("title music: only %u samples heard", (unsigned)n); free(recFile); recFile = NULL; return; }
    for (size_t i = 0; i < in; i++) o[i] = (int16_t)(o[i] * (int)i / (int)in);
    for (size_t i = 0; i < out; i++) o[n - 1 - i] = (int16_t)((int64_t)o[n - 1 - i] * (int64_t)i / (int64_t)out);
    uint32_t bytes = (uint32_t)(n * 2), h[11] = { 0x46464952, 36 + bytes, 0x45564157, 0x20746d66, 16, 0x00010001, MUS_RATE, MUS_RATE * 2, 0x00100002, 0x61746164, bytes };
    memcpy(recFile, h, 44);
    sd_write_later(MUS_FILE, recFile, 44 + bytes); recFile = NULL; musicWriting = 1;
    logp("title music: %u.%u s recorded at frame %d", (unsigned)(n / MUS_RATE), (unsigned)(n % MUS_RATE * 10 / MUS_RATE), kitFrame);
}
/* the launcher's music: that WAV, read a piece at a time into three small buffers on a channel of its own, softer than the game, a breath between rounds */
#define MB_N 4096
static ndspWaveBuf mb[3]; static int16_t *mbuf; static FILE *musF; static int musGap;
static void musicStop(void) { if (!musF) return; ndspChnWaveBufClear(1); fclose(musF); musF = NULL; }
static void musicTick(void) {
    if (musicWriting && !sd_busy()) { FILE *f = fopen(MUS_FILE, "rb"); musicWriting = 0; musicHave = f != NULL; if (f) fclose(f); }
    if (!haveSound || !pf.menuMusic || !musicHave || capOn || state != ST_LAUNCHER) { musicStop(); return; }
    if (!musF) {
        uint32_t h[11];
        if (!mbuf) mbuf = linearAlloc(3 * MB_N * 2);
        musF = mbuf ? fopen(MUS_FILE, "rb") : NULL;
        if (!musF || fread(h, 4, 11, musF) != 11 || h[0] != 0x46464952 || h[6] < 8000 || h[6] > 48000) { if (musF) fclose(musF); musF = NULL; musicHave = 0; logp("title music: the file would not open"); return; }
        ndspChnReset(1); ndspChnSetInterp(1, NDSP_INTERP_LINEAR); ndspChnSetRate(1, (float)h[6]); ndspChnSetFormat(1, NDSP_FORMAT_MONO_PCM16);
        float mix[12] = { .6f, .6f }; ndspChnSetMix(1, mix);
        memset(mb, 0, sizeof mb); musGap = 0;
        for (int i = 0; i < 3; i++) { mb[i].data_vaddr = mbuf + i * MB_N; mb[i].nsamples = MB_N; mb[i].status = NDSP_WBUF_DONE; }
    }
    for (int i = 0; i < 3; i++) {
        if (mb[i].status != NDSP_WBUF_DONE && mb[i].status != NDSP_WBUF_FREE) continue;
        int16_t *d = mbuf + i * MB_N; size_t got = 0;
        if (musGap > 0) musGap--; else { got = fread(d, 2, MB_N, musF); if (got < MB_N) { fseek(musF, 44, SEEK_SET); musGap = 8; } }
        memset(d + got, 0, (MB_N - got) * 2);
        DSP_FlushDataCache(d, MB_N * 2); ndspChnWaveBufAdd(1, &mb[i]);
    }
}
/* a few frames each loop on the launcher, so it stays live; the title screen in this ROM: mode 0, sub mode 2, BG1 + BG3, BG1CNT 1E09, BG3CNT 1F03 */
static void kitStep(void) {
    static int16_t snd[16384]; u64 from = svcGetSystemTick();
    for (int n = 0; n < 6 && capOn && svcGetSystemTick() - from < SYSCLOCK_ARM11 / 1000 * 13; n++, kitFrame++) {
        unsigned pad = 0;
        int title = io16(0x03000BDE) == 0 && io16(0x03000BE0) == 2 && (io16(0x04000000) & 0x0A00) == 0x0A00 && io16(0x0400000A) == 0x1E09 && io16(0x0400000E) == 0x1F03;
        if (title) {
            recSeen = 1;
            if (recOn && io16(0x03001486) == 161) gba_poke(0x03001486, 160);        /* the title's clock held short of the demo */
            if (++kitTitle == 170 && kitState == 1) {
                if (!kitBuf) kitBuf = malloc(KIT_SIZE);
                uint8_t *o = kitBuf; memcpy(o, "FUKT", 4); o[4] = 1; o[5] = o[6] = o[7] = 0; o += 8;
                gba_read(0x04000000, o, 0x60); o += 0x60; gba_read(0x05000000, o, 0x400); o += 0x400; gba_read(0x06000000, o, 0x18000); o += 0x18000; gba_read(0x07000000, o, 0x400);
                char p[340]; kitPath(p, sizeof p); uint8_t *copy = malloc(KIT_SIZE);
                if (copy) { memcpy(copy, kitBuf, KIT_SIZE); sd_write_later(p, copy, KIT_SIZE); }
                kitState = 2; kitGen++;
                logp("title capture done at frame %d", kitFrame);
                drawLauncherTop();
            }
        } else {
            if (recSeen && recOn) recDone();                    /* the title is over: what comes next isn't its theme */
            kitTitle = 0; if (kitFrame > 120 && (kitFrame % 60) < 6) pad = 1u << J_START;
        }
        if (kitState == 2 && !recOn) { kitStop(); return; }
        if (kitFrame >= 3600 && !recSeen) { logp("title capture: no title screen in 3600 frames"); kitStop(); return; }
        if (kitFrame >= 9000) { logp("title capture: given up"); kitStop(); return; }
        if (kitFrame % 120 == 0) logp("title capture: frame %d", kitFrame);
        gba_set_pad(pad);
        gba_skip_next_render();
        gba_run();
        int k, peak = 0;
        while ((k = gba_audio(snd, 16384)) > 0) {
            if (!recOn) continue;
            for (int i = 0; i + 1 < k; i += 2) { int m = abs((snd[i] + snd[i + 1]) / 2); if (m > peak) peak = m; }
            recPut(snd, k);
        }
        if (!recOn) continue;
        if (peak >= 100) { recQuiet = 0; recEnd = recN; }
        else if (++recQuiet >= 8 && !recSeen) recN = recEnd = 0;    /* a silence before the title: the theme is still to come */
        if (!recEnd) recN = 0;                                      /* nothing heard yet */
        if (recN >= MUS_WANT) recDone();
    }
}
void app_rebuild_kit(void) { if (started || capOn) return; musicStop(); kitState = 0; musicHave = 0; kitStart(); }

/* ------------------------------------------------------------------ the playtest codes (MainActivity.devAction): hidden, behind the Konami code on the launcher */
static int doorFor(int area, int room) {
    static const uint32_t ROM_DOORS[7] = { 0x3C068C, 0x3C1034, 0x3C15A4, 0x3C1C88, 0x3C26A8, 0x3C20CC, 0x3C2C3C };   /* 12-byte rows per area */
    if (area < 0 || area > 6) return -1;
    int fallback = -1;
    for (int i = 0; i < 240; i++) {
        uint32_t r = ROM_DOORS[area] + i * 12;
        if (r + 2 > romLen || rom[r + 1] != room) continue;
        if ((rom[r] & 15) != 1) return i;
        if (fallback < 0) fallback = i;
    }
    return fallback;
}
static void poke16(uint32_t a, int v) { gba_poke(a, v & 255); gba_poke(a + 1, (v >> 8) & 255); }
enum { EQUIP = 0x03001310, SECURITY = 0x0300001C, AREA = 0x0300002C, ROOM = 0x0300002D, LAST_DOOR = 0x0300002E, SUB_MODE1 = 0x03000BE0 };
static int inGame(void) { return io16(0x03000BDE) == 1; }
int app_dev_used(void) { return devUsed; }
const char *app_dev(const char *what) {
    if (!started) return "Start a game first";
    devUsed = 1;
    if (!strncmp(what, "warp:", 5)) {            /* warp:area:room, through a door of that room (as a door transition loads it) */
        int area = 0, room = 0; sscanf(what + 5, "%d:%d", &area, &room);
        int door = doorFor(area, room);
        if (door < 0) return "No door";
        gba_poke(AREA, area); gba_poke(ROOM, room); gba_poke(LAST_DOOR, door); poke16(SUB_MODE1, 0);
        return "Warped";
    }
    if (!strcmp(what, "refill")) { poke16(EQUIP, io16(EQUIP + 2)); poke16(EQUIP + 4, io16(EQUIP + 6)); gba_poke(EQUIP + 8, gba_peek(EQUIP + 9)); return "Refilled"; }
    if (!strcmp(what, "abilities")) { gba_poke(EQUIP + 10, 0x1F); gba_poke(EQUIP + 11, 0x3F); gba_poke(EQUIP + 12, 0x7F); return "All abilities"; }
    if (!strcmp(what, "tanks")) {
        int e = io16(EQUIP + 2) + 500, m = io16(EQUIP + 6) + 50, pb = gba_peek(EQUIP + 9) + 20;
        if (e > 2099) e = 2099; if (m > 999) m = 999; if (pb > 99) pb = 99;
        poke16(EQUIP + 2, e); poke16(EQUIP, e); poke16(EQUIP + 6, m); poke16(EQUIP + 4, m); gba_poke(EQUIP + 9, pb); gba_poke(EQUIP + 8, pb);
        return "More tanks";
    }
    if (!strcmp(what, "maps")) { gba_poke(EQUIP + 14, 0x7F); return "All maps"; }
    if (!strcmp(what, "security")) { gba_poke(SECURITY, 4); gba_poke(EQUIP + 13, 4); return "All hatches open"; }
    return "Done";
}
static void applyCodes(void) { if (inGame()) poke16(EQUIP, io16(EQUIP + 2)); }

/* ------------------------------------------------------------------ the app's states */
int app_running(void) { return started; }
const char *app_data_dir(void) { return DATA_DIR; }
static void logMemory(const char *when) { struct mallinfo mi = mallinfo(); logp("%s: linear memory free %u KB, heap in use %u KB", when, (unsigned)(linearSpaceFree() / 1024), (unsigned)(mi.uordblks / 1024)); }
static void startCore(void) {
    if (started) return;
    if (capOn) { kitStop(); logp("title capture stopped: the game started"); }
    musicStop(); ffOn = 0;
    gba_set_savedir(DATA_DIR);
    threadedNow = core2ok;
    gba_set_threaded(threadedNow);
    logp("drawing on %s", threadedNow ? "the third core" : "the main core");
    if (gba_load_mem(rom, romLen, ROMPATH)) { logp("core could not load the ROM"); exitFlag = 1; return; }
    applySettings();
    started = 1;
    /* one frame now: the core's first reset is what starts its drawing thread, and it doesn't say if that failed */
    gba_set_pad(0); gba_run();
    if (threadedNow) {
        int ok = gba_draw_thread_ok();
        logp("drawing thread %s", ok > 0 ? "running" : "would not start");
        if (ok <= 0) {
            gba_unload(); threadedNow = 0; gba_set_threaded(0);
            if (gba_load_mem(rom, romLen, ROMPATH)) { logp("core could not reload the ROM"); exitFlag = 1; return; }
            gba_set_pad(0); gba_run();
        }
    }
    int got = t3_start(threadedNow || core2ok);
    logp("3D scene on core %d", got);
    logMemory("after starting");
    noPic = 0;
    afterLoad();
}
/* Pictures have stopped coming from the third core, whatever the reason: the game goes on, drawing on the main core. Slower, but it can be seen (Fire Emblem Dual 3DS). */
static void drawOnMainCore(void) {
    logp("no picture from the third core for %d frames: moving the drawing to the main core", noPic);
    size_t n = gba_state_size(); void *b = n ? malloc(n) : NULL; int have = b && gba_state_save(b, n);
    gba_unload(); threadedNow = 0; gba_set_threaded(0);
    if (gba_load_mem(rom, romLen, ROMPATH)) { logp("core could not reload the ROM"); exitFlag = 1; free(b); return; }
    gba_set_pad(0); gba_run();
    if (have && !gba_state_load(b, n)) logp("the state would not come back");
    free(b);
    noPic = 0;
    afterLoad();
    showOsd("Drawing on the main core");
}
void app_start(int cont) {
    themeReset(); buildBorder();
    startCore();
    if (cont) { char p[340]; snprintf(p, sizeof p, "%s/auto.st", DATA_DIR); if (!loadStateFile(p)) { logp("the last place would not load"); showOsd("Last place unreadable"); } afterLoad(); }
    changeScreen(ST_GAME);
    clearTop();
}
static int quitAnyway;
void app_pause(void) { quitAnyway = 0; grabThumb(); changeScreen(ST_PAUSE); soundFlush(); menu_show(1); prefsSave(); gba_save_flush(); }
void app_resume(void) { changeScreen(ST_GAME); soundFlush(); }
void app_reset(void) { gba_reset(); afterLoad(); changeScreen(ST_GAME); }
void app_quit(void) {
    if (started) {
        /* the place is on the card before the game goes; if the card refuses it the game stays paused, and a second try quits all the same (Android 0.18) */
        sd_wait(); if (sd_failed()) gba_save_again();
        int ok = saveAuto(); sd_wait();
        if (sd_failed()) ok = 0;
        if (!ok) { gba_save_again(); logp("quitting: the last place would not save"); if (!quitAnyway) { quitAnyway = 1; menu_toast("Not saved. Again quits anyway"); return; } }
        quitAnyway = 0;
        gba_unload(); started = 0; ffOn = 0;
    }
    changeScreen(ST_LAUNCHER); soundFlush();
    menu_show(0); drawLauncherTop();
    kitStart();                                     /* what the capture still lacks, if the game cut it short */
}
void app_exit(void) { exitFlag = 1; }

/* ------------------------------------------------------------------ finding the ROM */
static uint32_t crc32of(const uint8_t *d, size_t n) {
    static uint32_t T[256]; static int ready;
    if (!ready) { for (uint32_t i = 0; i < 256; i++) { uint32_t c = i; for (int k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320u ^ (c >> 1) : c >> 1; T[i] = c; } ready = 1; }
    uint32_t c = 0xFFFFFFFFu;
    for (size_t i = 0; i < n; i++) c = T[(c ^ d[i]) & 255] ^ (c >> 8);
    return c ^ 0xFFFFFFFFu;
}
static int wrongRom;
static int findIn(const char *dir) {
    DIR *d = opendir(dir); struct dirent *e;
    if (!d) return 0;
    while ((e = readdir(d))) {
        size_t n = strlen(e->d_name);
        if (n < 5 || strcasecmp(e->d_name + n - 4, ".gba")) continue;
        char p[320]; snprintf(p, sizeof p, "%s/%s", dir, e->d_name);
        FILE *f = fopen(p, "rb"); if (!f) continue;
        char code[4]; fseek(f, 0, SEEK_END); size_t len = (size_t)ftell(f); fseek(f, 0xAC, SEEK_SET);
        int match = fread(code, 1, 4, f) == 4 && !memcmp(code, "AMTP", 4);
        if (!match) { fclose(f); continue; }
        u8 *b = malloc(len);
        if (!b) { fclose(f); logp("no memory for the ROM: %u bytes", (unsigned)len); continue; }
        fseek(f, 0, SEEK_SET);
        if (fread(b, 1, len, f) != len) { free(b); fclose(f); continue; }
        fclose(f);
        uint32_t c = crc32of(b, len);
        if (c == CRC_FUSION) { rom = b; romLen = len; snprintf(ROMPATH, sizeof ROMPATH, "%s", p); snprintf(ROMDIR, sizeof ROMDIR, "%s", dir); closedir(d); return 1; }
        logp("%s: AMTP but CRC32 %08lX", p, (unsigned long)c); wrongRom = 1;
        free(b);
    }
    closedir(d);
    return 0;
}
static int findRom(int argc, char **argv) {
    char dir[256] = "";
    if (argc > 0 && argv && argv[0] && strchr(argv[0], '/')) {
        snprintf(dir, sizeof dir, "%s", argv[0]);
        *strrchr(dir, '/') = 0;
        if (!strchr(dir, '/')) strcat(dir, "/");
        if (findIn(dir)) return 1;
    }
    static const char *const PLACES[] = { BASE_DIR, "sdmc:/3ds", "sdmc:/roms/gba", "sdmc:/roms", "sdmc:/gba" };
    for (size_t i = 0; i < sizeof PLACES / sizeof PLACES[0]; i++) if (findIn(PLACES[i])) return 1;
    snprintf(ROMDIR, sizeof ROMDIR, "%s", dir[0] ? dir : BASE_DIR);
    return 0;
}
static void waitExit(const char *msg) {
    consoleInit(GFX_BOTTOM, NULL);
    printf("\n  FUSION DUAL 3DS\n  %s\n\n%s\n\n  Press START to quit.\n", VERSION_3DS, msg);
    while (aptMainLoop()) { hidScanInput(); if (hidKeysDown() & KEY_START) break; gspWaitForVBlank(); }
}

/* ------------------------------------------------------------------ suspend and exit */
static aptHookCookie cookie;
static void aptEvent(APT_HookType hook, void *param) {
    (void)param;
    if (hook == APTHOOK_ONSUSPEND || hook == APTHOOK_ONSLEEP) { if (started) gba_save_flush(); if (prefsDirty) prefsSave(); sd_wait(); }
    if (hook == APTHOOK_ONRESTORE || hook == APTHOOK_ONWAKEUP) soundFlush();
}

/* ------------------------------------------------------------------ timing, in the log */
static struct { u64 gba, top, link, max; int nGba, n; } tm;
static int msGba, msWait, msTop, msLink, msMax, fpsGame, fpsShown;
static char timingLine[64], timingLine2[64];
static u64 waitTicks;
static const char *app_timing(void) {
    if (!msGba) return "";
    snprintf(timingLine, sizeof timingLine, "GBA %d.%d WAIT %d.%d", msGba / 10, msGba % 10, msWait / 10, msWait % 10);
    return timingLine;
}
static const char *app_timing2(void) {
    if (!msGba) return "";
    snprintf(timingLine2, sizeof timingLine2, "TOP %d.%d LINK %d.%d MAX %d.%d", msTop / 10, msTop % 10, msLink / 10, msLink % 10, msMax / 10, msMax % 10);
    return timingLine2;
}
/* The FPS and message lines: redrawn into their texture only when the words change. */
static void drawOverlays(TgFrame *f) {
    static uint16_t t[256 * TG_TEXT_H];
    static char last[2][40];
    char s[2][40] = { "", "" };
    if (pf.stats) { int v = t3_fps(); if (v) snprintf(s[0], 40, "%d FPS %d 3D", fpsGame, v); else snprintf(s[0], 40, fpsShown < fpsGame ? "%d FPS %d SHOWN" : "%d FPS", fpsGame, fpsShown); }
    if (osdT > 0) { osdT--; snprintf(s[1], 40, "%s", osd); }
    for (int i = 0; i < 2; i++) {
        int w = fg_width(s[i]) * 2 + 8; if (w > 256) w = 256;
        if (s[i][0] && strcmp(s[i], last[i])) {
            memset(t, 0, sizeof t);
            cv_target(t, 256, TG_TEXT_H); rect(0, 0, w, 14, C.navy); fg_text(s[i], 4, 2, i ? C.yellow : C.green, 2);
            tg_text(i, t, w);
        }
        memcpy(last[i], s[i], 40);
        f->textW[i] = s[i][0] ? w : 0;
        f->textX[i] = i ? (400 - w) / 2 : 2; f->textY[i] = i ? 16 : 0;
    }
}

int main(int argc, char **argv) {
    gfxInitDefault();
    osSetSpeedupEnable(true);
    APT_CheckNew3DS(&n3ds);
    s64 emu = 0; onEmulator = R_SUCCEEDED(svcGetSystemInfo(&emu, 0x20000, 0)) && emu == 2;
    mkdir("sdmc:/3ds", 0777); mkdir(BASE_DIR, 0777);
    logFile = fopen(BASE_DIR "/fusion-3ds.log", "w");
    logp("Fusion Dual 3DS %s, %s 3DS%s", VERSION_3DS, n3ds ? "New" : "old", onEmulator ? " (emulator)" : "");
    { extern u32 __ctru_heap_size, __ctru_linear_heap_size;     /* what the 3DS gave this launch: a .3dsx gets its host's memory, a .cia its own */
      logp("memory: heap %u KB, linear %u KB (%u KB free)", (unsigned)(__ctru_heap_size / 1024), (unsigned)(__ctru_linear_heap_size / 1024), (unsigned)(linearSpaceFree() / 1024)); }
    sd_init();
    prefs_defaults();
    prefsLoad();
    recoverAll();
#if defined(CTR_TEST) && !defined(TEST_TOURS)
    pf.toursSeen = 3;                                         /* the tours would cover what a script taps */
#endif
#ifdef TEST_PREFS
    TEST_PREFS
#endif
    if (!findRom(argc, argv)) {
        char msg[500];
        snprintf(msg, sizeof msg, "  Put your Metroid Fusion ROM\n  (Europe, AMTP, CRC32 974E46AB) in:\n  %s\n  or %s\n  (no game data ships with this app)%s", ROMDIR, BASE_DIR,
                 wrongRom ? "\n\n  A Metroid Fusion ROM was found, but\n  not that one: see fusion-3ds.log" : "");
        logp("no ROM");
        waitExit(msg); gfxExit(); return 0;
    }
    logp("ROM %s", ROMPATH);
    core2ok = canUseCore2();
    logp("third core %s", core2ok ? "available" : "refused");
    if (!fg_init(rom, romLen)) logp("the pause screen's graphics would not decode");
    logp("graphics from the ROM read; starting the GPU");
    gfxSetScreenFormat(GFX_TOP, GSP_BGR8_OES);
    gfxSetScreenFormat(GFX_BOTTOM, GSP_RGB565_OES);
    gfxSetDoubleBuffering(GFX_TOP, true);
    gfxSetDoubleBuffering(GFX_BOTTOM, false);
    hidSetRepeatParameters(24, 6);
    for (int i = 0; i < 3; i++) { gameLin[i] = linearAlloc(256 * 160 * 2); if (gameLin[i]) memset(gameLin[i], 0, 256 * 160 * 2); }
    if (!gameLin[0] || !gameLin[1] || !gameLin[2] || !tg_init()) { logp("the GPU would not start"); waitExit("  The GPU would not start."); gfxExit(); return 0; }
    gba_set_output(gameLin[0], 256);
    gba_set_frames(gameLin[0], gameLin[1], gameLin[2]);
    gfxScreenSwapBuffers(GFX_BOTTOM, false);
    logp("GPU started; core, sound, Link screen");
    gba_init(DATA_DIR, DATA_DIR);
    soundInit();
    link_init();
    readSlots();
    aptHook(&cookie, aptEvent, NULL);
    applySettings();
    logMemory("before the 3D view");
    logp("starting the 3D view");                 /* each step logged before it's taken, so a crash on a device shows where */
    if (!t3_init(rom, romLen)) logp("3D view would not start");
    logMemory("after the 3D view");
    kitLoad();
    logp("title capture %s; the launcher", kitState == 2 ? "on the card" : "not made yet");
    menu_show(0);

    int cont = 0;
#if defined(CTR_TEST) && !defined(TEST_LAUNCHER)
    cont = -1;
#endif
    if (pf.skipLauncher && app_have_auto()) cont = 1;
    if (cont > 0) app_start(1);
#ifdef CTR_TEST
    else if (cont < 0) { app_start(0); }
#endif
    else { drawLauncherTop(); kitStart(); }

    static int16_t snd[16384], snd2[8192];
    static int oddL, oddR, oddHave;
    u64 secAt = osGetTime(), lastDraw3d = svcGetSystemTick(); int frames = 0, shown = 0, frame = 0, comboHeld = 0, tick = 0, skipRender = 0, rwCombo = 0, wasRew = 0; u32 eaten = 0, wasSpecial = 0;
    static u64 due;
    int linkFresh = 0;
    u64 bootAt = osGetTime(); int logN = 0;
    while (aptMainLoop() && !exitFlag) {
        hidScanInput();
        u32 held = hidKeysHeld(), down = hidKeysDown(), rep = hidKeysDownRepeat();
        int tDown = (held & KEY_TOUCH) != 0, tx = 0, ty = 0;
        if (tDown) { touchPosition t; hidTouchRead(&t); tx = t.px; ty = t.py; }
        if (!tDown) touchBlock = 0;
        if (touchBlock) tDown = 0;
#ifdef CTR_TEST
        static int testPad, testFF, testTapX = -1, testTapY;
        {   /* test build only (tests/ctr): buttons, taps and fast-forward by frame, because an emulator's input can't be driven headless. TEST_SCRIPT entries: { frame, frames, pad bits, tap x, tap y, ff, act, stick x, stick y } */
            static const struct { int at, len; unsigned pad; int tx, ty, ff, act, sx, sy; } S[] = { TEST_SCRIPT };
            testPad = 0; testFF = 0; testTapX = -1;
            for (size_t i = 0; i < sizeof S / sizeof S[0]; i++) {
                if (frame < S[i].at || frame >= S[i].at + S[i].len) continue;
                testPad |= (int)S[i].pad; testFF |= S[i].ff;
                if (S[i].tx >= 0) { testTapX = S[i].tx; testTapY = S[i].ty; }
                if (S[i].act == 1 && frame == S[i].at && state == ST_GAME) app_pause();
                else if (S[i].act == 2 && frame == S[i].at && state == ST_PAUSE) app_resume();
                else if (S[i].act == 3 && frame == S[i].at) { pf.cam = (uint8_t)S[i].sx; pf.light3d = (uint8_t)S[i].sy; }
                else if (S[i].act == 4 && frame == S[i].at) { pf.view3d = (uint8_t)S[i].sx; }
                else if (S[i].act == 6 && frame == S[i].at) { pf.integer = (uint8_t)S[i].sx; pf.frame3d = (uint8_t)S[i].sy; app_settings_changed(); }
                else if (S[i].act == 5 && frame == S[i].at) { char w[24]; snprintf(w, sizeof w, "warp:%d:%d", S[i].sx, S[i].sy); logp("test: %s %s", w, app_dev(w)); }
                else if (S[i].act >= 10 && frame == S[i].at) menu_pad(S[i].act - 10);
            }
            if (testTapX >= 0) { tDown = 1; tx = testTapX; ty = testTapY; }
        }
#ifdef TEST_STATE
        if (frame == 2 && !loadStateFile(TEST_STATE)) logp("test state failed: " TEST_STATE); else if (frame == 2) afterLoad();
#endif
#ifdef TEST_QUIT
        if (frame == TEST_QUIT) break;
#endif
#endif
        if (state != ST_GAME) {
            wasSpecial = ~0u;                                  /* a key still held as the game comes back is no new press */
            if (menu_waiting()) { for (int k = 0; k < KEY3_N; k++) if (down & KEY3[k]) { menu_key(k); break; } }      /* CONTROLLER BUTTONS: the button to use */
            else {
                if (rep & (KEY_DUP | KEY_CPAD_UP)) menu_pad(MP_UP);
                if (rep & (KEY_DDOWN | KEY_CPAD_DOWN)) menu_pad(MP_DOWN);
                if (rep & (KEY_DLEFT | KEY_CPAD_LEFT)) menu_pad(MP_LEFT);
                if (rep & (KEY_DRIGHT | KEY_CPAD_RIGHT)) menu_pad(MP_RIGHT);
                if (down & KEY_A) menu_pad(MP_OK);
                if (down & KEY_B) menu_pad(MP_BACK);
                if ((down & KEY_START) && state == ST_PAUSE) app_resume();
            }
            menu_touch(tDown, tx, ty);
            if (state == ST_GAME) { frame++; continue; }
            if (state == ST_LAUNCHER) { if (capOn) kitStep(); musicTick(); }
            cardPoll();
            if (++tick % 3 == 0 && menu_tick() && state != ST_GAME) { menu_draw(menuBuf); drawBottom(menuBuf); }
            if (prefsDirty && tick % 60 == 0) prefsSave();
            frame++;
            gfxFlushBuffers(); gfxScreenSwapBuffers(GFX_BOTTOM, false); gspWaitForVBlank();
            continue;
        }

        /* in the game: the buttons as set on SETTINGS > CONTROLLER BUTTONS. A combo's key pressed while the COMBO KEY is held does the combo, and nothing of its own
           until it's let go */
        u32 special = 0; unsigned bits = 0; int quick = 0;
        eaten &= held;
        if (pf.comboKey >= 0 && (held & KEY3[pf.comboKey])) for (int c = 0; c < CB_N; c++) {
            int k = pf.combo[c];
            if (k < 0 || k == pf.comboKey || !(down & KEY3[k]) || (c == CB_REWIND && !pf.rewind)) continue;
            eaten |= KEY3[k];
            if (c == CB_SAVE) quick = 1; else if (c == CB_LOAD) quick = 2; else if (c == CB_FAST) app_ff(2); else rwCombo = 1;
        }
        if (rwCombo && (pf.combo[CB_REWIND] < 0 || !(held & KEY3[pf.combo[CB_REWIND]]))) rwCombo = 0;
        u32 game = held & ~eaten;
        for (int k = 0; k < KEY3_N; k++) if ((game & KEY3[k]) && pf.key[k] >= 0) {
            switch (pf.key[k]) {
            case ACT_UP: bits |= BTN(J_UP); break;      case ACT_DOWN: bits |= BTN(J_DOWN); break;
            case ACT_LEFT: bits |= BTN(J_LEFT); break;  case ACT_RIGHT: bits |= BTN(J_RIGHT); break;
            case ACT_B: bits |= BTN(J_B); break;        case ACT_A: bits |= BTN(J_A); break;
            case ACT_SELECT: bits |= BTN(J_SELECT); break; case ACT_START: bits |= BTN(J_START); break;
            case ACT_L: bits |= BTN(J_L); break;        case ACT_R: bits |= BTN(J_R); break;
            default: special |= 1u << pf.key[k]; break;
            }
        }
        if (held & KEY_CPAD_UP) bits |= BTN(J_UP);
        if (held & KEY_CPAD_DOWN) bits |= BTN(J_DOWN);
        if (held & KEY_CPAD_LEFT) bits |= BTN(J_LEFT);
        if (held & KEY_CPAD_RIGHT) bits |= BTN(J_RIGHT);
#ifdef CTR_TEST
        bits |= (unsigned)testPad;
#endif
        u32 press = special & ~wasSpecial; wasSpecial = special;
        if (press & (1u << ACT_FAST)) app_ff(2);
        if (press & (1u << ACT_SAVE)) quick = 1;
        if (press & (1u << ACT_LOAD)) quick = 2;
        if (quick == 1) { char p[340]; snprintf(p, sizeof p, "%s/quick.st", DATA_DIR); showOsd(saveStateFile(p) ? "Saved" : "Save failed"); }
        if (quick == 2) { char p[340]; snprintf(p, sizeof p, "%s/quick.st", DATA_DIR); if (loadStateFile(p)) { afterLoad(); showOsd("Loaded"); } else showOsd("No quick state"); }
        if (press & (1u << ACT_3D)) { pf.view3d = !pf.view3d; prefsDirty = 1; showOsd(pf.view3d ? "3D view" : "2D view"); }
        if (press & (1u << ACT_CAM)) { pf.cam = (uint8_t)((pf.cam + 1) % N_CAMS); prefsDirty = 1; char m[24]; snprintf(m, sizeof m, "Camera %s", CAM_NAME[pf.cam]); showOsd(m); }
        /* the C-Stick: 3D zoom, a step at a time as Android's 3D ZOOM buttons */
        if (rep & (KEY_CSTICK_UP | KEY_CSTICK_DOWN)) {
            int z = pf.zoom8 + ((rep & KEY_CSTICK_UP) ? 1 : -1); pf.zoom8 = (uint8_t)(z < 4 ? 4 : z > 16 ? 16 : z); prefsDirty = 1;
            char m[24]; snprintf(m, sizeof m, "Zoom %d%%", pf.zoom8 * 100 / 8); showOsd(m);
        }
        if (press & (1u << ACT_MENU)) { app_pause(); frame++; continue; }
        int combo = (bits & (BTN(J_SELECT) | BTN(J_START))) == (BTN(J_SELECT) | BTN(J_START));
        if (combo && !comboHeld) { comboHeld = 1; app_pause(); frame++; continue; }
        if (!combo) comboHeld = 0;
        if (combo) bits &= ~(BTN(J_SELECT) | BTN(J_START));

        int bottomDrawn = 0;
        if (link_touch(tDown, tx, ty) && state == ST_GAME) { drawBottom(link_buffer()); bottomDrawn = 1; }
        if (state != ST_GAME) { frame++; continue; }

        int ff = ffOn, rew = pf.rewind && (rwCombo || (special & (1u << ACT_REWIND)));
#ifdef CTR_TEST
        if (testFF) ff = 1;
#ifdef TEST_REWIND
        rew = pf.rewind && frame >= TEST_REWIND && frame < TEST_REWIND_END;
#endif
#endif
        if ((press & (1u << ACT_REWIND)) && !pf.rewind) showOsd("Rewind is off");
        if (rew != wasRew) { wasRew = rew; soundFlush(); if (rew) showOsd("Rewind"); }

        u64 t0 = svcGetSystemTick();
        int runs = rew ? 0 : ff ? 3 : 1;
        /* REWIND: every other refresh a step back (four frames), drawn by a frame with no buttons and no sound: twice the speed it was played at */
        if (rew && (frame & 1) && rw_step() >= 0) { gba_set_pad(0); if (skipRender) gba_skip_next_render(); gba_run(); frames++; runs = 1; while (gba_audio(snd, 16384) > 0) {} }
        else for (int r = 0; r < runs; r++) {
            unsigned b2 = bits;
            if ((frame + r) & 2) { if (special & (1u << ACT_TURBO_B)) b2 |= BTN(J_B); if (special & (1u << ACT_TURBO_A)) b2 |= BTN(J_A); }
            gba_set_pad(b2);
            /* with the 3D view up, nothing shows the flat picture, so the drawing core is free for the scene */
            if (skipRender || r + 1 < runs) gba_skip_next_render();
            gba_run(); frames++;
            if (pf.codeHealth && pf.devUnlock && (frame + r) % 30 == 0) { applyCodes(); devUsed = 1; }
            int n = gba_audio(snd, 16384);
            if (!ff && pf.audio) {
                int o = 0;
                for (int i = 0; i + 1 < n; i += 2) {
                    if (oddHave) { snd2[o * 2] = (int16_t)((oddL + snd[i]) >> 1); snd2[o * 2 + 1] = (int16_t)((oddR + snd[i + 1]) >> 1); o++; oddHave = 0; }
                    else { oddL = snd[i]; oddR = snd[i + 1]; oddHave = 1; }
                }
                soundPush(snd2, o);
            }
        }
        u64 t1 = svcGetSystemTick();
        if (frame % 20 == 0) sampleTheme();
        topLayout();
        if (topDirty) { tg_border(border); topDirty = 0; }
        /* the 3D view: hand the scene's thread this frame if it's free, and take what it has finished */
        u64 nowT = svcGetSystemTick();
        float dt = (float)(nowT - lastDraw3d) / (float)SYSCLOCK_ARM11; lastDraw3d = nowT;
        int want3d = t3_step(pf.view3d, CAM_PRESET[pf.cam % N_CAMS], pf.zoom8 / 8.0f, pf.depth4 / 4.0f, pf.light3d, dt);
        TgFrame tf; memset(&tf, 0, sizeof tf);
        u64 t2 = svcGetSystemTick();
        const uint16_t *pic = NULL;
        if (!skipRender || !want3d) {
            pic = gba_take_frame();
            if (!pic && gba_frames_async() && !want3d && runs) {
                u64 until = t0 + (u64)(SYSCLOCK_ARM11 / SCREEN_HZ) - (u64)(SYSCLOCK_ARM11 / 666);
                while (!pic && svcGetSystemTick() < until) { gba_nudge(); svcSleepThread(200000); pic = gba_take_frame(); }
            }
        }
#ifdef TEST_NOFRAMES
        if (threadedNow) pic = NULL;                               /* as if the third core had stopped */
#endif
        u64 t3 = svcGetSystemTick();
        waitTicks += t3 - t2;
        if (threadedNow && !skipRender && !want3d && !ff && !rew) {
            if (pic) noPic = 0;
            else if (++noPic >= 150) { drawOnMainCore(); if (exitFlag) break; frame++; continue; }
        } else noPic = 0;
        drawOverlays(&tf);
        if (pic) tg_game((void *)pic);
        tf.frame3d = pf.frame3d; tf.x = gx; tf.y = gy; tf.w = gw; tf.h = gh;
        if (want3d) { if (t3_draw(&tf)) shown++; }
        else {
            /* The flat picture comes back as soon as the drawing core has one: until then the last 3D frame stays up */
            tf.game = 1; tf.smooth = pf.smooth;
            if (pic || !skipRender) { if (tg_present(&tf) && pic) shown++; }
        }
        skipRender = want3d;
#ifdef TEST_DUMPS
        {   /* test builds: each driver dump in TEST_DUMPS drawn for TEST_DUMP_FRAMES frames instead of the game, and the top screen saved as shot_NN.ppm at the end
               (tests/ctr/render_parity.py compares them with Renderer3D's pictures of the same dumps) */
            static const char *const DUMPS[] = { TEST_DUMPS }; static uint8_t *db; const int N = sizeof DUMPS / sizeof DUMPS[0], F = TEST_DUMP_FRAMES;
            static int k = -1, at = -1;
            /* the next dump once this one's picture is saved: F frames, and the 3D view up (a cold room can take longer), or 4 F frames */
            if (k < 0 || (at >= F - 1 && (want3d || at >= 4 * F))) {
                if (k >= 0) {
                    const uint8_t *fb = gfxGetFramebuffer(GFX_TOP, GFX_LEFT, NULL, NULL);
                    char p[340]; snprintf(p, sizeof p, "%s/shot_%02d.ppm", DATA_DIR, k);
                    FILE *f = fopen(p, "wb");
                    if (f) { fprintf(f, "P6\n400 240\n255\n"); for (int y = 0; y < 240; y++) for (int x = 0; x < 400; x++) { const uint8_t *q = fb + (x * 240 + 239 - y) * 3; uint8_t o[3] = { q[2], q[1], q[0] }; fwrite(o, 1, 3, f); } fclose(f); }
                    logp("shot %d after %d frames, 3D %s", k, at, want3d ? "up" : "not up");
                }
                k++; at = -1;
            }
            at++;
            if (k >= N) { exitFlag = 1; }
            else if (at == 0) {
                if (!db) db = malloc(0x60C00 + GBA_WAS_LEN);
                FILE *f = fopen(DUMPS[k], "rb"); int ok = f && db && fread(db, 1, 0x60C00, f) == 0x60C00;
                if (ok && fread(db + 0x60C00, 1, GBA_WAS_LEN, f) != GBA_WAS_LEN) memcpy(db + 0x60C00, db, GBA_WAS_LEN);   /* a dump from before 0.26 */
                if (f) fclose(f);
                logp("dump %s %s", DUMPS[k], ok ? "loaded" : "missing");
                t3_test_dump(ok ? db : NULL); t3_reset();
            }
        }
#endif
        u64 t4 = svcGetSystemTick();
        ++frame;
        if (frame % 4 == 0) { link_tick(); linkFresh = 1; }
        else if (frame % 4 == 2 && linkFresh) { drawBottom(link_buffer()); bottomDrawn = 1; linkFresh = 0; }
        if (frame % 600 == 0) { gba_save_flush(); if (prefsDirty) prefsSave(); }
        if (frame % 30 == 0) cardPoll();
        if (bottomDrawn) GSPGPU_FlushDataCache(gfxGetFramebuffer(GFX_BOTTOM, GFX_LEFT, NULL, NULL), 320 * 240 * 2);
        u64 t5 = svcGetSystemTick();
        tm.gba += t1 - t0; tm.nGba += runs; tm.top += (t2 - t1) + (t4 - t3); tm.link += t5 - t4; tm.n++;
        if (t5 - t0 > tm.max) tm.max = t5 - t0;
        if (osGetTime() - secAt >= 1000) {
            secAt = osGetTime(); fpsGame = frames; fpsShown = shown; frames = 0; shown = 0;
            const double tenth = SYSCLOCK_ARM11 / 10000.0;
            msGba = (int)(tm.gba / tenth / (tm.nGba ? tm.nGba : 1) + 0.5); if (!msGba) msGba = 1;
            msWait = (int)((gba_wait_ticks() + waitTicks) / tenth / (tm.n ? tm.n : 1) + 0.5); waitTicks = 0;
            msTop = (int)(tm.top / tenth / tm.n + 0.5); msLink = (int)(tm.link / tenth / tm.n + 0.5); msMax = (int)(tm.max / tenth + 0.5);
            memset(&tm, 0, sizeof tm);
            if (++logN % 5 == 0) { logp("%ds: %d fps, shown %d, %s, %s, queue %d, %s", (int)((osGetTime() - bootAt) / 1000), fpsGame, fpsShown, app_timing(), app_timing2(), queued, t3_status()); if (pf.rewind) { int o[10]; rw_info(o); logp("  rewind: %d states, %d KB, a state %d bytes, %d us to take (mean %d)", o[0], o[1], o[2], o[3], o[4]); } if (logN % 30 == 0) logMemory("  memory"); }
        }
        { const u64 refresh = (u64)(SYSCLOCK_ARM11 / SCREEN_HZ);
          if (ff) due = t0 + refresh;
          if (pace_wait(svcGetSystemTick(), &due, refresh)) { gspWaitForVBlank(); pace_waited(svcGetSystemTick(), &due, refresh); } }
    }
    if (capOn) kitStop();
    musicStop();
    if (started) { saveAuto(); gba_unload(); }
    prefsSave();
    sd_fini();
    if (sd_failed()) logp("a write to the SD card failed at the end");
    if (haveSound) { ndspChnWaveBufClear(0); ndspExit(); }
    if (logFile) fclose(logFile);
    t3_fini();
    tg_fini();
    gfxExit();
    return 0;
}
