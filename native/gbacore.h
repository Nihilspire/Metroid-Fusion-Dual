#pragma once
#include <stdint.h>
#include <stddef.h>
/* gbacore.c - minimal libretro frontend around the statically linked mGBA core (GBA only).
 * Shared by the Android JNI layer (gbajni.c) and the desktop test driver (drive.c). */
void gba_log(const char *msg);                 /* provided by the frontend */
int gba_init(const char *sysdir, const char *savedir);
int gba_load(const char *path);
void gba_set_savedir(const char *savedir);    /* where game.sav lives; takes effect at the next gba_load */
/* extract.c: first-start capture of the title screen's video memory (see that file) */
size_t fus_extract_size(void);
int fus_extract(uint8_t *out, size_t cap);
void gba_unload(void);
void gba_reset(void);
void gba_set_pad(unsigned bits);               /* RETRO_DEVICE_ID_JOYPAD_* bits (B Y SELECT START U D L R A X L R ...) */
void gba_run(void);
const uint16_t *gba_frame(int *w, int *h, int *fresh);   /* RGB565, 240x160; with WIDE on, a room is wider */
int gba_audio(int16_t *out, int max);          /* interleaved stereo samples */
double gba_fps(void);
double gba_rate(void);
/* Side-effect-free reads of the GBA address space: 02xxxxxx EWRAM, 03xxxxxx IWRAM, 04xxxxxx IO,
 * 05xxxxxx palette, 06xxxxxx VRAM, 07xxxxxx OAM, 08xxxxxx ROM. */
int gba_peek(uint32_t a);
void gba_read(uint32_t a, uint8_t *out, size_t n);
void gba_poke(uint32_t a, unsigned v);
/* The first GBA_WAS_LEN bytes of IWRAM as they were when the game made the sprites now on the screen (0.26). */
#define GBA_WAS_LEN 0x1484
void gba_read_shown(uint8_t *out, size_t n);
/* WIDE (fusionwide.c, 0.26): 0 off, else how wide a room is drawn (240 to 400). gba_wide_class: what each pixel of the last frame is
 * (fusionwide.h), one byte each; returns the width, 0 if that frame isn't a room. Tests: gba_wide_check, gba_native_frame (mGBA's own picture). */
void gba_set_wide(int w);
void gba_skip_picture(int on);
int gba_wide_class(uint8_t *out, size_t cap);
void gba_wide_check(int on);
const uint16_t *gba_native_frame(int *stride);
/* RetroAchievements (ra.c, 0.12): the battery save's buffer and *n, its size as mGBA's libretro core maps it for
 * RetroArch (RETRO_MEMORY_SAVE_RAM's size at the game's first frame); NULL before that frame. */
const uint8_t *gba_save_ram(size_t *n);
size_t gba_state_size(void);
int gba_state_save(void *buf, size_t n);
int gba_state_load(const void *buf, size_t n);  /* clears REWIND's history */
size_t gba_raw_state_size(void);               /* REWIND's raw states (mGBA's GBASerializedState) */
int gba_raw_state_save(void *buf);
int gba_raw_state_load(const void *buf);
/* rewind.c: REWIND. rw_take after each frame (gba_run), rw_clear on a load, reset or new game. */
void rw_take(void);
void rw_clear(void);
void rw_set(int on, int mb, int every);
void rw_every(int every);
int rw_step(void);                             /* 1 stepped back, 0 at the oldest, -1 nothing kept */
void rw_info(int *o10);
/* battery save (EEPROM / flash / SRAM): kept in <savedir>/game.sav, flushed by gba_save_flush */
int gba_save_flush(void);
void gba_set_overclock(int on);                /* NO SLOWDOWN: CPU runs 2x relative to video/sound/timers */
void gba_set_color_correction(int on);
void gba_set_frame_blend(int on);
unsigned gba_lag_frames(void);                 /* frames since load in which the game never waited for vblank */
