/* gbajni.c - JNI bridge for Fusion Dual (com.jack.fusiondual.Native). */
#include <jni.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <signal.h>
#include <fcntl.h>
#include <unistd.h>
#include <dlfcn.h>
#include <sys/ucontext.h>
#include <android/log.h>
#include "gbacore.h"
#include "titlemusic.h"
#include "savefile.h"
#include "ra.h"

#define J(name) Java_com_jack_fusiondual_Native_##name
#define EXPORT __attribute__((visibility("default")))

void gba_log(const char *m) { __android_log_write(ANDROID_LOG_INFO, "FusionDual", m); }

static int16_t abuf[16384];

/* ---- crash report (0.12, Secret of Mana Dual's, after River King Dual 0.6). A crash in this library writes what it was doing and
 * where, as offsets into this .so, and Java (Crash.java) shows it on the next start. Then Android's own handler runs as before, so
 * the system's tombstone is still written. Only async-signal-safe calls in the handler. */
static char crashPath[512], stageText[96] = "start";
static struct sigaction oldAct[NSIG];
static uintptr_t libBase;
static char *put(char *p, char *end, const char *s) { while (*s && p < end) *p++ = *s++; return p; }
static char *hex(char *p, char *end, uintptr_t v) {
  char t[16]; int n = 0;
  do { t[n++] = "0123456789abcdef"[v & 15]; v >>= 4; } while (v && n < 16);
  p = put(p, end, "0x");
  while (n && p < end) *p++ = t[--n];
  return p;
}
static char *dec(char *p, char *end, long v) {
  char t[24]; int n = 0; if (v < 0) { p = put(p, end, "-"); v = -v; }
  do { t[n++] = (char)('0' + v % 10); v /= 10; } while (v && n < 24);
  while (n && p < end) *p++ = t[--n];
  return p;
}
static char *where(char *p, char *end, uintptr_t a) {
  a &= 0x0000FFFFFFFFFFFFull;
  if (libBase && a >= libBase && a - libBase < 0x4000000) { p = put(p, end, "lib+"); return hex(p, end, a - libBase); }
  return hex(p, end, a);
}
static void onCrash(int sig, siginfo_t *si, void *ucv) {
  char b[1536], *p = b, *end = b + sizeof b - 2;
  p = put(p, end, "signal "); p = dec(p, end, sig); p = put(p, end, " code "); p = dec(p, end, si->si_code);
  p = put(p, end, " addr "); p = hex(p, end, (uintptr_t)si->si_addr); p = put(p, end, "\nwhile ");
  p = put(p, end, stageText); p = put(p, end, "\n");
#if defined(__aarch64__)
  ucontext_t *uc = (ucontext_t *)ucv;
  uintptr_t fp = (uintptr_t)uc->uc_mcontext.regs[29], sp = (uintptr_t)uc->uc_mcontext.sp;
  p = put(p, end, "pc "); p = where(p, end, (uintptr_t)uc->uc_mcontext.pc);
  p = put(p, end, "\nlr "); p = where(p, end, (uintptr_t)uc->uc_mcontext.regs[30]); p = put(p, end, "\n");
  for (int i = 0; i < 16; i++) {
    if (!fp || (fp & 15) || fp < sp || fp > sp + 0x100000) break;
    const uintptr_t *f = (const uintptr_t *)fp;
    if (!f[1]) break;
    p = put(p, end, "at "); p = where(p, end, f[1]); p = put(p, end, "\n");
    if (f[0] <= fp) break;
    fp = f[0];
  }
#else
  (void)ucv;
#endif
  int fd = open(crashPath, O_WRONLY | O_CREAT | O_TRUNC, 0644);
  if (fd >= 0) { (void)!write(fd, b, (size_t)(p - b)); close(fd); }
  sigaction(sig, &oldAct[sig], NULL);
  if (si->si_code <= 0) raise(sig);
}
EXPORT void J(crashSetup)(JNIEnv *e, jclass c, jstring path) {
  const char *s = (*e)->GetStringUTFChars(e, path, 0);
  snprintf(crashPath, sizeof crashPath, "%s", s);
  (*e)->ReleaseStringUTFChars(e, path, s);
  static int done;
  if (done) return;
  done = 1;
  Dl_info di; if (dladdr((void *)onCrash, &di)) libBase = (uintptr_t)di.dli_fbase;
  static const int SIGS[] = { SIGSEGV, SIGBUS, SIGFPE, SIGILL, SIGABRT, SIGTRAP };
  struct sigaction sa; memset(&sa, 0, sizeof sa);
  sa.sa_sigaction = onCrash; sa.sa_flags = SA_SIGINFO | SA_ONSTACK;
  sigemptyset(&sa.sa_mask);
  for (size_t i = 0; i < sizeof SIGS / sizeof *SIGS; i++) sigaction(SIGS[i], &sa, &oldAct[SIGS[i]]);
}
EXPORT void J(stage)(JNIEnv *e, jclass c, jstring what) {
  const char *s = (*e)->GetStringUTFChars(e, what, 0);
  size_t n = strlen(s); if (n > sizeof stageText - 1) n = sizeof stageText - 1;
  memcpy(stageText, s, n); stageText[n] = 0;
  (*e)->ReleaseStringUTFChars(e, what, s);
}

