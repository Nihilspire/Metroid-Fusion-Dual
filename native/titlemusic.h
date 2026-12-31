/* titlemusic.h - the launcher's menu music (Dual Playbook 05 "Launcher: menu music"): the game's own title theme, recorded from the player's ROM.
 * titlemusic.c is the same file in all seven GBA Duals; what differs is title_music, in each game's extract.c. */
#pragma once
#include <stdint.h>
typedef struct {
  int (*on_title)(void);        /* the game's own state says the title is up */
  unsigned (*route)(int f);     /* what to press on frame f on the way there, until the title has been seen once; NULL: nothing */
  uint32_t idle;                /* the title's frame counter (u16), kept from running out so the demo never starts; 0: the theme ends by itself first */
  double secs, fade;            /* a theme that loops: how much to keep, its fade included. secs 0: it plays once, and stops at its own end */
} TitleMusic;
extern const TitleMusic title_music;
extern volatile int title_music_stop;        /* 1: give up at the next frame (another thread sets it) */
/* The ROM loaded with an empty save, just powered on: writes a WAV (mono, 22050 Hz, 16-bit) to out. Returns its length in ms, or
 * -2 the title never came, -3 stopped, -4 too short to be a theme, -5 out of memory, -11 not written. */
int title_music_record(const char *out);
