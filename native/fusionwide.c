/* fusionwide.c - WIDE for the 2D picture (0.26): the room drawn 284 (or any width to 400) x 160 instead of 240 x 160.
 *
 * Nothing in the game changes. mGBA calls wide_line() for every scanline just before it draws its own 240 pixels, and this file draws the
 * same line a second time, wider, from the same registers, tiles, sprites and colours: so fog, heat haze, gradient skies and the power bomb,
 * which the game does by changing a register on every line, come out right by themselves. After Aria of Sorrow Dual's aoswide.c.
 *
 * What lies past the GBA's screen:
 *  - BG1, BG2 and a BG0 made of blocks: the room's own block maps in EWRAM. The tile map in VRAM only holds what the 240 pixels need. The
 *    camera stops 2 blocks short of the room's edge, so at 16:9 the sides are still in the room. Those 2 blocks are mostly filler, never seen on a
 *    GBA: they and all past them carry the room's wall on, as the 3D view does (Scene3D.buildExt, the same rules).
 *  - BG3, and a BG0 that is a tile map (water, snow, fog): the map, which repeats. The dark rooms' mask doesn't: past its edge it stays dark.
 *  - Sprites: true places, and those the game leaves out because they're off its own screen (Scene3D.listSprites, the same list).
 *  - The HUD keeps to the picture's corners. Messages, area names and the escape clock stay in the middle.
 * Screens that aren't a room (title, menus, map, cutscenes) give no wide frame: the GBA's own picture is shown.
 *
 * wide_line with check on: only what the GBA draws, where it draws it, so the middle must be mGBA's picture to the bit (drive.c "wcheck"). */
#include <stdint.h>
#include <string.h>
#include <stdlib.h>
#include <math.h>
#include "fusionwide.h"

#define IW(a) (iw + ((a) & 0x7FFF))
#define EW(a) (ew + ((a) & 0x3FFFF))
static inline unsigned r16(const uint8_t *p) { return p[0] | p[1] << 8; }
static inline int s16(const uint8_t *p) { return (int16_t)r16(p); }
static inline uint32_t r32(const uint8_t *p) { return p[0] | p[1] << 8 | p[2] << 16 | (uint32_t)p[3] << 24; }
static int clampi(int v, int a, int b) { return v < a ? a : v > b ? b : v; }
static int near512(int reg, int want) { int d = (reg - want) & 511; if (d > 255) d -= 512; return want + d; }

enum { K_MAP, K_BLOCKS, K_MASK, K_WINDOW, K_DOOR };   /* a layer past the screen: its VRAM map, repeating; the room's blocks; the dark rooms' mask; nothing; the
                                                         * door between two rooms: only what goes on from the screen's edge (its map is too narrow to tell the sides apart) */
#define CELLS 512
typedef struct { int kind, x0, y0; const uint8_t *map; int16_t ext[2][CELLS]; } Lay;   /* ext: how each row runs on past the room's left and right (Scene3D.buildExt) */
static Lay lay[4];
static int wide_w, frame_ok, out_ok, lines_ok, room_w, room_h, cam_x, cam_y, pt;
static uint16_t out[160 * WIDE_MAX]; static uint8_t cls[160 * WIDE_MAX];
static int dbg_mis[3], dbg_n[3], why;
static uint32_t room_key;
static int bare;                                  /* between two rooms: only the HUD, and the door sliding across on black */

void wide_set(int w) { w = w <= 0 ? 0 : clampi(w, 240, WIDE_MAX) & ~1; if (w != wide_w) out_ok = frame_ok = 0; wide_w = w; }
const uint16_t *wide_frame(int *w) { if (!wide_w || !out_ok) return NULL; *w = wide_w; return out; }
const uint8_t *wide_class(void) { return cls; }