EXPORT jint J(init)(JNIEnv *e, jclass c, jstring sys, jstring save) {
  const char *a = (*e)->GetStringUTFChars(e, sys, 0), *b = (*e)->GetStringUTFChars(e, save, 0);
  int r = gba_init(a, b);
  (*e)->ReleaseStringUTFChars(e, sys, a); (*e)->ReleaseStringUTFChars(e, save, b);
  return r;
}
/* 0.31: the USA ROM keeps its own game.sav. A game still loaded writes its save to the old place first. */
EXPORT void J(saveDir)(JNIEnv *e, jclass c, jstring dir) {
  const char *d = (*e)->GetStringUTFChars(e, dir, 0);
  fus_ra_live(0); gba_unload(); gba_set_savedir(d);
  (*e)->ReleaseStringUTFChars(e, dir, d);
}
EXPORT jint J(load)(JNIEnv *e, jclass c, jstring path) {
  const char *p = (*e)->GetStringUTFChars(e, path, 0); int r = gba_load(p);
  (*e)->ReleaseStringUTFChars(e, path, p);
  if (r == 0) fus_ra_live(1);   /* RetroAchievements (ra.c) reads the game's memory from the next frame */
  return r;
}
EXPORT void J(unload)(JNIEnv *e, jclass c) { fus_ra_live(0); gba_unload(); }
EXPORT void J(reset)(JNIEnv *e, jclass c) { gba_reset(); fus_ra_reset(); }
EXPORT jdouble J(fps)(JNIEnv *e, jclass c) { return gba_fps(); }
EXPORT jdouble J(rate)(JNIEnv *e, jclass c) { return gba_rate(); }
EXPORT void J(setOverclock)(JNIEnv *e, jclass c, jboolean on) { gba_set_overclock(on); }
EXPORT void J(setColorCorrection)(JNIEnv *e, jclass c, jboolean on) { gba_set_color_correction(on); }
EXPORT void J(setFrameBlend)(JNIEnv *e, jclass c, jboolean on) { gba_set_frame_blend(on); }
EXPORT jint J(lagFrames)(JNIEnv *e, jclass c) { return (jint)gba_lag_frames(); }
EXPORT jint J(saveFlush)(JNIEnv *e, jclass c) { return gba_save_flush(); }
/* Runs one frame with the given pad bits. Copies the picture into dst (direct buffer, RGB565).
 * Returns (w << 16 | h) when a new picture was produced, else 0. */
