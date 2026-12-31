/* dual3ds.h - shared by Fusion Dual 3DS's screens. Only main.c and top3d.cpp know about the 3DS: the rest also builds on the desktop for tests/ctr/linkhost.c.
 *
 * canvas.c    drawing onto an RGB565 buffer
 * fusgfx.c    the game's own graphics from the player's ROM (assets/link/fusgfx.js): pause screen tiles, font, status screen, map cells, sector maps
 * fuslink.c   the Link screen (assets/link/link.js), at the page's own 320 x 240 layout
 * fusmenu.c   the launcher, pause menu and settings (assets/menu/menu.js), and the captured title screen and its logo (assets/menu/fuskit.js)
 * fusscene.c  the launcher's pixel scene (assets/menu/scene.js)
 * hall.c      the signed mission reports, for the Link screen's end report and SIGNED CARDS
 * sdwrite.c   files written to the SD card on a thread of their own, never over the only good copy */
#pragma once
#include <stdint.h>
#include <time.h>
#include <stddef.h>
/* A time as the player's clock shows it. The 3DS's clock is set to local time and knows no zones, so there gmtime is the local clock. Never localtime there: mGBA brings its
   own localtime_r for machines it doesn't know, one that only returns NULL, and the C library's localtime goes through it. Up to 0.6-alpha SAVE STATES with a used slot,
   and the mission report, read address 0 that way: a crash on a real 3DS. */
