/* link.js - Metroid Fusion's Link screen: two tabs, MAP and STATUS, each with the whole pane, drawn as an extension of the
 * game's own pause computer: its tiles, palettes, font, hologram and map cells from the ROM, its numbers from RAM (RAM-MAP.md).
 * Draws at about the GBA's resolution and lets CSS scale it up with nearest-neighbour.
 * 0.12 (Dual Playbook 05): the quiet screen (the title's logo dimmed and the FF tab, outside play), the FF tab at the bottom right, the end
 * report's date and buttons beside the signature with a CLOSE that holds through the credits, and NEXT hidden until tapped.
 * 0.17: the status column that sat beside the map is the STATUS tab at every size and MAP has the full pane; the OPTIONS tab is gone. Its rows
 * are in the menus (Dual Playbook 05): the save states, the 3D view, and this page's own settings under SETTINGS > LINK PANEL (onMenu). */
(function () {
  'use strict';
  var G = FG;
  var DUAL = !!(window.Native && Native.dual);
  var cv = document.getElementById('c'), ctx = cv.getContext('2d');
  var W = 256, H = 240, layout = {}, tabs = [], tab = 'map', buttons = [];
  var store = window.localStorage || { getItem: function () { return null; }, setItem: function () {} };
  function load(k, d) { try { var v = JSON.parse(store.getItem(k)); return v == null ? d : v; } catch (e) { return d; } }
  function save(k, v) { try { store.setItem(k, JSON.stringify(v)); } catch (e) {} }
  var OPTS = { reveal: false, guide: true, zoom: 1, tabSize: 0 }, opts = load('fd.opts', {});
  for (var ok0 in OPTS) if (opts[ok0] == null) opts[ok0] = OPTS[ok0];
  var tickN = 0, ram = null, romOk = false;
  var C = {};
  var AREAS = ['MAIN DECK', 'SECTOR 1', 'SECTOR 2', 'SECTOR 3', 'SECTOR 4', 'SECTOR 5', 'SECTOR 6'], CODES = ['BSL', 'SRX', 'TRO', 'PYR', 'AQA', 'ARC', 'NOC'];
  var MODE_INGAME = 1, MODE_ENDING = 9, MODE_CREDITS = 11;

  // RAM spec. Every address is in RAM-MAP.md.
  var SPEC = '3000014:4,300001B:2,300002C:2,3000031:2,3000138:4,3000B84:1,3000B87:1,3000BDE:4,30008D7:8,3001244:32,3001310:16,2037C00:896,2037200:2048,30000A4:28';
  var SIZES = [4, 2, 2, 2, 4, 1, 1, 4, 8, 32, 16, 896, 2048, 28];
  var NAMES = ['done', 'count', 'where', 'cell', 'igt', 'pause', 'ev', 'mode', 'esc', 'sam', 'eq', 'vis', 'tanks', 'entry'];
  // The escape's clock, MM:SS: the game keeps its digits smallest first (hundredths, tenths, seconds, tens, minutes, tens) after the status and a counter.
  function escTime(e) { return '' + e[7] + e[6] + ':' + e[5] + e[4]; }
  function parse(hex) {
    var o = 0, r = {};
    NAMES.forEach(function (n, k) {
      var a = new Uint8Array(SIZES[k]);
      for (var i = 0; i < SIZES[k]; i++, o += 2) a[i] = parseInt(hex.substr(o, 2), 16);
      r[n] = a;
    });
    r.main = r.mode[0] | r.mode[1] << 8; r.sub = r.mode[2] | r.mode[3] << 8;
    r.area = r.where[0]; r.roomN = r.where[1]; r.event = r.ev[0];
    var e = r.eq;
    r.energy = e[0] | e[1] << 8; r.maxEnergy = e[2] | e[3] << 8; r.missiles = e[4] | e[5] << 8; r.maxMissiles = e[6] | e[7] << 8;
    r.pb = e[8]; r.maxPb = e[9]; r.beams = e[10]; r.weapons = e[11]; r.suit = e[12]; r.security = e[13]; r.maps = e[14]; r.low = e[15];
    return r;
  }
  function inGame() { return ram && ram.main === MODE_INGAME; }

  // ------------------------------------------------------------------ ROM
  function loadRom() {
    if (!window.Native) return;
    if (G.init(function (o, l) { return Native.rom(o, l); })) {
      romOk = true; C = G.C;
      var ev = G.bytes(G.R.EVENTS, 110 * 12), tk = G.bytes(G.R.TANKS, 24);
      EVENTS = []; for (var i = 0; i < 110; i++) EVENTS.push({ a: ev[i * 12], r: ev[i * 12 + 1], nav: ev[i * 12 + 7] });
      TANKS = []; for (i = 0; i < 8; i++) TANKS.push([tk[i * 3], tk[i * 3 + 1], tk[i * 3 + 2]]);
    }
  }
  var EVENTS = [], TANKS = [];
  window.onRom = function () { loadRom(); suitScan = null; kitPic = undefined; draw(); };
  window.onSession = function () {};
  window.onLayout = function () { resize(); };
  window.onDev = function () { draw(); };
  /** From the menus (menu.js setLink and LINK TOUR, through Host.tellLink; 0.17): {opts: {name: value}} or {tour: true} */
  window.onMenu = function (m) {
    if (typeof m === 'string') { try { m = JSON.parse(m); } catch (e) { return; } }
    if (!m) return;
    if (m.opts) {
      for (var k in m.opts) if (k in OPTS) opts[k] = m.opts[k];
      mapKeys = {}; followX = null; mapPan.x = mapPan.y = 0;
      save('fd.opts', opts);
    }
    if (m.tour && DUAL) { tourAsked = true; tourBegin(); }
    resize();
  };

  // ------------------------------------------------------------------ layout: two tabs, the pane above them (0.17)
  function resize() {
    // the page's view is 0 x 0 while it's hidden: the size stays as it was, or the page's own to begin with
    var none = !(innerWidth >= 1 && innerHeight >= 1);
    if (none && layout.pane) return;
    if (shapeNow() !== shape) { shape = shapeNow(); cardPress = null; }   // the page changed size under the finger: its line would jump to the new shape
    var r = none ? 256 / 240 : Math.max(0.25, Math.min(8, innerWidth / innerHeight));
    if (!none && DUAL && Native.panelOn && Native.panelOn()) {     // SINGLE SCREEN's panel: whole screen pixels per page pixel, so the font stays even
      var d = window.devicePixelRatio || 1, pw = Math.round(innerWidth * d), ph = Math.round(innerHeight * d);
      var n = Math.max(1, Math.min(Math.floor(ph / 240), Math.floor(pw / 256)));
      W = Math.floor(pw / n); H = Math.floor(ph / n);
      cv.style.width = (W * n / d) + 'px'; cv.style.height = (H * n / d) + 'px';
      cv.style.left = Math.floor((pw - W * n) / 2) / d + 'px'; cv.style.top = Math.floor((ph - H * n) / 2) / d + 'px';
    } else {
      cv.style.width = cv.style.height = cv.style.left = cv.style.top = '';
      if (r >= 1) { H = 240; W = Math.max(256, Math.round(240 * r)); } else { W = 256; H = Math.round(256 / r); }
    }
    cv.width = W; cv.height = H;
    ctx.imageSmoothingEnabled = false;
    var tabH = Math.round(14 * ([1, 1.4, 1.8][opts.tabSize] || 1));      // TAB SIZE, under SETTINGS > LINK PANEL
    layout = { tabY: H - tabH, tabH: tabH, pane: { x: 2, y: 2, w: W - 4, h: H - tabH - 4 } };
    tabs = ['map', 'status'];
    if (tabs.indexOf(tab) < 0) tab = tabs[0];
    draw();
  }
  addEventListener('resize', resize);

  // ------------------------------------------------------------------ polling
  function tick() {
    tickN++;
    if (!romOk && window.Native && tickN % 15 === 1) loadRom();
    var hex = window.Native && Native.running() ? Native.mem(SPEC) : '';
    ram = hex ? parse(hex) : null;
    stepQuiet();
    stepEnding();
    if (DUAL && Native.ff) ffLit = !!Native.ff(-1);
    tourTick();
    draw();
  }

  // ------------------------------------------------------------------ the quiet screen (0.12, Dual Playbook 05)
  // Outside play the page is the title's logo, dimmed and centred by its ink, on the wall, with the FF tab and nothing else: no game, the
  // title, file select and intro, the demo, cutscenes, SA-X close-ups, Adam's talks and map downloads (the map screen with any flag but 2, the
  // player's own pause: mf agbmain.c), the SA-X elevator, dying, game over. Room loads and doors count only once they've run a second, so a
  // door doesn't blink the page; once quiet, a load straight after a scene stays quiet. Back at once when play is. The tab is kept.
  var quiet = true, quietRun = 99, QUIET_AFTER = 4, QUIET_LOAD = 15, logoBox = null, ffLit = false, FF_W = 22;
  /** 0 play (or the player's pause, or the ending's report), 1 a scene, 2 no game, 3 a room load or door */
  function quietKind(r) {
    if (!r) return 2;
    var m = r.main;
    if (m === MODE_ENDING || m === MODE_CREDITS) return 0;
    if (r.area > 6 || !r.maxEnergy) return 1;             // the new-game intro's values
    if (m === MODE_INGAME) return r.sub === 2 || r.sub === 6 ? 0 : r.sub === 4 || r.sub === 5 ? 1 : 3;
    if (m === 3) return r.pause[0] === 2 ? 0 : 1;
    return 1;
  }
  function stepQuiet() {
    var k = quietKind(ram);
    quietRun = k === 0 ? 0 : quietRun + 1;
    quiet = k !== 0 && (k === 2 || quietRun >= (k === 3 ? QUIET_LOAD : QUIET_AFTER) || (quiet && quietRun > 0));
  }
  window.onFF = function (on) { ffLit = !!on; draw(); };

  // ------------------------------------------------------------------ drawing
  function draw() {
    if (!romOk) { ctx.fillStyle = '#000'; ctx.fillRect(0, 0, W, H); buttons = []; return; }
    buttons = []; mapBox = null; sigBox = padBox = null; logoBox = null; tourBox = {}; tourShown = false;
    wall();
    var card = cardShown();
    if (!card && (endPad || endSmall)) { cardPress = null; setFull(false); setSmall(false); }   // its card went: the app has the page's size back
    if (card) missionReport(card);
    else if (quiet || endingUp) quietScreen();             // a report closed: quiet until the credits are over
    else {
      tourApply();
      if (tab === 'map') drawMap(layout.pane); else drawStatus(layout.pane);
      drawTabs();
    }
    if (!card || !(endPad || endSmall)) ffTab();           // the big field and the small box have the page to themselves
    if (tourLive()) drawTour();
    // the pause menu is up: the game isn't answering, so the last view stays at 40% (the playbook's "not the same as paused")
    if (DUAL && Native.paused && Native.paused()) { ctx.fillStyle = 'rgba(0,0,0,0.6)'; ctx.fillRect(0, 0, W, H); }
  }
  function quietScreen() {
    ctx.fillStyle = 'rgba(0,0,0,0.45)'; ctx.fillRect(0, 0, W, H);
    titlePic();
    var K = window.FuKit, L = K && K.logo ? K.logo() : null;
    ctx.save(); ctx.globalAlpha = 0.5;
    if (L) {
      // the biggest whole scale that leaves 8 page pixels each side, up to 3; the cut is the ink, so its middle goes on the page's middle
      var s = Math.max(1, Math.min(3, Math.floor(Math.min((W - 16) / L.w, (H - 16) / L.h))));
      var x = Math.round((W - L.w * s) / 2), y = Math.round((H - L.h * s) / 2);
      ctx.drawImage(L.cv, x, y, L.w * s, L.h * s);
      logoBox = { x: x, y: y, w: L.w * s, h: L.h * s, s: s, kit: true };
    } else {
      // no title capture yet: the name in the game's own font
      var tw = G.width('METROID FUSION') * 2;
      G.textC(ctx, 'METROID FUSION', W / 2, Math.round(H / 2 - 5), C.cyan, 2);
      logoBox = { x: Math.round((W - tw) / 2), y: Math.round(H / 2 - 5), w: tw, h: 10, s: 2, kit: false };
    }
    ctx.restore();
  }
  /** FF at the bottom right, lit while on: the same switch as the FAST FORWARD key and its combo (Native.ff). */
  function ffTab() {
    if (!DUAL || !Native.ff) return;
    var w = ffW(), h = layout.tabH, x = W - w, y = layout.tabY;
    ctx.fillStyle = C.dgrey; ctx.fillRect(x, y, w, h); ctx.fillStyle = C.silver; ctx.fillRect(x, y, w, 1);
    ctx.fillStyle = ffLit ? C.green3 : C.navy; ctx.fillRect(x + 2, y + 2, w - 4, h - 3);
    ctx.fillStyle = ffLit ? C.green : C.teal; ctx.fillRect(x + 2, y + 2, w - 4, 1); ctx.fillRect(x + 2, y + 2, 1, h - 3); ctx.fillRect(x + w - 3, y + 2, 1, h - 3);
    G.textC(ctx, 'FF', x + w / 2, y + 2 + ((h - 7) >> 1), ffLit ? C.yellow : C.pale2);
    buttons.push({ x: x, y: y, w: w, h: h, fn: function () { ffLit = !!Native.ff(2); }, label: 'FF' });
    mark('ff', x, y, w, h);
  }
  function ffW() { return Math.round(FF_W * layout.tabH / 14); }
  /** The wall behind everything: the map screen's grid. */
  function wall() {
    ctx.fillStyle = ctx.createPattern(G.grid, 'repeat');
    ctx.fillRect(0, 0, W, H);
  }
  /** A panel in the status screen's style: dark inside, cyan outline with a little bright corner. */
  function panel(x, y, w, h, title) {
    ctx.fillStyle = C.navy; ctx.fillRect(x, y, w, h);
    ctx.fillStyle = C.cyan4; ctx.fillRect(x, y, w, 1); ctx.fillRect(x, y + h - 1, w, 1); ctx.fillRect(x, y, 1, h); ctx.fillRect(x + w - 1, y, 1, h);
    ctx.fillStyle = C.cyan; ctx.fillRect(x, y, 3, 1); ctx.fillRect(x, y, 1, 3); ctx.fillRect(x + w - 3, y + h - 1, 3, 1); ctx.fillRect(x + w - 1, y + h - 3, 1, 3);
    if (title) { var tw = G.width(title) + 6; ctx.fillStyle = C.cyan; ctx.fillRect(x, y, tw, 7); ctx.fillStyle = C.cyan3; ctx.fillRect(x + tw, y, 1, 7); G.text(ctx, title, x + 3, y + 1, C.navy); }
  }
  /** The silver frame of the game's map screen, cut from its tiles, round any box. */
  function frame(x, y, w, h) {
    var o = G.outline, t = 8;
    ctx.save(); ctx.beginPath(); ctx.rect(x, y, w, h); ctx.clip();
    for (var xx = x + t; xx < x + w - t; xx += 16) {
      ctx.drawImage(o, 40, 152, 16, t, xx, y + h - t, 16, t);
      ctx.save(); ctx.translate(xx, y + t); ctx.scale(1, -1); ctx.drawImage(o, 40, 152, 16, t, 0, 0, 16, t); ctx.restore();
    }
    for (var yy = y + t; yy < y + h - t; yy += 16) { ctx.drawImage(o, 0, 64, t, 16, x, yy, t, 16); ctx.drawImage(o, 232, 64, t, 16, x + w - t, yy, t, 16); }
    ctx.save(); ctx.translate(x, y + t); ctx.scale(1, -1); ctx.drawImage(o, 0, 152, t, t, 0, 0, t, t); ctx.restore();
    ctx.save(); ctx.translate(x + w - t, y + t); ctx.scale(1, -1); ctx.drawImage(o, 232, 152, t, t, 0, 0, t, t); ctx.restore();
    ctx.drawImage(o, 0, 152, t, t, x, y + h - t, t, t); ctx.drawImage(o, 232, 152, t, t, x + w - t, y + h - t, t, t);
    ctx.restore();
  }
  function pad(n, w) { n = String(n); while (n.length < w) n = '0' + n; return n; }
  function clock(t) { return t[0] + ':' + pad(t[1], 2) + ':' + pad(t[2], 2); }

  function paused() { return ram.main !== MODE_INGAME || ram.sub !== 2; }

  // ------------------------------------------------------------------ STATUS
  // The abilities, as the status screen lists them. Owned ones lit.
  var ABILITIES = [
    ['CHARGE', 'beams', 1], ['WIDE', 'beams', 2], ['PLASMA', 'beams', 4], ['WAVE', 'beams', 8], ['ICE', 'beams', 16],
    ['MISSILE', 'weapons', 1], ['SUPER', 'weapons', 2], ['ICE M', 'weapons', 4], ['DIFF M', 'weapons', 8],
    ['BOMB', 'weapons', 16], ['POWER B', 'weapons', 32], ['VARIA', 'suit', 16], ['GRAVITY', 'suit', 32],
    ['MORPH', 'suit', 64], ['HI-JUMP', 'suit', 1], ['SPEED', 'suit', 2], ['SPACE', 'suit', 4], ['SCREW', 'suit', 8]];
  /** Tank counts: the game's own formula. Items % = E-tanks + missile tanks + PB tanks (20 + 48 + 32). */
  function progress() {
    var r = ram;
    var et = Math.max(0, Math.floor((r.maxEnergy - 99) / 100)), mt = Math.max(0, Math.floor((r.maxMissiles - 10) / 5)), pt = Math.max(0, Math.floor((r.maxPb - 10) / 2));
    var a = r.area <= 6 ? r.area : 0, base = a === 0 ? 0 : (a + 1) * 256, n = a === 0 ? 128 : 64, got = 0;
    for (var i = 0; i < n; i++) { if (r.tanks[base + i * 4] === 0xFF) break; got++; }
    var tot = TANKS[a] ? TANKS[a][0] + TANKS[a][1] + TANKS[a][2] : 0;
    return { percent: Math.min(100, et + mt + pt), et: et, mt: mt, pt: pt, here: [got, tot] };
  }

  // STATUS: keep only the suit silhouette from the decoded hologram.
  var suitScan;
  function suitImage() {
    if (suitScan) return suitScan;
    suitScan = G.canvas(52, 90);
    var c = suitScan.getContext('2d');
    c.drawImage(G.status, -89, -55);
    var im = c.getImageData(0, 0, 52, 90), d = im.data;
    // Bridge the old horizontal leader lines using adjacent scanlines.
    var raw = new Uint8ClampedArray(d);
    [[71,73,70,22,51],[74,74,75,22,25],[75,77,78,21,51],
     [83,86,87,22,51],[96,99,95,0,7],[100,103,104,0,6]].forEach(function(q) {
      for (var y=q[0];y<=q[1];y++) for (var x=q[3];x<=q[4];x++) {
        var src = ((q[2]-55)*52+x)*4;
        d.set(raw.subarray(src,src+4),((y-55)*52+x)*4);
      }
    });
    for (var i = 0; i < d.length; i += 4) {
      var g = d[i+1];
      if (g < d[i+2] || g <= d[i] || d[i+2]===255) d[i+3] = 0;
    }
    // Keep dark details enclosed by the visor and chest against the bright grid.
    for (var row=1;row<32;row++) {
      var first=-1, last=-1;
      for (var col=15;col<=32;col++) {
        if (d[4*(row*52+col)+3]) {
          if (first<0) first=col;
          last=col;
        }
      }
      for (col=first+1;col<last;col++) {
        var pixel=4*(row*52+col);
        if (!d[pixel+3]) { d.set(G.bgRgb[0x3F],pixel); d[pixel+3]=255; }
      }
    }
    c.putImageData(im, 0, 0);
    return suitScan;
  }

  function drawStatus(p) {
    var ink = C.navy, line = C.blue2, muted = C.steel, white = C.white;
    var aqua = C.cyan, gold = C.yellow, pink = C.pink;
    frame(p.x,p.y,p.w,p.h);
    var w = Math.min(p.w-18,510), h = Math.min(p.h-8,336);
    var x = (W-w)>>1, y = p.y + ((p.h-h-8)>>1), cx = W>>1;
    var a = ram.area <= 6 ? ram.area : 0, data = progress(), esc = ram.esc;
    function box(x,y,w,h,c) { ctx.fillStyle = c; ctx.fillRect(x,y,w,h); }
    box(x,y+3,w,9,C.green3);
    box(x,y+3,w,1,C.green2);
    G.text(ctx,AREAS[a]+'  '+CODES[a],x+4,y+5,gold);
    if (paused()) G.textC(ctx,'PAUSE',cx,y+5,white);
    G.textR(ctx,'TIME '+clock(ram.igt),x+w-4,y+5,white);

    // Use the pause computer's three small resource emblems. Layout and values
    // are independent of the pause tilemap and of the active gameplay palette.
    function meter(i,label,value,max,active,col) {
      var first = Math.max(85,Math.floor(w/3)), split = Math.floor((w+first)/2);
      var left = x+[0,first,split][i], right = x+[first,split,w][i]-1;
      var top = y+15, n = right-left;
      box(left,top,n,28,C.dgrey);
      box(left+1,top+1,n-2,26,ink);
      box(left+1,top+1,n-2,8,C.green3);
      box(left,top,1,27,C.silver);
      box(left,top,n,1,C.silver);
      var emblem = [10,98,170][i], ew = [6,11,10][i];
      ctx.drawImage(G.status,emblem,17,ew,7,left+8-(ew>>1),top+1,ew,7);
      G.text(ctx,label,left+16,top+3,C.green);
      if (active) G.text(ctx,value,left+5,top+13,gold);
      else G.text(ctx,'--',left+5,top+13,muted);
      G.textR(ctx,active ? '/ '+max : 'LOCKED',right-4,top+13,active ? C.green : muted);
      var count = Math.floor((n-7)/4), filled = active && max ? Math.ceil(count*value/max) : 0;
      for (var k=0;k<count;k++) box(left+4+k*4,top+21,3,3,k<filled ? col : line);
      if (!i && value<=30 && (tickN&4)) box(left,top,n,2,C.red);
    }
    meter(0,'ENERGY',ram.energy,ram.maxEnergy,true,ram.energy<=30 ? C.red : pink);
    meter(1,'MISSILES',ram.missiles,ram.maxMissiles,ram.weapons&1,gold);
    meter(2,'P-BOMBS',ram.pb,ram.maxPb,(ram.weapons&48)===48,aqua);
    mark('statusScreen',x,y,w,43);

    var top = y+46, bot = y+h-38, height = bot-top;
    var side = Math.floor((w-68)*.4)+4;
    var cy = ((top+bot)>>1)-4, gap = (w>>1)-side;
    var scale = height>=190 && gap>=56 ? 2 : 1;
    var suit = ram.suit&32 ? 'GRAVITY' : ram.suit&16 ? 'VARIA' : 'FUSION';
    // Extend the map grid into a holographic column. The four leads follow
    // the equipment headers as the pane changes shape.
    var i, j;
    for (i=-3;i<3;i++) {
      var band = [C.blue3,C.plum,C.purple,C.purple,C.plum,C.blue3][i+3];
      for (j=top;j<bot-10;j+=8)
        box(cx+i*8+1,j,7,Math.min(7,bot-10-j),band);
    }
    function lead(dir,sy,offset) {
      var end = cx+dir*(gap-1), elbow = cx+dir*(gap-6), target = cy+offset*scale;
      box(Math.min(end,elbow),sy,6,1,C.cyan2);
      box(elbow,Math.min(sy,target),1,Math.abs(target-sy)+1,C.cyan2);
      box(Math.min(elbow,cx),target,Math.abs(cx-elbow),1,C.cyan2);
    }
    box(cx-gap+3,bot-9,gap*2-6,9,ink);
    G.textC(ctx,suit+' SUIT',cx,bot-7,C.green);
    var longNames = {7:'ICE MISSILE',8:'DIFFUSION',10:'POWER BOMB',13:'MORPH BALL',15:'SPEED BOOST',16:'SPACE JUMP',17:'SCREW ATTACK'};
    function group(left,start,title,from,end) {
      var step = (height-5)/11, base = top+(start ? 5 : 0), yy = base+Math.floor(step*start);
      var rows = end-from+1;
      var gh = Math.floor(step*(start+rows))-Math.floor(step*start);
      panel(left,yy,side,gh);
      box(left+1,yy,side-2,8,C.cyan2);
      box(left+1,yy,side-2,1,C.mint);
      box(left+1,yy+7,side-2,1,C.cyan3);
      G.text(ctx,title,left+4,yy+1,ink);
      lead(left===x ? -1 : 1,yy+4,from===0 ? -6 : from===5 ? 8 : from===9 ? -22 : 19);
      var total = 0;
      for (var k=from;k<end;k++) {
        var item = ABILITIES[k], on = (ram[item[1]] & item[2]) !== 0;
        var ty = base+Math.floor(step*(start+k-from+1.45))-2;
        box(left+3,ty,5,5,on ? C.green : C.cyan4);
        if (!on) box(left+4,ty+1,3,3,ink);
        var name = longNames[k] || item[0];
        G.text(ctx,G.width(name)<=side-14 ? name : item[0],left+12,ty,on ? C.cyan : C.steel);
        if (on) total++;
      }
      G.textR(ctx,total+'/'+(end-from),left+side-3,yy+1,ink);
    }
    group(x,0,'BEAM',0,5);
    group(x,6,side<83 ? 'AMMO' : 'MISSILE',5,9);
    group(x+w-side,0,'GEAR',9,13);
    group(x+w-side,5,'MOVE',13,18);
    ctx.drawImage(suitImage(),cx-26*scale,cy-45*scale,52*scale,90*scale);
    mark('abilities',x,top,w,height);
    var bottom = y+h-35, mid = x+Math.floor(w*.51);
    panel(x,bottom,w,18);
    panel(x,bottom+20,w,13);
    G.text(ctx,'E-TANKS',x+4,bottom+7,pink);
    var tx = x+G.width('E-TANKS')+10, tw = Math.floor((mid-tx-4)/10);
    for (i=0;i<20;i++) {
      var px = tx+(i%10)*tw, py = bottom+4+6*Math.floor(i/10);
      box(px,py,tw-1,5,i<data.et ? pink : line);
      if (i>=Math.floor(ram.energy/100)) box(px+1,py+1,tw-3,3,ink);
    }
    G.text(ctx,'HATCH',mid+3,bottom+7,aqua);
    var lx = mid+G.width('HATCH')+8, lw = Math.floor((x+w-lx-1)/4);
    for (i=0;i<4;i++) {
      var open = ram.security!==255 && ram.security>i;
      var color = [C.cyan2,C.green,gold,C.red][i];
      box(lx+i*lw,bottom+4,lw-2,11,open ? color : line);
      G.textC(ctx,'L'+(i+1),lx+i*lw+(lw>>1)-1,bottom+7,open ? ink : muted);
    }
    function stat(index,label,value,color) {
      var center = x+Math.floor(w*(index+.5)/3);
      var width = G.width(label)+5+G.width(value);
      G.text(ctx,label,center-(width>>1),bottom+24,muted);
      G.textR(ctx,value,center+Math.ceil(width/2),bottom+24,color);
    }
    stat(0,'ITEMS',data.percent+'%',white);
    stat(1,'SECTOR',data.here.join('/'),white);
    if (esc[0]) stat(2,'ESC',escTime(esc),tickN&4 ? pink : white);
    else stat(2,'SKILLS',String(ram.count[0]),white);
    mark('stats',x,bottom,w,33);
  }

  // ------------------------------------------------------------------ map: the game's sector maps, in its own cells
  var mapKeys = {}, mapPics = {};
  var mapBox = null, mapPan = { x: 0, y: 0 }, mapDrag = null, viewArea = -1, viewUntil = 0, followX = null, followY = null;
  function cellsFor(area) {
    // MinimapSetVisitedTiles + MinimapSetCollectedItems, for any sector
    var raw = G.minimap(area), out = new Uint16Array(raw), r = ram, base = area * 128, dl = (r.maps >> area) & 1;
    if (!opts.reveal) for (var y = 0; y < 32; y++) {
      var bits = (r.vis[base + y * 4] | r.vis[base + y * 4 + 1] << 8 | r.vis[base + y * 4 + 2] << 16 | r.vis[base + y * 4 + 3] << 24) >>> 0;
      for (var x = 0; x < 32; x++) {
        var i = y * 32 + x, v = out[i], on = (bits >>> x) & 1;
        if (on) { if (!(v & 0x2000)) out[i] = v | 0x1000; }
        else if (dl) { if (v & 0x2000) out[i] = 0xA0; }
        else out[i] = 0xA0;
      }
    }
    else for (i = 0; i < 1024; i++) out[i] = out[i];
    var tb = area === 0 ? 0 : (area + 1) * 256, n = area === 0 ? 128 : 64;
    for (i = 0; i < n; i++) {
      var o = tb + i * 4; if (r.tanks[o] === 0xFF) break;
      var rm = G.room(area, r.tanks[o]);
      var cx = Math.floor((r.tanks[o + 2] - 2) / 15) + rm.mapX, cy = Math.floor((r.tanks[o + 3] - 2) / 10) + rm.mapY;
      if (cx >= 0 && cy >= 0 && cx < 32 && cy < 32) out[cy * 32 + cx]++;
    }
    return out;
  }
  function mapPic(area) {
    var k = (opts.reveal ? 'R' : '') + ram.maps + ':';
    var base = area * 128; for (var i = 0; i < 128; i++) k += ram.vis[base + i].toString(36);
    var tb = area === 0 ? 0 : (area + 1) * 256; for (i = 0; i < 256; i += 4) { if (ram.tanks[tb + i] === 0xFF) break; k += ','; }
    if (mapKeys[area] === k) return mapPics[area];
    mapKeys[area] = k;
    var cells = cellsFor(area), c = G.canvas(256, 256), x = c.getContext('2d'), id = x.createImageData(256, 256), d = id.data;
    for (i = 0; i < 1024; i++) {
      var e = cells[i], cx = i % 32, cy = i >> 5, t = e & 0x3FF;
      G.mapCell(d, 256, (t === 0xA0 ? 0xA0 : e), cx * 8, cy * 8);
    }
    x.putImageData(id, 0, 0);
    var ext = { x0: 32, y0: 32, x1: -1, y1: -1 };
    for (i = 0; i < 1024; i++) if ((cells[i] & 0x3FF) !== 0xA0 && (cells[i] & 0x3FF) !== 0x1F) { cx = i % 32; cy = i >> 5; if (cx < ext.x0) ext.x0 = cx; if (cx > ext.x1) ext.x1 = cx; if (cy < ext.y0) ext.y0 = cy; if (cy > ext.y1) ext.y1 = cy; }
    c.ext = ext; c.cells = cells;
    return (mapPics[area] = c);
  }
  // What's next: the game's own event list (location + nav room). The words are ours; the game keeps them in cutscene text.
  // Bosses on the map (0.12, Dual Playbook 05 "Map markers"): the rooms come from the ROM's own sprite lists (FG.bossRooms); the game's map
  // already marks items, save, recharge, navigation and data rooms, doors and the elevators. A boss shows where the room's list holds it at
  // this point in the story, lit until beaten, then dim; only on cells the map shows (visited, downloaded, or ALL ROOMS), so it spoils no
  // more than the map does. Beaten: what it leaves behind (an ability's bit, from the Core-X code in mf core_x.c) or the event the game counts.
  // A Core-X's resting place with no boss beside it is that sector's beam Core-X (Charge in Sector 1, Wide in Sector 3).
  var BEATEN = { 0x3F: ['suit', 64], 0x44: ['suit', 1], 0x45: ['suit', 2], 0x46: ['suit', 16], 0x47: ['suit', 4], 0x48: ['suit', 32], 0x49: ['suit', 8],
    0x51: ['suit', 4], 0x54: ['beams', 4], 0x55: ['beams', 8], 0x62: ['event', 40], 0xA6: ['suit', 2], 0xAF: ['suit', 16], 0xC0: ['event', 102],
    0xC3: ['event', 108], 0xCE: ['suit', 32] };
  var TARGET_BEAM = { 1: 1, 3: 2 };
  // One boss, two room versions (the Yakuza room as its Space Jump Core-X and as Yakuza; Varia's Core-X before and in its fight): one mark,
  // the later id in each pair
  var SAME = { 0x47: 0x51, 0xAF: 0x46, 0x45: 0xA6, 0x48: 0xCE };
  function bossMarks(area) {
    var list = G.bossRooms ? G.bossRooms(area) : [], cells = {}, out = [], who = {};
    list.forEach(function (b) {
      if (G.activeList(b, ram.event) !== b.list) return;
      var k = b.y * 32 + b.x, rule = b.id === 0x0E ? (TARGET_BEAM[area] ? ['beams', TARGET_BEAM[area]] : null) : BEATEN[b.id];
      if (!rule || (cells[k] && b.id === 0x0E)) return;      // a boss beside a resting place speaks for the cell
      if (cells[k] && cells[k].id !== 0x0E && SAME[b.id] === cells[k].id) return;
      cells[k] = { x: b.x, y: b.y, id: b.id, beaten: rule[0] === 'event' ? ram.event > rule[1] : (ram[rule[0]] & rule[1]) !== 0 };
    });
    var keyOf = function (k) { var c = cells[k]; return c.id === 0x0E ? 't' + k : SAME[c.id] || c.id; };
    for (var k in cells) { var key = keyOf(k); if (!who[key] || SAME[who[key].id]) who[key] = cells[k]; }
    for (k in cells) if (who[keyOf(k)] === cells[k]) out.push(cells[k]);
    return out;
  }
  function drawBosses(area, pic, ox, oy, cell) {
    bossMarks(area).forEach(function (b) {
      var c = pic.cells ? pic.cells[b.y * 32 + b.x] & 0x3FF : 0;
      if (c === 0xA0 || b.x < 0 || b.y < 0 || b.x > 31 || b.y > 31) return;    // not on the map yet
      var cx = ox + b.x * cell + (cell >> 1), cy = oy + b.y * cell + (cell >> 1), r = cell >= 16 ? 3 : 2;
      // a Core-X's look: a dark-edged diamond, red with a yellow eye while it's there, grey once beaten
      ctx.fillStyle = C.navy;
      for (var dy = -r - 1; dy <= r + 1; dy++) { var w = r + 1 - Math.abs(dy); ctx.fillRect(cx - w, cy + dy, w * 2 + 1, 1); }
      ctx.fillStyle = b.beaten ? C.dgrey : C.red;
      for (dy = -r; dy <= r; dy++) { w = r - Math.abs(dy); ctx.fillRect(cx - w, cy + dy, w * 2 + 1, 1); }
      ctx.fillStyle = b.beaten ? C.grey : (tickN >> 3) % 2 ? C.yellow : C.white; ctx.fillRect(cx, cy, 1, 1);
    });
  }
  var nextShown = -1;                  // the event whose NEXT was tapped open
  // The game's list of navigation rooms, area and room; an event's nav byte is the index into it (0 none, 12 any of them).
  var NAVROOMS = [null, [0, 16], [0, 9], [0, 32], [1, 2], [5, 2], [2, 2], [4, 2], [3, 2], [6, 2], [0, 56], [0, 66]];
  // Steps the game's table has no place for (a boss, a data pad, a lock): area, room, and the map cell within the room. From a game played by script
  // from start to end, on the frame the event counter went up (0.31, tests/steps.json).
  var PLACES = {
    2: [0, 71], 7: [0, 39], 10: [0, 38, 3, 2], 15: [1, 40, 1, 2], 16: [[1, 9, 1, 1], [1, 13, 1, 0], [1, 4, 0, 1], [1, 32, 1, 0], [1, 15, 1, 0]],
    19: [2, 26, 1, 1], 22: [2, 8], 25: [2, 18, 1, 1], 26: [2, 46, 0, 4], 29: [4, 42, 1, 0], 31: [4, 33, 3, 0], 32: [4, 33], 35: [3, 4], 38: [3, 21],
    40: [3, 23, 1, 1], 50: [6, 25], 51: [6, 13, 1, 1], 55: [5, 10], 58: [5, 5], 60: [3, 25, 0, 1], 61: [3, 25, 0, 1], 63: [0, 69, 1, 0], 66: [5, 5],
    67: [5, 43, 3, 0], 68: [5, 22, 0, 4], 73: [0, 86, 0, 2], 74: [0, 54], 76: [2, 24, 0, 1], 77: [2, 32, 0, 6], 78: [2, 22, 1, 1], 81: [5, 20, 0, 1],
    82: [4, 26, 1, 0], 83: [4, 26], 86: [4, 4], 91: [6, 16, 1, 1], 92: [0, 78, 0, 2], 93: [0, 79, 0, 3], 96: [1, 27, 0, 1], 101: [0, 85, 1, 2],
    102: [0, 85, 2, 1], 103: [0, 82], 107: [0, 63, 1, 0], 108: [0, 63, 1, 0], 109: [0, 63, 1, 0] };
  var GOALS = { 1: 'TALK TO ADAM', 2: 'CLEAR QUARANTINE BAY', 3: 'TALK TO ADAM', 4: 'TALK TO ADAM', 6: 'MISSILE DATA ROOM', 7: 'DOWNLOAD MISSILES', 9: 'TALK TO ADAM', 10: 'RECOVER MORPH BALL',
    11: 'TALK TO ADAM', 12: 'ELEVATOR TO SECTOR 1', 14: 'TALK TO ADAM', 15: 'RECOVER CHARGE BEAM', 16: 'START THE STABILIZERS', 17: 'TALK TO ADAM', 18: 'TALK TO ADAM', 19: 'UNLOCK LEVEL 1',
    21: 'BOMB DATA ROOM', 22: 'DOWNLOAD BOMBS', 25: 'RECOVER HI-JUMP', 26: 'ESCAPE THE SA-X', 27: 'TALK TO ADAM', 28: 'TALK TO ADAM', 29: 'RECOVER SPEED BOOSTER', 31: 'PUMP CONTROL UNIT', 32: 'LOWER THE WATER',
    33: 'TALK TO ADAM', 34: 'TALK TO ADAM', 35: 'UNLOCK LEVEL 2', 37: 'SUPER MISSILE DATA', 38: 'DOWNLOAD SUPER MISSILES', 40: 'DEFEAT BOX', 41: 'TALK TO ADAM', 44: 'RETURN TO THE MAIN DECK', 46: 'NOC NAVIGATION ROOM',
    47: 'TALK TO ADAM', 48: 'GO TO THE DATA ROOM', 49: 'ESCAPE THE SA-X', 50: 'REACH THE DATA ROOM', 51: 'RECOVER VARIA SUIT', 53: 'TALK TO ADAM', 54: 'TALK TO ADAM', 55: 'UNLOCK LEVEL 3', 57: 'ICE MISSILE DATA', 58: 'DOWNLOAD ICE MISSILES',
    59: 'TALK TO ADAM', 60: 'RECOVER WIDE BEAM', 61: 'FIX THE COOLING UNIT', 62: 'TALK TO ADAM', 63: 'RELEASE THE ANIMALS', 64: 'TALK TO ADAM', 65: 'TALK TO ADAM', 66: 'DOWNLOAD POWER BOMBS', 67: 'RETURN TO NAVIGATION', 68: 'ESCAPE THE SA-X',
    69: 'TALK TO ADAM', 72: 'GO DOWN THE SHAFT', 73: 'RECOVER SPACE JUMP', 74: 'ENGAGE AUX POWER', 75: 'TALK TO ADAM', 76: 'SEARCH SECTOR 2', 77: 'ESCAPE THE SA-X', 78: 'RECOVER PLASMA BEAM', 79: 'TALK TO ADAM', 80: 'TALK TO ADAM',
    81: 'RECOVER GRAVITY SUIT', 82: 'LEVEL 4 SECURITY ROOM', 83: 'UNLOCK LEVEL 4', 85: 'DIFFUSION MISSILE DATA', 86: 'DOWNLOAD DIFFUSION', 87: 'TALK TO ADAM', 88: 'TALK TO ADAM', 91: 'RECOVER WAVE BEAM', 92: 'RESTRICTED LABORATORY', 93: 'ESCAPE THE LABORATORY',
    94: 'GET OUT OF THE LABORATORY', 95: 'TALK TO ADAM', 96: 'RECOVER SCREW ATTACK', 97: 'TALK TO ADAM', 99: 'TALK TO ADAM', 101: 'OPERATIONS DECK', 102: 'DEFEAT THE SA-X', 103: 'CHANGE THE ORBIT', 105: 'RETURN TO THE SHIP',
    107: 'RECOVER ICE BEAM', 108: 'DEFEAT THE OMEGA METROID', 109: 'ESCAPE' };
  // The rooms of step i as [area, room, cell x, cell y]: the table's own (its room counts from 1), else PLACES.
  function placesOf(i, live) {
    var ev = EVENTS[i], p = PLACES[i];
    if (p) return typeof p[0] === 'number' ? [p] : p;
    if (ev.nav === 12) return NAVROOMS.filter(function (n) { return n && n[0] === live; });
    if (ev.nav > 0 && ev.nav < NAVROOMS.length) return [NAVROOMS[ev.nav]];
    return ev.a !== 255 && ev.r !== 255 && ev.r > 0 ? [[ev.a, ev.r - 1]] : [];
  }
  // The next step with a name, and where: its nearest room here is the target, all of them are in targets.
  function goal() {
    if (!EVENTS.length) return null;
    var live = ram.area <= 6 ? ram.area : 0;
    for (var i = ram.event + 1; i < 110; i++) if (GOALS[i]) {
      var ts = placesOf(i, live).map(function (q) { var rm = G.room(q[0], q[1]); return { area: q[0], room: q[1], x: rm.mapX + (q[2] || 0), y: rm.mapY + (q[3] || 0) }; });
      var far = function (t) { return (t.area === live ? 0 : 1000) + Math.abs(t.x - ram.cell[0]) + Math.abs(t.y - ram.cell[1]); };
      ts.sort(function (a, b) { return far(a) - far(b); });
      return { step: i, name: GOALS[i], target: ts[0] || null, targets: ts };
    }
    return null;
  }
  function drawMap(p) {
    frame(p.x, p.y, p.w, p.h);
    var live = ram.area <= 6 ? ram.area : 0, area = viewArea >= 0 && tickN < viewUntil ? viewArea : live;
    if (tickN >= viewUntil) viewArea = -1;
    var inner = { x: p.x + 6, y: p.y + 14, w: p.w - 12, h: p.h - 14 - 34 };
    var gd = opts.guide ? goal() : null, shown = !!gd && nextShown === ram.event;   // NEXT spoils: hidden until tapped, again at each new step
    var cell = opts.zoom === 2 ? 16 : 8, pic = mapPic(area), ext = pic.ext;
    // header: the sector, with arrows to read the other sectors' maps
    ctx.fillStyle = C.green3; ctx.fillRect(p.x + 28, p.y + 3, p.w - 56, 9);
    G.textC(ctx, AREAS[area] + (area ? '  ' + CODES[area] : ''), p.x + p.w / 2, p.y + 5, area === live ? C.yellow : C.white);
    tinyBtn(p.x + 10, p.y + 2, '<', function () { viewArea = (area + 6) % 7; viewUntil = tickN + 120; mapPan.x = mapPan.y = 0; followX = null; });
    tinyBtn(p.x + p.w - 22, p.y + 2, '>', function () { viewArea = (area + 1) % 7; viewUntil = tickN + 120; mapPan.x = mapPan.y = 0; followX = null; });
    mark('sectors', p.x + 10, p.y + 2, p.w - 20, 10);
    // where the view sits: follows Samus; the whole explored part when it fits
    var sx = (ram.cell[0] + 0.5) * cell, sy = (ram.cell[1] + 0.5) * cell, cx, cy;
    var here = area === live && ext.x1 >= 0;
    if (ext.x1 < 0) { cx = 128; cy = 128; }
    else {
      var bw = (ext.x1 - ext.x0 + 1) * cell, bh = (ext.y1 - ext.y0 + 1) * cell;
      cx = bw <= inner.w ? (ext.x0 * cell + bw / 2) : here ? sx : (ext.x0 * cell + bw / 2);
      cy = bh <= inner.h ? (ext.y0 * cell + bh / 2) : here ? sy : (ext.y0 * cell + bh / 2);
    }
    if (followX == null) { followX = cx; followY = cy; }
    followX += (cx - followX) * 0.25; followY += (cy - followY) * 0.25;
    var ox = Math.round(inner.x + inner.w / 2 - followX + mapPan.x), oy = Math.round(inner.y + inner.h / 2 - followY + mapPan.y);
    ctx.save(); ctx.beginPath(); ctx.rect(inner.x, inner.y, inner.w, inner.h); ctx.clip();
    ctx.imageSmoothingEnabled = false;
    ctx.save(); ctx.translate(ox, oy); ctx.scale(cell / 8, cell / 8); ctx.fillStyle = ctx.createPattern(G.grid, 'repeat');
    ctx.fillRect((inner.x - ox) * 8 / cell, (inner.y - oy) * 8 / cell, inner.w * 8 / cell, inner.h * 8 / cell); ctx.restore();
    ctx.drawImage(pic, ox, oy, 32 * cell, 32 * cell);
    drawBosses(area, pic, ox, oy, cell);
    // the goal
    if (shown && gd.target && gd.target.area === area) {
      var tx = ox + gd.target.x * cell, ty = oy + gd.target.y * cell;
      if ((tickN >> 3) % 2 === 0) gd.targets.forEach(function (t) {                       // the five stabilizers: all of them
        if (t.area === area) { ctx.strokeStyle = C.yellow; ctx.lineWidth = 1; ctx.strokeRect(ox + t.x * cell - 0.5, oy + t.y * cell - 0.5, cell + 1, cell + 1); }
      });
      if (here) {
        var ax = ox + sx, ay = oy + sy, bx2 = tx + cell / 2, by2 = ty + cell / 2, dist = Math.hypot(bx2 - ax, by2 - ay), steps = Math.floor(dist / 3);
        ctx.fillStyle = C.yellow;
        for (var k = 1; k < steps; k++) if ((k + (tickN >> 2)) % 3 === 0) ctx.fillRect(Math.round(ax + (bx2 - ax) * k / steps), Math.round(ay + (by2 - ay) * k / steps), 1, 1);
      }
    }
    // Samus: her whole square goes white, as on the game's own minimap: 8 frames on, 8 off (two polls each; until 0.33 an outline, half as often)
    if (here) {
      var mx = ox + ram.cell[0] * cell, my = oy + ram.cell[1] * cell;
      if ((tickN >> 1) % 2) { ctx.fillStyle = C.white; ctx.fillRect(mx, my, cell, cell); }
    }
    ctx.restore();
    mapBox = { x: inner.x, y: inner.y, w: inner.w, h: inner.h };
    mark('map', inner.x, inner.y, inner.w, inner.h);
    // under the map
    var ly = p.y + p.h - 32;
    panel(p.x + 5, ly, p.w - 10, 28);
    if (gd) {
      var nx = G.text(ctx, 'NEXT', p.x + 8, ly + 3, C.cyan) + 3, ev = ram.event;
      buttons.push({ x: p.x + 5, y: ly, w: p.w - 10, h: 17, fn: function () { nextShown = nextShown === ev ? -1 : ev; }, label: 'NEXT' });
      mark('next', p.x + 5, ly, p.w - 10, 17);
      if (!shown) G.text(ctx, 'TAP TO SHOW', nx, ly + 3, C.pale2);
    }
    if (shown) {
      G.text(ctx, G.fit(gd.name, p.x + p.w - 8 - nx), nx, ly + 3, C.yellow);
      var dir = '';
      if (gd.target) {
        if (gd.target.area !== live) dir = 'IN ' + AREAS[gd.target.area];
        else {
          var dx = gd.target.x - ram.cell[0], dy = gd.target.y - ram.cell[1];
          dir = !dx && !dy ? 'HERE' : (dx ? (dx > 0 ? '>' : '<') + Math.abs(dx) : '') + (dx && dy ? ' ' : '') + (dy ? (dy > 0 ? 'v' : '^') + Math.abs(dy) : '');
        }
      }
      if (dir) G.textR(ctx, dir, p.x + p.w - 8, ly + 11, C.white);
    }
    var rooms = 0, base = area * 128; for (var i = 0; i < 128; i++) { var v = ram.vis[base + i]; while (v) { rooms += v & 1; v >>= 1; } }
    var mapsOn = (ram.maps >> area) & 1;
    G.text(ctx, mapsOn ? 'MAP DATA' : 'NO MAP DATA', p.x + 8, ly + 19, mapsOn ? C.green : C.grey);
    G.textR(ctx, rooms + ' CELLS', p.x + p.w - 8, ly + 19, C.pale2);
  }
  function tinyBtn(x, y, ch, fn) {
    ctx.fillStyle = C.green3; ctx.fillRect(x, y, 12, 10); ctx.fillStyle = C.green; ctx.fillRect(x, y, 12, 1); ctx.fillRect(x, y + 9, 12, 1);
    G.textC(ctx, ch, x + 6, y + 3, C.white);
    buttons.push({ x: x - 4, y: y - 2, w: 20, h: 14, fn: fn });
  }

  // ------------------------------------------------------------------ mission report (ending), as Metroid Dual's
  // 0.12 (Dual Playbook 05, end report): the date and time sit beside the signature with the buttons under them, all in view at every shape.
  // CLOSE holds until the ending and credits are over (reportClosed), so the next poll doesn't open a blank card; the page goes quiet meanwhile.
  // 0.32, tap to sign (Dual Playbook 05 "Tap to sign: the field fills the screen", after Portrait of Ruin Dual 0.57 and Fire Emblem Dual 0.74). The
  // card's field is a button: a tap on it, a stroke begun on it, or SIGN opens the big field as the finger lifts, over the whole screen this page is
  // on (Native.panelFull: MainActivity.setPanelFull, DualLayout), with CLEAR, BACK and SAVE under it. SAVE keeps the card, its signature fitted into
  // the field, and the button then reads SIGN AGAIN (the same card, not a second one); BACK keeps the ink, not saved yet, and the button reads SAVE.
  // In SINGLE SCREEN, SAVE goes straight to a small box at the right edge ("the end card shrinks after it's signed"), so the credits show; a tap on
  // it brings the card back.
  //   The ink is strokes, not a picture (endcard.js). The card takes every touch while it's up, from one pointer at a time: a resting palm neither
  // draws nor presses a button. Nothing answers for 250 ms after the card, the big field or the small box came or went, so the second tap of a
  // double tap doesn't land on whatever took the first one's place.
  //   The ending running out never takes away the big field, the small box or a card with ink not saved yet: it's kept (heldCard) till it's closed.
  var report = null, reportClosed = false, heldCard = null, lastCard = null, endingUp = false, hall = load('fd.hall', []), sigBox = null, padBox = null;
  var endPad = false, endSmall = false, cardAt = -1e9, CARD_WAIT = 250, SIG_EASE = 0.6, inkVer = 0, cardPress = null, shape = '', GOLD = '#ffd23c';
  function ms() { return performance.now(); }                            // not Date.now(): a clock set back would hold every tap till it caught up
  function inPanel() { return !!(DUAL && Native.panelOn && Native.panelOn()); }
  function cardShown() { return heldCard || (report && !reportClosed ? report : null); }
  /** Each poll: the ending comes, with its card, or goes. */
  function stepEnding() {
    var on = !!ram && (ram.main === MODE_ENDING || ram.main === MODE_CREDITS);
    if (on === endingUp) return;
    endingUp = on;
    if (on) {
      // the same run's ending again (a state loaded, LINK PANEL off and on): the same card, its ink too, not a second one to sign
      report = lastCard && lastCard.time === clock(ram.igt) ? lastCard : newReport();
      lastCard = report; reportClosed = false; if (heldCard === report) heldCard = null;
      cardAt = ms();
    } else {
      if (report && !reportClosed && (endPad || endSmall || (report.ink.length && !report.saved))) heldCard = report;
      if (report && cardShown() !== report) cardAt = ms();
      report = null; reportClosed = false;
    }
  }
  function newReport() {
    var now = new Date();
    return { date: now.getFullYear() + '-' + pad(now.getMonth() + 1, 2) + '-' + pad(now.getDate(), 2), clock: pad(now.getHours(), 2) + ':' + pad(now.getMinutes(), 2),
             t: now.getTime(), time: clock(ram.igt), p: progress(), ab: ram.count[0], saved: false, ink: [] };
  }
  function setFull(on) {
    if (endPad === on) return;
    endPad = on; cardAt = ms(); padBox = null;
    if (DUAL && Native.panelFull) Native.panelFull(on);
  }
  /** The small box, in SINGLE SCREEN (Native.panelCompact: 4:3, 30% of the screen's height, at its right edge). */
  function setSmall(on) {
    if (endSmall === on) return;
    endSmall = on; cardAt = ms();
    if (DUAL && Native.panelCompact) Native.panelCompact(on);
  }
  function openPad() { setFull(true); }
  function cardClose() { if (heldCard) heldCard = null; else reportClosed = true; cardPress = null; cardAt = ms(); setFull(false); setSmall(false); }
  /** The app folded the big field (BACK, PAUSE MENU, the pause menu opening, its screen gone): the card again, its ink kept. */
  window.onPadShut = function () { cardPress = null; if (endPad) { endPad = false; cardAt = ms(); } draw(); };
  /** The panel was shut with the small box up: its card shuts too, and the panel opens on the page as usual. */
  window.onPanelShut = function () { if (endSmall) { endSmall = false; cardClose(); draw(); } };
  /** The panel is shutting (or the pause menu opens, in any layout): the big field folds, its ink kept, and a card closed before it was signed
   *  comes back the next time the panel opens, while its ending plays. */
  window.onSlide = function (open) {
    if (open) return;
    if (endPad) { cardPress = null; endPad = false; cardAt = ms(); }
    if (inPanel() && report && reportClosed && !report.saved) { reportClosed = false; cardAt = ms(); }
    draw();
  };
  /** A button a finger high; dim: nothing to do yet, a tap on it does nothing. */
  function cardBtn(label, x, y, w, h, fn, dim) {
    ctx.fillStyle = dim ? C.navy : C.green3; ctx.fillRect(x, y, w, h);
    ctx.fillStyle = dim ? C.teal : C.green; ctx.fillRect(x, y, w, 1); ctx.fillRect(x, y + h - 1, w, 1); ctx.fillRect(x, y, 1, h); ctx.fillRect(x + w - 1, y, 1, h);
    G.textC(ctx, label, x + w / 2, y + Math.floor((h - 5) / 2), dim ? C.grey : C.white);
    buttons.push({ x: x, y: y, w: w, h: h, fn: dim ? null : fn, label: label });
  }
  function missionReport(r) {
    sigBox = padBox = null;
    if (!r.saved && window.Native && Native.devUsed && Native.devUsed()) r.dev = true;
    if (endPad) { drawPad(r); return; }
    if (endSmall) { drawSmall(r); return; }
    ctx.fillStyle = C.navy; ctx.fillRect(0, 0, W, H);
    var cx = W / 2, y = 6, inked = r.ink.length > 0;
    G.textC(ctx, 'MISSION REPORT', cx, y, C.cyan, 2); y += 18;
    var rows = [['TIME', r.time, C.white], ['ITEMS', r.p.percent + '%', r.p.percent >= 100 ? C.yellow : C.white],
                ['E-TANKS', r.p.et + '/20', C.green], ['MISSILE TANKS', r.p.mt + '/48', C.pink], ['P-BOMB TANKS', r.p.pt + '/32', C.cyan], ['ABILITIES', String(r.ab), C.yellow]];
    var cols = W >= 300 ? 2 : 1, colW = Math.floor((W - 16) / cols), per = Math.ceil(rows.length / cols);
    rows.forEach(function (row, i) {
      var c = Math.floor(i / per), rr = i % per, x0 = 8 + c * colW + (c ? 6 : 0), x1 = 8 + (c + 1) * colW - (c ? 0 : 6);
      G.text(ctx, row[0], x0, y + rr * 10, C.pale2); G.textR(ctx, row[1], x1, y + rr * 10, row[2]);
    });
    y += per * 10 + 2;
    if (r.dev) { G.textC(ctx, 'DEV CODES USED', cx, y, C.red); y += 10; }
    y += 2;
    G.text(ctx, r.saved ? 'SIGNED' : inked ? 'NOT SAVED YET' : 'SIGN YOUR NAME', 8, y, r.saved ? C.green : C.yellow);
    y += 9;
    // the field, and beside it the date, the time and the buttons; above the tab row, which FF keeps
    var side = Math.max(48, G.width(r.date) + 6, G.width('SIGN AGAIN') + 8), bx = 8, bw = W - 16 - side - 4, by = y, bh = Math.max(64, layout.tabY - 3 - y), sx = W - 8 - side;
    panel(bx, by, bw, bh);
    var line = by + bh - Math.max(10, bh >> 2);
    ctx.fillStyle = C.blue3; ctx.fillRect(bx + 8, line, bw - 16, 1);
    drawSig(r, bx + 1, by + 1, bw - 2, bh - 2, 1);
    if (!inked) G.textC(ctx, 'TAP TO SIGN', bx + bw / 2, line - 12, C.white);
    sigBox = { x: bx, y: by, w: bw, h: bh };
    buttons.push({ x: bx, y: by, w: bw, h: bh, fn: openPad, any: true, label: 'SIGNATURE' });
    G.textC(ctx, r.date, sx + side / 2, by + 2, C.white);
    G.textC(ctx, r.clock, sx + side / 2, by + 11, C.white);
    var th = Math.max(16, Math.min(26, (bh - 22 - 4) >> 1));
    cardBtn(r.saved ? 'SIGN AGAIN' : inked ? 'SAVE' : 'SIGN', sx, by + 22, side, th, r.saved || !inked ? openPad : function () { cardSave(r); });
    cardBtn('CLOSE', sx, by + 22 + th + 4, side, th, cardClose);
  }
  /** The big field, and CLEAR, BACK and SAVE under it: 48 dp tall with their tap area, less where that is over a sixth of the page. */
  function drawPad(r) {
    var u = cv.getBoundingClientRect().height / H || 1, inked = r.ink.length > 0;                       // u: CSS pixels (dp) per page pixel
    var bh = Math.max(20, Math.min(Math.ceil(48 / u), Math.round(H / 6))), by = H - bh, f = { x: 3, y: 3, w: W - 6, h: by - 6 };
    ctx.fillStyle = '#000'; ctx.fillRect(0, 0, W, H);
    ctx.fillStyle = GOLD; ctx.fillRect(f.x, f.y, f.w, f.h);
    ctx.fillStyle = C.navy; ctx.fillRect(f.x + 2, f.y + 2, f.w - 4, f.h - 4);
    var ry = f.y + Math.round(f.h * 0.7), lx = f.x + 14;
    ctx.fillStyle = C.blue3; ctx.fillRect(lx, ry, f.w - 28, 1);          // the line to write along, an X at its start
    ctx.fillStyle = C.cyan3;
    for (var i = 0; i < 8; i++) { ctx.fillRect(lx + i, ry - 11 + i, 1, 1); ctx.fillRect(lx + 7 - i, ry - 11 + i, 1, 1); }
    if (!inked) {
      G.textC(ctx, 'SIGN YOUR CARD', f.x + f.w / 2, f.y + Math.round(f.h * 0.3), C.yellow, 2);
      G.textC(ctx, 'WRITE ANYWHERE IN THE BOX', f.x + f.w / 2, f.y + Math.round(f.h * 0.3) + 18, C.pale2);
    }
    f.pen = Math.max(2, Math.round(4 / u));                              // about 4 dp, in the page's own pixels
    var v = padView(r, f), k = r.ink.length - (cardPress && cardPress.pen ? 1 : 0);
    ctx.save(); ctx.beginPath(); ctx.rect(f.x + 2, f.y + 2, f.w - 4, f.h - 4); ctx.clip();
    if (k > 0) ctx.drawImage(EndCard.layer(r.ink, inkName(r), k, W, H, v.x, v.y, v.k, f.pen), 0, 0);
    ctx.fillStyle = '#f8f8f8';
    if (k < r.ink.length) EndCard.paintStroke(ctx, r.ink[k], v.x, v.y, v.k, f.pen);                     // the stroke being written
    ctx.restore();
    padBox = f;
    var bw = Math.floor((W - 6 - 8) / 3), xs = [3, 3 + bw + 4, W - 3 - bw];
    [['CLEAR', function () { r.ink = []; r.saved = false; inkVer++; }, !inked], ['BACK', function () { setFull(false); }, false],
     ['SAVE', function () { cardSave(r); }, !inked || r.saved]].forEach(function (b, i) {
      cardBtn(b[0], xs[i], by, bw, bh - 3, b[1], b[2]);
      buttons[buttons.length - 1].h = bh;                                 // the tap area runs to the screen's edge
    });
  }
  /** Where the ink goes on the big field: where it was written; all of it fitted in if the field has since changed shape (the device turned, the
   *  page on another screen) and some would be cut off. */
  function padView(r, f) {
    var U = Math.min(f.w, f.h), b = EndCard.inkBox(r.ink), own = { x: f.x, y: f.y, k: U, own: true };
    if (!b || (b[2] * U <= f.w && b[3] * U <= f.h)) return own;
    return EndCard.fitInk(b, f.x + 2, f.y + 2, f.w - 4, f.h - 4);
  }
  function inkName(r) { return r.t + ',' + inkVer; }
  function drawSig(r, x, y, w, h, least) { EndCard.sig(ctx, r, inkName(r), x, y, w, h, least, draw); }
  /** The signed card, small, so the credits show: the time as large as fits, the date, the signature. The whole box is one button. */
  function drawSmall(r) {
    ctx.fillStyle = GOLD; ctx.fillRect(0, 0, W, H);
    ctx.fillStyle = C.navy; ctx.fillRect(2, 2, W - 4, H - 4);
    var ts = Math.max(1, Math.min(24, Math.round(H / 22), Math.floor((W - 16) / G.width(r.clock)))), ds = Math.max(1, Math.min(14, Math.round(H / 45), Math.floor((W - 16) / G.width(r.date))));
    var y = 3 + 2 * Math.min(3, ts);
    G.textC(ctx, r.clock, W / 2, y, C.white, ts); y += 5 * ts + 2 * ds;
    G.textC(ctx, r.date, W / 2, y, C.yellow, ds); y += 5 * ds + 4;
    drawSig(r, 8, y, W - 16, H - 6 - y, Math.max(2, Math.round(H / 90)));
    buttons.push({ x: 0, y: 0, w: W, h: H, fn: function () { setSmall(false); }, label: 'SIGNED CARD' });
  }
  /** SAVE: the strokes with the figures in fd.hall (the last 20); signed again, in its own place. The card then shrinks to the small box in SINGLE
   *  SCREEN; otherwise it comes back. The store is read again first: SIGNED CARDS in the menus deletes them there (0.17). */
  function cardSave(r) {
    if (!r.ink.length) return;
    var at = -1, e = { u: 1, dev: !!r.dev, ink: r.ink, date: r.date, clock: r.clock, time: r.time, percent: r.p.percent, t: r.t, et: r.p.et, mt: r.p.mt, pt: r.p.pt, ab: r.ab };
    hall = load('fd.hall', []); if (!Array.isArray(hall)) hall = [];
    hall.forEach(function (h, i) { if (h && h.t === r.t) at = i; });
    if (at >= 0) hall[at] = e; else hall.push(e);
    hall = hall.slice(-20); save('fd.hall', hall);
    r.saved = true; cardPress = null; cardAt = ms();                     // SIGN AGAIN takes SAVE's place on the card: the wait covers that too
    if (inPanel() && Native.panelCompact) { endPad = false; padBox = null; setSmall(true); }   // straight to the box: the app drops the big field's size with it
    else setFull(false);
  }
  // page pixels under a touch; the canvas is smaller than the window in the SINGLE SCREEN panel
  function pageXY(e) { var b = cv.getBoundingClientRect(); return [(e.clientX - b.left) * W / Math.max(1, b.width), (e.clientY - b.top) * H / Math.max(1, b.height)]; }
  function shapeNow() { return innerWidth + 'x' + innerHeight + 'x' + (window.devicePixelRatio || 1); }
  function reshaped() { if (shapeNow() !== shape) resize(); }
  // The card's touches, ahead of the page's own. The pen is eased and curved for a fingertip.
  function hitAt(x, y) { for (var i = buttons.length - 1; i >= 0; i--) { var b = buttons[i]; if (x >= b.x && x < b.x + b.w && y >= b.y && y < b.y + b.h) return b; } return null; }
  function inkPoint(x, y) {                                              // held inside the field: off its edge the line runs along it
    var f = padBox, U = Math.min(f.w, f.h), m = 2 + (f.pen >> 1);
    return [+(Math.max(m, Math.min(f.w - m - 1, x - f.x)) / U).toFixed(4), +(Math.max(m, Math.min(f.h - m - 1, y - f.y)) / U).toFixed(4)];
  }
  function inkTo(x, y) {
    var r = cardShown(); if (!r || !padBox || !r.ink.length) return;
    var st = r.ink[r.ink.length - 1], q = inkPoint(x, y);
    if (q[0] !== st[st.length - 2] || q[1] !== st[st.length - 1]) st.push(q[0], q[1]);
  }
  cv.addEventListener('pointerdown', function (e) {
    reshaped();
    var r = cardShown(), wait = ms() - cardAt < CARD_WAIT;
    if (!r && !wait) { cardPress = null; return; }
    e.stopImmediatePropagation(); mapDrag = null;
    if (cardPress && !(e.isPrimary && e.pointerType === cardPress.type)) return; // a second pointer: a resting palm. (A first one again: the last one's lift never came)
    cardPress = { id: e.pointerId, type: e.pointerType };
    try { cv.setPointerCapture(e.pointerId); } catch (err) {}
    if (wait) return;                                                    // the whole press does nothing, its lift too
    var q = pageXY(e), x = q[0], y = q[1], f = endPad ? padBox : null;
    if (f && x >= f.x && x < f.x + f.w && y >= f.y && y < f.y + f.h) {
      var v = padView(r, f), U = Math.min(f.w, f.h);
      if (!v.own) {                                                      // ink shown fitted in: from here on that is where it is
        r.ink = r.ink.map(function (st) { return st.map(function (s, i) { return i & 1 ? (v.y + s * v.k - f.y) / U : (v.x + s * v.k - f.x) / U; }); }); inkVer++;
      } else r.ink = r.ink.slice();                                      // a saved card's strokes are left as they were saved
      r.saved = false; r.ink.push(inkPoint(x, y));
      cardPress.pen = true; cardPress.x = x; cardPress.y = y;
      draw(); return;
    }
    cardPress.b = hitAt(x, y);
  }, true);
  cv.addEventListener('pointermove', function (e) {
    if (cardPress || cardShown()) { e.stopImmediatePropagation(); reshaped(); }
    var c = cardPress;
    if (!c || e.pointerId !== c.id || !c.pen) return;
    var q = pageXY(e); c.x += (q[0] - c.x) * SIG_EASE; c.y += (q[1] - c.y) * SIG_EASE;
    inkTo(c.x, c.y); draw();
  }, true);
  cv.addEventListener('pointerup', function (e) {
    if (cardPress) { e.stopImmediatePropagation(); reshaped(); }
    var c = cardPress, r = cardShown();
    if (!c) { if (r) { e.stopImmediatePropagation(); mapDrag = null; } return; }   // a press begun before the card came up
    if (e.pointerId !== c.id) return;
    var q = pageXY(e), b = c.b;
    cardPress = null;
    if (c.pen) { inkTo(q[0], q[1]); draw(); return; }
    if (r && b && b.fn && (b.any || (q[0] >= b.x - 8 && q[0] < b.x + b.w + 8 && q[1] >= b.y - 8 && q[1] < b.y + b.h + 8))) { b.fn(1); draw(); }
  }, true);
  cv.addEventListener('pointercancel', function (e) {                    // the system took the touch: what was written stays
    if (!cardPress || e.pointerId !== cardPress.id) return;
    cardPress = null; e.stopImmediatePropagation(); draw();
  }, true);

  // ------------------------------------------------------------------ buttons
  function bigButton(label, x, y, w, h, hot, fn) {
    ctx.fillStyle = hot ? C.plum : C.green3; ctx.fillRect(x, y, w, h);
    ctx.fillStyle = hot ? C.pink : C.green; ctx.fillRect(x, y, w, 1); ctx.fillRect(x, y + h - 1, w, 1);
    G.textC(ctx, label, x + w / 2, y + Math.floor((h - 5) / 2), C.white);
    buttons.push({ x: x, y: y, w: w, h: h, fn: fn, label: label });
  }
  function button(label, x, y, w, fn) { bigButton(label, x, y, w, 12, false, fn); }
  var kitPic;
  var kitAt = -999;
  /** The title capture, tried again every 5 s until there is one: it's made when a ROM is first picked, maybe after this page is up. */
  function titlePic() {
    if (kitPic === undefined || (kitPic === null && tickN - kitAt >= 75)) {
      kitPic = null; kitAt = tickN;
      var K = window.FuKit;
      if (K && DUAL && Native.kit) { try { var s = Native.kit(); if (s) { K.load(G.b64(s)); kitPic = K.pic(); } } catch (e) { kitPic = null; } }
    }
    return kitPic;
  }

  // ------------------------------------------------------------------ tabs: the map screen's green buttons
  var TAB_NAMES = { status: 'STATUS', map: 'MAP' }, BACK_W = 34;
  function drawTabs() {
    // FF has the corner; over the game (LINK PANEL from the pause menu) BACK, to the game, is beside it (it was a row in OPTIONS)
    var over = DUAL && Native.overlay && Native.overlay(), bw = over ? Math.round(BACK_W * layout.tabH / 14) : 0;
    var y = layout.tabY, w = Math.floor((W - (DUAL && Native.ff ? ffW() : 0) - bw) / tabs.length), h = layout.tabH, ty = y + 2 + ((h - 7) >> 1);
    ctx.fillStyle = C.dgrey; ctx.fillRect(0, y, W, h);
    ctx.fillStyle = C.silver; ctx.fillRect(0, y, W, 1);
    tabs.forEach(function (t, i) {
      var sel = t === tab, x = i * w;
      ctx.fillStyle = sel ? C.green3 : C.navy; ctx.fillRect(x + 2, y + 2, w - 4, h - 3);
      ctx.fillStyle = sel ? C.green : C.teal; ctx.fillRect(x + 2, y + 2, w - 4, 1); ctx.fillRect(x + 2, y + 2, 1, h - 3); ctx.fillRect(x + w - 3, y + 2, 1, h - 3);
      G.textC(ctx, TAB_NAMES[t], x + w / 2, ty, sel ? C.yellow : C.pale2);
      buttons.push({ x: x, y: y, w: w, h: h, fn: function () { tab = t; }, label: TAB_NAMES[t] });
      mark('tab_' + t, x, y, w, h);
    });
    if (over) {
      var bx = w * tabs.length;
      ctx.fillStyle = C.navy; ctx.fillRect(bx + 2, y + 2, bw - 4, h - 3);
      ctx.fillStyle = C.teal; ctx.fillRect(bx + 2, y + 2, bw - 4, 1); ctx.fillRect(bx + 2, y + 2, 1, h - 3); ctx.fillRect(bx + bw - 3, y + 2, 1, h - 3);
      G.textC(ctx, 'BACK', bx + bw / 2, ty, C.white);
      buttons.push({ x: bx, y: y, w: bw, h: h, fn: function () { Native.close(); }, label: 'BACK' });
    }
    mark('tabs', 0, y, w * tabs.length, h);
  }

  function press(b, x) { if (b.fn) b.fn(x - b.x < b.w / 3 ? -1 : 1); draw(); }
  function tapAt(x, y) {
    for (var i = buttons.length - 1; i >= 0; i--) {
      var b = buttons[i];
      if (x >= b.x && x < b.x + b.w && y >= b.y && y < b.y + b.h) { press(b, x); return; }
    }
  }
  function inMap(x, y) { var b = mapBox; return b && x >= b.x && x < b.x + b.w && y >= b.y && y < b.y + b.h; }
  cv.addEventListener('pointermove', function (e) {
    if (!mapDrag || e.pointerId !== mapDrag.id) return;
    var q = pageXY(e), x = q[0], y = q[1], dx = x - mapDrag.x, dy = y - mapDrag.y;
    if (!mapDrag.moved && Math.abs(dx) + Math.abs(dy) > 5) mapDrag.moved = true;
    if (mapDrag.moved) { mapPan.x = mapDrag.px + dx; mapPan.y = mapDrag.py + dy; draw(); }
  });
  cv.addEventListener('pointerup', function (e) {
    if (mapDrag && e.pointerId === mapDrag.id) {
      var md = mapDrag; mapDrag = null;
      if (!md.moved) { opts.zoom = opts.zoom === 2 ? 1 : 2; mapPan.x = mapPan.y = 0; followX = null; save('fd.opts', opts); draw(); }
    }
  });
  cv.addEventListener('pointerdown', function (e) {
    var q = pageXY(e), x = q[0], y = q[1];
    if (tourShown) { tapAt(x, y); return; }                  // the tour's card takes every tap: no drags under it
    if (inMap(x, y)) {
      mapDrag = { id: e.pointerId, x: x, y: y, px: mapPan.x, py: mapPan.y, moved: false };
      try { cv.setPointerCapture(e.pointerId); } catch (err) {}
      return;
    }
    for (var i = buttons.length - 1; i >= 0; i--) {
      var b = buttons[i];
      if (x >= b.x && x < b.x + b.w && y >= b.y && y < b.y + b.h) { press(b, x); return; }
    }
  });
  // ------------------------------------------------------------------ the Link screen's app tour (0.12, DUAL PLAYBOOK 14, after Shantae Dual 0.62)
  // Starts by itself once a game has played calmly for 3 s (in a room, not paused, no scene, no report), the first time; LINK TOUR, under SETTINGS >
  // LINK PANEL in the pause menu, shows it again (onMenu). Each step shows its tab, frames the part it's about in gold (recorded by mark() as the page draws it), dims the rest and says what
  // the part does. The game keeps running: a scene, the pause menu or the ending hides the tour, which comes back at the same step. At the end the
  // player's tab comes back. Dual only (DUAL): mark() stores nothing without it. Seen mark: 'fd.tour' (the launcher's is 'fd.menuTour').
  var TOUR_KEY = 'fd.tour', tourBox = {}, tourStep = -1, tourAsked = false, tourCalm = 0, tourShown = false, tourCard = null, tourSaved = null, TOUR_CALM = 45;
  function mark(k, x, y, w, h) { if (DUAL) tourBox[k] = { x: x, y: y, w: w, h: h }; }
  function tourSeen() { try { return !!store.getItem(TOUR_KEY); } catch (e) { return false; } }
  function tourMark() { try { store.setItem(TOUR_KEY, '1'); } catch (e) {} }
  function tourCalmNow() {
    return !!ram && ram.main === MODE_INGAME && ram.sub === 2 && !quiet && !cardShown() && !(Native.paused && Native.paused());
  }
  function tourLive() {
    if (!DUAL || tourStep < 0 || !ram || quiet || cardShown()) return false;
    var ending = ram.main === MODE_ENDING || ram.main === MODE_CREDITS;
    return !ending && !(Native.paused && Native.paused());
  }
  function tourTick() {
    if (!DUAL) return;
    tourCalm = tourCalmNow() ? tourCalm + 1 : 0;
    if (tourStep < 0 && !tourAsked && tourCalm >= TOUR_CALM && !tourSeen()) { tourAsked = true; tourBegin(); }
  }
  function tourBegin() { if (!tourSaved) tourSaved = { tab: tab }; tourStep = 0; }
  function tourEnd(seen) {
    tourStep = -1;
    if (tourSaved) { if (tabs.indexOf(tourSaved.tab) >= 0) tab = tourSaved.tab; tourSaved = null; }
    if (seen) tourMark();
  }
  /** [id, title, words, tab, parts] for each step, from the layout and what the page has: the first part that leaves room for the card is framed */
  function tourSteps() {
    var s = [['tabs', 'THE LINK SCREEN', 'THIS SCREEN FOLLOWS THE GAME. TAP MAP OR STATUS AT THE BOTTOM TO SWITCH. THE GAME KEEPS RUNNING DURING THE TOUR.', 'map', ['tabs']]];
    s.push(['map', 'THE MAP', 'THE SECTOR\'S MAP FROM THE GAME. SAMUS IS THE BLINKING SQUARE, AND A RED DIAMOND MARKS EACH BOSS STILL TO BEAT. TAP THE MAP TO SWITCH BETWEEN X1 AND X2, AND DRAG IT TO LOOK AROUND.', 'map', ['map', 'tab_map']]);
    s.push(['sectors', 'SECTORS', 'TAP < OR > TO READ ANOTHER SECTOR\'S MAP. AFTER EIGHT SECONDS THE MAP GOES BACK TO SAMUS\'S SECTOR.', 'map', ['sectors']]);
    if (opts.guide) s.push(['next', 'NEXT', 'WHERE TO GO NEXT. TAP NEXT TO SHOW IT, WITH THE WAY THERE ON THE MAP, AND AGAIN TO HIDE IT. IT HIDES AGAIN AT EACH NEW STEP, SO IT NEVER SPOILS.', 'map', ['next']]);
    s.push(['status', 'STATUS', 'TRACK YOUR SECTOR, PLAY TIME, ENERGY, MISSILES AND POWER BOMBS AS YOU PLAY.', 'status', ['statusScreen', 'tab_status']]);
    s.push(['stats', 'TANKS AND COUNTS', 'HER E-TANKS, THE HATCH LEVELS THAT ARE OPEN, ITEMS COLLECTED AND TANKS FOUND IN THIS SECTOR.', 'status', ['stats', 'tab_status']]);
    s.push(['abilities', 'ABILITIES', 'UPGRADES LIGHT UP AS YOU COLLECT THEM. EACH GROUP SHOWS HOW MANY YOU HAVE.', 'status', ['abilities', 'tab_status']]);
    if (DUAL && Native.ff) s.push(['ff', 'FAST-FORWARD', 'TAP FF TO SPEED THE GAME UP, AND AGAIN FOR NORMAL SPEED. IT LIGHTS WHILE IT IS ON.', 'map', ['ff']]);
    s.push(['menu', 'THE PAUSE MENU', 'SAVE STATES, THE 3D VIEW AND THE MAP\'S OPTIONS ARE IN THE PAUSE MENU: PRESS BACK, OR SELECT AND START TOGETHER. SETTINGS > LINK PANEL THERE SHOWS THIS TOUR AGAIN.', 'map', []]);
    return s;
  }
  /** Before anything is drawn: the step's tab (not saved) */
  function tourApply() {
    if (!tourLive()) return;
    var st = tourSteps()[tourStep];
    if (!st) { tourEnd(true); return; }
    if (tabs.indexOf(st[3]) >= 0) tab = st[3];
  }
  function tourGo(n) { var N = tourSteps().length; if (n < 0) tourEnd(false); else if (n >= N) tourEnd(true); else tourStep = n; }
  function tourWrap(s, w) {
    var lines = [''];
    String(s).split(' ').forEach(function (wd) { wd = G.fit(wd, w); var t = lines[lines.length - 1]; if (t && G.width(t + ' ' + wd) > w) lines.push(wd); else lines[lines.length - 1] = t ? t + ' ' + wd : wd; });
    return lines;
  }
  /** Where the card goes round part p (null: the middle): the bigger space above or below, else the other, else beside, the wider side first */
  function tourPlace(p, words) {
    var cw = Math.min(W - 16, 240), lines = tourWrap(words, cw - 20), ch = 29 + lines.length * 8 + 11;
    if (!p) return { x: (W - cw) >> 1, y: (H - ch) >> 1, w: cw, h: ch, lines: lines, where: 'middle' };
    var above = p.y - 4 - 2, below = H - (p.y + p.h + 4) - 2, fa = above >= ch + 2, fb = below >= ch + 2;
    if (fa && (above >= below || !fb)) return { x: (W - cw) >> 1, y: Math.max(2, Math.min(Math.round((p.y - 4 - ch) / 2), p.y - 6 - ch)), w: cw, h: ch, lines: lines, where: 'above' };
    if (fb) { var top = p.y + p.h + 4; return { x: (W - cw) >> 1, y: Math.max(top + 2, Math.min(top + Math.round((H - top - ch) / 2), H - 2 - ch)), w: cw, h: ch, lines: lines, where: 'below' }; }
    var left = p.x - 6, right = W - (p.x + p.w + 4) - 2, side = right >= left ? 'right' : 'left', room = Math.min(240, (side === 'right' ? right : left) - 2);
    if (room < 120) return null;
    lines = tourWrap(words, room - 20); ch = 29 + lines.length * 8 + 11;
    if (ch > H - 4) return null;
    return { x: side === 'right' ? p.x + p.w + 6 : p.x - 6 - room, y: Math.max(2, Math.min(H - 2 - ch, Math.round(p.y + p.h / 2 - ch / 2))), w: room, h: ch, lines: lines, where: side };
  }
  function tourPart(k) {
    var b = tourBox[k]; if (!b) return null;
    var x0 = Math.max(3, b.x), y0 = Math.max(3, b.y), x1 = Math.min(W - 3, b.x + b.w), y1 = Math.min(H - 3, b.y + b.h);
    return x1 > x0 && y1 > y0 ? { x: x0, y: y0, w: x1 - x0, h: y1 - y0, key: k } : null;
  }
  /** Last in the draw: the dim, the frame, the catch-all, the card, its buttons */
  function drawTour() {
    var steps = tourSteps(), st = steps[tourStep];
    if (!st) return;
    var part = null, card = null;
    for (var i = 0; i < st[4].length && !card; i++) { part = tourPart(st[4][i]); if (part) card = tourPlace(part, st[2]); }
    if (!card) { part = null; card = tourPlace(null, st[2]); }        // a part not drawn yet (a map still being read): the card in the middle
    ctx.fillStyle = 'rgba(0,0,0,0.6)';
    if (part) {
      var hx = part.x - 3, hy = part.y - 3, hw = part.w + 6, hh = part.h + 6;
      ctx.fillRect(0, 0, W, hy); ctx.fillRect(0, hy + hh, W, H - hy - hh); ctx.fillRect(0, hy, hx, hh); ctx.fillRect(hx + hw, hy, W - hx - hw, hh);
      ctx.fillStyle = '#ffd23c';                                    // 2 px of gold just outside the part, inside the 3 px clamp
      ctx.fillRect(part.x - 3, part.y - 3, part.w + 6, 2); ctx.fillRect(part.x - 3, part.y + part.h + 1, part.w + 6, 2);
      ctx.fillRect(part.x - 3, part.y - 1, 2, part.h + 2); ctx.fillRect(part.x + part.w + 1, part.y - 1, 2, part.h + 2);
    } else ctx.fillRect(0, 0, W, H);
    buttons.push({ x: 0, y: 0, w: W, h: H, fn: function () {}, label: 'TOUR' });      // the catch-all, before the card's buttons
    panel(card.x, card.y, card.w, card.h);
    G.text(ctx, st[1], card.x + 10, card.y + 6, C.yellow);
    G.textR(ctx, (tourStep + 1) + '/' + steps.length, card.x + card.w - 10, card.y + 6, C.pale2);
    card.lines.forEach(function (l, j) { G.text(ctx, l, card.x + 10, card.y + 18 + j * 8, C.white); });
    var bh = 11, bw = 44, by = card.y + card.h - 7 - bh, first = tourStep === 0, last = tourStep === steps.length - 1;
    var bs = [{ x: card.x + 7, label: first ? 'SKIP' : 'BACK', fn: function () { if (first) tourEnd(true); else tourGo(tourStep - 1); } },
              { x: card.x + card.w - 7 - bw, label: last ? 'DONE' : 'NEXT', fn: function () { tourGo(tourStep + 1); } }];
    bs.forEach(function (b, j) {
      ctx.fillStyle = j ? '#ffd23c' : C.teal; ctx.fillRect(b.x, by, bw, bh);
      ctx.fillStyle = j ? C.green3 : C.navy; ctx.fillRect(b.x + 1, by + 1, bw - 2, bh - 2);
      G.textC(ctx, b.label, b.x + bw / 2, by + 3, j ? C.yellow : C.white);
      buttons.push({ x: b.x, y: by, w: bw, h: bh, fn: b.fn, label: 'TOUR ' + b.label });
    });
    tourShown = true;
    tourCard = { step: tourStep, id: st[0], title: st[1], words: st[2], lines: card.lines, tab: tab, frame: part, part: part ? part.key : null,
                 card: { x: card.x, y: card.y, w: card.w, h: card.h }, where: card.where, buttons: bs.map(function (b) { return { x: b.x, y: by, w: bw, h: bh, label: b.label }; }) };
  }
  window._linkTour = function () { return { live: tourLive(), shown: tourShown, card: tourShown ? tourCard : null, step: tourStep, calm: tourCalm, seen: tourSeen(),
    tab: tab, steps: tourSteps().map(function (s) { return [s[0], s[1], s[2], s[3], s[4]]; }), parts: tourBox, W: W, H: H }; };
  window._linkTourGo = function (n) { if (n < 0) tourEnd(false); else { if (tourStep < 0) tourBegin(); tourGo(n); } draw(); };
  window._linkTourReset = function () { try { store.removeItem(TOUR_KEY); } catch (e) {} tourAsked = false; tourCalm = 0; };

  window.__fu = { setTab: function (t) { tab = t; draw(); }, goal: function () { return ram ? goal() : null; },
    seen: function () { return ram ? { main: ram.main, area: ram.area, room: ram.roomN, event: ram.event, energy: ram.energy, maxEnergy: ram.maxEnergy, missiles: ram.missiles, cell: [ram.cell[0], ram.cell[1]], items: progress() } : null; }, tick: tick, tab: function () { return tab; }, size: function () { return [W, H]; },
    layout: function () { return layout; }, buttons: function () { return buttons.map(function (b) { return { x: b.x, y: b.y, w: b.w, h: b.h, label: b.label }; }); },
    tap: function (x, y) { tapAt(x, y); }, opts: function () { return opts; }, at: function (n) { tickN = n; draw(); }, parts: function () { return tourBox; },
    bosses: function (a) { return ram ? bossMarks(a) : []; }, view: function (a) { viewArea = a; viewUntil = tickN + 100000; draw(); },
    quiet: function () { return { quiet: quiet, run: quietRun, logo: logoBox, closed: reportClosed, report: !!cardShown(), sig: sigBox, next: nextShown }; },
    // the mission report (tests/padtest.py)
    end: function () { var r = cardShown(); return { live: endingUp, closed: reportClosed, shown: r ? (r === heldCard ? 'held' : 'live') : null, sigBox: sigBox, pad: endPad, padBox: padBox, small: endSmall,
      strokes: r ? r.ink.map(function (st) { return st.slice(); }) : null, pressed: !!cardPress, wait: Math.max(0, CARD_WAIT - (ms() - cardAt)),
      card: r ? { date: r.date, clock: r.clock, time: r.time, percent: r.p.percent, saved: !!r.saved, dev: !!r.dev, t: r.t } : null,
      hall: load('fd.hall', []).map(function (h) { return { t: h.t, date: h.date, u: h.u || 0, sig: (h.sig || '').length, strokes: (h.ink || []).length }; }) }; } };

  resize();
  loadRom();
  setInterval(tick, 66);
})();
