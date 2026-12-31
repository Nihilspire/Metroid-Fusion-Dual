/* fusscene.c - the launcher's backdrop: assets/menu/scene.js line for line ("Station over SR388", drawn from scratch: nothing taken from the game), at 320 x 240 on
 * the bottom screen. The still layer is made once per box; the moving parts are drawn over it each time. tests/ctr/link_parity.py compares it with the JS.
 *
 * Its two number makers go through JS's doubles (products past 2^53 lose their low bits there), so they do here too, or the stars would sit elsewhere. */
#include <math.h>
#include <stdlib.h>
#include <string.h>
#include "dual3ds.h"

#define W LINK_W
#define H LINK_H
typedef uint8_t C5[3];                                              /* a colour, 5 bits a channel */
static const C5 SKY[11] = { { 0, 0, 3 }, { 1, 1, 4 }, { 1, 1, 5 }, { 2, 2, 6 }, { 2, 2, 7 }, { 3, 3, 9 }, { 3, 4, 10 }, { 4, 6, 12 }, { 12, 13, 18 }, { 20, 22, 28 }, { 30, 30, 31 } };
static const C5 PLANET[13] = { { 31, 31, 26 }, { 28, 31, 20 }, { 22, 29, 16 }, { 14, 24, 17 }, { 9, 17, 18 }, { 6, 11, 15 }, { 15, 17, 9 }, { 10, 12, 7 }, { 6, 8, 6 }, { 3, 5, 5 }, { 2, 3, 4 }, { 1, 2, 3 }, { 4, 8, 11 } };
static const C5 STATION[7] = { { 1, 1, 3 }, { 9, 16, 15 }, { 31, 26, 12 }, { 22, 15, 6 }, { 12, 3, 3 }, { 5, 8, 14 }, { 8, 12, 20 } };
static const C5 SP_STAR[3] = { { 12, 13, 18 }, { 20, 22, 28 }, { 30, 30, 31 } };
static const C5 SP_SHIP[6] = { { 2, 2, 5 }, { 30, 30, 31 }, { 29, 6, 4 }, { 8, 28, 10 }, { 12, 20, 31 }, { 7, 12, 26 } };
static const C5 SP_BEACON[2] = { { 29, 6, 4 }, { 31, 20, 16 } };
static const C5 SP_WINDOW = { 10, 7, 4 };
static const uint8_t BAYER[16] = { 0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5 };
static uint16_t c565(const uint8_t *c) { return (uint16_t)(c[0] << 11 | (c[1] << 1 | c[1] >> 4) << 5 | c[2]); }
static int bay(int x, int y) { return BAYER[(y & 3) * 4 + (x & 3)]; }
static double seed = 1;
static double rnd(void) { double v = seed * 1103515245.0; v += 12345.0; seed = (double)((uint32_t)(uint64_t)v & 0x7fffffffu); return seed / 2147483647.0; }
static double hash(int x, int y) {
    int32_t h = (int32_t)(uint32_t)(uint64_t)((int64_t)x * 374761393 + (int64_t)y * 668265263);
    double v = (double)(int32_t)((uint32_t)h ^ ((uint32_t)h >> 13)) * 1274126177.0;
    uint32_t k = (uint32_t)(uint64_t)(int64_t)v;
    return (double)(k ^ (k >> 16)) / 4294967296.0;
}
static int rnd5(double v) { return (int)floor(v + 0.5); }           /* Math.round */
static double dmax(double a, double b) { return a > b ? a : b; }
static double dmin(double a, double b) { return a < b ? a : b; }

static uint16_t *still; static int have, kb[4];
static struct { short stars[1500][2], windows[64][2]; int nStars, nWindows, beacon[2], ship[2]; } L;
static double R, pcx, pcy;
static double edge(int x, int y) { double a = x + 0.5 - pcx, b = y + 0.5 - pcy; return sqrt(a * a + b * b) - R; }     /* < 0 on the planet */
static void put(int x, int y, const uint8_t *c) { if (x >= 0 && y >= 0 && x < W && y < H) still[y * W + x] = c565(c); }
static uint8_t *M;
static void m1(double xx, double yy, int v) { int x = rnd5(xx), y = rnd5(yy); if (x >= 0 && y >= 0 && x < W && y < H) M[y * W + x] = (uint8_t)v; }
static void mr(double xa, double ya, double xb, double yb, int v) { for (int y = rnd5(ya); y <= rnd5(yb); y++) for (int x = rnd5(xa); x <= rnd5(xb); x++) m1(x, y, v); }

