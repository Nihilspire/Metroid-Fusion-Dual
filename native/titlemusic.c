/* titlemusic.c - records the game's title theme for the launcher (titlemusic.h). Goes by the game's own state: it walks to the title as the picture's
 * capture does, starts at the first sound after the last silence before the title (a theme can start a few frames before the title's state is set),
 * and stops at the theme's own end, or after one time through and a fade. The WAV writer is Shantae Dual's emitMusic. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "gbacore.h"
#include "titlemusic.h"

#define OUT_RATE 22050
#define FIRST 3600              /* the title comes within a minute, or never */
#define LONGEST 120             /* seconds */
#define QUIET 100               /* a frame whose samples all stay under this is silent */

volatile int title_music_stop;

/* Low-pass, 22,050 Hz, 0.1 s in and `fade` s out. */
static int put_wav(const char *out, const int16_t *rec, size_t z, double rate, double fade) {
  double ratio = rate / OUT_RATE;
  size_t n = (size_t)(z / ratio), fo = (size_t)(fade * OUT_RATE);
  uint8_t *w = malloc(44 + n * 2); if (!w) return -5;
  int16_t *o = (int16_t *)(w + 44);
  for (size_t i = 0; i < n; i++) {
    double p = i * ratio, acc = 0, sum = 0; size_t k = (size_t)p; double f = p - k;
    for (int t = -2; t <= 2; t++) {
      long q = (long)k + t; if (q < 0 || q + 1 >= (long)z) continue;
      double wt = 3 - abs(t); acc += (rec[q] * (1 - f) + rec[q + 1] * f) * wt; sum += wt;
    }
    double v = sum ? acc / sum : 0;
    if (i < OUT_RATE / 10) v *= i / (OUT_RATE / 10.0);
    if (n - i < fo) v *= (double)(n - i) / fo;
    o[i] = (int16_t)(v > 32767 ? 32767 : v < -32768 ? -32768 : v);
  }
  uint32_t bytes = (uint32_t)(n * 2), h[11] = { 0x46464952, 36 + bytes, 0x45564157, 0x20746d66, 16, 0x00010001, OUT_RATE, OUT_RATE * 2, 0x00100002, 0x61746164, bytes };
  memcpy(w, h, 44);
  char tmp[600]; snprintf(tmp, sizeof tmp, "%s.tmp", out);
  FILE *f = fopen(tmp, "wb"); int ok = f && fwrite(w, 1, 44 + bytes, f) == 44 + bytes;
  if (f && fclose(f)) ok = 0;
  free(w);
  if (!ok || rename(tmp, out)) { remove(tmp); return -11; }
  return (int)(n * 1000.0 / OUT_RATE);
}

int title_music_record(const char *out) {
  static int16_t snd[16384];
  const TitleMusic *g = &title_music;
  double rate = gba_rate(), fps = gba_fps();
  size_t cap = (size_t)(rate * LONGEST), want = (size_t)(g->secs * rate), n = 0, end = 0;   /* end: after the last frame with a sound */
  int16_t *rec = malloc(cap * 2); if (!rec) return -5;
  int seen = 0, quiet = 0, r = -2, second = (int)(fps + .5);
  for (int f = 0; f < FIRST + (int)(LONGEST * fps); f++) {
    if (title_music_stop) { r = -3; break; }
    int on = g->on_title();
    if (on) {
      seen = 1;
      int t = g->idle ? gba_peek(g->idle) | gba_peek(g->idle + 1) << 8 : 0;
      if (t == 161) gba_poke(g->idle, 160);
    } else if (!seen && f >= FIRST) break;
    else if (seen) { r = 0; break; }                       /* the title is over: what comes next isn't its theme */
    gba_set_pad(!seen && g->route ? g->route(f) : 0);
    gba_run();
    int k, peak = 0;
    while ((k = gba_audio(snd, 16384)) > 0)
      for (int i = 0; i + 1 < k; i += 2) {
        int m = (snd[i] + snd[i + 1]) / 2, a = abs(m); if (a > peak) peak = a;
        if (n < cap) rec[n++] = (int16_t)m;
      }
    if (peak >= QUIET) { quiet = 0; end = n; }
    else if (++quiet >= 8 && !seen) n = end = 0;           /* a silence before the title: the theme is still to come */
    if (!end) n = 0;                                       /* nothing heard yet */
    if (want ? n >= want : seen && end && quiet >= second / 2) { r = 0; break; }
    if (n >= cap) { r = 0; break; }
  }
  gba_set_pad(0);
  if (!r) {
    size_t tail = end + (size_t)(rate * .25);              /* its last note rings out */
    if (want) { if (n > want) n = want; } else if (n > tail) n = tail;
    r = n < rate * 8 ? -4 : put_wav(out, rec, n, rate, g->fade);
  }
  free(rec);
  return r;
}