/* ---- the room's blocks */
#define COMMON_TILEMAP (G->rom[0xAF] == 'E' ? 0x3BE740 : 0x3BED9C)   /* block values with bit 15: hatches, tanks, breakable blocks, the same in every room; the USA ROM (AMTE, 0.31) has them 0x65C earlier */
#define CLIP_MAP 0x02026000
static const uint32_t MAPS[3] = { 0x02029000, 0x0202C000, 0x0202F000 };
static const WideSrc *G;
static unsigned block(const Lay *L, int bx, int by) { return r16(L->map + (by * room_w + bx) * 2); }
static unsigned entry_of(unsigned v, int q) {
  uint32_t o = (v & 0x8000 ? COMMON_TILEMAP + (v & 0x7FFF) * 8 : (uint32_t)pt + v * 8) + q * 2;
  return o + 2 <= G->rom_n ? r16(G->rom + o) : 0;
}
#define EXT_PAD 3
#define EXT_BAND 6
static int solid(int bx, int by) { const uint8_t *ew = G->ewram; return r16(EW(CLIP_MAP) + (by * room_w + bx) * 2) == 0x10; }
static int ext_line(const Lay *L, int bg, unsigned filler, unsigned filler2, int x, int y, int dx, int dy, int len) {
  int s = -1, n = 0;
  for (int i = 0; i < EXT_PAD; i++) { unsigned v = block(L, x + dx * i, y + dy * i); if (v != filler && v != filler2) { s = i; break; } }
  if (s < 0) return 1 << 8;
  if (bg == 1) {
    if (!solid(x + dx * s, y + dy * s)) return s | 1 << 8;
    while (n < EXT_BAND && s + n < len && solid(x + dx * (s + n), y + dy * (s + n))) n++;
    if (n < EXT_BAND && s + n < len) { if (n <= 2) return 1 << 8; n = n >= 4 ? n - 2 : n - 1; }
  } else while (n < EXT_BAND && s + n < len && block(L, x + dx * (s + n), y + dy * (s + n))) n++;
  n = n >= 4 ? 4 : n >= 2 ? 2 : 1;
  return s | n << 8;
}
static void build_ext(Lay *L, int bg) {
  static uint16_t count[65536]; int best = -1; unsigned filler = 0, v;
  /* the block the room's rim is mostly made of */
  for (int pass = 0; pass < 2; pass++) for (int i = 0; i < 2 * (room_w + room_h); i++) {
    v = i < room_w ? block(L, i, 0) : i < 2 * room_w ? block(L, i - room_w, room_h - 1) : i < 2 * room_w + room_h ? block(L, 0, i - 2 * room_w) : block(L, room_w - 1, i - 2 * room_w - room_h);
    if (pass) count[v] = 0; else if (++count[v] > best) { best = count[v]; filler = v; }
  }
  for (int side = 0; side < 2; side++) {
    /* and one of that side's own, if most of its last column is the same: the docking bay ends in a black block, a dark stripe before its floor went on */
    int x = side ? room_w - 1 : 0, dx = side ? -1 : 1; unsigned own = filler; best = 0;
    for (int y = 0; y < room_h; y++) if ((v = block(L, x, y)) != filler && ++count[v] > best) { best = count[v]; own = v; }
    for (int y = 0; y < room_h; y++) count[block(L, x, y)] = 0;
    if (bg == 1 || best * 3 < room_h * 2) own = filler;
    for (int y = 0; y < room_h && y < CELLS; y++) L->ext[side][y] = ext_line(L, bg, filler, own, x, y, dx, 0, room_w);
  }
}
static int fold(int e, int i, int *flip) { int s = e & 255, n = e >> 8, t = i % (2 * n); *flip = t < n; return s + (t < n ? t : 2 * n - 1 - t); }
/* The tile map entry for a pixel of the room, or past its sides. Where the camera itself shows the 2 blocks of rim (few rooms let it), they stay as they
 * are and their last one goes straight on: carried on instead, the wall began again beyond them. */
static int rim_l, rim_r;
static unsigned block_entry(const Lay *L, int wx, int wy) {
  int bx = wx >> 4, by = clampi(wy >> 4, 0, room_h - 1), fx = 0;
  if (bx < 2 && !rim_l) { int e = L->ext[0][by], s = e & 255; if (bx < s) bx = fold(e, s - 1 - bx, &fx); }
  else if (bx >= room_w - 2 && !rim_r) { int e = L->ext[1][by], s = e & 255, m = room_w - 1 - bx; if (m < s) bx = room_w - 1 - fold(e, s - 1 - m, &fx); }
  bx = clampi(bx, 0, room_w - 1);
  return entry_of(block(L, bx, by), ((wx >> 3 & 1) ^ fx) + (wy >> 3 & 1) * 2) ^ fx << 10;
}
static unsigned vram_entry(const uint8_t *vr, unsigned cnt, int wx, int wy) {
  int size = cnt >> 14, tx = wx >> 3, ty = wy >> 3; unsigned base = (cnt >> 8 & 31) * 0x800, sc = 0;
  if (size & 1) sc += tx >> 5 & 1;
  if (size & 2) sc += (ty >> 5 & 1) * (size == 3 ? 2 : 1);
  return r16(vr + ((base + sc * 0x800 + (ty & 31) * 64 + (tx & 31) * 2) & 0xFFFF));
}
/* Does VRAM's tile map show what the block map says? A room still loading, or a scene over it, doesn't: (hits, of) over the screen */
static int map_shown(const Lay *L, unsigned cnt, int art_only, int *of) {
  int ok = 0, n = 0;
  for (int sy = 12; sy < 150; sy += 28) for (int sx = 12; sx < 230; sx += 28) {
    int wx = sx + L->x0, wy = sy + L->y0, bx = wx >> 4, by = wy >> 4;
    if (bx < 0 || by < 0 || bx >= room_w || by >= room_h) continue;
    unsigned v = block(L, bx, by); if (art_only && !v) continue;
    n++; ok += ((entry_of(v, 0) ^ vram_entry(G->vram, cnt, bx * 16, by * 16)) & 0x3FF) == 0;
  }
  *of = n; return ok;
}

