/* drive.c - desktop test driver (Fusion Dual). Usage: drive rom script
 * script lines:  run N [buttons]   (buttons: U D L R A B T(start) E(select) Q(L) W(R))
 *                tap buttons (6 frames down, 6 up) | shot out.ppm | dump out.bin (see DUMP layout) | save f | load f
 *                poke addr val | peek addr [n] | oc 0/1 | lag (prints lag frames so far) | find hexbytes (searches RAM)
 * REWIND (0.12, rewind.c; tests/rewind/rewind.sh): rw ON MB EVERY | walk N SEED [START] (N frames of a made-up walk, its
 * buttons from SEED and the frame's number, each state's hash kept) | back K (K steps back as the app takes them: a step,
 * then a frame with no buttons; each rebuilt state checked against the hash kept) | step1 (one step back, no frame) |
 * ramhash TAG (a hash of the memory and the picture) | rwinfo */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "gbacore.h"
#include "titlemusic.h"
#include <pthread.h>
#include <unistd.h>
#include "libretro.h"
void gba_log(const char *m) { fputs(m, stderr); }
/* DUMP layout: IWRAM 0x8000 | EWRAM 0x40000 | IO 0x400 | PAL 0x400 | VRAM 0x18000 | OAM 0x400 | (0.26) the RAM the shown sprites came from, 0x1484 */
static const struct { uint32_t a, n; } DUMP[] = { {0x03000000,0x8000},{0x02000000,0x40000},{0x04000000,0x400},
  {0x05000000,0x400},{0x06000000,0x18000},{0x07000000,0x400} };
static unsigned parse(const char *s) {
  unsigned b = 0;
  for (; s && *s; s++) switch (*s) {
    case 'U': b |= 1 << RETRO_DEVICE_ID_JOYPAD_UP; break;   case 'D': b |= 1 << RETRO_DEVICE_ID_JOYPAD_DOWN; break;
    case 'L': b |= 1 << RETRO_DEVICE_ID_JOYPAD_LEFT; break; case 'R': b |= 1 << RETRO_DEVICE_ID_JOYPAD_RIGHT; break;
    case 'A': b |= 1 << RETRO_DEVICE_ID_JOYPAD_A; break;    case 'B': b |= 1 << RETRO_DEVICE_ID_JOYPAD_B; break;
    case 'T': b |= 1 << RETRO_DEVICE_ID_JOYPAD_START; break; case 'E': b |= 1 << RETRO_DEVICE_ID_JOYPAD_SELECT; break;
    case 'Q': b |= 1 << RETRO_DEVICE_ID_JOYPAD_L; break;    case 'W': b |= 1 << RETRO_DEVICE_ID_JOYPAD_R; break; }
  return b;
}
static long frames; static int16_t tmp[16384];
/* trace lo hi max file: log every CPU write in [lo,hi) (frame, addr, size, value, pc, lr). "trace off" stops. */
extern void (*gbx_trace_hook)(uint32_t, uint32_t, int, uint32_t, uint32_t);
static FILE *tf; static uint32_t tlo, thi; static long tmax, tn;
extern void (*gbx_read_hook)(uint32_t, int, uint32_t, uint32_t);
static FILE *rf; static uint32_t rlo, rhi; static long rmax, rn;
static void rhook(uint32_t a, int s, uint32_t pc, uint32_t lr) {
  if (a + s <= rlo || a >= rhi || rn >= rmax) return;
  fprintf(rf, "%ld %08X %d %08X %08X\n", frames, a, s, pc, lr); rn++;
}
static void thook(uint32_t a, uint32_t v, int s, uint32_t pc, uint32_t lr) {
  if (a + s <= tlo || a >= thi || tn >= tmax) return;
  fprintf(tf, "%ld %08X %d %08X %08X %08X\n", frames, a, s, s == 1 ? v & 0xFF : s == 2 ? v & 0xFFFF : v, pc, lr); tn++;
}
static void step(int n) { for (int i = 0; i < n; i++) { gba_run(); gba_audio(tmp, 16384); frames++; } }

