/* endcard.js - the mission report's signature, drawn the same wherever it shows (0.32, from Fire Emblem Dual 0.74): link.js has the card, its big
 * signing field and the small box, menu/menu.js the launcher's and the pause menu's SIGNED CARDS.
 *   The ink is strokes, [x, y, x, y, ...] each, both as shares of the big field's shorter side, so a signature keeps its proportions on any
 * field. Up to 0.31 it was a picture of the small field (a card's sig): those draw as they did.
 *   r: { ink: strokes } or { sig: a PNG's data URL }. key: names the ink (a new one whenever it changes), for the canvas it's kept on. */
var EndCard = (function () {
  'use strict';
  var cv = null, cvKey = '', imgs = {};
  /** The ink's bounds, [left, top, right, bottom]; null with no ink. */
  function inkBox(ink) {
    var b = null;
    ink.forEach(function (st) { for (var i = 0; i < st.length; i += 2) {
      if (!b) b = [st[i], st[i + 1], st[i], st[i + 1]];
      b[0] = Math.min(b[0], st[i]); b[1] = Math.min(b[1], st[i + 1]); b[2] = Math.max(b[2], st[i]); b[3] = Math.max(b[3], st[i + 1]);
    } });
    return b;
  }
  /** Ink of these bounds fitted into a box, centred, in its own proportions; never over 1.6 box widths a unit, so a dot stays a dot. */
  function fitInk(b, x, y, w, h) {
    var m = 5, k = Math.min((w - 2 * m) / Math.max(0.004, b[2] - b[0]), (h - 2 * m) / Math.max(0.004, b[3] - b[1]), (w - 2 * m) * 1.6);
    return { x: x + w / 2 - (b[0] + b[2]) / 2 * k, y: y + h / 2 - (b[1] + b[3]) / 2 * k, k: k };
  }
  /** A stroke as the game would draw it, square page pixels with no smoothing: curves through the midpoints of its points. */
  function paintStroke(c, st, ox, oy, k, pw) {
    var lx = 1e9, ly = 1e9, half = pw >> 1, x = ox + st[0] * k, y = oy + st[1] * k, mx = x, my = y;
    function dot(px, py) { px = Math.round(px) - half; py = Math.round(py) - half; if (px !== lx || py !== ly) { c.fillRect(px, py, pw, pw); lx = px; ly = py; } }
    function curve(cx, cy, x1, y1) {
      var n = Math.max(1, Math.ceil(2 * (Math.abs(cx - mx) + Math.abs(cy - my) + Math.abs(x1 - cx) + Math.abs(y1 - cy))));   // twice the length: a curve starts and ends at up to twice its mean speed, and a 1 px pen showed gaps there
      for (var i = 1; i <= n; i++) { var t = i / n, q = 1 - t; dot(q * q * mx + 2 * q * t * cx + t * t * x1, q * q * my + 2 * q * t * cy + t * t * y1); }
      mx = x1; my = y1;
    }
    dot(x, y);
    for (var i = 2; i < st.length; i += 2) {
      var nx = ox + st[i] * k, ny = oy + st[i + 1] * k;
      curve(x, y, (x + nx) / 2, (y + ny) / 2);
      x = nx; y = ny;
    }
    curve(x, y, x, y);
  }
  /** The first n strokes on a canvas of their own, kept until something about them changes. */
  function layer(ink, key, n, w, h, ox, oy, k, pw) {
    key = [key, n, w, h, ox, oy, k, pw].join();
    if (key !== cvKey) {
      if (!cv) cv = document.createElement('canvas');
      cv.width = w; cv.height = h; cvKey = key;
      var c = cv.getContext('2d'); c.fillStyle = '#f8f8f8';
      for (var i = 0; i < n; i++) paintStroke(c, ink[i], ox, oy, k, pw);
    }
    return cv;
  }
  /** A card's signature in a box: the strokes, the pen in proportion but never under `least`; an old card's picture whole (redraw: called
   *  once it has loaded). */
  function sig(ctx, r, key, x, y, w, h, least, redraw) {
    if (r.ink && r.ink.length) {
      var v = fitInk(inkBox(r.ink), 0, 0, w, h);
      ctx.drawImage(layer(r.ink, key, r.ink.length, w, h, v.x, v.y, v.k, Math.max(least, Math.round(v.k * 0.009))), x, y);
    } else if (typeof r.sig === 'string' && r.sig) {                      // signed before 0.32
      var im = imgs[key];
      if (!im) { im = imgs[key] = new Image(); im.onload = redraw; im.src = r.sig; }
      if (im.complete && im.naturalWidth) {
        var s = Math.min(w / im.naturalWidth, h / im.naturalHeight), iw = Math.round(im.naturalWidth * s), ih = Math.round(im.naturalHeight * s);
        for (var d = 0; d < (s < 1 ? 4 : 1); d++) ctx.drawImage(im, x + ((w - iw) >> 1) + (d & 1), y + ((h - ih) >> 1) + (d >> 1), iw, ih);   // drawn smaller, a pixel apart: a thin line stays whole
      }
    }
  }
  return { inkBox: inkBox, fitInk: fitInk, paintStroke: paintStroke, layer: layer, sig: sig };
})();