/* ---- the frame's sprites, in the game's order: OAM with true places, and the ones the game left out of it (Scene3D.java has the story) */
#define SPRITES 0x03000140
#define SHOTS 0x03000960
#define MAX_OB 640
static struct { int16_t x, y; uint16_t a0, a1, a2; int16_t m[4]; uint8_t hud, far, idx; } ob[MAX_OB];   /* idx: its place in OAM */
static struct { int x, y; unsigned a0, a1, a2; } si[64];
static int n_ob, n_si, ob_next, lost; static int16_t si_m[4];
static int see_l, see_r;
static const uint8_t OBW[3][4] = {{8,16,32,64},{16,32,32,64},{8,8,16,32}}, OBH[3][4] = {{8,16,32,64},{8,8,16,32},{16,32,32,64}};
#define WAS(a) (G->was + ((a) & 0x7FFF))
static uint32_t rom_frame(uint32_t table, int frame) {
  uint32_t e = table - 0x08000000 + frame * 8; if (table < 0x08000000 || e + 8 > G->rom_n) return 0;
  uint32_t f = r32(G->rom + e) - 0x08000000; if (f + 2 > G->rom_n) return 0;
  unsigned n = r16(G->rom + f); return n < 1 || n > 64 || f + 2 + n * 6 > G->rom_n ? 0 : f;
}
static int sim_sprite(int i) {                    /* SpriteDraw */
  const uint8_t *b = WAS(SPRITES + i * 0x38), *rom = G->rom; unsigned st = r16(b); uint32_t f = rom_frame(r32(b + 0x18), r16(b + 0x16));
  if (!f) return 0;
  int px = (int)(r16(b + 4) >> 2) - (int)(r16(WAS(0x03001228)) >> 2), py = (int)(r16(b + 2) >> 2) - (int)(r16(WAS(0x0300122A)) >> 2);
  if (b[0x34] & 0x20) { px = s16(b + 4); py = s16(b + 2); }
  int gfx = b[0x1F], row = gfx + b[0x20], prio = b[0x21] & 3; if (*WAS(0x0300001A) && prio) prio--;
  int hf = st >> 6 & 1, vf = st >> 8 & 1, whole = st >> 3 & 1, single = st >> 7 & 1, dbl = st >> 14 & 1, mos = st >> 5 & 1, scale = s16(b + 0x12);
  double an = b[0x2B] * M_PI / 128; int co = (int)floor(cos(an) * 256 + 0.5), sn = (int)floor(sin(an) * 256 + 0.5);
  n_si = r16(rom + f);
  for (int j = 0; j < n_si; j++) {
    unsigned a0 = r16(rom + f + 2 + j * 6), a1 = r16(rom + f + 4 + j * 6), a2 = r16(rom + f + 6 + j * 6); int x, y;
    if (a0 >> 14 == 3) return 0;
    int w = OBW[a0 >> 14][a1 >> 14], h = OBH[a0 >> 14][a1 >> 14], dx = (int)(a1 & 511) - (a1 & 256) * 2, dy = (int8_t)a0;
    a2 = ((a2 + gfx * 64) & 0x3FF) | prio << 10 | (((a2 >> 12) + row) & 15) << 12;
    if (!whole) {
      x = hf ? px - dx - w : px + dx; y = vf ? py - dy - h : py + dy;
      a1 ^= hf << 12 | vf << 13;
      if (single) { a0 = (a0 & ~0x300) | (dbl ? 0x300 : 0x100); a1 = (a1 & ~0x3E00) | i << 9; }
      if (mos) a0 |= 0x1000;
    } else {
      int cx = (dx + w / 2) * scale >> 8, cy = (dy + h / 2) * scale >> 8, pf = a1 >> 12 & 1;
      x = px + ((cx * co - cy * sn) >> 8) - (dbl ? w : w / 2) - pf; y = py + ((cx * sn + cy * co) >> 8) - (dbl ? h : h / 2);
      a0 = (a0 & ~0x300) | (dbl ? 0x300 : 0x100); a1 = (a1 & ~0x3E00) | ((mos ? 28 : 30) + pf) << 9;
    }
    si[j].x = x; si[j].y = y; si[j].a0 = (a0 & 0xFF00) | (y & 255); si[j].a1 = (a1 & 0xFE00) | (x & 511); si[j].a2 = a2;
  }
  double inv = scale ? 256.0 / scale : 1; si_m[0] = si_m[3] = (int)(co * inv); si_m[1] = (int)(sn * inv); si_m[2] = -si_m[1];
  if (!whole && hf) { si_m[0] = -si_m[0]; si_m[1] = -si_m[1]; }
  return 1;
}
static int sim_shot(int i) {                      /* ProjectileDraw */
  const uint8_t *b = WAS(SHOTS + i * 0x20), *rom = G->rom; unsigned st = b[0]; uint32_t f = rom_frame(r32(b + 4), r16(b + 12));
  if (!f) return 0;
  int px = (int)(r16(b + 10) >> 2) - (int)(r16(WAS(0x03001228)) >> 2), py = (int)(r16(b + 8) >> 2) - (int)(r16(WAS(0x0300122A)) >> 2);
  int prio = ((r16(WAS(0x0300007A)) & 3) + !(st & 8)) & 3, hf = st >> 6 & 1, vf = st >> 5 & 1;
  n_si = r16(rom + f);
  for (int j = 0; j < n_si; j++) {
    unsigned a0 = r16(rom + f + 2 + j * 6), a1 = r16(rom + f + 4 + j * 6), a2 = r16(rom + f + 6 + j * 6);
    if (a0 >> 14 == 3) return 0;
    int w = OBW[a0 >> 14][a1 >> 14], h = OBH[a0 >> 14][a1 >> 14], dx = (int)(a1 & 511) - (a1 & 256) * 2, dy = (int8_t)a0;
    int x = hf ? px - dx - w : px + dx, y = vf ? py - dy - h : py + dy;
    a1 ^= hf << 12 | vf << 13;
    si[j].x = x; si[j].y = y; si[j].a0 = (a0 & 0xFF00) | (y & 255); si[j].a1 = (a1 & 0xFE00) | (x & 511);
    si[j].a2 = (a2 & 0x3FF) | prio << 10 | (((a2 >> 12) + b[0x11]) & 15) << 12;
  }
  return 1;
}
static int away(int d, int wrap) { d &= wrap - 1; return d < wrap - d ? d : wrap - d; }
static int find_sim(int k) {
  const uint8_t *oam = G->oam;
  for (; k + n_si <= 128; k++) {
    int j = 0;
    for (; j < n_si; j++) {
      unsigned a0 = r16(oam + (k + j) * 8), a1 = r16(oam + (k + j) * 8 + 2);
      if (r16(oam + (k + j) * 8 + 4) != si[j].a2 || ((a0 ^ si[j].a0) & 0xC300) || ((a1 ^ si[j].a1) & 0xC000) || away((int)a1 - si[j].x, 512) > 6 || away((int)a0 - si[j].y, 256) > 6) break;
    }
    if (j == n_si) return k;
  }
  return -1;
}
static void emit(int x, int y, unsigned a0, unsigned a1, unsigned a2, int hud, int far) {
  if (n_ob == MAX_OB) return;
  ob[n_ob].x = x; ob[n_ob].y = y; ob[n_ob].a0 = a0; ob[n_ob].a1 = a1; ob[n_ob].a2 = a2; ob[n_ob].hud = hud; ob[n_ob].far = far; ob[n_ob].idx = ob_next;
  if ((a0 & 0x100) && !far) { const uint8_t *m = G->oam + (a1 >> 9 & 31) * 32; for (int q = 0; q < 4; q++) ob[n_ob].m[q] = s16(m + 6 + q * 8); }
  n_ob++;
}
static int hud_tile(unsigned a2) { unsigned t = a2 & 0x3FF, p = a2 >> 12; if (a2 & 0xC00) return 0;
  return (p == 3 && t >= 0x50 && t < 0x60) || (p == 6 && (t == 0xC5 || t == 0xC6 || t == 0xDC)) ? 1 : p == 15 && t >= 0x3C0 ? 2 : 0; }   /* HudDrawOam's; the escape clock */
