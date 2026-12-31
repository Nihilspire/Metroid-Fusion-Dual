/* fuskit.js - draws the title screen captured on first start (native/extract.c) as the launcher's backdrop.
 * File: "FUKT" u32 version, then IO 0x60 | PAL 0x400 | VRAM 0x18000 | OAM 0x400. Composited here: BG0, BG1 and sprites by priority. */
(function (root) {
  'use strict';
  var K = { ok: false }, pic = null, logo = null, IO = 8, PAL = IO + 0x60, VRAM = PAL + 0x400, OAM = VRAM + 0x18000;
  var SIZES = [[8, 8], [16, 16], [32, 32], [64, 64], [16, 8], [32, 8], [32, 16], [64, 32], [8, 16], [8, 32], [16, 32], [32, 64]];
  K.load = function (b) {
    if (b.length < OAM + 0x400 || b[0] !== 0x46 || b[1] !== 0x55 || b[2] !== 0x4B || b[3] !== 0x54) return;
    var u16 = function (o) { return b[o] | b[o + 1] << 8; };
    var col = function (i) { var c = u16(PAL + i * 2), r = c & 31, g = (c >> 5) & 31, bl = (c >> 10) & 31; return [r << 3 | r >> 2, g << 3 | g >> 2, bl << 3 | bl >> 2]; };
    pic = document.createElement('canvas'); pic.width = 240; pic.height = 160;
    var x = pic.getContext('2d'), id = x.createImageData(240, 160), d = id.data;
    var bg0 = col(0);
    for (var i = 0; i < 240 * 160; i++) { d[i * 4] = bg0[0]; d[i * 4 + 1] = bg0[1]; d[i * 4 + 2] = bg0[2]; d[i * 4 + 3] = 255; }
    var disp = u16(IO);
    function plot(px, py, c) { if (px < 0 || py < 0 || px >= 240 || py >= 160) return; var k = (py * 240 + px) * 4; d[k] = c[0]; d[k + 1] = c[1]; d[k + 2] = c[2]; }
    function bg(n) {
      var cnt = u16(IO + 8 + n * 2), sb = (cnt >> 8) & 31, cb = (cnt >> 2) & 3, hof = u16(IO + 0x10 + n * 4) & 511, vof = u16(IO + 0x12 + n * 4) & 511;
      var wide = cnt & 0x4000, tall = cnt & 0x8000;
      for (var sy = 0; sy < 160; sy++) for (var sx = 0; sx < 240; sx++) {
        var lx = (sx + hof) & (wide ? 511 : 255), ly = (sy + vof) & (tall ? 511 : 255), tx = lx >> 3, ty = ly >> 3, blk = sb;
        if (tx >= 32) { blk++; tx -= 32; }
        if (ty >= 32) { blk += wide ? 2 : 1; ty -= 32; }
        var e = u16(VRAM + blk * 0x800 + (ty * 32 + tx) * 2), px = lx & 7, py = ly & 7;
        if (e & 0x400) px = 7 - px;
        if (e & 0x800) py = 7 - py;
        var v;
        if (cnt & 0x80) { v = b[VRAM + cb * 0x4000 + (e & 0x3FF) * 64 + py * 8 + px]; if (v) plot(sx, sy, col(v)); }
        else { var by = b[VRAM + cb * 0x4000 + (e & 0x3FF) * 32 + py * 4 + (px >> 1)]; v = px & 1 ? by >> 4 : by & 15; if (v) plot(sx, sy, col((e >> 12) * 16 + v)); }
      }
    }
    function obj(prio) {
      var map1d = disp & 0x40;
      for (var s = 127; s >= 0; s--) {
        var o = OAM + s * 8, a0 = u16(o), a1 = u16(o + 2), a2 = u16(o + 4);
        if ((a0 & 0x300) === 0x200 || (a0 >> 14) === 3 || ((a2 >> 10) & 3) !== prio) continue;
        var sz = SIZES[(a0 >> 14) * 4 + (a1 >> 14)], y = a0 & 255, xx = a1 & 511, t0 = a2 & 0x3FF, pal = 16 + (a2 >> 12), hf = !(a0 & 0x100) && (a1 & 0x1000), vf = !(a0 & 0x100) && (a1 & 0x2000);
        if (y >= 160) y -= 256;
        if (xx >= 240) xx -= 512;
        var tw = sz[0] >> 3;
        for (var j = 0; j < sz[1]; j++) for (var i2 = 0; i2 < sz[0]; i2++) {
          var px = hf ? sz[0] - 1 - i2 : i2, py = vf ? sz[1] - 1 - j : j;
          var t = map1d ? t0 + (py >> 3) * tw + (px >> 3) : t0 + (py >> 3) * 32 + (px >> 3);
          var by = b[VRAM + 0x10000 + (t & 0x3FF) * 32 + (py & 7) * 4 + ((px & 7) >> 1)], v = px & 1 ? by >> 4 : by & 15;
          if (v) plot(xx + i2, y + j, col(pal * 16 + v));
        }
      }
    }
    for (var p = 3; p >= 0; p--) {
      for (var n = 3; n >= 0; n--) if ((disp & (0x100 << n)) && (u16(IO + 8 + n * 2) & 3) === p) bg(n);
      if (disp & 0x1000) obj(p);
    }
    x.putImageData(id, 0, 0);
    // 0.12: the logo alone, for the Link page's quiet screen (Dual Playbook 05). On Fusion's title it is a layer of its own (BG1; BG3 is the
    // space behind it, the sprites PRESS START and the copyright). Each shown layer is drawn on its own over nothing, and the one that covers
    // the least, but some, is the logo; it is cut to its ink.
    logo = null;
    var best = null;
    for (n = 0; n < 4; n++) {
      if (!(disp & (0x100 << n))) continue;
      for (i = 0; i < d.length; i++) d[i] = 0;
      plot = function (px, py, c) { if (px < 0 || py < 0 || px >= 240 || py >= 160) return; var k = (py * 240 + px) * 4; d[k] = c[0]; d[k + 1] = c[1]; d[k + 2] = c[2]; d[k + 3] = 255; };
      bg(n);
      var cnt = 0, x0 = 240, y0 = 160, x1 = -1, y1 = -1;
      for (var yy = 0; yy < 160; yy++) for (var xx = 0; xx < 240; xx++) if (d[(yy * 240 + xx) * 4 + 3]) { cnt++; if (xx < x0) x0 = xx; if (xx > x1) x1 = xx; if (yy < y0) y0 = yy; if (yy > y1) y1 = yy; }
      if (cnt >= 400 && cnt < 240 * 160 * 0.7 && (!best || cnt < best.cnt)) best = { cnt: cnt, x: x0, y: y0, w: x1 - x0 + 1, h: y1 - y0 + 1, data: new Uint8ClampedArray(d) };
    }
    if (best) {
      var lc = document.createElement('canvas'); lc.width = best.w; lc.height = best.h;
      var lx = lc.getContext('2d'), li = lx.createImageData(best.w, best.h);
      for (yy = 0; yy < best.h; yy++) for (xx = 0; xx < best.w; xx++) {
        var s = ((yy + best.y) * 240 + xx + best.x) * 4, t = (yy * best.w + xx) * 4;
        li.data[t] = best.data[s]; li.data[t + 1] = best.data[s + 1]; li.data[t + 2] = best.data[s + 2]; li.data[t + 3] = best.data[s + 3];
      }
      lx.putImageData(li, 0, 0);
      logo = { cv: lc, x: best.x, y: best.y, w: best.w, h: best.h };
    }
    K.ok = true;
  };
  /** The title screen itself (240 x 160): a save state with no picture shows it, dimmed. */
  K.pic = function () { return K.ok ? pic : null; };
  /** The title's logo cut to its ink (0.12): { cv, x, y, w, h }, x and y where it sat on the title screen; null if none. */
  K.logo = function () { return K.ok ? logo : null; };
  K.backdrop = function (ctx, W, H) {
    var s = Math.max(W / 240, H / 160), w = Math.round(240 * s), h = Math.round(160 * s);
    ctx.drawImage(pic, (W - w) >> 1, (H - h) >> 1, w, h);
  };
  root.FuKit = K;
})(this);
