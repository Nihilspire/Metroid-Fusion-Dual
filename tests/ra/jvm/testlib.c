/* tests/ra/jvm (0.12): the core's side of RetroAchievements, standing in, for a PC build of native/rajni.c + ra.c +
 * rcheevos that the PC's JVM loads as libfusiondual.so. The app's Ra.java and Native.java run over it unchanged.
 * Fire Emblem Dual 0.43's (after Shantae Dual 0.61's tests/cheevos/jvm/testlib.c), for the Game Boy Advance:
 *  - what ra.c takes from gbacore: gba_peek (IWRAM at 0x03000000, 32 KB; EWRAM at 0x02000000, 256 KB) and gba_save_ram
 *    (the battery save's buffer and the part RetroArch's mGBA maps: 128 KB at a game's first frame, which RA's map cuts
 *    to 64 KB; tests/ra/ramap.c checks that against the real core), which the test pokes at RA's GBA addresses, mapped
 *    as ra.c reads them;
 *  - RaJniTest's helpers: the server's address, rc_client's clock in frames, live, frames run (fus_ra_frame once after
 *    each, as gbajni's runFrame does after gba_run), pokes, the save's mapped size, and the state hooks gbajni.c calls. */
#include <jni.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>

#include "gbacore.h"
#include "ra.h"

static uint8_t iwram[0x8000], ewram[0x40000], save[0x20000];
static size_t save_mapped = sizeof save;
int gba_peek(uint32_t a)
{
    if ((a >> 24) == 3) return iwram[a & 0x7FFF];
    if ((a >> 24) == 2) return ewram[a & 0x3FFFF];
    return 0;
}
const uint8_t *gba_save_ram(size_t *n) { *n = save_mapped; return save_mapped ? save : NULL; }

#define T(name) Java_com_jack_fusiondual_RaJniTest_##name

JNIEXPORT void JNICALL T(host)(JNIEnv *env, jclass c, jstring url)
{
    (void)c;
    const char *u = (*env)->GetStringUTFChars(env, url, NULL);
    fus_ra_set_host(u);
    (*env)->ReleaseStringUTFChars(env, url, u);
}

JNIEXPORT void JNICALL T(clock)(JNIEnv *env, jclass c, jboolean frames) { (void)env; (void)c; fus_ra_frame_clock(frames ? 1 : 0); }
JNIEXPORT void JNICALL T(live)(JNIEnv *env, jclass c, jboolean on) { (void)env; (void)c; fus_ra_live(on ? 1 : 0); }
JNIEXPORT jint JNICALL T(pending)(JNIEnv *env, jclass c) { (void)env; (void)c; return fus_ra_pending(); }
/* the save's size as the core maps it for RetroArch (0: no save RAM) */
JNIEXPORT void JNICALL T(saveSize)(JNIEnv *env, jclass c, jint n) { (void)env; (void)c; save_mapped = n < 0 ? 0 : (size_t)n > sizeof save ? sizeof save : (size_t)n; }

/* n frames, as the emulation thread runs them */
JNIEXPORT void JNICALL T(frames)(JNIEnv *env, jclass c, jint n)
{
    (void)env; (void)c;
    for (int i = 0; i < n; i++) fus_ra_frame();
}

/* One byte at RA's GBA address, where ra.c reads it: 0x00000-0x07FFF IWRAM, 0x08000-0x47FFF EWRAM, 0x48000 on the save. */
static void poke1(unsigned a, uint8_t v)
{
    if (a < 0x8000) iwram[a] = v;
    else if (a < 0x48000) ewram[a - 0x8000] = v;
    else if (a - 0x48000 < sizeof save) save[a - 0x48000] = v;
}

JNIEXPORT void JNICALL T(poke)(JNIEnv *env, jclass c, jint addr, jbyteArray b)
{
    (void)c;
    jsize n = (*env)->GetArrayLength(env, b);
    jbyte v[64];
    if (addr < 0 || n > 64) return;
    (*env)->GetByteArrayRegion(env, b, 0, n, v);
    for (jsize i = 0; i < n; i++) poke1((unsigned)addr + (unsigned)i, (uint8_t)v[i]);
}

/* gbajni.c's state hooks, after a state is written / loaded at path: "<path>.ra" beside it */
JNIEXPORT void JNICALL T(stateSaved)(JNIEnv *env, jclass c, jstring path)
{
    (void)c;
    const char *p = (*env)->GetStringUTFChars(env, path, NULL);
    fus_ra_state_saved(p);
    (*env)->ReleaseStringUTFChars(env, path, p);
}

JNIEXPORT void JNICALL T(stateLoaded)(JNIEnv *env, jclass c, jstring path)
{
    (void)c;
    const char *p = (*env)->GetStringUTFChars(env, path, NULL);
    fus_ra_state_loaded(p);
    (*env)->ReleaseStringUTFChars(env, path, p);
}

/* gbajni.c's reset: gba_reset, then this */
JNIEXPORT void JNICALL T(reset)(JNIEnv *env, jclass c) { (void)env; (void)c; fus_ra_reset(); }
