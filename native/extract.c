/* extract.c - first-start capture for Fusion Dual. Boots the user's ROM with an empty, throwaway save folder, presses START through the
 * Nintendo Presents screen and snapshots video memory once the title screen has held still. The launcher draws that snapshot as its backdrop
 * (menu/fuskit.js). Everything else on the two screens is read from the ROM directly (assets/link/fusgfx.js), so this is the only capture
 * the app needs. The real game.sav is never opened.
 * File: "FUKT" u32 version, then IO 0x60 | PAL 0x400 | VRAM 0x18000 | OAM 0x400. */
#include <stdio.h>
#include <string.h>
#include "gbacore.h"
#include "titlemusic.h"
#include "libretro.h"

#define SHOT_IO 0x60
#define SHOT (SHOT_IO + 0x400 + 0x18000 + 0x400)
#define MAXF 3600

static void snap(uint8_t *o) {
  gba_read(0x04000000, o, SHOT_IO); o += SHOT_IO;
  gba_read(0x05000000, o, 0x400); o += 0x400;
  gba_read(0x06000000, o, 0x18000); o += 0x18000;
  gba_read(0x07000000, o, 0x400);
}
static int io16(uint32_t a) { return gba_peek(a) | gba_peek(a + 1) << 8; }

size_t fus_extract_size(void) { return 8 + SHOT; }

/* The title screen in this ROM: game mode 0, sub mode 2, BG1 + BG3, BG1CNT 1E09, BG3CNT 1F03. */
static int on_title(void) {
  return io16(0x03000BDE) == 0 && io16(0x03000BE0) == 2 && (io16(0x04000000) & 0x0A00) == 0x0A00 && io16(0x0400000A) == 0x1E09 && io16(0x0400000E) == 0x1F03;
}

static unsigned route(int f) { return f > 120 && (f % 60) < 6 ? 1 << RETRO_DEVICE_ID_JOYPAD_START : 0; }

/* ROM must be loaded (fresh, empty save). Returns bytes written, or <0: -1 buffer, -2 timeout. */
int fus_extract(uint8_t *out, size_t cap) {
  static int16_t snd[16384];
  if (cap < fus_extract_size()) return -1;
  memcpy(out, "FUKT", 4); out[4] = 1; out[5] = out[6] = out[7] = 0;
  int title = 0;
  for (int f = 0; f < MAXF; f++) {
    unsigned pad = 0;
    if (on_title()) {
      if (++title == 170) {                /* faded in and settled */
        snap(out + 8);
        gba_set_pad(0);
        return (int)fus_extract_size();
      }
    } else {
      title = 0;
      pad = route(f);
    }
    gba_set_pad(pad);
    gba_run();
    while (gba_audio(snd, 16384) > 0) {}
  }
  gba_set_pad(0);
  return -2;
}

/* The menu music (titlemusic.c): 6.5 s that never come back, then 35.47 s round and round. */
const TitleMusic title_music = { on_title, route, 0x03001486, 44, 2 };