static void emit_raw(int k) {
  for (; ob_next < k; ob_next++) {
    const uint8_t *o = G->oam + ob_next * 8; unsigned a0 = r16(o), a1 = r16(o + 2), a2 = r16(o + 4); int y = a0 & 255, x = a1 & 511;
    if ((a0 & 0x300) == 0x200 || a0 >> 14 == 3 || (a0 == 0xFF && x == 255)) continue;
    int bh = OBH[a0 >> 14][a1 >> 14] * ((a0 & 0x300) == 0x300 ? 2 : 1);
    if (x >= 240 + 136) x -= 512;
    if (y >= 208 || y + bh > 256) y -= 256;
    emit(x, y, a0, a1, a2, hud_tile(a2), 0);
  }
}
static void place(int drawn, int pf_matrix, int fixed) {
  if (drawn) {
    int k = find_sim(ob_next); if (k < 0) { lost++; return; }
    emit_raw(k);
    for (int j = 0; j < n_si; j++, ob_next++) {
      const uint8_t *o = G->oam + ob_next * 8; unsigned a0 = r16(o), a1 = r16(o + 2); int d = (a1 - si[j].x) & 511;
      emit(si[j].x + (d & 256 ? d - 512 : d), si[j].y + (int8_t)(a0 - si[j].y), a0, a1, r16(o + 4), fixed ? 2 : 0, 0);
    }
    return;
  }
  if (G->check) return;
  for (int j = 0; j < n_si; j++) {
    int d = (si[j].a0 & 0x300) == 0x300 ? 2 : 1, w = OBW[si[j].a0 >> 14][si[j].a1 >> 14] * d, h = OBH[si[j].a0 >> 14][si[j].a1 >> 14] * d;
    if (si[j].x + w <= see_l || si[j].x >= see_r || si[j].y + h <= 0 || si[j].y >= 160 || n_ob == MAX_OB) continue;
    int k = n_ob, flip = pf_matrix && (si[j].a1 >> 9 & 1);
    emit(si[j].x, si[j].y, si[j].a0, si[j].a1, si[j].a2, 0, 1);
    for (int q = 0; q < 4; q++) ob[k].m[q] = flip && q < 2 ? -si_m[q] : si_m[q];
  }
}
static void place_sprites(int first, int last, unsigned high) {
  for (int order = first; order <= last; order++) for (int i = 0; i < 24; i++) {
    const uint8_t *b = WAS(SPRITES + i * 0x38); unsigned st = r16(b); int drawn = st >> 1 & 1;
    if (b[0x22] != order || (st & 0x2015) != (1 | high)) continue;                               /* exists, not NOT_DRAWN, not HIDDEN */
    if (!drawn && ((b[0x34] & 0x20) || !b[0x24] || (int)(r16(b + 4) >> 6) >= room_w || (int)(r16(b + 2) >> 6) >= room_h)) continue;
    if (sim_sprite(i)) place(drawn, st >> 3 & 1, b[0x34] >> 5 & 1);
  }
}
static void place_shots(unsigned low) {
  for (int i = 0; i < 16; i++) { unsigned st = *WAS(SHOTS + i * 0x20); if ((st & 0x85) == (1 | low) && sim_shot(i)) place(st >> 1 & 1, 0, 0); }
}
static void list_sprites(void) {
  const uint8_t *iw = G->iwram; int sub = r16(IW(0x03000BE0)), k;
  n_ob = ob_next = lost = 0;
  if (!bare && ((sub >= 1 && sub <= 3) || sub == 6) && !*IW(0x0300147C)) {
    if (sub == 2) { place_sprites(1, 8, 0x10); place_shots(0); }
    place_sprites(1, 8, 0);
    int after = 128;                               /* Samus is next: all that's hers goes ahead of what the game draws after her */
    for (int order = 9; order <= 16 && after == 128; order++) for (int i = 0; i < 24; i++) {
      const uint8_t *b = WAS(SPRITES + i * 0x38);
      if (b[0x22] == order && (r16(b) & 0x2017) == 3 && sim_sprite(i) && (k = find_sim(ob_next)) >= 0) { after = k; break; }
    }
    if (after == 128 && sub == 2) for (int i = 0; i < 16; i++) if ((*WAS(SHOTS + i * 0x20) & 0x87) == 0x83 && sim_shot(i) && (k = find_sim(ob_next)) >= 0) { after = k; break; }
    emit_raw(after);
    place_sprites(9, 16, 0);
    if (sub == 2) place_shots(0x80);
  }
  emit_raw(128);
}
int wide_list(int k, int *o) { if (k >= n_ob) return 0; o[0] = ob[k].x; o[1] = ob[k].y; o[2] = ob[k].a0; o[3] = ob[k].a1; o[4] = ob[k].a2; o[5] = ob[k].far; return 1; }