/* ---- REWIND checks */
const uint8_t *rw_newest(size_t *n);
static uint64_t fnv(uint64_t h, const uint8_t *p, size_t n) { for (size_t i = 0; i < n; i++) { h ^= p[i]; h *= 1099511628211ULL; } return h; }
static uint64_t raw_hash(void) {
  static uint8_t *b; static size_t bn; size_t n = gba_raw_state_size();
  if (bn < n) { free(b); b = calloc(1, n); bn = n; }
  gba_raw_state_save(b); return fnv(1469598103934665603ULL, b, n);
}
static uint64_t ram_hash(void) {
  uint8_t *buf = malloc(0x40000); uint64_t h = 1469598103934665603ULL;
  for (int k = 0; k < 6; k++) { gba_read(DUMP[k].a, buf, DUMP[k].n); h = fnv(h, buf, DUMP[k].n); }
  int w, hh, f; const uint16_t *p = gba_frame(&w, &hh, &f); h = fnv(h, (const uint8_t *)p, (size_t)w * hh * 2);
  free(buf); return h;
}
static uint64_t hstack[40000]; static int hn;      /* the hash of each state REWIND took, newest last */
static unsigned walk_pad(int seed, int a) {        /* a made-up walk: a move every 12 frames */
  static const char *moves[] = { "R", "R", "RA", "L", "LA", "B", "RB", "D", "U", "", "LB", "RW" };
  unsigned x = (unsigned)seed * 2654435761u ^ (unsigned)(a / 12) * 40503u; x ^= x >> 13; x *= 1274126177u; x ^= x >> 16;
  return parse(moves[x % 12]);
}
static int bad_rebuilt, bad_roundtrip, steps_back, at_oldest, just_stepped;   /* just_stepped: REWIND takes no state after a step */
static void back1(int frame_after) {
  int r = rw_step();
  if (r < 0) { printf("rw_step -1\n"); return; }
  if (r == 1 && hn > 1) hn--;
  if (r == 0) at_oldest++;
  steps_back++;
  size_t n; const uint8_t *cur = rw_newest(&n);
  uint64_t hc = fnv(1469598103934665603ULL, cur, n);
  if (hc != hstack[hn - 1]) bad_rebuilt++;
  if (raw_hash() != hc) bad_roundtrip++;
  if (frame_after) { gba_set_pad(0); step(1); } else just_stepped = 1;
}
static void *music_stopper(void *ms) { usleep(*(int *)ms * 1000); title_music_stop = 1; return 0; }
int main(int argc, char **argv) {
  gba_init(".", argc > 3 ? argv[3] : ".");
  if (gba_load(argv[1])) { fprintf(stderr, "load failed\n"); return 1; }
  gba_set_overclock(1);   /* as the app runs by default; "oc 0" for real speed, "oc 2" forces it on everywhere */
  fprintf(stderr, "fps %.4f rate %.0f state %zu\n", gba_fps(), gba_rate(), gba_state_size());
  FILE *sc = fopen(argv[2], "r"); char line[512];
  while (fgets(line, sizeof line, sc)) {
    char cmd[32] = "", a[400] = "", b[64] = ""; if (sscanf(line, "%31s %399s %63s", cmd, a, b) < 1 || cmd[0] == '#') continue;
    if (!strcmp(cmd, "run")) { gba_set_pad(parse(b)); step(atoi(a)); }
    else if (!strcmp(cmd, "tap")) { gba_set_pad(parse(a)); step(6); gba_set_pad(0); step(6); }
    else if (!strcmp(cmd, "shot")) { int w, h, f; const uint16_t *p = gba_frame(&w, &h, &f); FILE *o = fopen(a, "wb");
      fprintf(o, "P6 %d %d 255\n", w, h);
      for (int i = 0; i < w * h; i++) { uint16_t c = p[i]; fputc((c >> 11) << 3, o); fputc(((c >> 5) & 63) << 2, o); fputc((c & 31) << 3, o); }
      fclose(o); }
    else if (!strcmp(cmd, "dump")) { FILE *o = fopen(a, "wb"); uint8_t *buf = malloc(0x40000);
      for (int k = 0; k < 6; k++) { gba_read(DUMP[k].a, buf, DUMP[k].n); fwrite(buf, 1, DUMP[k].n, o); }
      gba_read_shown(buf, GBA_WAS_LEN); fwrite(buf, 1, GBA_WAS_LEN, o);
      free(buf); fclose(o); }
    else if (!strcmp(cmd, "dump2")) { static uint8_t c[400 * 160]; int w, h, f; const uint16_t *p = gba_frame(&w, &h, &f); int cw = gba_wide_class(c, sizeof c); FILE *o = fopen(a, "wb");   /* the picture, and what its pixels are (wide) */
      fwrite(&w, 4, 1, o); fwrite(&cw, 4, 1, o); fwrite(p, 2, w * h, o); fwrite(c, 1, cw * 160, o); fclose(o); }
    else if (!strcmp(cmd, "save")) { size_t n = gba_state_size(); void *buf = malloc(n); gba_state_save(buf, n); FILE *o = fopen(a, "wb"); fwrite(buf, 1, n, o); fclose(o); free(buf); }
    else if (!strcmp(cmd, "load")) { FILE *i = fopen(a, "rb"); fseek(i, 0, SEEK_END); size_t n = ftell(i); rewind(i); void *buf = malloc(n); fread(buf, 1, n, i); fclose(i); printf("load %d\n", gba_state_load(buf, n)); free(buf); }
    else if (!strcmp(cmd, "poke")) { gba_poke(strtoul(a, 0, 16), strtoul(b, 0, 16)); }
    else if (!strcmp(cmd, "peek")) { uint32_t ad = strtoul(a, 0, 16); int n = b[0] ? atoi(b) : 1; printf("%08X:", ad); for (int i = 0; i < n; i++) printf(" %02X", gba_peek(ad + i)); printf("\n"); }
    else if (!strcmp(cmd, "trace")) {
      if (!strcmp(a, "off")) { gbx_trace_hook = NULL; if (tf) fclose(tf); tf = NULL; }
      else { char c[64], lo[32], hi[32], mx[32], fn[256]; sscanf(line, "%63s %31s %31s %31s %255s", c, lo, hi, mx, fn);
        tlo = strtoul(lo, 0, 16); thi = strtoul(hi, 0, 16); tmax = atol(mx); tn = 0; tf = fopen(fn, "w"); gbx_trace_hook = thook; } }
    else if (!strcmp(cmd, "rec")) {   /* rec N buttons file: run N frames, append IWRAM (32 KB) after each */
      char c[16], n[16], bt[64], fn[256]; sscanf(line, "%15s %15s %63s %255s", c, n, bt, fn);
      FILE *o = fopen(fn, "ab"); uint8_t *buf = malloc(0x8000); gba_set_pad(parse(bt[0] == '-' ? "" : bt));
      for (int i = 0; i < atoi(n); i++) { step(1); gba_read(0x03000000, buf, 0x8000); fwrite(buf, 1, 0x8000, o); }
      free(buf); fclose(o); }
    else if (!strcmp(cmd, "rtrace")) {   /* rtrace lo hi max file: log every CPU read in [lo,hi) */
      if (!strcmp(a, "off")) { gbx_read_hook = NULL; if (rf) fclose(rf); rf = NULL; }
      else { char c[64], lo[32], hi[32], mx[32], fn[256]; sscanf(line, "%63s %31s %31s %31s %255s", c, lo, hi, mx, fn);
        rlo = strtoul(lo, 0, 16); rhi = strtoul(hi, 0, 16); rmax = atol(mx); rn = 0; rf = fopen(fn, "w"); gbx_read_hook = rhook; } }
    else if (!strcmp(cmd, "wide")) gba_set_wide(atoi(a));
    else if (!strcmp(cmd, "wcheck")) {   /* wcheck [tag] : one frame; the middle of WIDE, with only what the GBA draws, against mGBA's own picture */
      extern void wide_debug(int *); int d[8], w, h, f, st, bad = 0, x0 = -1, y0 = -1; gba_wide_check(1); step(1); gba_wide_check(0); wide_debug(d);
      const uint16_t *p = gba_frame(&w, &h, &f), *q = gba_native_frame(&st); int e = (w - 240) / 2;
      if (w > 240) for (int y = 0; y < 160; y++) for (int x = 0; x < 240; x++) if (p[y * w + x + e] != q[y * st + x]) { if (!bad++) { x0 = x; y0 = y; } }
      printf("wcheck %s w %d why %d bad %d at %d,%d blocks %d %d %d sprites %d lost %d far %d\n", a, w, d[0], bad, x0, y0, d[1], d[2], d[3], d[4], d[5], d[6]); }
    else if (!strcmp(cmd, "skip")) gba_skip_picture(atoi(a));
    else if (!strcmp(cmd, "look")) { gba_set_color_correction(atoi(a)); gba_set_frame_blend(atoi(b)); }   /* look CORRECTION BLEND: GBA LCD COLORS and FRAME BLEND */
    else if (!strcmp(cmd, "midhash")) {   /* the picture under the HUD, its middle 240 columns, at any width */
      int w, h, f; const uint16_t *p = gba_frame(&w, &h, &f); uint64_t x = 1469598103934665603ull;
      for (int y = 32; y < h; y++) for (int i = 0; i < 240; i++) x = (x ^ p[y * w + (w - 240) / 2 + i]) * 1099511628211ull; printf("midhash %s %016llx\n", a, (unsigned long long)x); }
    else if (!strcmp(cmd, "nativehash")) {   /* the memory and mGBA's own picture, whatever WIDE does */
      uint8_t *buf = malloc(0x40000); uint64_t hh = 1469598103934665603ULL; int st; const uint16_t *q = gba_native_frame(&st);
      for (int k = 0; k < 6; k++) { gba_read(DUMP[k].a, buf, DUMP[k].n); hh = fnv(hh, buf, DUMP[k].n); }
      for (int y = 0; y < 160; y++) hh = fnv(hh, (const uint8_t *)(q + y * st), 480);
      free(buf); printf("nativehash %s %016llx\n", a, (unsigned long long)hh); }
    else if (!strcmp(cmd, "nshot")) { int st; const uint16_t *p = gba_native_frame(&st); FILE *o = fopen(a, "wb"); fprintf(o, "P6 240 160 255\n");   /* mGBA's own picture */
      for (int y = 0; y < 160; y++) for (int x = 0; x < 240; x++) { uint16_t c = p[y * st + x]; fputc((c >> 11) << 3, o); fputc(((c >> 5) & 63) << 2, o); fputc((c & 31) << 3, o); } fclose(o); }
    else if (!strcmp(cmd, "black")) { int st, n = 0; const uint16_t *p = gba_native_frame(&st); for (int y = 0; y < 160; y++) for (int x = 0; x < 240; x++) n += p[y * st + x] != 0; printf("lit %d\n", n > 0 ? n > 5000 ? 2 : 1 : 0); }
    else if (!strcmp(cmd, "wlist")) { extern int wide_list(int, int *); int o[6]; for (int k = 0; wide_list(k, o); k++) printf("wlist %s %d %d %04X %04X %04X %d\n", a, o[0], o[1], o[2], o[3], o[4], o[5]); }
    else if (!strcmp(cmd, "oc")) gba_set_overclock(atoi(a));
    else if (!strcmp(cmd, "lag")) printf("frame %ld lag %u\n", frames, gba_lag_frames());
    else if (!strcmp(cmd, "flush")) printf("flush %d\n", gba_save_flush());
    else if (!strcmp(cmd, "music")) { gba_set_overclock(0); title_music_stop = 0;                                   /* music out.wav [ms]: from power-on; ms: stopped by another thread after that long, then done afresh with an empty save, as the app does */
      if (atoi(b)) { pthread_t th; int ms = atoi(b); pthread_create(&th, 0, music_stopper, &ms); printf("music stopped %d\n", title_music_record(a)); pthread_join(th, 0); title_music_stop = 0; gba_unload();
        char sv[600]; snprintf(sv, sizeof sv, "%s/game.sav", argc > 3 ? argv[3] : "."); remove(sv); if (gba_load(argv[1])) return 1; }
      printf("music %d\n", title_music_record(a)); }
    else if (!strcmp(cmd, "extract")) { size_t n = fus_extract_size(); uint8_t *buf = malloc(n); int r = fus_extract(buf, n);
      printf("extract %d\n", r); if (r > 0) { FILE *o = fopen(a, "wb"); fwrite(buf, 1, r, o); fclose(o); } free(buf); }
    else if (!strcmp(cmd, "rw")) { rw_set(atoi(a), atoi(b), 1); hn = 0; }
    else if (!strcmp(cmd, "walk")) { char c[16], n[16], sd[16], st[16] = "0"; sscanf(line, "%15s %15s %15s %15s", c, n, sd, st);
      int N = atoi(n), S = atoi(sd), A0 = atoi(st);
      for (int i = 0; i < N; i++) { gba_set_pad(walk_pad(S, A0 + i)); step(1); if (just_stepped) just_stepped = 0; else if (hn < 40000) hstack[hn++] = raw_hash(); } }
    else if (!strcmp(cmd, "back")) { int K = atoi(a); bad_rebuilt = bad_roundtrip = steps_back = at_oldest = 0;
      for (int i = 0; i < K; i++) back1(1);
      printf("back %d: rebuilt wrong %d, load-save differs %d, at oldest %d\n", steps_back, bad_rebuilt, bad_roundtrip, at_oldest); }
    else if (!strcmp(cmd, "load1")) { rw_step(); just_stepped = 1; }   /* a step, nothing checked (rwdiff after it) */
    else if (!strcmp(cmd, "step1")) { bad_rebuilt = bad_roundtrip = steps_back = at_oldest = 0; back1(0);
      printf("step1: rebuilt wrong %d, load-save differs %d\n", bad_rebuilt, bad_roundtrip); }
    else if (!strcmp(cmd, "ramhash")) printf("ramhash %s %016llx\n", a, (unsigned long long)ram_hash());
    else if (!strcmp(cmd, "rwdiff")) {   /* where the newest state REWIND kept and a fresh one differ */
      size_t n; const uint8_t *cur = rw_newest(&n); uint8_t *b2 = calloc(1, n); gba_raw_state_save(b2); int k = 0;
      printf("rwdiff:"); for (size_t i = 0; i < n; i++) if (cur[i] != b2[i]) { if (k++ < 24) printf(" %zx:%02x/%02x", i, cur[i], b2[i]); }
      printf(" (%d bytes)\n", k); free(b2); }
    else if (!strcmp(cmd, "rwinfo")) { int o[10]; rw_info(o);
      printf("rwinfo states %d history %d KB state %d B take %d us mean %d us step %d B budget %d MB on %d\n", o[0], o[1], o[2], o[3], o[4], o[5], o[6], o[7]); }
    else if (!strcmp(cmd, "echo")) printf("%s", line + 5);
  }
  gba_save_flush();
  fprintf(stderr, "frames %ld lag %u\n", frames, gba_lag_frames());
  return 0;
}