static inline struct tm app_when(time_t t) {
#ifdef __3DS__
    return *gmtime(&t);
#else
    return *localtime(&t);
#endif
}
#ifdef __cplusplus
extern "C" {
#endif

#define LINK_W 320
#define LINK_H 240
#ifndef VERSION_3DS                     /* the Makefile passes its VERSION; this is for the desktop test builds (tests/ctr) */
#define VERSION_3DS "0.7-alpha"
#endif

/* ------------------------------------------------------------------ canvas.c */
typedef struct { short w, h; uint16_t *px; uint8_t *a; } Img;   /* a: 0-255 per pixel, or NULL when opaque */
static inline uint16_t rgb565(uint32_t c) { return (uint16_t)(((c >> 8) & 0xF800) | ((c >> 5) & 0x07E0) | ((c >> 3) & 0x001F)); }
void cv_target(uint16_t *buf, int w, int h);
void cv_clip(int x, int y, int w, int h);
void cv_noclip(void);
void rect(int x, int y, int w, int h, uint32_t rgb);
void rectA(int x, int y, int w, int h, uint32_t rgb, int alpha);        /* alpha 0-255 */
void frame(int x, int y, int w, int h, uint32_t rgb);                   /* a 1 px outline */
void blit(const Img *im, int x, int y);
void blitA(const Img *im, int x, int y, int alpha);
void blitSub(const Img *im, int sx, int sy, int sw, int sh, int dx, int dy);
void blitSubFlipV(const Img *im, int sx, int sy, int sw, int sh, int dx, int dy);   /* upside down, as ctx.scale(1, -1) */
void blitZoom(const Img *im, int x, int y, int w, int h);               /* nearest neighbour, alpha kept */
void blitRaw(const uint16_t *src, int stride, int w, int h, int x, int y);
void blitScaled(const uint16_t *src, int sw, int sh, int x, int y, int w, int h);
void blitScaledSub(const uint16_t *src, int sstride, int sw, int sh, int x, int y, int w, int h);
void blitCentre(const uint16_t *src, int sw, int sh, int x, int y, int w, int h);   /* as a canvas's drawImage with smoothing off */
void pattern(const Img *im, int x, int y, int w, int h);                /* ctx.createPattern(im, 'repeat'), anchored at the canvas's corner */
void patternAt(const Img *im, int ox, int oy, int s, int x, int y, int w, int h);   /* anchored at (ox, oy), each of its pixels s x s */
void blitWholeA(const Img *im, int x, int y, int s, int alpha);         /* each pixel s x s, the whole image at alpha 0-255 */
void cv_plot(int x, int y, uint16_t c);
Img *img_new(int w, int h, int alpha);
void img_free(Img *im);

/* ------------------------------------------------------------------ fusgfx.c */
typedef struct { uint32_t white, yellow, gold, red, pink, purple, plum, green, green2, green3, silver, grey, dgrey, navy, teal, cyan, cyan2, cyan3, cyan4, blue, blue2, blue3, pale, pale2, steel, mint, ink; } FgColors;
typedef struct { int tileset, mapX, mapY; } FgRoom;
typedef struct { uint8_t list, ev1, ev2, id; short x, y; } FgBoss;       /* a boss in a room's sprite list, by map cell; list and events: which list the room loads when */
#define FG_LINE 64
extern int fg_ok;
extern FgColors C;
extern uint16_t fg_bgRaw[256];                                          /* the pause screen's BG palette, GBA colours */
extern uint32_t fg_bgRgb[256];
extern const uint8_t *fg_bgGfx, *fg_mapGfx;                             /* 4bpp tiles */
extern Img *fg_status, *fg_outline, *fg_grid;                            /* the status screen and the map screen's frame (240 x 160), the map's grid cell */
int fg_init(const uint8_t *rom, size_t len);
const uint8_t *fg_rom(uint32_t off);                                    /* a file offset into the ROM, or NULL */
uint8_t *fg_lz(uint32_t off, int *len);                                 /* GBA LZ77, malloc'd; NULL if not LZ77 */
static inline uint32_t fg_rgb(unsigned c) { unsigned r = c & 31, g = (c >> 5) & 31, b = (c >> 10) & 31; return (r << 3 | r >> 2) << 16 | (g << 3 | g >> 2) << 8 | (b << 3 | b >> 2); }
static inline int fg_u16(const uint8_t *b, int o) { return b[o] | b[o + 1] << 8; }
static inline uint32_t fg_u32(const uint8_t *b, int o) { return (uint32_t)b[o] | (uint32_t)b[o + 1] << 8 | (uint32_t)b[o + 2] << 16 | (uint32_t)b[o + 3] << 24; }
void fg_tile(Img *im, const uint8_t *gfx, int t, int palOff, int x, int y, int hf, int vf, const uint32_t *pal);   /* clear pixels left alone */
int fg_width(const char *s);
int fg_text(const char *s, int x, int y, uint32_t col, int scale);      /* returns the end */
void fg_textR(const char *s, int rx, int y, uint32_t col, int scale);
void fg_textC(const char *s, int cx, int y, uint32_t col, int scale);
const char *fg_fit(const char *s, int w);                               /* one of a few static buffers */
void fg_textA(const char *s, int x, int y, uint32_t col, int scale, int alpha);     /* alpha 0-255 */
int fg_wrap(const char *s, int w, char out[][FG_LINE], int max);        /* words on lines of width w; returns the lines */
int fg_bosses(int area, const FgBoss **out);
const uint16_t *fg_minimap(int area);                                   /* 32 x 32 cells */
FgRoom fg_room(int area, int n);
void fg_mapCell(Img *im, int e, int x, int y);
#define FG_EVENTS 0x5760BC
#define FG_TANKS 0x5765E4

/* ------------------------------------------------------------------ the settings (main.c keeps the file) */
enum { ACT_UP, ACT_DOWN, ACT_LEFT, ACT_RIGHT, ACT_B, ACT_A, ACT_SELECT, ACT_START, ACT_L, ACT_R, ACT_TURBO_B, ACT_TURBO_A, ACT_MENU, ACT_FAST, ACT_SAVE, ACT_LOAD, ACT_3D, ACT_CAM, ACT_REWIND, ACT_N };
enum { KEY3_UP, KEY3_DOWN, KEY3_LEFT, KEY3_RIGHT, KEY3_A, KEY3_B, KEY3_X, KEY3_Y, KEY3_L, KEY3_R, KEY3_ZL, KEY3_ZR, KEY3_START, KEY3_SELECT, KEY3_N };
enum { CB_SAVE, CB_LOAD, CB_REWIND, CB_FAST, CB_N };                     /* the combos: a key pressed while the COMBO KEY is held (Android's Keymap) */
typedef struct {
    uint8_t scale, unused, stats, audio, overclock, skipLauncher, colorfix, blend, bezels, integer;   /* as Android's DISPLAY: scale 0 3:2, 2 stretch; integer: whole-pixel scale (1:1 here) */
    uint8_t view3d, cam, light3d, depth4, zoom8, frame3d;                /* depth4: depth x 4 (1-10, 4 = 100%); zoom8: zoom x 8 (4-16); frame3d: the 3D view framed at 3:2 */
    uint8_t reveal, guide, mapZoom;                                      /* the Link map's options */
    uint8_t devUnlock, codeHealth;
    int8_t key[KEY3_N];
    /* 0.7: new fields only ever go at the end, one byte each, so an older file still loads (main.c prefsLoad) */
    uint8_t tabSize;                                                     /* the Link screen's TAB SIZE, 0-2 */
    uint8_t toursSeen;                                                   /* bit 0 the Link screen's tour, bit 1 the launcher's */
    uint8_t rewind, menuMusic;
    int8_t comboKey, combo[CB_N];                                        /* KEY3_*, or -1 */
    uint8_t smooth;                                                      /* SMOOTH SCALING: every GBA pixel the same width at 1.5 screen pixels each (top3d.cpp) */
} Prefs;
extern Prefs pf;
void prefs_defaults(void);
extern const char *const KEY3_NAME[KEY3_N];
extern const char *const ACT_NAME[ACT_N];
extern const char *const CB_NAME[CB_N];
/* The 3D cameras the 3DS offers: Tilt and Low (the owner's choice; Android also has Diorama, Far and Hero). pf.cam indexes these; CAM_PRESET is Renderer3D's preset number */
#define N_CAMS 2
extern const char *const CAM_NAME[N_CAMS];
static const int CAM_PRESET[N_CAMS] = { 0, 2 };

/* ------------------------------------------------------------------ what the screens ask of the app */
typedef struct { uint32_t time; const uint16_t *thumb; } AppSlot;      /* thumb: 120x80 RGB565, NULL when empty; time: seconds since 1970, 0 empty */
#define APP_SLOTS 4                                                     /* four everywhere (DUAL PLAYBOOK\12-save-states.md, Nov 30; 0.4-alpha had two) */
#define THUMB_W 120
#define THUMB_H 80
const AppSlot *app_slot(int n);                                         /* 1-4 */
int app_save_slot(int n);
int app_load_slot(int n);
void app_pause(void);
int app_running(void);
int app_have_auto(void);
void app_start(int cont);
void app_resume(void);
void app_reset(void);
void app_quit(void);
void app_exit(void);
void app_settings_changed(void);
void app_prefs_touch(void);                                             /* a setting that only needs keeping (nothing on the top screen changes) */
int app_ff(int v);                                                      /* fast forward: 0 off, 1 on, 2 the other, -1 as it is; returns what it is now */
int app_music_state(void);                                              /* the title theme for the menus: 0 none, 1 being recorded, 2 ready */
const char *app_data_dir(void);
const char *app_dev(const char *what);                                  /* the playtest codes: a short message */
int app_dev_used(void);
const uint8_t *app_kit(void);                                           /* the title screen captured on first start (fuskit layout), or NULL */
int app_kit_state(void);                                                /* 0 none, 1 working, 2 ready */
void app_rebuild_kit(void);
/* the game's memory, in gbacore's */
int gba_peek(uint32_t a);
void gba_read(uint32_t a, uint8_t *out, size_t n);

/* ------------------------------------------------------------------ fuslink.c */
void link_init(void);
void link_tick(void);                                                   /* 15 times a second, as link.js's setInterval(66): reads the game, draws into the buffer */
const uint16_t *link_buffer(void);
int link_touch(int down, int x, int y);                                 /* every frame; 1 when the page should be drawn again */
void link_redraw(void);
void link_touch_cancel(void);
void link_session(void);                                                /* a new game or a loaded state */
void link_opts(void);                                                   /* the menus changed one of its settings (link.js onMenu) */
void link_tour(void);                                                   /* LINK TOUR in the menus */

/* ------------------------------------------------------------------ hall.c */
typedef struct { char date[16], clock[8], time[16]; int percent, dev, et, mt, pt, ab; uint32_t t; } Card;   /* et, mt, pt, ab: -1 in a card from before 0.7 */
int hall_count(void);
const Card *hall_card(int i);                                           /* 0 the oldest */
int hall_add(const Card *c, const uint8_t *sig, int w, int h);
int hall_delete(int i);
const Img *hall_ink(int i);                                             /* the signature, one kept at a time */

/* ------------------------------------------------------------------ sdwrite.c */
void sd_init(void);
void sd_write_later(const char *path, void *buf, size_t n);             /* takes buf (malloc'd) over */
void sd_wait(void);                                                     /* until everything handed over is on the card */
int sd_busy(void);                                                      /* something is still queued or being written */
int sd_failed(void);                                                    /* how many writes failed since the last call */
void sd_recover(const char *path);                                      /* before a first read: a write the power cut short */
void sd_fini(void);
void app_log(const char *m);

/* ------------------------------------------------------------------ fusmenu.c */
void menu_show(int pause);
void menu_draw(uint16_t *fb);
int menu_tick(void);                                                    /* 20 times a second; 1 when it should be drawn */
void menu_pad(int key);                                                 /* MP_* */
void menu_touch(int down, int x, int y);
enum { MP_UP, MP_DOWN, MP_LEFT, MP_RIGHT, MP_OK, MP_BACK };
void menu_toast(const char *msg);
int menu_waiting(void);                                                 /* CONTROLLER BUTTONS waits for a button: the next one pressed goes to menu_key */
void menu_key(int key3);
void kit_title(uint16_t *out, int w, int h);                            /* the captured title screen, scaled to cover w x h (fuskit.js K.backdrop) */
int kit_ok(void);
const Img *kit_img(void);                                               /* the captured title screen, 240 x 160 (fuskit.js K.pic), or NULL */
const Img *kit_logo(void);                                              /* its logo alone, cut to its ink (K.logo), or NULL */

/* ------------------------------------------------------------------ fusscene.c */
void scene_draw(int t, int bx, int by, int bw, int bh);                 /* onto the canvas, LINK_W x LINK_H; t: the menu's tick; the box is where the station goes */
#ifdef __cplusplus
}
#endif