/* ---- once a frame, at line 0: is this a room, where is the camera, what is each layer past the screen */
#define ROOM_ENTRY 0x030000A4                     /* +1 BG0's properties, +3 BG2's: 0x10 blocks, 0x40 a tile map, 0x43-0x45 the dark rooms' masks */
static int bomb_x;                                /* the power bomb's middle while it goes off, or -1000 */
static void setup(void) {
  const uint8_t *io = G->io, *iw = G->iwram, *ew = G->ewram; unsigned dc = r16(io); int of;
  frame_ok = 0; lines_ok = 0; why = 1;
  if (r16(IW(0x03000BDE)) != 1) return;                                     /* not in play */
  why = 2; if (dc & 7) return;
  bare = !(dc & 0x200); bomb_x = -1000;
  if (bare) {
    for (int n = 0; n < 4; n++) { lay[n].kind = K_DOOR; lay[n].x0 = r16(io + 0x10 + n * 4) & 511; lay[n].y0 = r16(io + 0x12 + n * 4) & 511; }
    see_l = see_r = 0; list_sprites(); why = 0; frame_ok = 1; return;
  }
  room_w = r16(IW(0x03000090)); room_h = r16(IW(0x03000092));
  why = 3; if (room_w < 15 || room_h < 10 || room_w * room_h > 0x1800) return;
  pt = (int)(r32(IW(0x03004DDC)) - 0x08000000);
  why = 4; if (pt < 0 || (uint32_t)pt + 0x4000 > G->rom_n) return;
  cam_x = near512(r16(io + 0x14) & 511, r16(IW(0x03001228)) >> 2); cam_y = near512(r16(io + 0x16) & 511, r16(IW(0x0300122A)) >> 2);
  int blocks[3] = { (IW(ROOM_ENTRY)[1] & 0x10) && (r16(IW(0x03000084)) || r16(IW(0x03000086))), 1, (IW(ROOM_ENTRY)[3] & 0x10) != 0 };
  for (int n = 0; n < 4; n++) {
    Lay *L = &lay[n]; unsigned cnt = r16(io + 8 + n * 2);
    L->x0 = near512(r16(io + 0x10 + n * 4) & 511, cam_x); L->y0 = near512(r16(io + 0x12 + n * 4) & 511, cam_y);
    L->kind = K_MAP;
    if (n == 3 || !(dc >> (8 + n) & 1)) continue;
    int prop = IW(ROOM_ENTRY)[1];
    if (n == 0 && !blocks[0]) { if (prop == 0x43 || prop == 0x44 || prop == 0x45) L->kind = K_MASK; continue; }
    if (!blocks[n]) continue;
    L->map = EW(MAPS[n]);
    int ok = map_shown(L, cnt, n != 1, &of);
    if (n == 1) { why = 5; if (!of || ok * 10 < of * 7) return; }                                  /* the room isn't what's on the screen */
    L->kind = n == 1 || of < 4 || ok * 10 >= of * 7 ? K_BLOCKS : K_WINDOW;
  }
  /* how the blocks run on past the room's edges: once a room, and again when its rim changes */
  uint32_t key = (IW(0x0300002C)[0] * 131u + IW(0x0300002D)[0]) * 977 + room_w * 7 + room_h + pt * 31u;
  for (int n = 0; n < 3; n++) if (lay[n].kind == K_BLOCKS) {
    key = key * 31 + n;
    for (int y = 0; y < room_h; y++) for (int i = 0; i < 9; i++) key = key * 33 + block(&lay[n], i, y) * 5 + block(&lay[n], room_w - 1 - i, y);
    for (int x = 0; x < room_w; x++) key = key * 33 + block(&lay[n], x, 0) * 5 + block(&lay[n], x, room_h - 1);
  }
  if (key != room_key) { room_key = key; for (int n = 0; n < 3; n++) if (lay[n].kind == K_BLOCKS) build_ext(&lay[n], n); }
  rim_l = cam_x < 24; rim_r = cam_x + 240 > room_w * 16 - 24;
  int e = (wide_w - 240) / 2; see_l = -e; see_r = 240 + e;
  list_sprites();
  /* A power bomb's blast is window 1, a circle the game cuts off at its own screen: from a line where it isn't, its middle */
  int hz = *IW(0x03000043);
  if ((dc & 0x4000) && (hz == 8 || hz == 9) && !G->check) for (int y = 0; y < 160; y++) {
    unsigned v = r16(EW(0x02024000 + y * 2)); int l = v >> 8, r = v & 255; if (l > 0 && r < 240 && r > l) { bomb_x = l + r; break; }
  }
  memset(dbg_mis, 0, sizeof dbg_mis); memset(dbg_n, 0, sizeof dbg_n);
  why = 0; frame_ok = 1;
}
void wide_debug(int *o) { o[0] = why; for (int i = 0; i < 3; i++) o[1 + i] = dbg_n[i] ? dbg_mis[i] * 1000 / dbg_n[i] : -1; o[4] = n_ob; o[5] = lost; o[6] = 0; o[7] = room_w; for (int i = 0; i < n_ob; i++) o[6] += ob[i].far; }

