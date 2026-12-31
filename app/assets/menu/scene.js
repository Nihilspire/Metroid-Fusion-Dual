/* scene.js - the launcher's backdrop for Fusion Dual 0.12 (DUAL PLAYBOOK 05 "Launcher: the pixel-scene backdrop").
 * The user's pick, "Station over SR388": the research station seen from far off, a silhouette against the lit curve of
 * the planet below it, the sun just rising over the planet's edge behind the station; stars; now and then a ship's lights
 * crossing slowly. Drawn here from scratch: nothing taken or traced from the game.
 * GBA limits: every colour a 15-bit one (5 bits a channel, widened as the hardware shows it: v << 3 | v >> 2). The still
 * layer uses background palettes of at most 15 colours (BG), what moves sprite palettes (SP). Hard pixels, no smoothing
 * or alpha; dither only where two shades meet.
 *   MFScene.draw(ctx, W, H, t, box)   ctx: the menu's canvas in game pixels (W x H); t: the menu's tick (20 a second; the
 *   scene moves at 10); box {x, y, w, h}: where the station and the sunrise go (menu.js keeps it clear of the menu).
 * The still layer is made once per size and box; the moving parts are drawn over it at each call. */
(function () {
  'use strict';
  // The background palettes, [r, g, b] 0-31 each
  var BG = {
    sky: [[0, 0, 3], [1, 1, 4], [1, 1, 5], [2, 2, 6], [2, 2, 7], [3, 3, 9], [3, 4, 10], [4, 6, 12],   // 8 bands, far to near the planet
          [12, 13, 18], [20, 22, 28], [30, 30, 31]],                                               // stars: dim, pale, white
    planet: [[31, 31, 26], [28, 31, 20], [22, 29, 16], [14, 24, 17], [9, 17, 18], [6, 11, 15],      // the sun; the edge lit near it, green, teal; the air's glow, inner and outer
             [15, 17, 9], [10, 12, 7], [6, 8, 6], [3, 5, 5], [2, 3, 4], [1, 2, 3], [4, 8, 11]],    // the lit face: cloud, ground; dusk; night 1-3; the edge far from the sun
    station: [[1, 1, 3], [9, 16, 15], [31, 26, 12], [22, 15, 6], [12, 3, 3], [5, 8, 14], [8, 12, 20]]
    //        hull       lit edge     window lit    window dim   beacon off  solar panel, its seams
  };
  var SP = {
    star: [[12, 13, 18], [20, 22, 28], [30, 30, 31]],                                  // a star twinkling
    ship: [[2, 2, 5], [30, 30, 31], [29, 6, 4], [8, 28, 10], [12, 20, 31], [7, 12, 26]],   // hull; strobe, port, starboard; engine, its trail
    beacon: [[29, 6, 4], [31, 20, 16]],                                                 // the mast's light, its core
    window: [[10, 7, 4]]                                                                // a window going dim
  };
  function c8(v) { return v << 3 | v >> 2; }
  function abgr(c) { return (0xFF000000 | c8(c[2]) << 16 | c8(c[1]) << 8 | c8(c[0])) >>> 0; }
  var CSS = {};
  function css(c) { var k = c.join(','); return CSS[k] || (CSS[k] = 'rgb(' + c8(c[0]) + ',' + c8(c[1]) + ',' + c8(c[2]) + ')'); }
  var BAYER = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5];
  function bay(x, y) { return BAYER[(y & 3) * 4 + (x & 3)]; }
  var seed = 1;
  function rnd() { seed = (seed * 1103515245 + 12345) & 0x7fffffff; return seed / 0x7fffffff; }
  function hash(x, y) { var h = (x * 374761393 + y * 668265263) | 0; h = (h ^ (h >>> 13)) * 1274126177 | 0; return ((h ^ (h >>> 16)) >>> 0) / 4294967296; }

  var SKY = 1, STAR = 2, AIR = 3, EDGE = 4, PLANET = 5, SUN = 6, STATION = 7;
  var still = null, key = '', L = null;

  function build(W, H, box) {
    var N = W * H, px = new Uint32Array(N), what = new Uint8Array(N);
    var S = BG.sky, P = BG.planet, T = BG.station;
    function put(x, y, c, w) { if (x >= 0 && y >= 0 && x < W && y < H) { px[y * W + x] = abgr(c); what[y * W + x] = w; } }
    // the station's size and place (it spans 0.57 u above its hub to 0.4 u below), the planet's edge just under the hub, so the station's
    // lower half is in front of the sunlit crescent and the upper against the sky, and the sun rising behind it, just right of the spine
    var u = Math.round(Math.max(16, Math.min(60, (box.h - 2) / 0.98, box.w * 0.55)));
    var gx = Math.round(box.x + box.w / 2), cy = Math.round(box.y + 1 + u * 0.57 + Math.max(0, box.h - 2 - u * 0.98) * 0.5);
    var y0 = Math.round(cy + u * 0.1);
    var R = Math.round(Math.max(W, H) * 1.3 + 60), pcx = gx + 0.5, pcy = y0 + R;
    var sunX = Math.round(gx + Math.max(3, u * 0.15)), sunR = Math.max(2, Math.round(u * 0.07));
    var spread = Math.max(40, Math.min(W * 0.6, box.w * 0.9));        // how far along the edge the sunlight reaches
    var yE = pcy - Math.sqrt(R * R - Math.pow(sunX + 0.5 - pcx, 2));   // the edge's height under the sun
    L = { W: W, H: H, box: box, u: u, gx: gx, y0: y0, cy: cy, R: R, sunX: sunX, sunY: yE, sunR: sunR, stars: [], windows: [], what: what };
    function edge(x, y) { return Math.hypot(x + 0.5 - pcx, y + 0.5 - pcy) - R; }   // < 0 on the planet

    // the sky: eight flat bands following the planet's curve, lighter near it, each meeting the next in short dithered steps
    var span = Math.max(24, y0 - 2);
    for (var y = 0; y < H; y++) for (var x = 0; x < W; x++) {
      var t = Math.min(7.999, Math.max(0, edge(x, y)) / span * 8), i = Math.floor(t), f = t - i, th = f < 0.7 ? 0 : f < 0.8 ? 4 : f < 0.9 ? 8 : 12;
      px[y * W + x] = abgr(S[7 - (bay(x, y) < th ? Math.min(7, i + 1) : i)]); what[y * W + x] = SKY;
    }
    // stars: many, dimmer near the planet's glow, none on it or behind the station
    seed = 388;
    var nStars = Math.round(W * H / 55);
    for (var s = 0; s < nStars; s++) {
      var sx = Math.floor(rnd() * W), sy = Math.floor(rnd() * H), r0 = rnd(), dl = edge(sx, sy);
      if (dl < 9 || rnd() < 10 / dl) continue;
      if (Math.abs(sx - gx) < u * 0.62 && sy > cy - u * 0.66 && sy < cy + u * 0.45) continue;
      var sc = r0 < 0.62 ? 8 : r0 < 0.9 ? 9 : 10;
      put(sx, sy, S[sc], STAR);
      if (sc > 8) L.stars.push([sx, sy]);
    }
    // the planet: the air's glow over its edge, widest by the sun; the edge itself; the face, a sunlit crescent of cloud
    // and ground near the edge, then dusk, then the night side
    for (y = Math.max(0, y0 - 10); y < H; y++) for (x = 0; x < W; x++) {
      dl = edge(x, y);
      var lit = Math.max(0, 1 - Math.abs(x + 0.5 - sunX) / spread);
      if (dl >= 0) {
        var gw = 1 + 6 * lit * lit, b = bay(x, y);
        if (lit < 0.04 || dl > gw + 1.2) continue;
        if (dl < gw * 0.45 || (dl < gw * 0.6 && b < 8)) put(x, y, P[4], AIR);
        else if (dl < gw || b < 4) put(x, y, P[5], AIR);
      } else if (dl > -1) {
        var near = Math.abs(x - sunX);
        put(x, y, near <= sunR * 2.5 ? P[0] : near <= sunR * 5 ? P[1] : P[lit > 0.78 ? 1 : lit > 0.5 ? 2 : lit > 0.25 ? 3 : lit > 0.06 ? 4 : 12], EDGE);
      } else {
        var d = -dl, cr = 1 + 11 * lit, c, bb = bay(x, y);
        if (d < cr * 0.45) c = hash((x + Math.round(d * 3)) >> 3, Math.floor(d / 2)) < 0.45 ? P[6] : P[7];
        else if (d < cr * 0.7) c = bb < 8 ? P[7] : P[8];
        else if (d < cr) c = P[8];
        else if (d < cr + 3) c = bb < 8 ? P[8] : P[9];
        else if (d < cr + 8) c = P[9];
        else if (d < cr + 10) c = bb < 8 ? P[9] : P[10];
        else if (d < cr + 22) c = P[10];
        else if (d < cr + 24) c = bb < 8 ? P[10] : P[11];
        else c = P[11];
        put(x, y, c, PLANET);
      }
    }
    // the sun, just risen over the edge: its disc and a two-step halo, above the edge only
    for (y = Math.floor(yE - sunR - 6); y <= yE + 1; y++) for (x = sunX - sunR - 6; x <= sunX + sunR + 6; x++) {
      if (x < 0 || y < 0 || x >= W || y >= H || edge(x, y) < -0.5) continue;
      var ds = Math.hypot(x + 0.5 - (sunX + 0.5), y + 0.5 - yE), bs = bay(x, y);
      if (ds <= sunR) put(x, y, P[0], SUN);
      else if (ds <= sunR + 1.6 || (ds <= sunR + 3.2 && bs < 8)) put(x, y, P[1], SUN);
      else if (ds <= sunR + 5 && bs < 4) put(x, y, P[2], SUN);
    }

    // the station: a mask first (1 hull, 2 solar panel, 3 its seams, 4 window, 5 window dim, 6 the beacon), then its colours
    var M = new Uint8Array(N);
    function m(xx, yy, v) { xx = Math.round(xx); yy = Math.round(yy); if (xx >= 0 && yy >= 0 && xx < W && yy < H) M[yy * W + xx] = v; }
    function rect(xa, ya, xb, yb, v) { for (var yy = Math.round(ya); yy <= Math.round(yb); yy++) for (var xx = Math.round(xa); xx <= Math.round(xb); xx++) m(xx, yy, v); }
    var cx = gx, sw = Math.max(0, Math.round(u * 0.03)), mw = Math.max(2, Math.round(u * 0.08)), lw = Math.max(1, Math.round(u * 0.06));
    rect(cx - sw, cy - u * 0.42, cx + sw, cy + u * 0.36, 1);                       // the spine
    rect(cx, cy - u * 0.56, cx, cy - u * 0.42, 1);                                 // the mast
    rect(cx - mw, cy - u * 0.37, cx + mw, cy - u * 0.17, 1);                       // the upper module, with a cap
    rect(cx - mw + 1, cy - u * 0.41, cx + mw - 1, cy - u * 0.37, 1);
    var wy0 = Math.round(cy - u * 0.33), wy1 = Math.max(wy0 + 2, Math.round(cy - u * 0.25)), wyM = Math.round((wy0 + wy1) / 2);
    rect(cx - u * 0.16, wyM, cx + u * 0.16, wyM, 1);                               // the wings' strut
    [-1, 1].forEach(function (sd) {                                                // the solar wings, with seams every third column
      var xa = Math.round(cx + sd * u * 0.17), xb = Math.round(cx + sd * u * 0.46);
      for (var yy = wy0; yy <= wy1; yy++) for (var xx = Math.min(xa, xb); xx <= Math.max(xa, xb); xx++) m(xx, yy, (xx - cx) % 3 === 0 || yy === wyM ? 3 : 2);
    });
    var hx = u * 0.17, hy = Math.max(2, u * 0.085);                                // the hub
    for (y = Math.floor(cy - hy); y <= Math.ceil(cy + hy); y++) for (x = Math.floor(cx - hx); x <= Math.ceil(cx + hx); x++)
      if (Math.pow((x - cx) / hx, 2) + Math.pow((y - cy) / hy, 2) <= 1) m(x, y, 1);
    var rx = u * 0.5, ry = Math.max(3, u * 0.13), rt = Math.max(2, u * 0.065), ryc = cy + Math.round(u * 0.02);   // the ring, tipped toward us
    for (y = Math.floor(ryc - ry - 1); y <= Math.ceil(ryc + ry + 1); y++) for (x = Math.floor(cx - rx - 1); x <= Math.ceil(cx + rx + 1); x++) {
      var eo = Math.pow((x - cx) / rx, 2) + Math.pow((y - ryc) / ry, 2), ei = Math.pow((x - cx) / (rx - rt), 2) + Math.pow((y - ryc) / Math.max(1, ry - rt * 0.55), 2);
      if (eo <= 1 && ei > 1) m(x, y, 1);
    }
    rect(cx - rx + rt, ryc, cx + rx - rt, ryc, 1);                                 // its spokes
    rect(cx - lw, cy + u * 0.08, cx + lw, cy + u * 0.22, 1);                       // the lower module, and the spire under it
    for (y = Math.round(cy + u * 0.22); y <= Math.round(cy + u * 0.4); y++) { var hw = lw * (1 - (y - (cy + u * 0.22)) / (u * 0.18)); rect(cx - hw, y, cx + hw, y, 1); }
    var ay = Math.round(cy + u * 0.29), ax = Math.round(u * 0.13);                 // the docking arm and its two berths
    rect(cx - ax, ay, cx + ax, ay, 1); rect(cx - ax - 1, ay - 1, cx - ax, ay + 1, 1); rect(cx + ax, ay - 1, cx + ax + 1, ay + 1, 1);
    // windows: a row round the hub, a few along the ring's near side and on the upper module
    var wins = [];
    for (x = Math.round(cx - hx + 2); x <= cx + hx - 2; x += 2) if (Math.abs(x - cx) > sw) wins.push([x, cy + 1]);
    var nr = Math.max(3, Math.round(rx / 4));
    for (var k = 1; k < nr; k++) { var a = Math.PI * (0.12 + 0.76 * k / nr); wins.push([Math.round(cx + (rx - rt / 2) * Math.cos(a)), Math.round(ryc + (ry - rt * 0.3) * Math.sin(a))]); }
    wins.push([cx - mw + 1, Math.round(cy - u * 0.3)], [cx + mw - 1, Math.round(cy - u * 0.24)]);
    seed = 17;
    wins.forEach(function (w) { if (M[w[1] * W + w[0]] === 1) { var on = rnd() < 0.8; m(w[0], w[1], on ? 4 : 5); if (on) L.windows.push(w); } });
    var bx = cx, byy = Math.round(cy - u * 0.56) - 1; m(bx, byy, 6); L.beacon = [bx, byy];
    // colours: dark against the sky, lit along the edges that face the sun below it
    var x0 = W, x1 = -1, top = H, base = -1;
    for (y = 0; y < H; y++) for (x = 0; x < W; x++) {
      var v = M[y * W + x];
      if (!v) continue;
      if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < top) top = y; if (y > base) base = y;
      var col = T[0];
      if (v === 2) col = T[5]; else if (v === 3) col = T[6]; else if (v === 4) col = T[2]; else if (v === 5) col = T[3]; else if (v === 6) col = T[4];
      else {
        var below = y + 1 >= H || !M[(y + 1) * W + x], toSun = x + 1 < W && !M[y * W + x + 1] && y > cy - u * 0.2;
        if (below || toSun) col = T[1];
      }
      put(x, y, col, STATION);
    }
    L.station = { x0: x0, x1: x1, top: top, base: base };
    // the ship's way across: high over the station, coming down a little
    L.ship = [box.y + Math.max(2, Math.round(box.h * 0.06)), box.y + Math.max(4, Math.round(box.h * 0.12))];
    var cv = document.createElement('canvas'); cv.width = W; cv.height = H;
    var cc = cv.getContext('2d'), id = cc.createImageData(W, H);
    new Uint32Array(id.data.buffer).set(px);
    cc.putImageData(id, 0, 0);
    return cv;
  }

  function dot(ctx, x, y, c) { if (x >= 0 && y >= 0 && x < L.W && y < L.H) { ctx.fillStyle = css(c); ctx.fillRect(x, y, 1, 1); } }
  function draw(ctx, W, H, t, box) {
    var k = W + 'x' + H + ':' + box.x + ',' + box.y + ',' + box.w + ',' + box.h;
    if (k !== key || !still) { still = build(W, H, box); key = k; }
    ctx.drawImage(still, 0, 0);
    var f = t >> 1;                                                     // the scene's frames: 10 a second
    // a star twinkling, one at a time: brighter, a small cross at its peak, then back
    if (L.stars.length) {
      var st = L.stars[Math.floor(hash(Math.floor(f / 12), 7) * L.stars.length)], ph = f % 12;
      if (ph < 8) {
        dot(ctx, st[0], st[1], SP.star[ph < 2 || ph > 5 ? 1 : 2]);
        if (ph >= 3 && ph <= 4) { dot(ctx, st[0] - 1, st[1], SP.star[0]); dot(ctx, st[0] + 1, st[1], SP.star[0]); dot(ctx, st[0], st[1] - 1, SP.star[0]); dot(ctx, st[0], st[1] + 1, SP.star[0]); }
      }
    }
    // the mast's beacon: on for half a second in every two and a half
    var bp = f % 25;
    if (bp < 5) { dot(ctx, L.beacon[0], L.beacon[1], SP.beacon[bp === 2 ? 1 : 0]); }
    // a window going dim now and then
    if (L.windows.length && f % 70 < 30) { var w = L.windows[Math.floor(hash(Math.floor(f / 70), 11) * L.windows.length)]; dot(ctx, w[0], w[1], SP.window[0]); }
    // a ship's lights crossing slowly, right to left, once every 72 seconds (42 of them crossing)
    var sp = f % 720;
    if (sp < 420) {
      var p = sp / 420, sx = Math.round(W + 10 - p * (W + 24)), sy = Math.round(L.ship[0] + p * (L.ship[1] - L.ship[0])), C = SP.ship;
      [[1, 0], [2, 0], [3, 0], [2, -1], [3, -1], [2, 1], [3, 1]].forEach(function (q) { dot(ctx, sx + q[0], sy + q[1], C[0]); });
      dot(ctx, sx + 4, sy, C[4]); if (f & 1) dot(ctx, sx + 5, sy, C[5]);
      dot(ctx, sx + 3, sy - 2, C[2]); dot(ctx, sx + 3, sy + 2, C[3]);
      if (f % 12 < 2) dot(ctx, sx, sy, C[1]);
    }
  }
  function plan() {
    return { u: L.u, edge: L.y0, sun: { x: L.sunX, y: L.sunY, r: L.sunR }, station: L.station, beacon: L.beacon, windows: L.windows.length,
             stars: L.stars.length, ship: L.ship, W: L.W, H: L.H };
  }
  window.MFScene = { BG: BG, SP: SP, draw: draw, _still: function () { return still; }, _plan: plan };
})();
