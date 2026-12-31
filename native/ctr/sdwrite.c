/* sdwrite.c - files written to the SD card on a thread of their own, and never over the only good copy. From Fire Emblem Dual 3DS's.
 *
 * On a New 3DS, writing a save from the main loop stopped the game for 180 to 350 ms (Fire Emblem's 0.32 log). Here the caller hands over the bytes and goes on; the
 * thread writes them while the main core waits for the screen. A newer copy of a file still waiting replaces the older one. sd_wait() blocks until everything is on
 * the card.
 *
 * The SD card won't rename over a file that exists, so a file is replaced in three steps: the bytes go to X.tmp, X.tmp becomes X.new, and only then X goes and X.new
 * takes its name. X.new is always whole, so whatever moment the power goes, sd_recover(X) at the next start finds the newest whole copy. (0.6-alpha wrote states and
 * settings straight over the old file, and removed the old save before the new one had its name: a power-off in between could lose either.) */
#include <3ds.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "dual3ds.h"

#define JOBS 8
typedef struct { char path[340]; void *buf; size_t n; } Job;
static Job q[JOBS];
static int head, count;                 /* q[head] is written next */
static LightLock lock;
static LightEvent go, idle;             /* go: there's work; idle: nothing queued or being written */
static Thread th;
static volatile int quit, failed;

static int exists(const char *p) { FILE *f = fopen(p, "rb"); if (!f) return 0; fclose(f); return 1; }
static int put(const char *path, const void *buf, size_t n) {
    char tmp[352], fresh[352];
    snprintf(tmp, sizeof tmp, "%s.tmp", path); snprintf(fresh, sizeof fresh, "%s.new", path);
    FILE *f = fopen(tmp, "wb"); if (!f) return 0;
    int ok = fwrite(buf, 1, n, f) == n && fflush(f) == 0;
    if (fclose(f) != 0) ok = 0;
    if (!ok) { remove(tmp); return 0; }                    /* the card is full or gone: the old file stays */
    remove(fresh);
    if (rename(tmp, fresh)) return 0;
    remove(path);
    return rename(fresh, path) == 0;
}
void sd_recover(const char *path) {
    char fresh[352]; snprintf(fresh, sizeof fresh, "%s.new", path);
    if (!exists(fresh)) return;
    remove(path);
    if (rename(fresh, path) == 0) { char m[400]; snprintf(m, sizeof m, "the power went while saving: took the new copy of %s", path); app_log(m); }
}
static void run(void *arg) {
    (void)arg;
    for (;;) {
        LightEvent_Wait(&go);
        LightLock_Lock(&lock);
        if (!count) {
            LightEvent_Clear(&go); LightEvent_Signal(&idle);
            int stop = quit;
            LightLock_Unlock(&lock);
            if (stop) return;
            continue;
        }
        Job j = q[head]; head = (head + 1) % JOBS; count--;
        LightLock_Unlock(&lock);
        if (!put(j.path, j.buf, j.n)) __atomic_add_fetch(&failed, 1, __ATOMIC_RELAXED);
        free(j.buf);
    }
}
void sd_init(void) {
    LightLock_Init(&lock);
    LightEvent_Init(&go, RESET_STICKY); LightEvent_Init(&idle, RESET_STICKY);
    LightEvent_Signal(&idle);
    s32 prio = 0x30; svcGetThreadPriority(&prio, CUR_THREAD_HANDLE);
    /* the main core, just below the main thread: it's mostly waiting on the card, and the main thread sleeps for the screen every frame */
    th = threadCreate(run, NULL, 0x4000, prio + 1 < 0x3F ? prio + 1 : 0x3F, -2, false);
}
void sd_write_later(const char *path, void *buf, size_t n) {
    if (!buf) { __atomic_add_fetch(&failed, 1, __ATOMIC_RELAXED); return; }
    if (!th) { if (!put(path, buf, n)) failed++; free(buf); return; }
    for (;;) {
        LightLock_Lock(&lock);
        for (int k = 0; k < count; k++) {
            Job *o = &q[(head + k) % JOBS];
            if (!strcmp(o->path, path)) { free(o->buf); o->buf = buf; o->n = n; LightLock_Unlock(&lock); return; }
        }
        if (count < JOBS) break;
        LightLock_Unlock(&lock); sd_wait();
    }
    Job *j = &q[(head + count) % JOBS]; count++;
    snprintf(j->path, sizeof j->path, "%s", path); j->buf = buf; j->n = n;
    LightEvent_Clear(&idle); LightEvent_Signal(&go);
    LightLock_Unlock(&lock);
}
void sd_wait(void) { if (th) LightEvent_Wait(&idle); }
int sd_busy(void) { return th && !LightEvent_TryWait(&idle); }
int sd_failed(void) { return __atomic_exchange_n(&failed, 0, __ATOMIC_RELAXED); }
void sd_fini(void) {
    if (!th) return;
    sd_wait();
    LightLock_Lock(&lock); quit = 1; LightEvent_Signal(&go); LightLock_Unlock(&lock);
    threadJoin(th, U64_MAX); threadFree(th); th = NULL;
}
