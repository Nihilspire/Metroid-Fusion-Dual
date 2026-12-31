/* fusgfx.js - Metroid Fusion's own graphics, read from the player's ROM: the pause computer's tiles, palettes and tile maps, the map
 * tiles and sector maps, and its small capitals. Nothing here ships with the app.
 *   FG.init(romFn)   romFn(off, len) -> base64 (Native.rom / Host.rom)
 *   FG.text / textR / textC / width   the pause screen's font in any colour
 *   FG.status, FG.outline             the status screen and the map screen's silver frame as 240x160 canvases
 *   FG.obj(ctx, tile, w, h, row, x, y)   pieces of the pause screen's sprite sheet
 *   FG.minimap(area), FG.room(area, n)   the sector's map as the game stores it, a room's place on it */
(function (root) {
  'use strict';
  var FG = { ok: false }, rom = null;
  // The Europe ROM's. The USA one (0.31, game code AMTE) has the same data 0x65C earlier, its tables of pointers 0x834: FG.init sets R by the ROM
  var R0 = { BG_GFX: 0x56A8B0, NAV_GFX: 0x56CEC4, OBJ_GFX: 0x56FD78, MAP_TILES: 0x562604, MAP_PAL: 0x565E04, BG_PAL: 0x565E64, NAV_PAL: 0x566004,
                   OBJ_PAL: 0x5661A4, OUTLINE_MAP: 0x574758, STATUS_MAP: 0x574F08, NAV_MAP: 0x5753A4, MINIMAPS: 0x79C690, ROOMS: 0x79C0F0, EVENTS: 0x5760BC, TANKS: 0x5765E4,
                   SPRITESETS: 0x79B60C };   // sSpritesetPointers: found in this ROM by the spacing of the decomp's 130 pointers
  var R = FG.R = {}, TABLES = { MINIMAPS: 1, ROOMS: 1, SPRITESETS: 1 };
  FG.b64 = function (s) { var b = atob(s || ''), a = new Uint8Array(b.length); for (var i = 0; i < b.length; i++) a[i] = b.charCodeAt(i); return a; };
  function u16(b, o) { return b[o] | b[o + 1] << 8; }
  function u32(b, o) { return (b[o] | b[o + 1] << 8 | b[o + 2] << 16 | b[o + 3] << 24) >>> 0; }
  FG.u16 = u16; FG.u32 = u32;
  function get(off, len) { return FG.b64(rom(off, len)); }
  FG.bytes = get;
  /* GBA LZ77 */
  function lz(off, maxIn) {
    var s = get(off, maxIn || 0x4000);
    if (s[0] !== 0x10) return null;
    var n = s[1] | s[2] << 8 | s[3] << 16, o = 0, p = 4, out = new Uint8Array(n);
    while (o < n && p < s.length) {
      var f = s[p++];
      for (var i = 0; i < 8 && o < n; i++, f <<= 1) {
        if (f & 0x80) {
          var v = s[p] << 8 | s[p + 1]; p += 2;
          var c = (v >> 12) + 3, d = (v & 0xFFF) + 1;
          for (var k = 0; k < c && o < n; k++, o++) out[o] = o >= d ? out[o - d] : 0;
        } else out[o++] = s[p++];
      }
    }
    return out;
  }
  FG.lz = lz;
  FG.rgb = function (c) { var r = c & 31, g = (c >> 5) & 31, b = (c >> 10) & 31; return [r << 3 | r >> 2, g << 3 | g >> 2, b << 3 | b >> 2]; };
  FG.css = function (c) { var v = FG.rgb(c); return 'rgb(' + v[0] + ',' + v[1] + ',' + v[2] + ')'; };
  function canvas(w, h) { var c = document.createElement('canvas'); c.width = w; c.height = h; return c; }
  FG.canvas = canvas;

  /** Draws a 4bpp tile into an ImageData. pal: Uint8Array of RGB triples by colour index; clear pixels are left alone. */
  function tile(d, W, gfx, t, palOff, x, y, hf, vf, palRgb) {
    for (var j = 0; j < 8; j++) {
      var sy = vf ? 7 - j : j;
      for (var i = 0; i < 8; i++) {
        var sx = hf ? 7 - i : i, b = gfx[t * 32 + sy * 4 + (sx >> 1)], v = sx & 1 ? b >> 4 : b & 15;
        if (!v) continue;
        var c = palRgb[palOff + v], k = ((y + j) * W + x + i) * 4;
        d[k] = c[0]; d[k + 1] = c[1]; d[k + 2] = c[2]; d[k + 3] = 255;
      }
    }
  }
  FG.tile = tile;
  /** A 30x20 tile map (u16 entries) as a 240x160 canvas. */
  function mapCanvas(map, gfx, pal, wT, hT, x0, y0) {
    wT = wT || 30; hT = hT || 20; x0 = x0 || 0; y0 = y0 || 0;
    var c = canvas(wT * 8, hT * 8), x = c.getContext('2d'), id = x.createImageData(c.width, c.height);
    for (var ty = 0; ty < hT; ty++) for (var tx = 0; tx < wT; tx++) {
      var e = u16(map, ((ty + y0) * 32 + tx + x0) * 2), t = e & 0x3FF;
      if (t) tile(id.data, c.width, gfx, t, (e >> 12) * 16, tx * 8, ty * 8, e & 0x400, e & 0x800, pal);
    }
    x.putImageData(id, 0, 0);
    return c;
  }
  FG.mapCanvas = mapCanvas;

  // ---- font: the pause screen's capitals (tiles 96.. A-Z, 128.. 0-9, 138 -, 38 /). 5 pixels tall, proportional.
  var glyphs = {}, inks = {};
  function buildFont(gfx) {
    var add = function (ch, t, top) {
      var rows = [], l = 8, r = -1;
      for (var y = 0; y < 5; y++) {
        var row = [];
        for (var x = 0; x < 8; x++) {
          var b = gfx[t * 32 + (y + top) * 4 + (x >> 1)], v = x & 1 ? b >> 4 : b & 15, on = v === 8;
          row.push(on); if (on) { if (x < l) l = x; if (x > r) r = x; }
        }
        rows.push(row);
      }
      glyphs[ch] = { rows: rows, l: r < 0 ? 0 : l, w: r < 0 ? 3 : r - l + 1 };
    };
    for (var i = 0; i < 26; i++) add(String.fromCharCode(65 + i), 96 + i, 1);
    for (i = 0; i < 10; i++) add(String.fromCharCode(48 + i), 128 + i, 2);
    add('/', 38, 2);
    // a few marks the font doesn't have, in its style
    var hand = { '-': ['000', '000', '111', '000', '000'], '.': ['0', '0', '0', '0', '1'], ':': ['0', '1', '0', '1', '0'], "'": ['1', '1', '0', '0', '0'], '%': ['10001', '00010', '00100', '01000', '10001'],
                 '+': ['000', '010', '111', '010', '000'], '?': ['1110', '0001', '0110', '0000', '0100'], '>': ['100', '010', '001', '010', '100'], '<': ['001', '010', '100', '010', '001'],
                 '^': ['010', '101', '000', '000', '000'], 'v': ['000', '000', '000', '101', '010'], ',': ['0', '0', '0', '1', '1'], '!': ['1', '1', '1', '0', '1'], '=': ['000', '111', '000', '111', '000'],
                 '&': ['01100', '10010', '01101', '10010', '01101'] };
    Object.keys(hand).forEach(function (ch) {
      var h = hand[ch];
      glyphs[ch] = { rows: h.map(function (s) { return s.split('').map(function (c) { return c === '1'; }); }), l: 0, w: h[0].length };
    });
  }
  function sheet(col) {
    var s = inks[col];
    if (s) return s;
    var keys = Object.keys(glyphs), c = canvas(keys.length * 8, 5), x = c.getContext('2d');
    x.fillStyle = col;
    var pos = {};
    keys.forEach(function (k, i) {
      var g = glyphs[k]; pos[k] = i * 8;
      for (var y = 0; y < 5; y++) for (var xx = 0; xx < 8; xx++) if (g.rows[y][xx]) x.fillRect(i * 8 + xx - g.l, y, 1, 1);
    });
    return (inks[col] = { c: c, pos: pos });
  }
  FG.width = function (s) {
    s = String(s).toUpperCase(); var w = 0;
    for (var i = 0; i < s.length; i++) { var g = glyphs[s[i]]; w += (g ? g.w : 3) + 1; }
    return Math.max(0, w - 1);
  };
  FG.text = function (ctx, s, x, y, col, scale) {
    s = String(s).toUpperCase(); col = col || '#fff'; scale = scale || 1;
    x = Math.round(x); y = Math.round(y);
    var sh = sheet(col);
    for (var i = 0; i < s.length; i++) {
      var g = glyphs[s[i]];
      if (!g) { x += 4 * scale; continue; }
      ctx.drawImage(sh.c, sh.pos[s[i]], 0, g.w, 5, x, y, g.w * scale, 5 * scale);
      x += (g.w + 1) * scale;
    }
    return x;
  };
  FG.textR = function (ctx, s, rx, y, col, scale) { FG.text(ctx, s, rx - FG.width(s) * (scale || 1), y, col, scale); };
  FG.textC = function (ctx, s, cx, y, col, scale) { FG.text(ctx, s, cx - Math.floor(FG.width(s) * (scale || 1) / 2), y, col, scale); };
  FG.fit = function (s, w) { s = String(s); while (s && FG.width(s) > w) s = s.slice(0, -1); return s; };

  // ---- sprite sheet pieces
  var objRows = {};
  FG.objSheet = function (row) {
    var c = objRows[row];
    if (c) return c;
    c = canvas(256, 256);
    var x = c.getContext('2d'), id = x.createImageData(256, 256);
    for (var t = 0; t < 1024; t++) tile(id.data, 256, FG.objGfx, t, row * 16, (t % 32) * 8, (t >> 5) * 8, false, false, FG.objRgb);
    x.putImageData(id, 0, 0);
    return (objRows[row] = c);
  };
  /** tile: first tile in 2D mapping; w, h in pixels. */
  FG.obj = function (ctx, t, w, h, row, x, y) { ctx.drawImage(FG.objSheet(row), (t % 32) * 8, (t >> 5) * 8, w, h, Math.round(x), Math.round(y), w, h); };

  // ---- maps
  var mini = {};
  FG.minimap = function (area) {
    if (mini[area]) return mini[area];
    var p = u32(get(R.MINIMAPS + area * 4, 4), 0) - 0x08000000, d = lz(p, 0x1000), a = new Uint16Array(1024);
    for (var i = 0; i < 1024; i++) a[i] = u16(d, i * 2);
    return (mini[area] = a);
  };
  var roomCache = {};
  FG.room = function (area, n) {
    var k = area * 256 + n;
    if (roomCache[k]) return roomCache[k];
    var p = u32(get(R.ROOMS + area * 4, 4), 0) - 0x08000000, b = get(p + n * 60, 60);
    return (roomCache[k] = { tileset: b[0], mapX: b[53], mapY: b[54] });
  };
  // ---- bosses (0.12, Dual Playbook 05 "Map markers"): every room whose sprite lists hold a boss, an ability's Core-X or a Core-X's resting
  // place (TargetCoreX), read from the room's own data as the game loads it (mf sprite.c SpriteLoadRoomSprites: y, x, slot; a slot over 0x10
  // is the spriteset's entry (slot - 1) % 16, else sprite id slot - 1). Each with its list's event: room.c takes the second list from its
  // event on, else the first from its, else the default. Rooms per area: the room tables sit back to back (in the order 0 1 2 3 5 4 6).
  var BOSS_IDS = [0x0E, 0x3F, 0x44, 0x45, 0x46, 0x47, 0x48, 0x49, 0x51, 0x54, 0x55, 0x62, 0xA6, 0xAF, 0xC0, 0xC3, 0xCE];
  var bossCache = {}, roomCounts = null, setCache = {};
  FG.roomCount = function (area) {
    if (!roomCounts) {
      var t = get(R.ROOMS, 32), p = [];
      for (var i = 0; i < 8; i++) p.push(u32(t, i * 4));
      var s = p.slice().sort(function (a, b) { return a - b; });
      roomCounts = p.map(function (v) { var nx = s[s.indexOf(v) + 1]; return nx ? Math.min(160, (nx - v) / 60 | 0) : 0; });
    }
    return roomCounts[area] || 0;
  };
  function spriteset(n) {
    if (setCache[n]) return setCache[n];
    return (setCache[n] = get(u32(get(R.SPRITESETS + Math.min(n, 129) * 4, 4), 0) - 0x08000000, 32));
  }
  FG.bossRooms = function (area) {
    if (bossCache[area]) return bossCache[area];
    var out = [], n = FG.roomCount(area), base = u32(get(R.ROOMS + area * 4, 4), 0) - 0x08000000;
    for (var r = 0; r < n; r++) {
      var e = get(base + r * 60, 60), lists = [[0, u32(e, 32), e[36]], [e[37], u32(e, 40), e[44]], [e[45], u32(e, 48), e[52]]];
      for (var k = 0; k < 3; k++) {
        var L = lists[k];
        if ((k && !L[0]) || L[1] < 0x08000000) continue;
        var d = get(L[1] - 0x08000000, 72), ss = spriteset(L[2]);
        for (var i = 0; i < 24 && d[i * 3] !== 0xFF; i++) {
          var sl = d[i * 3 + 2] & 0x7F, id = sl > 0x10 ? ss[((sl - 1) % 16) * 2] : sl - 1;
          if (BOSS_IDS.indexOf(id) >= 0)
            out.push({ room: r, list: k, ev: L[0], ev1: e[37], ev2: e[45], id: id, x: e[53] + Math.floor((d[i * 3 + 1] - 2) / 15), y: e[54] + Math.floor((d[i * 3] - 2) / 10) });
        }
      }
    }
    return (bossCache[area] = out);
  };
  /** The list room.c loads at this point in the story: 2 the second, 1 the first, 0 the default. */
  FG.activeList = function (b, event) { return b.ev2 && event >= b.ev2 ? 2 : b.ev1 && event >= b.ev1 ? 1 : 0; };
  /** Draws map cell e (tile | flips | palette row << 12) at x,y on ImageData d. */
  FG.mapCell = function (d, W, e, x, y) { tile(d, W, FG.mapGfx, e & 0x3FF, (e >> 12) * 16, x, y, e & 0x400, e & 0x800, FG.bgRgb); };

  FG.init = function (romFn) {
    rom = romFn;
    try {
      var usa = get(0xAC, 4)[3] === 0x45;
      for (var k in R0) R[k] = R0[k] - (usa ? TABLES[k] ? 0x834 : 0x65C : 0);
      mini = {}; roomCache = {}; bossCache = {}; setCache = {}; roomCounts = null; objRows = {}; inks = {}; glyphs = {};       // another ROM picked: nothing of the last one stays
      var bg = lz(R.BG_GFX, 0x4000), obj = lz(R.OBJ_GFX, 0x5000);
      var mp = get(R.MAP_PAL, 0x60), bp = get(R.BG_PAL, 13 * 32), op = get(R.OBJ_PAL, 16 * 32);
      if (!bg || !obj || bg.length !== 0x8000 || obj.length !== 0x8000) return false;
      FG.bgGfx = bg; FG.objGfx = obj;
      FG.mapGfx = get(R.MAP_TILES, 0x3800);
      var bgc = new Array(256), objc = new Array(256);
      FG.bgRaw = new Uint16Array(256); FG.objRaw = new Uint16Array(256);
      for (var i = 0; i < 48; i++) { var c = u16(mp, i * 2); FG.bgRaw[i] = c; bgc[i] = FG.rgb(c); }
      for (i = 48; i < 256; i++) { c = u16(bp, (i - 48) * 2); FG.bgRaw[i] = c; bgc[i] = FG.rgb(c); }
      for (i = 0; i < 256; i++) { c = u16(op, i * 2); FG.objRaw[i] = c; objc[i] = FG.rgb(c); }
      FG.bgRgb = bgc; FG.objRgb = objc;
      buildFont(bg);
      FG.status = mapCanvas(lz(R.STATUS_MAP, 0x800), bg, bgc);
      FG.outline = mapCanvas(lz(R.OUTLINE_MAP, 0x400), bg, bgc);
      // the map screen's background cell
      var g = canvas(8, 8), gx = g.getContext('2d'), id = gx.createImageData(8, 8);
      for (i = 0; i < 64; i++) { id.data[i * 4] = bgc[0][0]; id.data[i * 4 + 1] = bgc[0][1]; id.data[i * 4 + 2] = bgc[0][2]; id.data[i * 4 + 3] = 255; }
      tile(id.data, 8, FG.mapGfx, 0xA0, 0, 0, 0, false, false, bgc);
      gx.putImageData(id, 0, 0);
      FG.grid = g;
      var col = function (n) { return FG.css(FG.bgRaw[n]); };
      FG.C = { white: col(0x51), yellow: col(0x32), gold: col(0x33), red: col(0x34), pink: col(0x35), purple: col(0x36), plum: col(0x37), green: col(0x38), green2: col(0x39), green3: col(0x3A),
               silver: col(0x3B), grey: col(0x3C), dgrey: col(0x3D), navy: col(0x3E), teal: col(0x3F), cyan: col(0xB8), cyan2: col(0xB9), cyan3: col(0xBB), cyan4: col(0xBC), blue: col(0xB6), blue2: col(0xB7), blue3: col(0xB5),
               pale: col(0x88), pale2: col(0x89), steel: col(0x8A), mint: col(0xBF), ink: '#000' };
      FG.ok = true;
    } catch (e) { FG.ok = false; }
    return FG.ok;
  };
  root.FG = FG;
})(this);
