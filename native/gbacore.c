/* gbacore.c - minimal libretro frontend around the statically linked mGBA core.
 * mGBA's libretro.c is compiled into this file (its `core` object is static), so we can read the GBA's memory
 * directly. */
#include "libretro.c"
#include "savefile.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>
#include <sys/stat.h>
#include "gbacore.h"
#include "fusionwide.h"

/* from mgba-dual.patch */
extern int gbx_overclock;
extern unsigned gbx_vblank_waits;
extern void (*gbx_line_hook)(int y);

static char fus_sysdir[512] = ".", fus_savedir[512] = ".", fus_savepath[600];
static uint16_t fb[WIDE_MAX * 160];
static int fb_w = 240, fb_h = 160, fb_new;
static int16_t abuf[16384 * 2];
static volatile int alen;
static uint16_t pad;
static int loaded;
static int fus_var_update, fus_cc, fus_blend;
static unsigned lag_frames;
static uint8_t *last_save; static size_t last_save_n;
/* RETRO_MEMORY_SAVE_RAM's size at the first frame after a load: what libretro.c's _setupMaps, run inside that first
 * retro_run, maps for RetroArch, and so what RetroAchievements reads there (gba_save_ram, ra.c; 0.12) */
static size_t save_mapped; static int save_mapped_set;

static void fus_log(enum retro_log_level l, const char *fmt, ...) {
  char b[512]; va_list ap; va_start(ap, fmt); vsnprintf(b, sizeof b, fmt, ap); va_end(ap);
  if (l >= RETRO_LOG_WARN) gba_log(b);
}
static bool fus_env(unsigned cmd, void *d) {
  switch (cmd) {
  case RETRO_ENVIRONMENT_GET_LOG_INTERFACE: ((struct retro_log_callback *)d)->log = fus_log; return true;
  case RETRO_ENVIRONMENT_GET_SYSTEM_DIRECTORY: *(const char **)d = fus_sysdir; return true;
  case RETRO_ENVIRONMENT_GET_SAVE_DIRECTORY: *(const char **)d = fus_savedir; return true;
  case RETRO_ENVIRONMENT_SET_PIXEL_FORMAT: return *(enum retro_pixel_format *)d == RETRO_PIXEL_FORMAT_RGB565;
  case RETRO_ENVIRONMENT_GET_INPUT_BITMASKS: return true;
  case RETRO_ENVIRONMENT_GET_VARIABLE: {
    struct retro_variable *v = d; v->value = NULL;
    if (!strcmp(v->key, "mgba_use_bios")) v->value = "OFF";             /* built-in HLE BIOS, no file needed */
    else if (!strcmp(v->key, "mgba_skip_bios")) v->value = "ON";
    else if (!strcmp(v->key, "mgba_idle_optimization")) v->value = "Remove Known";
    else if (!strcmp(v->key, "mgba_frameskip")) v->value = "disabled";
    else if (!strcmp(v->key, "mgba_color_correction")) v->value = fus_cc ? "GBA" : "OFF";
    else if (!strcmp(v->key, "mgba_interframe_blending")) v->value = fus_blend ? "mix_smart" : "OFF";
    else if (!strcmp(v->key, "mgba_audio_low_pass_filter")) v->value = "disabled";
    else if (!strcmp(v->key, "mgba_allow_opposing_directions")) v->value = "no";
    else if (!strcmp(v->key, "mgba_force_gbp")) v->value = "OFF";
    return v->value != NULL;
  }
  case RETRO_ENVIRONMENT_GET_VARIABLE_UPDATE: *(bool *)d = fus_var_update; fus_var_update = 0; return true;
  case RETRO_ENVIRONMENT_GET_CAN_DUPE: *(bool *)d = true; return true;
  case RETRO_ENVIRONMENT_GET_CORE_OPTIONS_VERSION: *(unsigned *)d = 0; return true;
  case RETRO_ENVIRONMENT_SET_SYSTEM_AV_INFO: return true;
  default: return false;
  }
}
/* WIDE's picture as libretro.c would hand over the GBA's: its colour correction and its "mix_smart" frame blending (0.26) */
static uint16_t wide_prev[3][WIDE_MAX * 160]; static int wide_prev_w;
static void wide_post(uint16_t *o, const uint16_t *s, int w) {
  int n = w * 160, blend = frameBlendEnabled, fresh = wide_prev_w != w; const uint16_t *lut = colorCorrectionEnabled ? ccLUT : NULL; wide_prev_w = blend ? w : 0;
  if (blend && fresh) for (int i = 0; i < 3; i++) memcpy(wide_prev[i], s, n * 2);
  if (!blend) { if (lut) for (int i = 0; i < n; i++) o[i] = lut[s[i]]; else memcpy(o, s, n * 2); return; }
  for (int i = 0; i < n; i++) {
    unsigned c = s[i], p1 = wide_prev[0][i], p2 = wide_prev[1][i], p3 = wide_prev[2][i];
    wide_prev[0][i] = c; wide_prev[1][i] = p1; wide_prev[2][i] = p2;
    if ((c == p2 || p1 == p3) && c != p1 && c != p3 && p1 != p2) c = (c + p1 + ((c ^ p1) & 0x821)) >> 1;
    o[i] = lut ? lut[c] : c;
  }
}
static int wide_skipping;
static void fus_video(const void *d, unsigned w, unsigned h, size_t pitch) {
  if (!d || wide_skipping) return;
  if (w > 240) w = 240; if (h > 160) h = 160;
  int ww; const uint16_t *wf = wide_frame(&ww);
  if (wf && h == 160) { wide_post(fb, wf, ww); fb_w = ww; fb_h = 160; fb_new = 1; return; }
  wide_prev_w = 0;
  fb_w = w; fb_h = h;
  for (unsigned y = 0; y < h; y++) memcpy(fb + y * w, (const uint8_t *)d + y * pitch, w * 2);
  fb_new = 1;
}
static size_t fus_audio_batch(const int16_t *d, size_t frames) {
  int n = (int)frames * 2;
  if (alen + n > (int)(sizeof abuf / 2)) n = (int)(sizeof abuf / 2) - alen;
  if (n > 0) { memcpy(abuf + alen, d, n * 2); alen += n; }
  return frames;
}
static void fus_audio(int16_t l, int16_t r) { int16_t s[2] = {l, r}; fus_audio_batch(s, 1); }
static void fus_poll(void) {}
static int16_t fus_input(unsigned port, unsigned dev, unsigned idx, unsigned id) {
  if (port || dev != RETRO_DEVICE_JOYPAD) return 0;
  if (id == RETRO_DEVICE_ID_JOYPAD_MASK) return pad;
  return (pad >> id) & 1;
}