EXPORT jint J(runFrame)(JNIEnv *e, jclass c, jint pad, jobject dst) {
  gba_set_pad((unsigned)pad);
  gba_run();
  fus_ra_frame();   /* RetroAchievements looks at every frame the game runs (nothing while it is off or no game) */
  int w, h, fresh; const uint16_t *fb = gba_frame(&w, &h, &fresh);
  if (!fresh || !dst) return 0;
  void *d = (*e)->GetDirectBufferAddress(e, dst); jlong cap = (*e)->GetDirectBufferCapacity(e, dst);
  if (!d || cap < (jlong)w * h * 2) return 0;
  memcpy(d, fb, (size_t)w * h * 2);
  return (w << 16) | h;
}
/* WIDE (0.26, fusionwide.c): the 2D picture w wide from the next frame on, 240 to WIDE_MAX; 0: mGBA's own. */
EXPORT void J(setWide)(JNIEnv *e, jclass c, jint w) { gba_set_wide(w); }
EXPORT void J(skipPicture)(JNIEnv *e, jclass c, jboolean on) { gba_skip_picture(on); }
/* What each pixel of the last picture is (fusionwide.h), a byte each, into dst (direct buffer). Its width, or 0: not a room. */
EXPORT jint J(wideClass)(JNIEnv *e, jclass c, jobject dst) {
  void *d = (*e)->GetDirectBufferAddress(e, dst); jlong cap = (*e)->GetDirectBufferCapacity(e, dst);
  return d ? gba_wide_class(d, (size_t)cap) : 0;
}
EXPORT jint J(audio)(JNIEnv *e, jclass c, jshortArray out) {
  int max = (*e)->GetArrayLength(e, out); if (max > 16384) max = 16384;
  int n = gba_audio(abuf, max);
  if (n > 0) (*e)->SetShortArrayRegion(e, out, 0, n, abuf);
  return n;
}
EXPORT jint J(peek)(JNIEnv *e, jclass c, jint a) { return gba_peek((uint32_t)a); }
EXPORT void J(poke)(JNIEnv *e, jclass c, jint a, jint v) { gba_poke((uint32_t)a, (unsigned)v); }
/* Reads memory ranges "addr:len,addr:len" (hex GBA address, decimal len) and returns them as one hex string. */
#define MEM_MAX 0x30000
EXPORT jstring J(mem)(JNIEnv *e, jclass c, jstring spec) {
  const char *s = (*e)->GetStringUTFChars(e, spec, 0);
  static char out[MEM_MAX * 2 + 8]; static uint8_t tmp[MEM_MAX]; int o = 0; const char *p = s;
  static const char hx[] = "0123456789abcdef";
  while (*p) {
    char *end; uint32_t a = strtoul(p, &end, 16); unsigned n = 1;
    if (*end == ':') n = strtoul(end + 1, &end, 10);
    if (n > (unsigned)(MEM_MAX - o / 2)) n = MEM_MAX - o / 2;
    gba_read(a, tmp, n);
    for (unsigned i = 0; i < n; i++) { out[o++] = hx[tmp[i] >> 4]; out[o++] = hx[tmp[i] & 15]; }
    p = *end ? end + 1 : end;
  }
  out[o] = 0;
  (*e)->ReleaseStringUTFChars(e, spec, s);
  return (*e)->NewStringUTF(e, out);
}
/* Any memory range into a byte array (for Java-side readers: bezel theme, 3D view). */
EXPORT void J(read)(JNIEnv *e, jclass c, jint a, jbyteArray out, jint off, jint n) {
  jbyte *b = (*e)->GetByteArrayElements(e, out, 0);
  gba_read((uint32_t)a, (uint8_t *)b + off, (size_t)n);
  (*e)->ReleaseByteArrayElements(e, out, b, 0);
}
/* IWRAM as it was when the game made the sprites now on the screen (0.26), n bytes from its start. */
EXPORT void J(readShown)(JNIEnv *e, jclass c, jbyteArray out, jint off, jint n) {
  jbyte *b = (*e)->GetByteArrayElements(e, out, 0);
  gba_read_shown((uint8_t *)b + off, (size_t)n);
  (*e)->ReleaseByteArrayElements(e, out, b, 0);
}
/* State files are plain mGBA states. RetroAchievements' progress goes beside each one, "<state>.ra" (ra.c, 0.12). */
EXPORT jint J(stateSave)(JNIEnv *e, jclass c, jstring path) {
  size_t n = gba_state_size(); if (!n) return -1;
  void *buf = malloc(n);
  if (!buf || !gba_state_save(buf, n)) { free(buf); return -2; }
  const char *p = (*e)->GetStringUTFChars(e, path, 0);
  if (!p) { free(buf); return -2; }
  int r = save_replace(p, buf, n) ? 0 : -3;
  if (r == 0) fus_ra_state_saved(p);
  (*e)->ReleaseStringUTFChars(e, path, p); free(buf); return r;
}
EXPORT jint J(stateLoad)(JNIEnv *e, jclass c, jstring path) {
  const char *p = (*e)->GetStringUTFChars(e, path, 0);
  if (!p) return -1;
  FILE *f = fopen(p, "rb");
  if (!f) { (*e)->ReleaseStringUTFChars(e, path, p); return -1; }
  fseek(f, 0, SEEK_END); long n = ftell(f); fseek(f, 0, SEEK_SET);
  void *buf = n > 0 && n <= 16777216 ? malloc(n) : NULL; int r = -2;
  if (buf && fread(buf, 1, n, f) == (size_t)n) r = gba_state_load(buf, n) ? 0 : -3;
  fclose(f); free(buf);
  if (r == 0) fus_ra_state_loaded(p);
  (*e)->ReleaseStringUTFChars(e, path, p);
  return r;
}

