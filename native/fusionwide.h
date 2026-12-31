#pragma once
#include <stdint.h>
/* fusionwide.c (0.26): the 2D picture wider than the GBA's 240, a line at a time from what the core has as it draws that line. */
#define WIDE_MAX 400                          /* 160 x 2.5: wider than any phone */
typedef struct { const uint8_t *io, *vram, *oam, *ewram, *iwram, *rom; uint32_t rom_n; const uint16_t *pal;
  const uint8_t *was;                         /* the RAM the shown sprites came from (gbacore.c, was_shown) */
  int check; } WideSrc;                       /* check: nothing drawn that the GBA wouldn't, so the middle can be compared with its picture */
void wide_set(int w);                         /* 0 off, else the picture's width, 240 to WIDE_MAX */
void wide_line(const WideSrc *g, int y);      /* gbx_line_hook, before mGBA draws the same line */
const uint16_t *wide_frame(int *w);           /* RGB565 of a room's whole frame, or NULL: not a room, show the GBA's picture */
/* What each pixel of it is (2D's effects): bits 0-2 what's on top (0-3 BG0-BG3, 4 a sprite, 5 the backdrop), 3-5 the same for what it is blended
 * with (7: nothing), 6-7 the sprite's priority; or WIDE_FLAT for the HUD and messages, which nothing may change. */
#define WIDE_FLAT 0xFF
const uint8_t *wide_class(void);
void wide_debug(int *o8);
int wide_list(int k, int *o6);                /* tests: sprite k of the frame's list: x, y, a0, a1, a2, 1 if the game left it out */