/* ---- one line. mGBA's own sums, so the middle comes out the same to the bit */
static inline unsigned c565(unsigned v) { return (v & 0x1F) << 11 | (v & 0x3E0) << 1 | (v & 0x7C00) >> 10; }
static unsigned mix(int wa, unsigned ca, int wb, unsigned cb) {
  unsigned a = (ca & 0xF81F) | (ca & 0x7C0) << 16, b = (cb & 0xF81F) | (cb & 0x7C0) << 16, c = (a * wa + b * wb) / 16;
  if (c & 0x08000000) c = (c & ~0x0FC00000) | 0x07C00000;
  if (c & 0x0020) c = (c & ~0x003F) | 0x001F;
  if (c & 0x10000) c = (c & ~0x1F800) | 0xF800;
  return (c & 0xF81F) | ((c >> 16) & 0x07C0);
}
static unsigned lighter(unsigned c, int y) {
  unsigned a = c & 0x1F, o = (a + ((0x1F - a) * y) / 16) & 0x1F;
  a = c & 0x7C0; o |= (a + ((0x7C0 - a) * y) / 16) & 0x7C0;
  a = c & 0xF800; return o | ((a + ((0xF800 - a) * y) / 16) & 0xF800);
}
static unsigned darker(unsigned c, int y) {
  unsigned a = c & 0x1F, o = (a - (a * y) / 16) & 0x1F;
  a = c & 0x7C0; o |= (a - (a * y) / 16) & 0x7C0;
  a = c & 0xF800; return o | ((a - (a * y) / 16) & 0xF800);
}
#define SOLID 0x10000u
static uint32_t bgl[4][WIDE_MAX], obl[WIDE_MAX];      /* a layer's colour | SOLID; sprites: + priority << 20, semi << 24, HUD << 25 */
static uint8_t objw[WIDE_MAX];