/* REWIND (0.12, rewind.c): on or off (off frees the history), its budget in MB, a state every n frames; one step back
 * (1 back, 0 at the oldest, -1 nothing kept), drawn by the next runFrame; the history's numbers (rw_info). */
EXPORT void J(rewindSet)(JNIEnv *e, jclass c, jboolean on, jint mb, jint every) { rw_set(on, mb, every); }
EXPORT void J(rewindEvery)(JNIEnv *e, jclass c, jint every) { rw_every(every); }
EXPORT jint J(rewindStep)(JNIEnv *e, jclass c) { return rw_step(); }
EXPORT void J(rewindInfo)(JNIEnv *e, jclass c, jintArray out) {
  int o[10]; rw_info(o);
  int n = (*e)->GetArrayLength(e, out); if (n > 10) n = 10;
  (*e)->SetIntArrayRegion(e, out, 0, n, o);
}

/* First start: boots the ROM with an empty save folder (tmpdir), captures the title screen (extract.c) into
 * outPath, then unloads and points battery saves back at savedir. Returns bytes written or <0. */
EXPORT jint J(extract)(JNIEnv *e, jclass c, jstring rom, jstring tmpdir, jstring savedir, jstring outPath) {
  const char *r = (*e)->GetStringUTFChars(e, rom, 0), *t = (*e)->GetStringUTFChars(e, tmpdir, 0);
  const char *s = (*e)->GetStringUTFChars(e, savedir, 0), *o = (*e)->GetStringUTFChars(e, outPath, 0);
  gba_set_savedir(t);
  int n = gba_load(r) ? -10 : 0;
  if (!n) {
    size_t cap = fus_extract_size(); uint8_t *buf = malloc(cap);
    n = fus_extract(buf, cap);
    if (n > 0) { char tmp[600]; snprintf(tmp, sizeof tmp, "%s.tmp", o); FILE *f = fopen(tmp, "wb");
      if (!f || fwrite(buf, 1, n, f) != (size_t)n) n = -11; if (f) fclose(f); if (n > 0) rename(tmp, o); }
    free(buf);
    gba_unload();
  }
  gba_set_savedir(s);
  (*e)->ReleaseStringUTFChars(e, rom, r); (*e)->ReleaseStringUTFChars(e, tmpdir, t);
  (*e)->ReleaseStringUTFChars(e, savedir, s); (*e)->ReleaseStringUTFChars(e, outPath, o);
  return n;
}

/* The launcher's menu music (titlemusic.c): boots the ROM with an empty save folder (tmpdir), as extract does, records the title theme
 * into outPath (a WAV), then unloads and points battery saves back at savedir. Returns its length in ms or <0, -3 = musicStop(true). */
EXPORT jint J(music)(JNIEnv *e, jclass c, jstring rom, jstring tmpdir, jstring savedir, jstring outPath) {
  if (title_music_stop) return -3;
  const char *r = (*e)->GetStringUTFChars(e, rom, 0), *t = (*e)->GetStringUTFChars(e, tmpdir, 0);
  const char *s = (*e)->GetStringUTFChars(e, savedir, 0), *o = (*e)->GetStringUTFChars(e, outPath, 0);
  gba_set_savedir(t);
  int n = -10;
  if (!gba_load(r)) { n = title_music_record(o); gba_unload(); }
  gba_set_savedir(s);
  (*e)->ReleaseStringUTFChars(e, rom, r); (*e)->ReleaseStringUTFChars(e, tmpdir, t);
  (*e)->ReleaseStringUTFChars(e, savedir, s); (*e)->ReleaseStringUTFChars(e, outPath, o);
  return n;
}
EXPORT void J(musicStop)(JNIEnv *e, jclass c, jboolean stop) { title_music_stop = stop; }