/* NO SLOWDOWN: 1 = while Samus is in a room, the only place the game can lag; cutscenes and menus keep the real clock. 2 = always (tests). */
static int fus_oc;
void gba_set_overclock(int on) { fus_oc = on; gbx_overclock = on == 2; }
void gba_set_color_correction(int on) { fus_cc = on; fus_var_update = 1; }
void gba_set_frame_blend(int on) { fus_blend = on; fus_var_update = 1; }
unsigned gba_lag_frames(void) { return lag_frames; }

void gba_set_savedir(const char *save) {
  snprintf(fus_savedir, sizeof fus_savedir, "%s", save);
  snprintf(fus_savepath, sizeof fus_savepath, "%s/game.sav", fus_savedir);
}
int gba_init(const char *sys, const char *save) {
  snprintf(fus_sysdir, sizeof fus_sysdir, "%s", sys); snprintf(fus_savedir, sizeof fus_savedir, "%s", save);
  snprintf(fus_savepath, sizeof fus_savepath, "%s/game.sav", fus_savedir);
  retro_set_environment(fus_env);
  retro_set_video_refresh(fus_video);
  retro_set_audio_sample(fus_audio);
  retro_set_audio_sample_batch(fus_audio_batch);
  retro_set_input_poll(fus_poll);
  retro_set_input_state(fus_input);
  retro_init();
  return 0;
}
static void remember_save(const uint8_t *s, size_t n) {
  free(last_save);
  last_save = malloc(n);
  last_save_n = last_save ? n : 0;
  if (last_save) memcpy(last_save, s, n);
}
static void save_load(void) {
  free(last_save); last_save = NULL; last_save_n = 0;
  uint8_t *s = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM); size_t n = retro_get_memory_size(RETRO_MEMORY_SAVE_RAM);
  if (!s || !n) return;
  FILE *f = fopen(fus_savepath, "rb");
  if (f) { fread(s, 1, n, f); fclose(f); }
  remember_save(s, n);
}
int gba_save_flush(void) {
  if (!loaded) return 0;
  uint8_t *s = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM); size_t n = retro_get_memory_size(RETRO_MEMORY_SAVE_RAM);
  if (!s || !n) return 0;
  if (last_save && last_save_n == n && !memcmp(last_save, s, n)) return 0;
  if (!save_replace(fus_savepath, s, n)) return -1;
  remember_save(s, n);
  return 1;
}
int gba_load(const char *path) {
  FILE *f = fopen(path, "rb"); if (!f) return -1;
  fseek(f, 0, SEEK_END); long n = ftell(f); fseek(f, 0, SEEK_SET);
  if (n <= 0 || n > 0x2000000) { fclose(f); return -2; }
  void *buf = malloc(n);
  if (!buf || fread(buf, 1, n, f) != (size_t)n) { fclose(f); free(buf); return -2; }
  fclose(f);
  struct retro_game_info gi = { path, buf, (size_t)n, NULL };
  if (loaded) { gba_save_flush(); retro_unload_game(); }
  loaded = retro_load_game(&gi);     /* mGBA copies the ROM */
  free(buf);
  if (loaded) { retro_set_controller_port_device(0, RETRO_DEVICE_JOYPAD); save_load(); }
  lag_frames = 0;
  save_mapped = 0; save_mapped_set = 0;
  rw_clear();
  return loaded ? 0 : -3;
}
void gba_unload(void) { if (loaded) { gba_save_flush(); retro_unload_game(); } loaded = 0; rw_clear(); }
void gba_reset(void) { if (loaded) retro_reset(); rw_clear(); }
void gba_set_pad(unsigned bits) { pad = bits; }
/* The RAM the sprites on the screen were made from (0.26: Scene3D and fusionwide.c draw the ones the game leaves out of OAM).
 * The game fills its OAM buffer (gOamData) in one frame and copies it to OAM at the next vblank, so by the time a picture is done
 * RAM is a frame ahead of it. was_pre is RAM as the frame began; if that buffer isn't what OAM holds, the game lagged and the
 * last one still stands. */
