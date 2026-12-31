#include "gbacore.h"
#include <string.h>
#include <stdint.h>
void gba_log(const char *m) { (void)m; }
static int16_t snd[16384];
__attribute__((visibility("default"))) void fp_run(unsigned pad, int n) { gba_set_pad(pad); for (int i = 0; i < n; i++) { gba_run(); gba_audio(snd, 16384); } }