static void draw_bg(int n, int y, int e) {
  const uint8_t *vr = G->vram; unsigned cnt = r16(G->io + 8 + n * 2); const Lay *L = &lay[n];
  int x0 = near512(r16(G->io + 0x10 + n * 4) & 511, L->x0), y0 = near512(r16(G->io + 0x12 + n * 4) & 511, L->y0);
  unsigned mos = cnt & 0x40 ? r16(G->io + 0x4C) : 0; int mh = (mos & 15) + 1, mv = (mos >> 4 & 15) + 1, wy = y0 + y - y % mv, py = wy & 7;
  unsigned cb = (cnt >> 2 & 3) * 0x4000, c8 = cnt & 0x80, en = 0; uint32_t *o = bgl[n]; int mw = cnt & 0x4000 ? 512 : 256, have = 1 << 30;
  for (int c = 0; c < wide_w; c++) {
    int sx = c - e; if (mh > 1) sx -= ((sx % mh) + mh) % mh;
    int wx = x0 + sx, in = sx >= 0 && sx < 240;
    if (!in && L->kind == K_WINDOW) { o[c] = 0; continue; }
    if (!in && L->kind == K_DOOR) {
      int ok = 1; for (int k = sx < 0 ? 0 : 239; ok; k += sx < 0 ? -8 : 8) {
        if (sx < 0 ? k <= sx - 8 : k >= sx + 8) break;
        int q = sx < 0 ? (k < sx ? sx : k) : (k > sx ? sx : k); unsigned en1 = vram_entry(vr, cnt, x0 + q, wy) & 1023, a = cb + en1 * (c8 ? 64 : 32); int any = 0;
        for (unsigned i = 0; i < (c8 ? 64u : 32u) && a + i < 0x10000; i++) any |= vr[a + i];
        ok = any != 0;
      }
      if (!ok) { o[c] = 0; continue; }
    }
    if (!in && L->kind == K_MASK) {                     /* one spotlight, at the map's corner: half a map away from it is its own darkness */
      int d = ((wx + mw / 2) & (mw - 1)) - mw / 2, s = 120 - 1 + x0, near = ((s + mw / 2) & (mw - 1)) - mw / 2;
      int at = near + (sx - 119); if (at < -mw / 2 || at >= mw / 2) d = mw / 2;
      wx = d;
    }
    int cell = (wx >> 3) * 2 + in; if (cell != have) {
      have = cell; en = in || L->kind != K_BLOCKS ? vram_entry(vr, cnt, wx, wy) : block_entry(L, wx, wy);
      if (in && L->kind == K_BLOCKS && n < 3 && py == 0 && (wx >> 4) >= 2 && (wx >> 4) < room_w - 2) { dbg_n[n]++; dbg_mis[n] += block_entry(L, wx, wy) != en; }
    }
    int px = wx & 7, qy = en & 0x800 ? 7 - py : py; if (en & 0x400) px = 7 - px;
    unsigned a, v;
    if (c8) { a = cb + (en & 1023) * 64 + qy * 8 + px; v = a < 0x10000 ? vr[a] : 0; o[c] = v ? c565(G->pal[v]) | SOLID : 0; }
    else { a = cb + (en & 1023) * 32 + qy * 4 + (px >> 1); v = a < 0x10000 ? vr[a] >> ((px & 1) * 4) & 15 : 0; o[c] = v ? c565(G->pal[(en >> 12) * 16 + v]) | SOLID : 0; }
  }
}
static void draw_obj(int y, int e) {
  const uint8_t *vr = G->vram; unsigned dc = r16(G->io), mos = r16(G->io + 0x4C);
  memset(obl, 0, sizeof obl); memset(objw, 0, sizeof objw);
  if (!(dc & 0x1000)) return;
  int one_d = dc & 0x40, left = dc & 0x20 ? 954 : 1210, last = 0;
  for (int i = 0; i < n_ob; i++) {
    unsigned a0 = ob[i].a0, a1 = ob[i].a1, a2 = ob[i].a2; int aff = a0 & 0x100, mode = a0 >> 10 & 3, sh = a0 >> 14, sz = a1 >> 14; if (mode == 3) continue;
    int w = OBW[sh][sz], h = OBH[sh][sz], bw = w, bh = h; if (aff && (a0 & 0x200)) { bw *= 2; bh *= 2; }
    int ox = ob[i].x, ly = y - ob[i].y;
    if (G->check) { left -= 2 * (ob[i].idx - last); last = ob[i].idx; if (left <= 0) break; }   /* a GBA has time for only so many a line; WIDE draws them all */
    if (ly < 0 || ly >= bh) continue;
    left -= aff ? 8 + 2 * bw + (ox < 0 ? ox : 0) : w - 2 + (ox < 0 ? ox >> 1 : 0);
    /* the HUD keeps to the picture's corners; a message and the clock stay in the middle */
    int pin = ob[i].hud == 1 && !G->check ? (ox < 120 ? 0 : wide_w - 240) : e, pr = a2 >> 10 & 3, c8 = a0 & 0x2000; unsigned tile = a2 & 1023;
    if (ox + pin >= wide_w || ox + pin + bw <= 0) continue;
    int mh = a0 & 0x1000 ? (mos >> 8 & 15) + 1 : 1, mv = a0 & 0x1000 ? (mos >> 12 & 15) + 1 : 1;
    if (mv > 1) { ly = (y - y % mv) - ob[i].y; if (ly < 0) ly = 0; }
    /* mosaic (an X changing shape): blocks counted from the screen's edge, the last one filled out past the sprite; a turned sprite's first is what's before it */
    int fill = mh > 1 ? (mh - (((ox + bw) % mh) + mh) % mh) % mh : 0;
    for (int x = 0; x < bw + fill; x++) {
      int c = ox + x + pin; if (c < 0 || c >= wide_w) continue;
      int px = x, py = ly;
      if (mh > 1) { px = x - (((ox + x) % mh) + mh) % mh; if (px < 0) px = aff ? -1 : 0; if (!aff && px >= bw) px = bw - 1; }
      if (aff) {
        int dx = px - bw / 2, dy = ly - bh / 2; const int16_t *m = ob[i].m;
        px = ((m[0] * dx + m[1] * dy) >> 8) + w / 2; py = ((m[2] * dx + m[3] * dy) >> 8) + h / 2;
        if (px < 0 || py < 0 || px >= w || py >= h) continue;
      } else { if (a1 & 0x1000) px = w - 1 - px; if (a1 & 0x2000) py = h - 1 - py; }
      unsigned t = tile, v;
      if (c8) { t = (one_d ? t + (py >> 3) * (w >> 3) * 2 : (t & ~1u) + (py >> 3) * 32) + (px >> 3) * 2; v = vr[0x10000 + ((t * 32 + (py & 7) * 8 + (px & 7)) & 0x7FFF)]; }
      else { t += (one_d ? (py >> 3) * (w >> 3) : (py >> 3) * 32) + (px >> 3); v = vr[0x10000 + ((t * 32 + (py & 7) * 4 + ((px & 7) >> 1)) & 0x7FFF)] >> ((px & 1) * 4) & 15; }
      if (!v) {                                           /* the GBA's quirk: a clear pixel of a nearer sprite brings the one behind it forward */
        if (obl[c] && (int)(obl[c] >> 20 & 3) > pr) obl[c] = (obl[c] & ~(3u << 20 | 1u << 24)) | (unsigned)pr << 20 | (mode == 1) << 24;
        continue;
      }
      if (mode == 2) { objw[c] = 1; continue; }
      if (obl[c] && (int)(obl[c] >> 20 & 3) <= pr) continue;
      obl[c] = c565(G->pal[256 + (c8 ? v : (a2 >> 12) * 16 + v)]) | SOLID | (unsigned)pr << 20 | (mode == 1) << 24 | (unsigned)(ob[i].hud != 0) << 25;
    }
  }
}
static int in_range(unsigned r, int v, int max) { int a = r >> 8, b = r & 255; if (b > max || b < a) { if (b > max) b = max; if (a > b) return a > (int)(r & 255) ? v >= a || v < (int)(r & 255) : 0; } return v >= a && v < b; }