#define WAS_OAM 0xDE8
static uint8_t was_pre[GBA_WAS_LEN], was_shown[GBA_WAS_LEN];
static void was_settle(void) {
  const uint8_t *oam = (const uint8_t *)((struct GBA *)core->board)->video.oam.raw;
  if (!memcmp(was_pre + WAS_OAM, oam, 0x400) || memcmp(was_shown + WAS_OAM, oam, 0x400)) memcpy(was_shown, was_pre, GBA_WAS_LEN);
}
void gba_read_shown(uint8_t *out, size_t n) {
  if (n > GBA_WAS_LEN) { memset(out + GBA_WAS_LEN, 0, n - GBA_WAS_LEN); n = GBA_WAS_LEN; }
  memcpy(out, was_shown, n);
}
/* WIDE (fusionwide.c): every line drawn a second time, wider, just before mGBA draws its own. */
static int wide_checking;
static void fus_line(int y) {
  struct GBA *g = core->board; if (y == 0) was_settle();
  WideSrc s = { (const uint8_t *)g->memory.io, (const uint8_t *)g->video.vram, (const uint8_t *)g->video.oam.raw, (const uint8_t *)g->memory.wram,
    (const uint8_t *)g->memory.iwram, (const uint8_t *)g->memory.rom, g->memory.romSize, g->video.palette, was_shown, wide_checking };
  wide_line(&s, y);
}
static int wide_on;
void gba_set_wide(int w) { wide_set(w); wide_on = w; if (!w) wide_skipping = 0; gbx_line_hook = w && !wide_skipping ? fus_line : NULL; }
/* The frames until this is off again are never shown (fast forward's first two of three): WIDE isn't drawn and gba_frame gets no new picture. */
void gba_skip_picture(int on) { wide_skipping = on && wide_on; gbx_line_hook = wide_on && !wide_skipping ? fus_line : NULL; }
int gba_wide_class(uint8_t *out, size_t cap) {
  int w; if (!wide_frame(&w) || cap < (size_t)w * 160) return 0;
  memcpy(out, wide_class(), (size_t)w * 160); return w;
}
void gba_wide_check(int on) { wide_checking = on; }
const uint16_t *gba_native_frame(int *stride) { *stride = VIDEO_WIDTH_MAX; return outputBuffer; }
void gba_run(void) {
  if (!loaded) return;
  unsigned w0 = gbx_vblank_waits;
  memcpy(was_pre, ((struct GBA *)core->board)->memory.iwram, GBA_WAS_LEN);
  if (fus_oc == 1) gbx_overclock = gba_peek(0x03000BDE) == 1 && gba_peek(0x03000BDF) == 0;   /* gMainGameMode */
  retro_run();
  if (gbx_vblank_waits == w0) lag_frames++;
  was_settle();
  if (!save_mapped_set) { save_mapped = retro_get_memory_size(RETRO_MEMORY_SAVE_RAM); save_mapped_set = 1; }
  rw_take();                          /* REWIND (rewind.c): a state into the history, unless this frame drew a step back */
}
/* The battery save's buffer (libretro.c's, GBA_SIZE_FLASH1M long) and *n the part RetroArch is given as save RAM
 * (above); NULL before a game's first frame. */
