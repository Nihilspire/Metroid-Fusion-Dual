/* top3d.h - the top screen on the GPU: the flat picture as one quad (tg_*), or the live 3D room (t3_*). */
#pragma once
#include <stdint.h>
#include <stddef.h>
#ifdef __cplusplus
extern "C" {
#endif
#define TG_TEXT_H 16
typedef struct { int game, x, y, w, h, smooth /* SMOOTH SCALING */, frame3d; int textX[2], textY[2], textW[2]; } TgFrame;   /* frame3d: the border's sides over the 3D view */
int tg_init(void);
void tg_fini(void);
void tg_border(const uint16_t *b400);                 /* 400x240 RGB565: what's beside the flat picture */
void tg_game(void *lin256);                           /* linear, 256 stride x 160 */
void tg_text(int row, const uint16_t *pixels, int w);
int tg_present(const TgFrame *f);                     /* 0 when the GPU is still busy with the last frame */
int tg_frames(void);                                  /* frames the GPU has started, for freeing what it may still read */

int t3_init(const uint8_t *rom, size_t n);
int t3_start(int preferCore2);                        /* after the core's drawing thread has started; returns the core it got */
void t3_fini(void);
void t3_reset(void);                                  /* a new game or a state loaded */
/* every frame: 1 when the 3D view is what's showing. cam 0-4 (Tilt Diorama Low Far Hero), zoom and depth as the 3D options, light: LIGHT ON SAMUS */
int t3_step(int on, int cam, float zoom, float depth, int light, float dt);
int t3_draw(const TgFrame *over);
int t3_fps(void);
void t3_test_dump(const uint8_t *dump);                /* test builds: draw this driver dump instead of the running game (NULL: the game again) */
const char *t3_status(void);
void app_log(const char *m);
#ifdef __cplusplus
}
#endif