void wide_line(const WideSrc *g, int y) {
  if (!wide_w) return;
  G = g;
  if (y == 0) { out_ok = 0; setup(); }
  if (!frame_ok) return;
  const uint8_t *io = g->io; unsigned dc = r16(io); uint16_t *row = out + y * wide_w; uint8_t *cl = cls + y * wide_w; int e = (wide_w - 240) / 2;
  if (dc & 7) { frame_ok = 0; return; }
  lines_ok++;
  if (y == 159 && lines_ok == 160) out_ok = 1;
  if (dc & 0x80) { memset(row, 0xFF, wide_w * 2); memset(cl, WIDE_FLAT, wide_w); return; }
  int order[4], prio[4], no = 0;
  for (int n = 0; n < 4; n++) if (dc >> (8 + n) & 1) draw_bg(n, y, e);
  for (int p = 0; p < 4; p++) for (int n = 0; n < 4; n++) if ((dc >> (8 + n) & 1) && (int)(r16(io + 8 + n * 2) & 3) == p) { prio[no] = p; order[no++] = n; }
  draw_obj(y, e);
  unsigned bc = r16(io + 0x50), al = r16(io + 0x52), wi = r16(io + 0x48), wo = r16(io + 0x4A), backdrop = c565(g->pal[0]);
  int ey = r16(io + 0x54) & 31, ea = al & 31, eb = al >> 8 & 31, fx = bc >> 6 & 3, wins = dc & 0xE000; if (ey > 16) ey = 16; if (ea > 16) ea = 16; if (eb > 16) eb = 16;
  int w0 = (dc & 0x2000) && in_range(r16(io + 0x44), y, 228), w1 = (dc & 0x4000) && in_range(r16(io + 0x46), y, 228);
  /* the power bomb's circle goes on past the screen: a side cut off at the edge is as far from its middle as the other one */
  int b0 = 0, b1 = 0; if (w1 && bomb_x > -1000) { int l = r16(io + 0x42) >> 8, r = r16(io + 0x42) & 255; if (r > l) { b0 = l; b1 = r; if (l == 0) b0 = r >= 240 ? -e : bomb_x - r; if (r >= 240) b1 = l == 0 ? 240 + e : bomb_x - l; } }
  for (int c = 0; c < wide_w; c++) {
    unsigned ctl = 0x3F;
    if (wins) {
      int sx = clampi(c - e, 0, 239);                    /* a window's edge pixels go on past the old edges */
      if (w0 && in_range(r16(io + 0x40), sx, 240)) ctl = wi & 63;
      else if (w1 && (b1 > b0 ? c - e >= b0 && c - e < b1 : in_range(r16(io + 0x42), sx, 240))) ctl = wi >> 8 & 63;
      else if ((dc & 0x8000) && objw[c]) ctl = wo >> 8 & 63;
      else ctl = wo & 63;
    }
    unsigned top = backdrop, tl = 5, bot = backdrop, bl = 5; int got = 0, semi = 0, k = 0, hud = 0; uint32_t obj = ctl & 16 ? obl[c] : 0; int op = obj >> 20 & 3, o3 = op;
    while (got < 2) {
      unsigned col, id; uint32_t px = 0;
      for (; k < no; k++) { if (!(ctl >> order[k] & 1)) continue; px = bgl[order[k]][c]; if (px) break; }
      if (obj && op <= (k < no ? prio[k] : 4)) { col = obj & 0xFFFF; id = 4; if (!got) { semi = obj >> 24 & 1; hud = obj >> 25 & 1; } obj = 0; }
      else if (k < no) { col = px & 0xFFFF; id = order[k]; k++; }
      else break;
      if (!got) { top = col; tl = id; } else { bot = col; bl = id; }
      got++;
    }
    unsigned v = top; int t2 = tl != 5 && (bc >> (8 + bl) & 1), mixed = 0;
    if (semi && t2) { v = mix(ea, top, eb, bot); mixed = 1; }
    else if ((ctl & 32) && (bc >> tl & 1)) {
      if (fx == 1) { if (t2) { v = mix(ea, top, eb, bot); mixed = 1; } }
      else if (fx == 2) v = lighter(top, ey);
      else if (fx == 3) v = darker(top, ey);
    }
    row[c] = v; cl[c] = hud ? WIDE_FLAT : tl | (mixed ? bl : 7) << 3 | (tl == 4 || (mixed && bl == 4) ? o3 : 0) << 6;
  }
}