const uint8_t *gba_save_ram(size_t *n) {
  *n = loaded && save_mapped_set && savedata ? (save_mapped < GBA_SIZE_FLASH1M ? save_mapped : GBA_SIZE_FLASH1M) : 0;
  return *n ? (const uint8_t *)savedata : NULL;
}
const uint16_t *gba_frame(int *w, int *h, int *fresh) { *w = fb_w; *h = fb_h; *fresh = fb_new; fb_new = 0; return fb; }
int gba_audio(int16_t *out, int max) { int n = alen < max ? alen : max; memcpy(out, abuf, n * 2);
  memmove(abuf, abuf + n, (alen - n) * 2); alen -= n; return n; }
double gba_fps(void) { struct retro_system_av_info av; retro_get_system_av_info(&av); return av.timing.fps; }
double gba_rate(void) { struct retro_system_av_info av; retro_get_system_av_info(&av); return av.timing.sample_rate; }

static uint8_t *region(uint32_t a, uint32_t *mask) {
  if (!loaded) return NULL;
  struct GBA *g = core->board;
  switch (a >> 24) {
  case 0x02: *mask = 0x3FFFF; return (uint8_t *)g->memory.wram;
  case 0x03: *mask = 0x7FFF;  return (uint8_t *)g->memory.iwram;
  case 0x04: if ((a & 0xFFFFFF) >= 0x400) return NULL; *mask = 0x3FF; return (uint8_t *)g->memory.io;
  case 0x05: *mask = 0x3FF;   return (uint8_t *)g->video.palette;
  case 0x06: { uint32_t o = a & 0x1FFFF; if (o >= 0x18000) return NULL; *mask = 0x1FFFF; return (uint8_t *)g->video.vram; }
  case 0x07: *mask = 0x3FF;   return (uint8_t *)g->video.oam.raw;
  case 0x08: case 0x09: { uint32_t o = a & 0x1FFFFFF; if (o >= g->memory.romSize) return NULL; *mask = 0x1FFFFFF; return (uint8_t *)g->memory.rom; }
  default: return NULL;
  }
}
int gba_peek(uint32_t a) { uint32_t m; uint8_t *p = region(a, &m); return p ? p[a & m] : 0; }
void gba_read(uint32_t a, uint8_t *out, size_t n) {
  uint32_t m; uint8_t *p = region(a, &m);
  if (!p) { memset(out, 0, n); return; }
  uint32_t o = a & m;
  if (o + n <= m + 1) { memcpy(out, p + o, n); return; }
  for (size_t i = 0; i < n; i++) out[i] = gba_peek(a + i);
}
void gba_poke(uint32_t a, unsigned v) {
  uint32_t m; uint8_t *p = region(a, &m);
  if (p && (a >> 24) >= 2 && (a >> 24) <= 3) p[a & m] = v;
}
size_t gba_state_size(void) { return loaded ? retro_serialize_size() : 0; }
int gba_state_save(void *buf, size_t n) { return loaded && retro_serialize(buf, n); }
int gba_state_load(const void *buf, size_t n) { rw_clear(); return loaded && retro_unserialize(buf, n); }
/* REWIND's states: mGBA's own, raw (no screenshot, no battery save, no extra data). */
size_t gba_raw_state_size(void) { return loaded ? core->stateSize(core) : 0; }
int gba_raw_state_save(void *buf) { return loaded && core->saveState(core, buf); }
int gba_raw_state_load(const void *buf) { return loaded && core->loadState(core, buf); }