static void build(int bx, int by, int bw, int bh) {
    /* the station's size and place, the planet's edge just under the hub, and the sun rising behind it, just right of the spine */
    int u = rnd5(dmax(16, dmin(dmin(60, (bh - 2) / 0.98), bw * 0.55)));
    int gx = rnd5(bx + bw / 2.0), cy = rnd5(by + 1 + u * 0.57 + dmax(0, bh - 2 - u * 0.98) * 0.5), y0 = rnd5(cy + u * 0.1);
    R = rnd5(W * 1.3 + 60); pcx = gx + 0.5; pcy = y0 + R;
    int sunX = rnd5(gx + dmax(3, u * 0.15)), sunR = rnd5(u * 0.07); if (sunR < 2) sunR = 2;
    double spread = dmax(40, dmin(W * 0.6, bw * 0.9)), yE = pcy - sqrt(R * R - (sunX + 0.5 - pcx) * (sunX + 0.5 - pcx));
    L.nStars = L.nWindows = 0;
    /* the sky: eight flat bands following the planet's curve, each meeting the next in short dithered steps */
    double span = dmax(24, y0 - 2);
    for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) {
        double t = dmin(7.999, dmax(0, edge(x, y)) / span * 8); int i = (int)t; double f = t - i; int th = f < 0.7 ? 0 : f < 0.8 ? 4 : f < 0.9 ? 8 : 12;
        still[y * W + x] = c565(SKY[7 - (bay(x, y) < th ? (i + 1 > 7 ? 7 : i + 1) : i)]);
    }
    /* stars: many, dimmer near the planet's glow, none on it or behind the station */
    seed = 388;
    int nStars = rnd5(W * H / 55.0);
    for (int s = 0; s < nStars; s++) {
        int sx = (int)floor(rnd() * W), sy = (int)floor(rnd() * H); double r0 = rnd(), dl = edge(sx, sy);
        if (dl < 9 || rnd() < 10 / dl) continue;
        if (abs(sx - gx) < u * 0.62 && sy > cy - u * 0.66 && sy < cy + u * 0.45) continue;
        int sc = r0 < 0.62 ? 8 : r0 < 0.9 ? 9 : 10;
        put(sx, sy, SKY[sc]);
        if (sc > 8 && L.nStars < 1500) { L.stars[L.nStars][0] = (short)sx; L.stars[L.nStars++][1] = (short)sy; }
    }
    /* the planet: the air's glow over its edge, widest by the sun; the edge; the face: a sunlit crescent, dusk, the night side */
    for (int y = y0 - 10 > 0 ? y0 - 10 : 0; y < H; y++) for (int x = 0; x < W; x++) {
        double dl = edge(x, y), lit = dmax(0, 1 - fabs(x + 0.5 - sunX) / spread);
        if (dl >= 0) {
            double gw = 1 + 6 * lit * lit; int b = bay(x, y);
            if (lit < 0.04 || dl > gw + 1.2) continue;
            if (dl < gw * 0.45 || (dl < gw * 0.6 && b < 8)) put(x, y, PLANET[4]);
            else if (dl < gw || b < 4) put(x, y, PLANET[5]);
        } else if (dl > -1) {
            int near = abs(x - sunX);
            put(x, y, near <= sunR * 2.5 ? PLANET[0] : near <= sunR * 5 ? PLANET[1] : PLANET[lit > 0.78 ? 1 : lit > 0.5 ? 2 : lit > 0.25 ? 3 : lit > 0.06 ? 4 : 12]);
        } else {
            double d = -dl, cr = 1 + 11 * lit; int c, b = bay(x, y);
            if (d < cr * 0.45) c = hash((x + rnd5(d * 3)) >> 3, (int)floor(d / 2)) < 0.45 ? 6 : 7;
            else if (d < cr * 0.7) c = b < 8 ? 7 : 8;
            else if (d < cr) c = 8;
            else if (d < cr + 3) c = b < 8 ? 8 : 9;
            else if (d < cr + 8) c = 9;
            else if (d < cr + 10) c = b < 8 ? 9 : 10;
            else if (d < cr + 22) c = 10;
            else if (d < cr + 24) c = b < 8 ? 10 : 11;
            else c = 11;
            put(x, y, PLANET[c]);
        }
    }
    /* the sun, just risen over the edge: its disc and a two-step halo, above the edge only */
    for (int y = (int)floor(yE - sunR - 6); y <= yE + 1; y++) for (int x = sunX - sunR - 6; x <= sunX + sunR + 6; x++) {
        if (x < 0 || y < 0 || x >= W || y >= H || edge(x, y) < -0.5) continue;
        double dx = x - sunX, dy = y + 0.5 - yE, ds = sqrt(dx * dx + dy * dy); int b = bay(x, y);
        if (ds <= sunR) put(x, y, PLANET[0]);
        else if (ds <= sunR + 1.6 || (ds <= sunR + 3.2 && b < 8)) put(x, y, PLANET[1]);
        else if (ds <= sunR + 5 && b < 4) put(x, y, PLANET[2]);
    }
    /* the station: a mask first (1 hull, 2 solar panel, 3 its seams, 4 window, 5 window dim, 6 the beacon), then its colours */
    M = calloc(1, W * H);
    if (!M) return;
    int cx = gx, sw = rnd5(u * 0.03), mw = rnd5(u * 0.08), lw = rnd5(u * 0.06);
    if (mw < 2) mw = 2;
    if (lw < 1) lw = 1;
    mr(cx - sw, cy - u * 0.42, cx + sw, cy + u * 0.36, 1);                         /* the spine */
    mr(cx, cy - u * 0.56, cx, cy - u * 0.42, 1);                                   /* the mast */
    mr(cx - mw, cy - u * 0.37, cx + mw, cy - u * 0.17, 1);                         /* the upper module, with a cap */
    mr(cx - mw + 1, cy - u * 0.41, cx + mw - 1, cy - u * 0.37, 1);
    int wy0 = rnd5(cy - u * 0.33), wy1 = rnd5(cy - u * 0.25); if (wy1 < wy0 + 2) wy1 = wy0 + 2;
    int wyM = rnd5((wy0 + wy1) / 2.0);
    mr(cx - u * 0.16, wyM, cx + u * 0.16, wyM, 1);                                 /* the wings' strut */
    for (int sd = -1; sd <= 1; sd += 2) {                                          /* the solar wings, with seams every third column */
        int xa = rnd5(cx + sd * u * 0.17), xb = rnd5(cx + sd * u * 0.46), lo = xa < xb ? xa : xb, hi = xa < xb ? xb : xa;
        for (int y = wy0; y <= wy1; y++) for (int x = lo; x <= hi; x++) m1(x, y, (x - cx) % 3 == 0 || y == wyM ? 3 : 2);
    }
    double hx = u * 0.17, hy = dmax(2, u * 0.085);                                 /* the hub */
    for (int y = (int)floor(cy - hy); y <= (int)ceil(cy + hy); y++) for (int x = (int)floor(cx - hx); x <= (int)ceil(cx + hx); x++) {
        double a = (x - cx) / hx, b = (y - cy) / hy; if (a * a + b * b <= 1) m1(x, y, 1);
    }
    double rx = u * 0.5, ry = dmax(3, u * 0.13), rt = dmax(2, u * 0.065); int ryc = cy + rnd5(u * 0.02);   /* the ring, tipped toward us */
    for (int y = (int)floor(ryc - ry - 1); y <= (int)ceil(ryc + ry + 1); y++) for (int x = (int)floor(cx - rx - 1); x <= (int)ceil(cx + rx + 1); x++) {
        double a = (x - cx) / rx, b = (y - ryc) / ry, c = (x - cx) / (rx - rt), d = (y - ryc) / dmax(1, ry - rt * 0.55);
        if (a * a + b * b <= 1 && c * c + d * d > 1) m1(x, y, 1);
    }
    mr(cx - rx + rt, ryc, cx + rx - rt, ryc, 1);                                   /* its spokes */
    mr(cx - lw, cy + u * 0.08, cx + lw, cy + u * 0.22, 1);                         /* the lower module, and the spire under it */
    for (int y = rnd5(cy + u * 0.22); y <= rnd5(cy + u * 0.4); y++) { double hw = lw * (1 - (y - (cy + u * 0.22)) / (u * 0.18)); mr(cx - hw, y, cx + hw, y, 1); }
    int ay = rnd5(cy + u * 0.29), ax = rnd5(u * 0.13);                             /* the docking arm and its two berths */
    mr(cx - ax, ay, cx + ax, ay, 1); mr(cx - ax - 1, ay - 1, cx - ax, ay + 1, 1); mr(cx + ax, ay - 1, cx + ax + 1, ay + 1, 1);
    /* windows: a row round the hub, a few along the ring's near side and on the upper module */
    short wins[96][2]; int nw = 0;
    #define WIN(a, b) do { if (nw < 96) { wins[nw][0] = (short)(a); wins[nw++][1] = (short)(b); } } while (0)
    for (int x = rnd5(cx - hx + 2); x <= cx + hx - 2; x += 2) if (abs(x - cx) > sw) WIN(x, cy + 1);
    int nr = rnd5(rx / 4); if (nr < 3) nr = 3;
    for (int k = 1; k < nr; k++) { double a = 3.141592653589793 * (0.12 + 0.76 * k / nr); WIN(rnd5(cx + (rx - rt / 2) * cos(a)), rnd5(ryc + (ry - rt * 0.3) * sin(a))); }
    WIN(cx - mw + 1, rnd5(cy - u * 0.3)); WIN(cx + mw - 1, rnd5(cy - u * 0.24));
    seed = 17;
    for (int i = 0; i < nw; i++) {
        int x = wins[i][0], y = wins[i][1];
        if (x < 0 || y < 0 || x >= W || y >= H || M[y * W + x] != 1) continue;
        int on = rnd() < 0.8; m1(x, y, on ? 4 : 5);
        if (on && L.nWindows < 64) { L.windows[L.nWindows][0] = (short)x; L.windows[L.nWindows++][1] = (short)y; }
    }
    L.beacon[0] = cx; L.beacon[1] = rnd5(cy - u * 0.56) - 1; m1(L.beacon[0], L.beacon[1], 6);
    /* colours: dark against the sky, lit along the edges that face the sun below it */
    for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) {
        int v = M[y * W + x], c = 0;
        if (!v) continue;
        if (v == 2) c = 5; else if (v == 3) c = 6; else if (v == 4) c = 2; else if (v == 5) c = 3; else if (v == 6) c = 4;
        else {
            int below = y + 1 >= H || !M[(y + 1) * W + x], toSun = x + 1 < W && !M[y * W + x + 1] && y > cy - u * 0.2;
            if (below || toSun) c = 1;
        }
        put(x, y, STATION[c]);
    }
    /* the ship's way across: high over the station, coming down a little */
    int s0 = rnd5(bh * 0.06), s1 = rnd5(bh * 0.12);
    L.ship[0] = by + (s0 < 2 ? 2 : s0); L.ship[1] = by + (s1 < 4 ? 4 : s1);
    free(M); M = NULL;
}
static void dot(int x, int y, const uint8_t *c) { if (x >= 0 && y >= 0 && x < W && y < H) cv_plot(x, y, c565(c)); }
void scene_draw(int t, int bx, int by, int bw, int bh) {
    if (!still) still = malloc(W * H * 2);
    if (!still) { rect(0, 0, W, H, 0x080818); return; }
    if (!have || kb[0] != bx || kb[1] != by || kb[2] != bw || kb[3] != bh) { build(bx, by, bw, bh); have = 1; kb[0] = bx; kb[1] = by; kb[2] = bw; kb[3] = bh; }
    blitRaw(still, W, W, H, 0, 0);
    int f = t >> 1;                                                 /* the scene's frames: 10 a second */
    /* a star twinkling, one at a time: brighter, a small cross at its peak, then back */
    if (L.nStars) {
        const short *st = L.stars[(int)floor(hash(f / 12, 7) * L.nStars)]; int ph = f % 12;
        if (ph < 8) {
            dot(st[0], st[1], SP_STAR[ph < 2 || ph > 5 ? 1 : 2]);
            if (ph >= 3 && ph <= 4) { dot(st[0] - 1, st[1], SP_STAR[0]); dot(st[0] + 1, st[1], SP_STAR[0]); dot(st[0], st[1] - 1, SP_STAR[0]); dot(st[0], st[1] + 1, SP_STAR[0]); }
        }
    }
    /* the mast's beacon: on for half a second in every two and a half */
    int bp = f % 25;
    if (bp < 5) dot(L.beacon[0], L.beacon[1], SP_BEACON[bp == 2 ? 1 : 0]);
    /* a window going dim now and then */
    if (L.nWindows && f % 70 < 30) { const short *w = L.windows[(int)floor(hash(f / 70, 11) * L.nWindows)]; dot(w[0], w[1], SP_WINDOW); }
    /* a ship's lights crossing slowly, right to left, once every 72 seconds (42 of them crossing) */
    int sp = f % 720;
    if (sp < 420) {
        double p = sp / 420.0; int sx = rnd5(W + 10 - p * (W + 24)), sy = rnd5(L.ship[0] + p * (L.ship[1] - L.ship[0]));
        static const int8_t Q[7][2] = { { 1, 0 }, { 2, 0 }, { 3, 0 }, { 2, -1 }, { 3, -1 }, { 2, 1 }, { 3, 1 } };
        for (int i = 0; i < 7; i++) dot(sx + Q[i][0], sy + Q[i][1], SP_SHIP[0]);
        dot(sx + 4, sy, SP_SHIP[4]); if (f & 1) dot(sx + 5, sy, SP_SHIP[5]);
        dot(sx + 3, sy - 2, SP_SHIP[2]); dot(sx + 3, sy + 2, SP_SHIP[3]);
        if (f % 12 < 2) dot(sx, sy, SP_SHIP[1]);
    }
}
