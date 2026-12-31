/* linkhost rom dump.bin outprefix kit.bin|- "steps" : the 3DS's Link screen and menus (fuslink.c, fusmenu.c, fusscene.c, hall.c) on the desktop, from a driver dump.
 * steps, separated by ";" (tests/ctr/link_parity.py drives link.js and menu.js with the same ones):
 *   Link: "tick N", "tap X,Y" (then a tick), "drag X,Y,X,Y", "ltour" (LINK TOUR), "shot NAME"
 *   menus: "menu 0|1" (launcher, pause), "pad KEYS" (u d l r a b), "mtick N", "mtap X,Y", "key K" (the button CONTROLLER BUTTONS waits for), "mshot NAME"
 *   the app: "set FIELD V" (Prefs), "opts" (after a Link setting), "slot N TIME", "auto V", "ff V", "music V", "kit V" (0 none, 1 working, 2 ready), "card N", "running V"
 * Pictures are 320 x 240 PPMs, OUTPREFIX_NAME.ppm. A dump: IWRAM | EWRAM | IO | PAL | VRAM | OAM. Holds game art: pictures stay on the desktop or in the Renders folder. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include "dual3ds.h"
static uint8_t *rom, *dump; static size_t romLen;
Prefs pf;
const char *const KEY3_NAME[KEY3_N] = { "UP", "DOWN", "LEFT", "RIGHT", "A", "B", "X", "Y", "L", "R", "ZL", "ZR", "START", "SELECT" };
const char *const ACT_NAME[ACT_N] = { "UP", "DOWN", "LEFT", "RIGHT", "B", "A", "SELECT", "START", "L", "R", "TURBO B", "TURBO A", "PAUSE MENU", "FAST FORWARD", "QUICK SAVE", "QUICK LOAD", "3D VIEW", "3D CAMERA", "REWIND" };
const char *const CB_NAME[CB_N] = { "QUICK SAVE", "QUICK LOAD", "REWIND", "FAST FORWARD" };
const char *const CAM_NAME[N_CAMS] = { "Tilt", "Low" };
void prefs_defaults(void) {                        /* main.c's */
    memset(&pf, 0, sizeof pf); pf.audio = 1; pf.overclock = 1; pf.view3d = 1; pf.depth4 = 4; pf.zoom8 = 8; pf.guide = 1; pf.mapZoom = 1; pf.bezels = 1; pf.smooth = 1; pf.menuMusic = 1;
    static const int8_t K[KEY3_N] = { ACT_UP, ACT_DOWN, ACT_LEFT, ACT_RIGHT, ACT_A, ACT_B, ACT_CAM, ACT_FAST, ACT_L, ACT_R, ACT_3D, ACT_MENU, ACT_START, ACT_SELECT };
    memcpy(pf.key, K, sizeof K);
    pf.comboKey = KEY3_L; pf.combo[CB_SAVE] = KEY3_X; pf.combo[CB_LOAD] = KEY3_Y; pf.combo[CB_REWIND] = KEY3_ZL; pf.combo[CB_FAST] = KEY3_ZR;
}
static uint8_t *region(uint32_t a, uint32_t *mask) {
    switch (a >> 24) {
    case 2: *mask = 0x3FFFF; return dump + 0x8000;
    case 3: *mask = 0x7FFF; return dump;
    case 4: *mask = 0x3FF; return dump + 0x48000;
    case 5: *mask = 0x3FF; return dump + 0x48400;
    case 6: *mask = 0x1FFFF; return dump + 0x48800;
    case 7: *mask = 0x3FF; return dump + 0x60800;
    }
    return NULL;
}
int gba_peek(uint32_t a) { uint32_t m; uint8_t *p = region(a, &m); return p ? p[a & m] : 0; }
void gba_read(uint32_t a, uint8_t *o, size_t n) { for (size_t i = 0; i < n; i++) o[i] = (uint8_t)gba_peek(a + (uint32_t)i); }
static AppSlot sl[APP_SLOTS];
const AppSlot *app_slot(int n) { return &sl[n < 1 ? 0 : n > APP_SLOTS ? APP_SLOTS - 1 : n - 1]; }
int app_save_slot(int n) { sl[n - 1].time = (uint32_t)time(NULL); return 1; } int app_load_slot(int n) { (void)n; return 1; }
static int running = 1, haveAuto, ff, music = 2, kitSt; static char dataDir[300];
void app_pause(void) {} int app_running(void) { return running; } int app_have_auto(void) { return haveAuto; } void app_start(int c) { (void)c; } void app_resume(void) {} void app_reset(void) {} void app_quit(void) {} void app_exit(void) {}
void app_settings_changed(void) {} void app_prefs_touch(void) {} int app_music_state(void) { return music; } int app_ff(int v) { if (v >= 0) ff = v == 2 ? !ff : v; return ff; }
const char *app_data_dir(void) { return dataDir; }
const char *app_dev(const char *w) { (void)w; return "Done"; } int app_dev_used(void) { return 0; }
void app_log(const char *m) { fprintf(stderr, "%s\n", m); }
/* sdwrite.c's, at once */
static int failed;
void sd_write_later(const char *path, void *buf, size_t n) { FILE *f = fopen(path, "wb"); if (!f || fwrite(buf, 1, n, f) != n) failed++; if (f) fclose(f); free(buf); }
void sd_wait(void) {} int sd_busy(void) { return 0; } int sd_failed(void) { int n = failed; failed = 0; return n; } void sd_recover(const char *p) { (void)p; }
static uint8_t *kitBuf;
const uint8_t *app_kit(void) { return kitSt == 2 ? kitBuf : NULL; } int app_kit_state(void) { return kitSt; } void app_rebuild_kit(void) {}
static void *readAll(const char *p, size_t *n) { FILE *f = fopen(p, "rb"); if (!f) { perror(p); exit(2); } fseek(f, 0, SEEK_END); *n = (size_t)ftell(f); fseek(f, 0, SEEK_SET); void *b = malloc(*n); if (fread(b, 1, *n, f) != *n) exit(2); fclose(f); return b; }
static void ppm(const char *pre, const char *name, const uint16_t *b) {
    char p[400]; snprintf(p, sizeof p, "%s_%s.ppm", pre, name);
    FILE *f = fopen(p, "wb"); if (!f) { perror(p); exit(2); }
    fprintf(f, "P6\n320 240\n255\n");
    for (int i = 0; i < 320 * 240; i++) { unsigned c = b[i]; uint8_t o[3] = { (uint8_t)((c >> 11) << 3 | (c >> 13)), (uint8_t)(((c >> 5) & 63) << 2 | ((c >> 9) & 3)), (uint8_t)((c & 31) << 3 | ((c >> 2) & 7)) }; fwrite(o, 1, 3, f); }
    fclose(f);
}
static void setPref(const char *k, int v) {
#define F(n) if (!strcmp(k, #n)) { pf.n = (uint8_t)v; return; }
    F(scale) F(stats) F(audio) F(overclock) F(skipLauncher) F(colorfix) F(blend) F(bezels) F(integer) F(view3d) F(cam) F(light3d) F(depth4) F(zoom8) F(frame3d) F(reveal) F(guide) F(mapZoom)
    F(devUnlock) F(codeHealth) F(tabSize) F(toursSeen) F(rewind) F(menuMusic) F(smooth)
#undef F
    fprintf(stderr, "no setting %s\n", k); exit(2);
}
/* card n: a made-up report and a signature of two strokes in a 200 x 56 field, as link_parity.py makes the same ones for menu.js */
static void addCard(int n) {
    static uint8_t sig[200 * 56]; memset(sig, 0, sizeof sig);
    for (int i = 0; i < 150; i++) { sig[(8 + i / 4) * 200 + 20 + i] = 1; sig[(48 - i / 5) * 200 + 30 + i] = 1; }
    Card c; memset(&c, 0, sizeof c);
    snprintf(c.date, sizeof c.date, "2026-12-%02d", 10 + n); snprintf(c.clock, sizeof c.clock, "12:%02d", 30 + n); snprintf(c.time, sizeof c.time, "5:%02d:09", 10 + n);
    c.percent = 40 + n; c.et = 10; c.mt = 20 + n; c.pt = 10; c.ab = 15; c.dev = n == 2; c.t = 1000u + (uint32_t)n;
    hall_add(&c, sig, 200, 56);
}
int main(int argc, char **argv) {
    if (argc < 6) { fprintf(stderr, "linkhost rom dump outprefix kit.bin|- \"steps\"\n"); return 2; }
    size_t dn, kn; rom = readAll(argv[1], &romLen); dump = readAll(argv[2], &dn);
    const char *pre = argv[3];
    if (strcmp(argv[4], "-")) { kitBuf = readAll(argv[4], &kn); kitSt = 2; }
    snprintf(dataDir, sizeof dataDir, "%s", getenv("DATA_DIR") ? getenv("DATA_DIR") : "/tmp");
    if (!fg_init(rom, romLen)) { fprintf(stderr, "fg_init failed\n"); return 1; }
    prefs_defaults(); pf.toursSeen = 3;
    link_init(); link_session();
    static uint16_t mb[320 * 240]; char *all = strdup(argv[5]), *save = NULL;
    for (char *t = strtok_r(all, ";", &save); t; t = strtok_r(NULL, ";", &save)) {
        char k[24] = "", a[32] = ""; int b = 0, x, y, x2, y2; long v = 0;
        while (*t == ' ') t++;
        if (sscanf(t, "%23s %31s %d", k, a, &b) < 1) continue;
        v = atol(a);
        if (!strcmp(k, "tick")) while (v-- > 0) link_tick();
        else if (!strcmp(k, "tap") && sscanf(a, "%d,%d", &x, &y) == 2) { link_touch(1, x, y); link_touch(0, x, y); link_tick(); }
        else if (!strcmp(k, "drag") && sscanf(a, "%d,%d,%d,%d", &x, &y, &x2, &y2) == 4) { link_touch(1, x, y); link_touch(1, x2, y2); link_touch(0, x2, y2); link_tick(); }
        else if (!strcmp(k, "ltour")) link_tour();
        else if (!strcmp(k, "shot")) ppm(pre, a, link_buffer());
        else if (!strcmp(k, "menu")) { menu_show((int)v); menu_draw(mb); }
        else if (!strcmp(k, "pad")) for (const char *q = a; *q; q++) { const char *S = "udlrab", *at = strchr(S, *q); if (at) { menu_pad((int)(at - S)); menu_draw(mb); } }
        else if (!strcmp(k, "mtick")) { while (v-- > 0) menu_tick(); menu_draw(mb); }
        else if (!strcmp(k, "mtap") && sscanf(a, "%d,%d", &x, &y) == 2) { menu_touch(1, x, y); menu_touch(0, x, y); menu_draw(mb); }
        else if (!strcmp(k, "key")) { if (!menu_waiting()) { fprintf(stderr, "nothing waits for a button\n"); return 1; } menu_key((int)v); menu_draw(mb); }
        else if (!strcmp(k, "mshot")) { menu_draw(mb); ppm(pre, a, mb); }
        else if (!strcmp(k, "set")) setPref(a, b);
        else if (!strcmp(k, "opts")) link_opts();
        else if (!strcmp(k, "slot")) sl[v - 1].time = (uint32_t)b;
        else if (!strcmp(k, "auto")) haveAuto = (int)v;
        else if (!strcmp(k, "ff")) ff = (int)v;
        else if (!strcmp(k, "music")) music = (int)v;
        else if (!strcmp(k, "kit")) kitSt = (int)v;
        else if (!strcmp(k, "card")) addCard((int)v);
        else if (!strcmp(k, "running")) running = (int)v;
        else { fprintf(stderr, "step not understood: %s\n", t); return 2; }
    }
    return failed ? 1 : 0;
}
