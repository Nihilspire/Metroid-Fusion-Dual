/* menu.js - launcher and pause menu for Fusion Dual. Talks to MainActivity.Host (window.Host).
 * Drawn in the game's own font and colours, from the player's ROM (../link/fusgfx.js). Since 0.12 the backdrop is a pixel scene drawn in code
 * (scene.js, MFScene: the station over SR388, DUAL PLAYBOOK 05), with the game's logo over it on the launcher, cut from the title captured on first
 * start (fuskit.js). Every pixel a whole number of screen pixels and a 15-bit colour.
 * 0.17: Portrait of Ruin Dual's standard layout and tree (Dual Playbook 05 "Launcher and pause", after Fire Emblem Dual 0.79 and Metroid Dual
 * 0.58): six launcher rows, everything else under SETTINGS, one centred column of buttons a page. */
(function () {
  'use strict';
  var H0 = window.Host || {   // browser preview stub
    info: function () { return JSON.stringify({ version: 'dev', mode: 'launcher', rom: { present: false }, auto: false, settings: {}, slots: [], screens: {} }); },
    binds: function () { return '[]'; }
  };
  var K = window.FuKit || { ok: false };
  var INK = function () { var C = FG.C || {}; return { shade: C.navy, gold: C.yellow, white: C.white, gray: C.pale2, blue: C.cyan, green: C.green, red: C.red }; };
  /* The pause computer's look: the file select's teal glass, with a cyan edge, from the ROM's palette. */
  var FE = {
    ok: false,
    init: function (f) { this.ok = FG.init(f); return this.ok; },
    b64: function (s) { return FG.b64(s); },
    width: function (s) { return FG.width(s); },
    fit: function (s, w) { return FG.fit(s, w); },
    write: function (c, s, x, y, ink) { FG.text(c, s, x, y + 5, INK()[ink] || INK().white); },
    panel: function (c, x, y, w, h) {
      var C = FG.C;
      c.fillStyle = C.navy; c.fillRect(x, y, w, h);
      c.fillStyle = C.cyan4; c.fillRect(x, y, w, 1); c.fillRect(x, y + h - 1, w, 1); c.fillRect(x, y, 1, h); c.fillRect(x + w - 1, y, 1, h);
      c.fillStyle = C.cyan; c.fillRect(x, y, 4, 1); c.fillRect(x, y, 1, 4); c.fillRect(x + w - 4, y + h - 1, 4, 1); c.fillRect(x + w - 1, y + h - 4, 1, 4);
    },
    statusArt: function () { return FG.status || null; }
  };
  // The buttons' colours before there's a ROM (and so no palette)
  var NOPAL = { cyan: '#58d8f8', cyan4: '#3060a0', navy: '#101038', plum: '#582050', pink: '#f85888', blue3: '#283060', green: '#10f880', green3: '#108048', teal: '#205070' };
  function pal() { return FE.ok && FG.C ? FG.C : NOPAL; }
  var cv = document.getElementById('c'), ctx = cv.getContext('2d', { willReadFrequently: true });   // gbaColours() reads it back each frame
  var W = 240, H = 160, info = {}, page = 'main', sel = -1, scroll = 0, rows = [], tick = 0, toastMsg = '', toastT = 0;
  var thumbs = {}, binds = [], waiting = -1, kitTried = false, fontTried = -1;
  var hit = [];

  function refreshInfo() {
    try { info = JSON.parse(H0.info()); } catch (e) { info = {}; }
    var crc = (info.rom || {}).ok ? info.rom.crc : null;
    if (H0.rom && crc && fontTried !== crc) {                     // 0.31: read again for another ROM (Europe, USA): their data sits in different places
      if (fontTried !== -1) { K.ok = false; kitTried = false; }
      fontTried = crc; FE.init(function (o, l) { return H0.rom(o, l); });
    }
    if (!K.ok && !kitTried && info.kit === 'ready' && H0.kit) { kitTried = true; try { K.load(FE.b64(H0.kit())); } catch (e) { K.ok = false; } }
    if (info.kit === 'working') { kitTried = false; K.ok = false; }
  }
  window.refresh = function () {
    var was = (rows[sel] || {}).label;
    refreshInfo(); if (page === 'ach') loadAch(); build();   // 0.12: the achievements read again
    // the cursor stays on its row: the app calls this as a display comes or goes too (0.17), and the pause menu's LINK PANEL row goes with it
    if ((rows[sel] || {}).label !== was) pickRow(was);
    draw(); music();
  };
  window.show = function (mode) { appAsleep = false; refreshInfo(); page = 'main'; sel = -1; scroll = 0; disarm(); cardArm = null; thumbs = {}; stack = []; st.arm = null; build(); draw(); music(); };
  window.toast = function (m) { toastMsg = m; toastT = tick + 40; draw(); };
  // The scene only moves while it can be seen (a hidden WebView keeps its timers): the app calls musicStop when the menu hides or the app
  // goes to the background, musicStart when it comes back, show() when the menu opens (the names are the playbook's, from menus with music).
  var appAsleep = false, docAsleep = false;
  window.musicStart = function () { appAsleep = false; draw(); music(); };
  window.musicStop = function () { appAsleep = true; music(); };
  document.addEventListener('visibilitychange', function () { docAsleep = document.hidden; if (!docAsleep && !appAsleep) draw(); music(); });
  // Menu music (0.27): the game's own title theme, recorded from the player's ROM and played by the app (TitleMusic.java). On the launcher only, and only
  // while it can be seen; asking for what it's already doing changes nothing
  function music() {
    if (H0.titleMusic) H0.titleMusic(info.mode === 'launcher' && (info.settings || {}).music !== false && info.titleMusic === 'ready' && !appAsleep && !docAsleep);
  }
  // CONTROLLER BUTTONS (0.12): the row changed; -1 cancelled (BACK); -2 refused (a combo's key the same as the COMBO KEY)
  window.onRebind = function (i) {
    waiting = -1; loadBinds(); build();
    if (i === -1) toast('Not changed'); else if (i === -2) toast('Not changed: that is the combo key');
    draw();
  };
  window.__menu = { page: function () { return page; }, rows: function () { return rows.map(function (r) { return r.label; }); },   // tests
    size: function () { return [W, H]; }, now: function () { return tick; }, asleep: function () { return appAsleep || docAsleep; },
    // 0.17: the launcher's fixed plan (layout()), and the plan the page on screen was last drawn with (columnPage)
    layout: function () { var l = layout(); return { x0: l.x0, y0: l.y0, blockW: l.blockW, blockH: l.blockH, colW: l.colW, cols: l.cols, pitch: l.pitch, bh: l.bh, head: l.head.kind,
      hx: (W - l.head.w) >> 1, hy: l.headY, hw: l.head.w, hh: l.head.h, dual: l.head.dual, lineY: l.lineY, footY: l.footY, box: l.box, boxBehind: l.boxBehind, scroll: l.scroll }; },
    plan: function () { if (!lastPlan) return null; var p = lastPlan.P; return { cols: p.cols, colW: p.colW, pitch: p.pitch, bh: p.bh, head: p.head.kind, dual: p.head.dual, x0: p.x0, y0: p.y0,
      blockW: p.blockW, blockH: p.blockH, lineY: p.lineY, footY: p.footY, headY: p.headY, scroll: p.scroll, visible: p.visible || 0, at: p.at, idx: lastPlan.idx, lines: lastPlan.lines }; },
    armed: function () { return armed ? { label: armed.label, line: armed.line } : null; },
    heading: function () { return page === 'main' ? '' : heading(page); }, foot: function () { return footText(); },
    helps: function () { return rows.map(function (r) { return r.head ? '' : helpOf(r); }); },
    hits: function () { return hit.map(function (h) { return { x: h.x, y: h.y, w: h.w, h: h.h, label: h.label || '' }; }); },
    values: function () { return rows.map(function (r) { return r.head ? '#' + r.head : r.value || ''; }); }, sel: function () { return sel; },
    toast: function () { return toastT > tick ? toastMsg : ''; },
    states: function () { var a = stArmed(); return { sel: st.sel, arm: a ? a.act + ' ' + a.n : '', line: stLine(), side: stSide,
      buttons: stB.map(function (b, i) { return { x: b.x, y: b.y, w: b.w, h: b.h, label: stLabel(i), dim: stDim(i) }; }), W: W, H: H }; },
    press: function (i) { st.sel = i; stPress(i); refreshInfo(); build(); draw(); }, select: function (i) { st.sel = i; draw(); },
    tick: function (n) { tick += n || 1; draw(); } };

  // GBA pixels (0.12, after Fire Emblem Dual 0.44): every game pixel the same whole number of device pixels, s = the most that still shows the
  // GBA's 240 x 160; the canvas as many game pixels as cover the screen, centred (its overhang under a game pixel). Smaller screens stretch, as before.
  var scr = { kx: 1, ky: 1, ox: 0, oy: 0 };
  function resize() {
    if (!(innerWidth >= 1 && innerHeight >= 1)) return;      // a page that's hidden is 0 x 0: the size stays as it was (0.17, River King Dual 0.27's fault)
    var dpr = window.devicePixelRatio || 1, dw = Math.max(1, Math.round(innerWidth * dpr)), dh = Math.max(1, Math.round(innerHeight * dpr));
    var s = Math.min(Math.floor(dw / 240), Math.floor(dh / 160));
    if (s >= 1) {
      W = Math.ceil(dw / s); H = Math.ceil(dh / s);
      scr = { kx: s / dpr, ky: s / dpr, ox: -Math.floor((W * s - dw) / 2) / dpr, oy: -Math.floor((H * s - dh) / 2) / dpr };
    } else {
      var r = Math.max(0.25, Math.min(8, innerWidth / innerHeight));       // a sliver, on its way in or out, isn't a shape to draw for
      if (r >= 1.5) { H = 160; W = Math.max(240, Math.round(160 * r)); } else { W = 240; H = Math.round(240 / r); }
      scr = { kx: innerWidth / W, ky: innerHeight / H, ox: 0, oy: 0 };
    }
    cv.style.left = scr.ox + 'px'; cv.style.top = scr.oy + 'px'; cv.style.width = W * scr.kx + 'px'; cv.style.height = H * scr.ky + 'px';
    cv.width = W; cv.height = H; ctx.imageSmoothingEnabled = false;
    if (pv) { pv.width = Math.max(1, Math.round(innerWidth * dpr)); pv.height = Math.max(1, Math.round(innerHeight * dpr)); }   // RA's pictures, sharp
    draw();
  }
  addEventListener('resize', resize);

  // ------------------------------------------------------------------ pages
  function set(k, v) { H0.set(k, String(v)); info.settings[k] = v; }
  function cycle(k, list, dir) {
    var i = list.indexOf(String(info.settings[k] == null ? list[0] : info.settings[k])); i = (i + (dir || 1) + list.length) % list.length; set(k, list[i]);
  }
  function onoff(v) { return v ? 'On' : 'Off'; }
  function Cap(s) { return String(s).charAt(0).toUpperCase() + String(s).slice(1); }
  function ls(k, d) { try { var v = JSON.parse(localStorage.getItem(k)); return v == null ? d : v; } catch (e) { return d; } }
  // The Link page's own settings (LINK PANEL, 0.17): the two pages share the file:// origin's store; the app passes each change on (link.js onMenu)
  function linkOpts() {
    var o = ls('fd.opts', {}), r = { reveal: false, guide: true, zoom: 1, tabSize: 0 };
    for (var k in o) if (o[k] != null) r[k] = o[k];
    return r;
  }
  function setLink(k, v) {
    var o = linkOpts(), m = { opts: {} }; o[k] = v; m.opts[k] = v;
    try { localStorage.setItem('fd.opts', JSON.stringify(o)); } catch (e) {}
    if (H0.tellLink) H0.tellLink(JSON.stringify(m));
  }

  // Each page's name and the page it's under: the heading says the way there ("Settings - Picture")
  var PAGES = { settings: ['Settings'], picture: ['Picture', 'settings'], two: ['Two-screen options', 'picture'], '3d': ['3D view', 'picture'], fx: ['Effects', '3d'], fx2: ['2D effects', 'picture'], gameplay: ['Gameplay', 'settings'],
                dev: ['Playtest codes', 'gameplay'], panel: ['Link panel', 'settings'], touch: ['Touch pad', 'settings'], buttons: ['Controller buttons', 'settings'],
                ra: ['RetroAchievements', 'settings'] };
  // The line under the column: what the picked row does. Keys: the label, or page:label where a label means different things. One line at the GBA's
  // own 240 pixels (tests/menustdtest.py measures them).
  var HELP = {
    'settings:Picture': 'Screens, 3D view, borders', 'settings:Gameplay': 'Speed, rewind, sound',
    'settings:Link panel': 'On or off, tabs, guide, map', 'settings:Touch pad': 'The on-screen buttons',
    'settings:Controller buttons': 'Which button does what', 'settings:RetroAchievements': 'From retroachievements.org',
    'settings:Signed cards': 'The reports you signed',
    'Two-screen options': 'Split, swap, side panel', 'picture:3D view': 'The game in 3D, its camera',
    'Wide picture': 'More of the room at each side', '2D effects': 'Light and water for 2D too',
    'Picture shape': '3:2 as on the GBA, or wide', 'Integer scale': 'Even pixels, smaller picture',
    'GBA LCD colors': 'Colors as the GBA showed them', 'Frame blend': 'Mixes frames, as the GBA did',
    'Borders': 'Frames in the area\'s style', 'Show FPS': 'The frame rate, in the corner',
    'Split': 'One screen, game and Link', 'Hinge gap': 'Room for a hinge between', 'Swap screens': 'The game on the other screen',
    'Link side panel': 'The Link beside the game', 'Second display': 'The Link on a 2nd screen or TV',
    '3d:3D view': 'The 2D game, or the 3D view', 'Camera': 'Where the camera looks from', 'Depth': 'How deep the blocks are',
    'Effects': 'Light, liquids, shadows', 'Light and glow': 'Acid, shots and lamps shine', 'Living liquids': 'Surfaces, ripples, depth',
    'Shadows': 'Samus and the walls cast them', 'Vapor and dust': 'Over lava and acid, in the air', 'Clean edges': 'Smooth edges, even pixels', 'fx:Show FPS': 'And what 3D costs, in ms',
    'Light on Samus': 'A lamp that follows Samus', 'Frame the picture': 'A border round the picture',
    'No slowdown': 'Extra speed in busy rooms', 'Rewind': 'Hold REWIND to go back', 'Game sound': 'The game\'s music and sound',
    'Skip launcher': 'Straight into your last game', 'App tour': 'A short tour of the launcher', 'Reset game': 'As the GBA off and on',
    'Capture title again': 'Logo and music, from the ROM', 'Playtest codes': 'Cheats for testing',
    'panel:Link panel': 'Off: the game alone, no arrow', 'Tab size': 'How tall the Link\'s tabs are', 'Guide': 'Where to go next, on the map',
    'All rooms': 'The whole map, unseen too', 'Map zoom': 'X2: map squares twice as big', 'Link tour': 'The Link\'s tour, again',
    'Infinite energy': 'Energy never runs out', 'Refill': 'Energy and ammo, full', 'All abilities': 'Every beam, bomb and suit', 'More tanks': '5 E-tanks, 50 missiles, 20 PB',
    'All map data': 'Every sector\'s map', 'Open all hatches': 'Security levels 1 to 4', 'Warp Main Deck': 'Samus goes there at once',
    'Pad opacity': 'How solid the pad looks', 'buttons:Back to defaults': 'Every button as it was'
  };
  var FX = [['Light and glow', 'fxLight'], ['Living liquids', 'fxLiquid'], ['Shadows', 'fxShadow'], ['Vapor and dust', 'fxAir'], ['Clean edges', 'fxClean']];
  var FX2 = FX.map(function (f) { return [f[0], f[1].replace('fx', 'fx2')]; });     // 2D's own five (0.26), off at first
  function helpOf(r) { return r.help || (/^Warp Sector/.test(r.label) ? HELP['Warp Main Deck'] : '') || HELP[page + ':' + r.label] || HELP[r.label] || ''; }
  /** What SCREEN LAYOUT comes to on the screens found (0.17; DualLayout.describe's how and two). */
  function layoutHelp() {
    var s = info.settings || {}, sc = info.screens || {}, own = sc.how === 'external' || sc.how === 'hinge';
    if (s.linkOn === false) return 'The Link panel is off';
    if (s.layout === 'single') return 'The Link slides in';
    if (sc.how === 'split' || sc.how === 'side') return 'The Link is where you set it';
    if (s.layout === 'second') return own ? 'The Link has its own screen' : 'No second screen found';
    if (sc.two && !own) return 'Two screens, one turned off';
    return own ? 'Two screens: one for the Link' : 'One screen: the Link slides in';
  }

  function build() {
    var s = info.settings || {}, rom = info.rom || {}, pause = info.mode === 'pause';
    rows = [];
    // a row that does something; a setting; a page's row (value: what it stands at); a setting that's on unless it's off
    var act = function (label, fn, more) { var r = { label: label, fn: fn }; for (var k in more || {}) r[k] = more[k]; rows.push(r); };
    var opt = function (label, value, fn, more) { var r = { label: label, value: value, fn: fn, step: true }; for (var k in more || {}) r[k] = more[k]; rows.push(r); };
    var flag = function (label, k, def) { var on = def ? s[k] !== false : !!s[k]; opt(label, onoff(on), function () { set(k, !on); }); };
    var sub = function (label, p, value) { rows.push({ label: label, value: value || '', fn: function () { go(p); } }); };
    var backRow = function () { rows.push({ label: 'Back', fn: back }); };
    if (page === 'main') {
      if (pause) {
        act('Resume', function () { H0.resume(); });
        if (s.linkOn !== false && !info.linkShown) act('Link panel', function () { H0.showLink(true); });   // the Link isn't on a screen
        act('Save states', function () { go('states'); });
        if (raSet()) act('Achievements', openAch);                                   // 0.12: while a set is loaded
        if (hallList().length) act('Signed cards', openCards);                       // 0.17: once a card is signed
        act('Settings', function () { go('settings'); });
        act('Quit to title', function () { H0.quit(); });
      } else {
        // the launcher: these six, always, so that it stays uncluttered (0.17, as in Portrait of Ruin Dual 0.58: CONTINUE, START GAME,
        // SAVE STATES, CHANGE ROM, SETTINGS and EXIT). A new feature's row goes on one of SETTINGS' pages
        var noRom = function () { toast('Pick your ROM first'); };
        if (rom.present && info.auto) act('Continue', function () { H0.start(true); });
        act('Start game', rom.present ? function () { H0.start(false); } : noRom, { dim: !rom.present, ask: info.auto ? 'Press again. Your saves stay' : '' });
        act('Save states', rom.present ? function () { go('states'); } : noRom, { dim: !rom.present });      // the same page, SAVE dim
        act(rom.present ? 'Change ROM' : 'Pick ROM', function () { H0.pickRom(); });
        act('Settings', function () { go('settings'); });
        act('Exit', function () { H0.exit(); });
      }
    } else if (page === 'states' || page === 'ach' || page === 'cards') {
      backRow();                                  // drawn and driven by their own pages; this row only keeps sel and the list sane
    } else if (page === 'settings') {
      // eight rows at most, each a page: a new setting goes on one of them
      sub('Picture', 'picture');
      sub('Gameplay', 'gameplay');
      sub('Link panel', 'panel');
      sub('Touch pad', 'touch');
      act('Controller buttons', function () { loadBinds(); go('buttons'); });
      // 0.12: RetroAchievements, softcore, off at first (Dual Playbook 13); the row says whether it's on, and opens its page
      if (info.ra) sub('RetroAchievements', 'ra', onoff(info.ra.on));
      if (!pause && hallList().length) act('Signed cards', openCards);               // the pause menu has it on its first page
      backRow();
    } else if (page === 'ra') {
      // RetroAchievements (0.12, Fire Emblem Dual 0.43's page): LOG IN opens the app's own box for the name and password (the password never
      // comes to this page); only the token RetroAchievements gives back is kept. raLines go under the rows.
      var ra = info.ra || {};
      opt('RetroAchievements', onoff(ra.on), function () { H0.raOn(!ra.on); });
      if (ra.user) act('Log out', function () { H0.raLogout(); });
      else act(ra.state === 'busy' ? 'Logging in...' : 'Log in', function () { if (ra.state !== 'busy') H0.raLogin(); }, { dim: ra.state === 'busy' });
      if (raSet()) act('Achievements', openAch);
      backRow();
    } else if (page === 'picture') {
      opt('Screen layout', { single: 'Single screen', second: 'Second screen' }[s.layout] || 'Auto', function (d) { cycle('layout', ['auto', 'single', 'second'], d); }, { help: layoutHelp() });
      if (s.layout !== 'single' && s.linkOn !== false) sub('Two-screen options', 'two');   // one screen, or no Link, leaves them nothing to do
      flag('Wide picture', 'wide2d', true);
      var on2 = FX2.filter(function (f) { return s[f[1]] === true; }).length;
      sub('2D effects', 'fx2', on2 === FX2.length ? 'On' : on2 ? on2 + ' of ' + FX2.length : 'Off');
      sub('3D view', '3d', onoff(s.dev3d));
      opt('Picture shape', { '3:2': '3:2', stretch: 'Stretch' }[s.aspect] || '3:2', function (d) { cycle('aspect', ['3:2', 'stretch'], d); });
      flag('Integer scale', 'integer');
      flag('GBA LCD colors', 'colorfix');
      flag('Frame blend', 'blend');
      flag('Borders', 'bezels');
      flag('Show FPS', 'stats');
      backRow();
    } else if (page === 'two') {
      opt('Split', { auto: 'Auto', off: 'Off', lr: 'Side by side', tb: 'Top + bottom' }[s.split] || 'Auto', function (d) { cycle('split', ['auto', 'off', 'lr', 'tb'], d); });
      if (s.split === 'lr' || s.split === 'tb') opt('Hinge gap', (s.gap || 0) + 'dp', function (d) { cycle('gap', ['0', '16', '26', '34', '40'], d); });
      flag('Swap screens', 'swap');
      flag('Link side panel', 'side');
      flag('Second display', 'useExternal');
      backRow();
    } else if (page === '3d') {
      flag('3D view', 'dev3d');
      opt('Camera', Cap(s.cam3d || 'tilt'), function (d) { cycle('cam3d', s.devUnlock ? ['tilt', 'diorama', 'low', 'far', 'hero'] : ['tilt', 'low'], d); });   // CamPick.java's (0.28)
      opt('Depth', Math.round((+s.depth3d || 1) * 100) + '%', function (d) { var v = Math.max(0.25, Math.min(2.5, (+s.depth3d || 1) + 0.25 * (d || 1))); set('depth3d', v); });
      var fxOn = FX.filter(function (f) { return s[f[1]] !== false; }).length;
      sub('Effects', 'fx', fxOn === FX.length ? 'On' : fxOn ? fxOn + ' of ' + FX.length : 'Off');
      flag('Light on Samus', 'light3d');
      flag('Frame the picture', 'border3d');
      backRow();
    } else if (page === 'fx') {
      // 0.23: each on its own, all on at first. SHOW FPS is here too: it gives what a 3D frame costs, to judge them by
      FX.forEach(function (f) { flag(f[0], f[1], true); });
      flag('Show FPS', 'stats');
      backRow();
    } else if (page === 'fx2') {
      FX2.forEach(function (f) { flag(f[0], f[1]); });
      flag('Show FPS', 'stats');
      backRow();
    } else if (page === 'gameplay') {
      flag('No slowdown', 'overclock', true);
      flag('Rewind', 'rewind', true);
      flag('Game sound', 'audio');
      opt('Menu music', s.music === false ? 'Off' : 'Title theme', function () { set('music', s.music === false); music(); },   // 0.27
        { help: info.titleMusic === 'working' ? 'Being recorded from your ROM' : info.titleMusic === 'failed' ? (pause ? 'Not recorded' : 'Not recorded. Capture again below') : 'The title theme, on the launcher' });
      flag('Skip launcher', 'skipLauncher');
      if (pause) act('Reset game', function () { H0.reset(); }, { ask: 'Unsaved play will be lost' });
      else {
        act('App tour', function () { stack = []; page = 'main'; sel = 0; scroll = 0; tourAsked = true; tourStep = 0; build(); });     // back to the launcher, at the first step
        var busy = info.kit === 'working' || info.titleMusic === 'working';                 // 0.27: the picture, then the music
        if (rom.ok && H0.rebuildKit) act(info.kit === 'working' ? 'Capturing the title...' : busy ? 'Recording the music...' : 'Capture title again', function () {
          if (busy) return; K.ok = false; kitTried = false; H0.rebuildKit(); toast('Capturing from the ROM'); }, { dim: busy, ask: 'Press again. It takes a moment' });
      }
      if (s.devUnlock) sub('Playtest codes', 'dev');
      backRow();
    } else if (page === 'panel') {
      // LINK PANEL (0.17, Portrait of Ruin Dual's): the Link itself on or off, then its page's own settings (they were its OPTIONS tab), which wait
      // while it's off
      var lo = linkOpts(), off = s.linkOn === false, own = function (label, value, fn) {
        opt(label, value, off ? function () { toast('Turn the Link panel on first'); } : fn, { dim: off }); };
      flag('Link panel', 'linkOn', true);
      own('Tab size', ['Normal', 'Large', 'Larger'][lo.tabSize] || 'Normal', function (d) { setLink('tabSize', ((lo.tabSize || 0) + (d || 1) + 3) % 3); });
      own('Guide', onoff(lo.guide), function () { setLink('guide', !lo.guide); });
      own('All rooms', onoff(lo.reveal), function () { setLink('reveal', !lo.reveal); });
      own('Map zoom', lo.zoom === 2 ? 'X2' : 'X1', function () { setLink('zoom', lo.zoom === 2 ? 1 : 2); });
      if (pause && !off) act('Link tour', function () {                              // in play only: the Link's page is quiet otherwise
        if (H0.tellLink) H0.tellLink('{"tour":true}');
        if (info.linkShown) H0.resume(); else H0.showLink(true);
      });
      backRow();
    } else if (page === 'touch') {
      opt('Touch pad', Cap(s.touch || 'auto'), function (d) { cycle('touch', ['auto', 'on', 'off'], d); },
        { help: (s.touch || 'auto') !== 'auto' ? 'The on-screen buttons' : info.controller ? 'Hidden: controller connected' : 'Showing: no controller' });
      opt('Pad opacity', (s.padOpacity || 70) + '%', function (d) {
        var v = (s.padOpacity || 70) + 10 * (d || 1); if (v > 100) v = 20; if (v < 20) v = 100; set('padOpacity', v); });
      backRow();
    } else if (page === 'dev') {
      flag('Infinite energy', 'codeHealth');
      var code = function (label, what) { act(label, function () { toast(H0.dev(what)); }); };
      code('Refill', 'refill');
      code('All abilities', 'abilities');
      code('More tanks', 'tanks');
      code('All map data', 'maps');
      code('Open all hatches', 'security');
      code('Warp Main Deck', 'warp:0:0');
      for (var si = 1; si <= 6; si++) code('Warp Sector ' + si, 'warp:' + si + ':2');
      backRow();
    } else if (page === 'buttons') {
      // every function, then COMBOS: the COMBO KEY and each combo as 'L3 & L1' (Dual Playbook 05 'Remapping', 'Combos')
      var ck = '';
      binds.forEach(function (b, i) {
        if (b.head) { rows.push({ head: Cap(b.head.toLowerCase()) }); ck = (b.keys || [])[0] || ''; }
        var combo = !!ck && !b.head;
        rows.push({ label: b.name, value: waiting === i ? 'Press a button' : (b.keys.length ? b.keys.join(' / ') : 'None'), fn: function () {
          waiting = i; H0.rebind(i); build();
          if (combo) toast('Press the button to use with ' + ck); else if (b.head) toast('Press the new combo key');
        } });
      });
      act('Back to defaults', function () { H0.resetBinds(); loadBinds(); build(); toast('Defaults restored'); });
      backRow();
    }
    if (sel < 0 || sel >= rows.length || rows[sel].head) sel = firstSelectable();          // dim rows can still be reached
  }
  function loadBinds() { try { binds = JSON.parse(H0.binds()); } catch (e) { binds = []; } }
  /** Past the dim rows: before there's a ROM the launcher's cursor starts on PICK ROM. */
  function firstSelectable() {
    for (var i = 0; i < rows.length; i++) if (!rows[i].head && !rows[i].dim) return i;
    return 0;
  }
  function pickRow(label) { for (var i = 0; label && i < rows.length; i++) if (rows[i].label === label) { sel = i; return true; } return false; }
  var stack = [];
  function go(p) {
    disarm(); stack.push([page, sel, rows[sel] ? rows[sel].label : '']); page = p; sel = 0; scroll = 0;
    refreshInfo(); build(); if (p === 'states') stOpen();
  }
  function back() {
    if (waiting >= 0) { waiting = -1; H0.cancelRebind(); build(); return; }
    if (armed) { disarm(); return; }
    if (page === 'states' && stArmed()) { st.arm = null; return; }     // BACK clears an armed button first
    st.arm = null;
    if (!stack.length) { if (info.mode === 'pause') H0.resume(); return; }
    // on the row that opened the page, by its name: rows come and go (the last signed card deleted, the set loaded), and then it's the row now in
    // its place (0.17)
    var s = stack.pop(); page = s[0]; sel = 0; scroll = 0; refreshInfo(); build();
    if (!pickRow(s[2])) sel = Math.max(0, Math.min(s[1], rows.length - 1));
    if (rows[sel].head) sel = firstSelectable();
  }
  /* Asking first (0.17, the standard's way, as the SAVE STATES page's): the button turns red and reads SURE?, the line under the column says what a
   * second press does. A second press on it acts; a move, BACK, another button, 5 s or the menu shown again lets it go, and neither a double tap nor a
   * held button is an answer (the app sends a held A once). Until 0.16 it was a YES / NO box. */
  var armed = null, ARM_MS = 5000, DOUBLE_MS = 350;
  function now() { return performance.now(); }                          // not Date.now(): the device's clock can be set while one waits
  function disarm() { armed = null; }
  function pick(r, d) {
    if (!r || !r.fn) return;
    if (armed && armed.label !== r.label) disarm();
    if (armed) { if (now() - armed.at < DOUBLE_MS) return; armed = null; r.fn(d); return; }
    if (r.ask && !r.dim) { armed = { label: r.label, line: r.ask, at: now(), until: now() + ARM_MS }; return; }
    r.fn(d);
  }

  // ------------------------------------------------------------------ RetroAchievements (0.12, Dual Playbook 13)
  var raView = null;                            // where the RETROACHIEVEMENTS page's lines went, for the tests
  // Fire Emblem Dual 0.43's pages (Shantae Dual 0.61's) in this game's look: the pause computer's windows and the pause screen's 5-pixel
  // capitals, a line every 8 pixels. The playbook's middle dot is " - " here. RetroAchievements' own words come in the letters the font
  // draws (MainActivity.raJson, Ra.achievementsJson, Ra.plain).
  function raSet() { var r = info.ra; return !!(r && r.on && r.game); }
  var LH = 8;                                   // a line's step: the 5-pixel letters and 3 between
  /** Lines at most w pixels wide in the game's letters (a longer word is cut), at most max lines (0: any), the last ending "..." if cut. */
  function wrapPx(s, w, max) {
    var out = [], line = '';
    String(s == null ? '' : s).split(' ').forEach(function (word) {
      if (!word) return;
      while (textW(word) > w) {
        if (line) { out.push(line); line = ''; }
        var n = 1;
        while (n < word.length && textW(word.substr(0, n + 1)) <= w) n++;
        out.push(word.substr(0, n)); word = word.substr(n);
      }
      var t = line ? line + ' ' + word : word;
      if (textW(t) <= w) line = t; else { out.push(line); line = word; }
    });
    if (line) out.push(line);
    if (max && out.length > max) {
      out = out.slice(0, max);
      var last = out[max - 1];
      while (textW(last + '...') > w && last.lastIndexOf(' ') > 0) last = last.substr(0, last.lastIndexOf(' '));   // at a word
      while (last && textW(last + '...') > w) last = last.slice(0, -1);
      out[max - 1] = last.replace(/[ ,.:;-]+$/, '') + '...';
    }
    return out;
  }
  /** The RetroAchievements page's lines under its column (columnPage), [text, ink], w pixels wide: who's logged in, the set, what's sent. */
  function raLines(w) {
    var r = info.ra || {}, l = [];
    var add = function (s, ink, most) { wrapPx(s, w, most || 2).forEach(function (t) { l.push([t, ink || 'gray']); }); };
    var said = function (e) { return String(e == null ? '' : e).replace(/[ .]+$/, ''); };   // RetroAchievements' own words
    if (r.user) add('Logged in as ' + r.user + ' - ' + r.points + ' points', 'green', 2);   // this game's letters are wide: room for a long name
    else if (r.state === 'busy') add('Logging in' + (r.saved ? ' as ' + r.saved : '') + '...', 'white', 1);
    else if (r.state === 'failed') add('Could not log in: ' + said(r.err) + '.', 'red', 2);
    else if (r.err) add((/log in again/i.test(r.err) ? '' : 'Log in again: ') + said(r.err) + '.', 'red', 2);   // as Ra.loginDone
    else add('Not logged in', 'gray', 1);
    if (r.on) {
      if (r.game) add(r.game + ': ' + r.unlocked + ' of ' + r.total + ' unlocked', 'gold', 2);
      else if (r.loading) add('Fetching the achievements...', 'white', 1);
      else if (r.noSet) add(r.noSetWhy || 'RetroAchievements has no set for this ROM.', 'red', 3);
      else if (r.gameErr) add('No achievements this game: ' + said(r.gameErr) + '. Tried again when you go back to the game.', 'red', 3);
      add('Softcore only. Your name, unlocks and the game you play go to retroachievements.org.', 'gray', 3);   // whole, never cut
    } else add('Off: nothing is sent to retroachievements.org.', 'gray', 2);
    return l;
  }
  // Ra.say's line: the page's own lines say the same while it's open, so a toast elsewhere. One that won't fit (RA's own words after it) is
  // shortened to its start: the RetroAchievements page has the rest.
  window.say = function (m) {
    m = String(m || '');
    var w = W - 40;
    var again = textW('RetroAchievements: log in again') <= w ? 'RetroAchievements: log in again' : 'Achievements: log in again';   // wide letters
    if (textW(m) > w) m = /log in again/i.test(m) ? again : m.indexOf(':') > 0 ? m.substr(0, m.indexOf(':')) : m;
    m = FE.fit(m, w);
    refreshInfo(); build();
    if (page !== 'ra') toast(m); else draw();
  };

  /* Achievements (0.12, Dual Playbook 13; Fire Emblem Dual 0.43's page): the loaded set's every achievement (Host.raList,
   * Ra.achievementsJson), grouped as rc_client groups it for a player, in a window that scrolls (pad or finger). From the pause menu and
   * SETTINGS > RETROACHIEVEMENTS while a set is loaded (the set stays loaded after a game). Up and down move a row (BACK after the last),
   * left and right a group, B goes back. Each: RA's badge (dark and grey while locked, a gold edge once won), the title (gold once won)
   * and its points, the description, then when it was unlocked or how far along, its kind, and how many players have it (only once it's
   * unlocked), and a bar for one that counts. */
  var ach = null, achSel = 0, achTop = 0, achWant = false, achLay = null, achView = null;
  var BADGE = 24;                               // a badge's side in game pixels (RA's are 64)
  var BUCKETS = { 6: 'Active challenges', 5: 'Recently unlocked', 7: 'Almost there', 8: 'Unlocked, not sent yet',
    1: 'Locked', 4: 'Unofficial', 3: 'Not checked by this app', 2: 'Unlocked' };
  var MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  function loadAch() {
    try { ach = H0.raList ? JSON.parse(H0.raList()) : null; } catch (e) { ach = null; }
    if (ach && !Array.isArray(ach.list)) ach = null;
    achLay = null;
  }
  function achN() { return ach ? ach.list.length : 0; }
  function openAch() { loadAch(); go('ach'); achSel = 0; achTop = 0; achWant = true; }
  function achGroups() {                        // the first row of each group
    var g = [];
    if (ach) ach.list.forEach(function (a, i) { if (!i || a.b !== ach.list[i - 1].b) g.push(i); });
    return g;
  }
  function achPad(k) {
    var n = achN(), g = achGroups();
    if (k === 'back') { back(); return; }
    if (k === 'ok') { if (achSel >= n) back(); return; }
    if (k === 'up') achSel = (achSel + n) % (n + 1);
    else if (k === 'down') achSel = (achSel + 1) % (n + 1);
    else if (k === 'right') { var nx = g.filter(function (i) { return i > achSel; })[0]; achSel = nx === undefined ? n : nx; }
    else if (k === 'left') { var pv0 = g.filter(function (i) { return i < achSel; }); achSel = pv0.length ? pv0[pv0.length - 1] : 0; }
    achWant = true;
  }
  /** An achievement's status parts: when it was unlocked or how far along, its kind, and (only once unlocked) how many players have it. */
  function achStatus(a) {
    var s = [], won = a.time > 0;
    if (won) { var d = new Date(a.time * 1000); s.push('Unlocked ' + d.getDate() + ' ' + MON[d.getMonth()] + ' ' + d.getFullYear()); }
    else if (a.b === 3) s.push('This app can\'t check it');
    else if (a.prog) s.push('Progress ' + a.prog);
    else s.push('Locked');
    if (a.type === 1) s.push('Missable');
    else if (a.type === 2) s.push('Progression');
    else if (a.type === 3) s.push('Win condition');
    if (won && a.rarity > 0) s.push((a.rarity >= 10 ? Math.round(a.rarity) : (+a.rarity).toFixed(1)) + '% of players have it');
    return s;
  }
  function wrapParts(parts, w, max) {           // a line broken only between the parts where each fits
    var out = [], line = '';
    parts.forEach(function (p, k) {
      var piece = p + (k < parts.length - 1 ? ',' : ''), t = line ? line + ' ' + piece : piece;
      if (!line || textW(t) <= w) line = t; else { out.push(line); line = piece; }
    });
    if (line) out.push(line);
    return out.some(function (l) { return textW(l) > w; }) || out.length > max ? wrapPx(parts.join(', '), w, max) : out;
  }
  /** Every row's place in the list (game pixels from its top) for a list iw wide. The points sit at the title's right, or first on the
   *  status line where that would leave the title under 60 pixels a line. A row: its text from 3 down, a line every LH, a bar under a
   *  counted one, 3 under that; never shorter than its badge. */
  function achLayout(iw) {
    if (achLay && achLay.iw === iw && achLay.ach === ach) return achLay;
    var rowsA = [], y = 0, count = {}, tx = BADGE + 2 + 5, tw = iw - tx - 3;
    if (ach) ach.list.forEach(function (a) { count[a.b] = (count[a.b] || 0) + 1; });
    if (ach) ach.list.forEach(function (a, i) {
      if (!i || a.b !== ach.list[i - 1].b) { rowsA.push({ kind: 'head', i: i, y: y, h: 11, text: (BUCKETS[a.b] || 'Other') + ': ' + count[a.b] }); y += 11; }
      var pts = (+a.pts || 0) + (a.pts === 1 ? ' point' : ' points'), pw = textW(pts), side = tw - pw - 6 >= 60;
      var parts = achStatus(a);
      if (!side) parts.unshift(pts);
      var title = wrapPx(String(a.title || ''), side ? tw - pw - 6 : tw, 2);
      var desc = wrapPx(String(a.desc || ''), tw, 3), st = wrapParts(parts, tw, 2);
      var bar = a.prog && !(a.time > 0) ? 5 : 0;
      var h = Math.max(2 + BADGE + 2 + 2, 3 + LH * (title.length + desc.length + st.length) - 3 + bar + 3);
      rowsA.push({ kind: 'ach', i: i, y: y, h: h, title: title, desc: desc, st: st, pts: side ? pts : '', bar: bar, a: a });
      y += h + 2;
    });
    achLay = { iw: iw, ach: ach, rows: rowsA, total: y, tx: tx, tw: tw };
    return achLay;
  }
  /* RA's pictures: the kept files Ra.achievementsJson names (file:// URLs), loaded once each, drawn on #pics over the menu at the screen's
   * full resolution (the menu's canvas is 160 game pixels high, which would make a 64-pixel badge a blur). Each is queued with its place in
   * game pixels and the list's window as its clip; a picture not here yet leaves its dark square. finish() draws them, or clears the old
   * ones, at the end of every page. RA's own pictures, so not held to the GBA's colours. */
  var pv = document.getElementById('pics'), pctx = pv && pv.getContext ? pv.getContext('2d') : null, pics = [], picCache = {};
  function picImg(u) {
    // only the app's own kept pictures (file:///); on a page the tests serve over HTTP, their made-up /ra-test/ ones
    if (!/^file:\/\/\//.test(u || '') && !(location.protocol === 'http:' && /^\/ra-test\/[\w-]+\.png$/.test(u || ''))) return null;
    var im = picCache[u];
    if (im !== undefined) return im || null;
    picCache[u] = false;
    var img = new Image();
    img.onload = function () { picCache[u] = img; draw(); };
    img.src = u;
    return null;
  }
  /** A picture's square in game pixels: a 1-px edge (gold when won) round a dark well, the picture over it. */
  function pic(u, x, y, s, won, grey, clip) {
    ctx.fillStyle = won ? '#f8d838' : '#3860a0'; ctx.fillRect(x, y, s + 2, s + 2);
    ctx.fillStyle = '#080810'; ctx.fillRect(x + 1, y + 1, s, s);
    if (u) pics.push({ u: u, x: x + 1, y: y + 1, s: s, grey: !!grey, clip: clip || null, shown: !!picImg(u) });
  }
  function drawPics() {
    if (!pctx) return;
    pctx.setTransform(1, 0, 0, 1, 0, 0);
    pctx.clearRect(0, 0, pv.width, pv.height);
    if (!pics.length) return;
    var dpr = window.devicePixelRatio || 1, sx = scr.kx * dpr, sy = scr.ky * dpr, tw = (textW(toastMsg) + 22) & ~7;
    pctx.setTransform(1, 0, 0, 1, Math.round(scr.ox * dpr), Math.round(scr.oy * dpr));   // where the canvas's corner is
    var tb = toastT > tick ? [(W - tw) >> 1, H - 34, tw, 24] : null;   // the toast's window (finish)
    pctx.imageSmoothingEnabled = true;
    if ('imageSmoothingQuality' in pctx) pctx.imageSmoothingQuality = 'high';
    pics.forEach(function (p) {
      var im = p.im || picImg(p.u), ph = p.t || p.s;                 // p.im: a signature's ink (SIGNED CARDS), s by t, its pixels kept hard
      if (!im) return;
      if (tb && p.x < tb[0] + tb[2] && p.x + p.s > tb[0] && p.y < tb[1] + tb[3] && p.y + ph > tb[1]) return;   // under the toast
      pctx.save();
      if (p.clip) { pctx.beginPath(); pctx.rect(p.clip[0] * sx, p.clip[1] * sy, p.clip[2] * sx, p.clip[3] * sy); pctx.clip(); }
      var x = Math.round(p.x * sx), y = Math.round(p.y * sy), w = Math.round((p.x + p.s) * sx) - x, h = Math.round((p.y + ph) * sy) - y;
      var canFilter = 'filter' in pctx;
      pctx.imageSmoothingEnabled = !p.im;
      if (p.grey && canFilter) pctx.filter = 'grayscale(1) brightness(0.55)';
      pctx.drawImage(im, x, y, w, h);
      if (p.grey && !canFilter) { pctx.fillStyle = 'rgba(8,8,16,0.55)'; pctx.fillRect(x, y, w, h); }
      pctx.restore();
    });
  }
  /** The summary under the heading, w pixels wide: the set's title, its counts and Softcore on one line where it fits; else the title and
   *  Softcore (the title cut to make room), then the counts, shorter where they don't fit. Softcore always shows. */
  function achSummary(w) {
    if (!ach) return [];
    var t = String(ach.title || '');
    var counts = [ach.unlocked + ' of ' + ach.total + ' unlocked', ach.points + ' of ' + ach.pointsTotal + ' points'];
    var one = (t ? [t] : []).concat(counts, ['Softcore']).join(' - ');
    if (textW(one) <= w) return [one];
    var l1 = t ? wrapPx(t, w - textW(' - Softcore'), 1)[0] + ' - Softcore' : 'Softcore', l2 = counts.join(' - ');
    if (textW(l2) > w) l2 = ach.unlocked + '/' + ach.total + ' unlocked - ' + ach.points + '/' + ach.pointsTotal + ' points';
    if (textW(l2) > w) l2 = FE.fit(counts[0], w);
    return [l1, l2];
  }
  function achPage() {
    var cx = W / 2, n = achN(), icon = ach && ach.icon ? ach.icon : '';
    var head = 'Achievements', hw = textW(head) + (icon ? 15 : 0), hx = Math.round(cx - hw / 2);
    if (icon) pic(icon, hx, 0, 9, true, false, null);
    txt(head, hx + (icon ? 15 : 0), 3, 'gold');
    var sum = achSummary(W - 12), sy = 14;
    sum.forEach(function (l, k) { txtC(l, cx, sy + k * LH, k || sum.length === 1 ? 'gray' : 'white'); });
    var backH = 11, backY = H - 2 - backH;
    var bw = Math.min(W - 4, 400) & ~7, bx = Math.round(cx - bw / 2), by = sy + Math.max(1, sum.length) * LH + 1;
    var bh = Math.max(24, backY - 2 - by);
    if (FE.ok) FE.panel(ctx, bx, by, bw, bh); else { ctx.fillStyle = '#202048'; ctx.fillRect(bx, by, bw, bh); }
    var vx = bx + 4, vy = by + 3, vw = bw - 8, vh = bh - 6, iw = vw - 6;
    achView = { x: vx, y: vy, w: vw, h: vh };
    if (!n) {
      wrapPx('No achievements loaded: start a game with RetroAchievements on.', vw - 8, 3).forEach(function (l, k) { txtC(l, cx, vy + 4 + LH * k, 'gray'); });
    } else {
      var lay = achLayout(iw);
      if (achWant && achSel < n) {                                   // the picked row (and its group's heading) in view
        var r0 = null, hd = null;
        lay.rows.forEach(function (r) { if (r.kind === 'ach' && r.i === achSel) r0 = r; if (r.kind === 'head' && r.i === achSel) hd = r; });
        if (r0) {
          var top = (hd || r0).y, bot = r0.y + r0.h;
          if (top < achTop) achTop = top;
          else if (bot > achTop + vh) achTop = Math.min(top, bot - vh);
        }
      }
      achWant = false;
      achTop = Math.max(0, Math.min(achTop, Math.max(0, lay.total - vh)));
      ctx.save(); ctx.beginPath(); ctx.rect(vx, vy, vw, vh); ctx.clip();
      lay.rows.forEach(function (r) {
        var y = vy + r.y - achTop;
        if (y + r.h < vy || y > vy + vh) return;
        if (r.kind === 'head') {
          txt(r.text, vx + 2, y + 2, 'gold');
          ctx.fillStyle = 'rgba(248,216,56,0.45)'; ctx.fillRect(vx + 2, y + 8, vw - 4, 1);
          return;
        }
        var a = r.a, on = r.i === achSel, won = a.time > 0, dim = a.b === 3, x = vx + 3, x0 = x + lay.tx;
        ctx.fillStyle = on ? 'rgba(16,248,128,0.24)' : 'rgba(8,8,32,0.30)'; ctx.fillRect(vx + 2, y, vw - 4, r.h);
        if (on) { ctx.fillStyle = FG.C ? FG.C.green : '#10f880'; ctx.fillRect(vx + 2, y, 2, r.h); }
        pic(a.badge, x + 2, y + 2, BADGE, won, !won, [vx, vy, vw, vh]);
        var yy = y + 3, seen = function () { return yy + 5 > vy && yy < vy + vh; };   // only the lines the window shows
        r.title.forEach(function (l, k) {
          if (seen()) {
            txt(l, x0, yy, won ? 'gold' : dim ? 'gray' : 'white');
            if (!k && r.pts) txtR(r.pts, x0 + lay.tw, yy, 'blue');
          }
          yy += LH;
        });
        r.desc.forEach(function (l) { if (seen()) txt(l, x0, yy, 'gray'); yy += LH; });
        r.st.forEach(function (l) {
          var m = l.indexOf('Missable'), ink = won ? 'green' : 'blue';
          if (!seen()) { /* off the window */ }
          else if (m < 0) txt(l, x0, yy, ink);
          else {                                                       // Missable in red, the rest round it
            var xx = x0;
            if (m) { txt(l.substr(0, m), xx, yy, ink); xx += textW(l.substr(0, m)) + 1; }
            txt('Missable', xx, yy, 'red'); xx += textW('Missable') + 1;
            if (m + 8 < l.length) txt(l.substr(m + 8), xx, yy, ink);
          }
          yy += LH;
        });
        if (r.bar) {
          var pct = Math.max(0, Math.min(100, +a.pct || 0)), bw2 = lay.tw - 2;
          ctx.fillStyle = '#182058'; ctx.fillRect(x0, yy - 1, bw2, 3);
          ctx.fillStyle = '#f8d838'; ctx.fillRect(x0, yy - 1, Math.round(bw2 * pct / 100), 3);
        }
        (function (idx, ty, th) {
          var t0 = Math.max(vy, ty), t1 = Math.min(vy + vh, ty + th);
          if (t1 > t0) hit.push({ x: vx, y: t0, w: vw, h: t1 - t0, label: 'ach' + idx, fn: function () { achSel = idx; } });
        })(r.i, y, r.h);
      });
      ctx.restore();
      // more above or below: a mark on the window's top edge, and one beside the BACK button
      if (achTop > 0) txtC('^', cx, by - 1, 'gold');
      if (achTop < lay.total - vh) txtR('v', bx + bw - 6, backY + 3, 'gold');
    }
    var bw3 = 44, bx3 = Math.round(cx - bw3 / 2), bon = achSel >= n, C = FG.C || {};
    ctx.fillStyle = bon ? (C.cyan || '#58d8f8') : (C.cyan4 || '#3060a0'); ctx.fillRect(bx3, backY, bw3, backH);
    ctx.fillStyle = C.navy || '#101038'; ctx.fillRect(bx3 + 1, backY + 1, bw3 - 2, backH - 2);
    txtC('Back', cx, backY + 3, bon ? 'gold' : 'white');
    hit.push({ x: bx3, y: backY, w: bw3, h: backH, label: 'back', fn: function () { achSel = n; back(); } });
  }
  // tests: the Achievements list as loaded and laid out, the row picked, the scroll, the pictures queued, the RA page's lines
  window._achState = function () {
    return { page: page, n: achN(), sel: achSel, top: achTop, view: achView, ach: ach, W: W, H: H, summary: achSummary(W - 12),
             rows: achLay ? achLay.rows.map(function (r) { return { kind: r.kind, i: r.i, y: r.y, h: r.h, text: r.text, title: r.title, desc: r.desc, st: r.st, pts: r.pts }; }) : [],
             pics: pics.map(function (p) { return { u: p.u, x: p.x, y: p.y, s: p.s, grey: p.grey, shown: !!picImg(p.u) }; }),
             raView: raView, rows0: rows.map(function (r) { return r.label || r.head || ''; }),
             values: rows.map(function (r) { return r.value || ''; }), sel0: sel,
             hits: hit.map(function (b) { return [b.label || '', b.x, b.y, b.w, b.h]; }) };
  };

  // ------------------------------------------------------------------ SIGNED CARDS (0.17, Portrait of Ruin Dual 0.54 and 0.58, after Metroid Dual 0.58)
  // The mission reports signed on the Link screen (its own store, fd.hall: link.js missionReport), one at a time, newest first, to look at and to
  // delete. LEFT / RIGHT: the card before or after; UP picks DELETE, DOWN picks BACK. DELETE asks first, by the same rules as every SURE? here.
  // The Link page reads the store again before it adds a card, so a deleted one stays gone.
  var cardAt = 0, cardDel = false, cardArm = null, cardMsg = '', cardMsgT = 0, cardInk = {}, cardBox = null, cardLine = '';
  function hallList() { var h = ls('fd.hall', []); return Array.isArray(h) ? h.filter(function (c) { return c && typeof c === 'object'; }) : []; }
  /** A card's own name: when its ending was. */
  function cardId(c) { return c.t ? String(c.t) : [c.date, c.clock, c.time].join(' '); }
  function cardList() { return hallList().reverse(); }
  function openCards() { go('cards'); cardAt = 0; cardDel = false; cardArm = null; cardMsgT = 0; }
  function cardArmed() { return !!(cardArm && now() < cardArm.until); }
  function cardStep(d) { var n = cardList().length, to = Math.max(0, Math.min(n - 1, cardAt + d)); cardArm = null; cardMsgT = 0; cardAt = to; }
  function deleteCard() {
    var c = cardList()[cardAt]; if (!c) return;
    var id = cardId(c); cardDel = true;
    if (!cardArmed() || cardArm.id !== id) { cardArm = { id: id, at: now(), until: now() + ARM_MS }; cardMsgT = 0; return; }
    if (now() - cardArm.at < DOUBLE_MS) return;
    cardArm = null; cardDel = false;                 // BACK picked again: a third press mustn't start on the next card
    var gone = false, left = hallList().filter(function (x) { if (!gone && cardId(x) === id) { gone = true; return false; } return true; });
    try { localStorage.setItem('fd.hall', JSON.stringify(left)); cardMsg = 'Card deleted'; } catch (e) { cardMsg = 'Could not delete it'; }
    cardMsgT = tick + 40; cardAt = Math.max(0, Math.min(cardAt, left.length - 1));
  }
  function cardsPad(k) {
    if (k === 'left') cardStep(-1);
    else if (k === 'right') cardStep(1);
    else if (k === 'up' || k === 'down') { cardDel = k === 'up' && cardList().length > 0; cardArm = null; }
    else if (k === 'ok') { if (cardDel) deleteCard(); else back(); }
    else if (k === 'back') { if (cardArmed()) cardArm = null; else back(); }
  }
  function cardsPage() {
    var list = cardList(), n = list.length, cx = W / 2, C = pal();
    cardAt = Math.max(0, Math.min(cardAt, n - 1));
    var c = list[cardAt], bh = 13, by = H - 3 - bh, my = by - 9, top = 12;
    txtC(n ? 'Signed card ' + (cardAt + 1) + ' of ' + n : 'Signed cards', cx, 4, 'gold');
    cardLine = cardArmed() ? 'Press again to delete for good' : cardMsgT > tick ? cardMsg : !n ? 'No signed cards' : 'Up: delete' + (n > 1 ? ' - Left, right: more' : '');
    txtC(cardLine, cx, my, cardArmed() ? 'gold' : 'gray');
    var bb = 52, gap = 5, btn = function (label, x, y, w, on, dim, hot, fn) {
      box(x, y, w, bh, on, dim ? 'dim' : hot ? 'armed' : '');
      txtC(hot ? 'Sure?' : label, x + w / 2, y + ((bh - 5) >> 1), dim ? 'gray' : on && !hot ? 'gold' : 'white');
      hit.push({ x: x, y: y, w: w, h: bh, label: label, fn: dim ? function () {} : fn });
    }, bx = Math.round(cx - bb / 2);
    if (n > 1) btn('Newer', bx - bb - gap, by, bb, false, cardAt === 0, false, function () { cardDel = false; cardStep(-1); });
    btn('Back', bx, by, bb, !cardDel, false, false, function () { cardArm = null; back(); });
    if (n > 1) btn('Older', bx + bb + gap, by, bb, false, cardAt === n - 1, false, function () { cardDel = false; cardStep(1); });
    cardBox = null;
    if (!c) return;
    var w = Math.min(W - 8, 340), x = (W - w) >> 1, h = Math.min(my - 4 - top, Math.round(w * 0.8)), y = top + ((my - 4 - top - h) >> 1);       // a tall screen: no taller than that
    if (FE.ok) FE.panel(ctx, x, y, w, h); else { ctx.fillStyle = '#202048'; ctx.fillRect(x, y, w, h); }
    var cells = [['Time', String(c.time || '')], ['Items', (c.percent || 0) + '%']];
    if (c.et != null) cells.push(['E-tanks', c.et + '/20'], ['Missiles', c.mt + '/48'], ['P-bombs', c.pt + '/32'], ['Abilities', String(c.ab)]);
    var colW = (w - 22) >> 1;
    cells.forEach(function (q, i) {
      var sx = x + 6 + (i & 1) * (colW + 10), sy = y + 6 + (i >> 1) * LH;
      txt(q[0], sx, sy, 'gray'); txtR(q[1], sx + colW, sy, 'white');
    });
    var date = String(c.date || ''), side = Math.max(textW(date), textW('Delete') + 12, 48) + 2, fx = x + 6, fy = y + 6 + Math.ceil(cells.length / 2) * LH + 2, fw = w - 12 - side - 5, fh = y + h - 6 - fy, rx = x + w - 6 - side;
    ctx.fillStyle = C.cyan4; ctx.fillRect(fx, fy, fw, fh); ctx.fillStyle = '#080818'; ctx.fillRect(fx + 1, fy + 1, fw - 2, fh - 2);
    ctx.fillStyle = C.blue3; ctx.fillRect(fx + 8, fy + fh - 10, fw - 16, 1);          // the signing line
    txtC(date, rx + side / 2, fy + 1, 'white'); txtC(String(c.clock || ''), rx + side / 2, fy + 1 + LH, 'white');
    if (c.dev) wrapPx('Dev codes', side, 2).forEach(function (l, k) { txtC(l, rx + side / 2, fy + 1 + LH * (2 + k), 'red'); });
    var id = cardId(c), im = cardInk[id];
    if (Array.isArray(c.ink) && c.ink.length) {       // 0.32: strokes (endcard.js), drawn in this page's own pixels, two to one so they stay fine on a small page
      var v = EndCard.fitInk(EndCard.inkBox(c.ink), 0, 0, (fw - 4) * 2, (fh - 4) * 2);
      pics.push({ im: EndCard.layer(c.ink, id + ',' + c.ink.join(';'), c.ink.length, (fw - 4) * 2, (fh - 4) * 2, v.x, v.y, v.k, Math.max(2, Math.round(v.k * 0.009))), x: fx + 2, y: fy + 2, s: fw - 4, t: fh - 4 });
      im = null;
    }
    if (im === undefined && /^data:image\/png/.test(c.sig || '')) { cardInk[id] = null; var img = new Image(); img.onload = function () { cardInk[id] = img; draw(); }; img.src = c.sig; }
    if (im && im.width && im.height) {                // the ink, whole, as big as it was written or smaller, on the line; at the screen's own pixels
      var k = Math.min(1, (fw - 4) / im.width, (fh - 4) / im.height), iw = im.width * k, ih = im.height * k;
      pics.push({ im: im, x: fx + (fw - iw) / 2, y: fy + fh - 2 - ih, s: iw, t: ih });
    }
    btn('Delete', rx, fy + fh - bh, side, cardDel, false, cardArmed(), deleteCard);
    cardBox = { x: x, y: y, w: w, h: h, field: [fx, fy, fw, fh], del: [rx, fy + fh - bh, side, bh] };
  }
  window._cards = function () { return { page: page, n: cardList().length, at: cardAt, del: cardDel, armed: cardArmed(), msg: cardLine, box: cardBox, W: W, H: H,
    ink: pics.filter(function (p) { return p.im; }).map(function (p) { return [p.x, p.y, p.s, p.t]; }) }; };      // tests

  // ------------------------------------------------------------------ input
  // Up up down down left right left right B A on the launcher's main screen shows or hides the playtest codes, and the 3D view's
  // three other cameras with them (0.28).
  var KONAMI = ['up', 'up', 'down', 'down', 'left', 'right', 'left', 'right', 'back', 'ok'], kon = 0;
  function konami(k) {
    if (page !== 'main' || info.mode === 'pause' || armed) { kon = 0; return false; }
    if (k === KONAMI[kon]) kon++; else kon = k === 'up' ? (kon === 2 ? 2 : 1) : 0;
    if (kon < KONAMI.length) return false;
    kon = 0;
    var on = !(info.settings || {}).devUnlock;
    set('devUnlock', on);
    if (!on) set('codeHealth', false);
    toast(on ? 'Codes and cameras unlocked' : 'Codes and cameras hidden');
    return true;
  }
  window.pad = function (k) {
    if (crashLines()) { crashDismiss(); return; }
    if (tourOn()) { tourPad(k); refreshInfo(); build(); draw(); return; }   // the tour takes the pad while it's up: up and down do nothing
    if (konami(k)) { refreshInfo(); build(); draw(); return; }      // the final A doesn't also pick a menu item
    if (armed && !(k === 'ok' && rows[sel] && rows[sel].label === armed.label)) {   // anything but A on it lets it go
      disarm();
      if (k === 'back') { refreshInfo(); build(); draw(); return; }
    }
    if (waiting >= 0) { if (k === 'back') back(); draw(); return; }
    if (page === 'ach') { achPad(k); draw(); return; }                // 0.12: a pad move only moves the mark
    if (page === 'cards') { cardsPad(k); refreshInfo(); build(); draw(); return; }
    if (page === 'states') {
      if (k === 'ok') stPress(st.sel); else if (k === 'back') back(); else stMove(k);
      refreshInfo(); build(); draw(); return;
    }
    // down past a column's foot goes on at the next one's top (the rows' own order); left and right change a setting's value, or move to the next
    // column where there are two (0.17)
    if (k === 'up' || k === 'down') {
      var d = k === 'up' ? -1 : 1, i = sel;
      do { i = (i + d + rows.length) % rows.length; } while (rows[i].head && i !== sel);
      sel = i;
    } else if (k === 'ok') pick(rows[sel], 1);
    else if (k === 'left' || k === 'right') {
      var r2 = rows[sel];
      if (r2 && r2.step && r2.fn) r2.fn(k === 'left' ? -1 : 1); else sideways(k === 'left' ? -1 : 1);
    }
    else if (k === 'back') back();
    refreshInfo(); build(); draw();
  };
  function hitAt(e) {
    var x = (e.clientX - scr.ox) / scr.kx, y = (e.clientY - scr.oy) / scr.ky;
    for (var i = hit.length - 1; i >= 0; i--) {
      var b = hit[i];
      if (x >= b.x && x < b.x + b.w && y >= b.y && y < b.y + b.h) return { fn: b.fn, d: x - b.x < b.w / 3 ? -1 : 1, id: e.pointerId, x: e.clientX, y: e.clientY };
    }
    return null;
  }
  function act(h) { h.fn(h.d); refreshInfo(); build(); draw(); }
  // A finger acts as it lifts, on what was under it as it landed, and not at all once it has moved: a drag scrolls a long page (0.17; until 0.16 the
  // row a drag started on was pressed too). A mouse acts at once.
  var held = null;
  cv.addEventListener('pointerdown', function (e) {
    if (crashLines()) { crashDismiss(); return; }
    var h = hitAt(e); held = null;
    if (!h) return;
    if (e.pointerType === 'touch') held = h; else act(h);
  });
  cv.addEventListener('pointermove', function (e) { if (held && e.pointerId === held.id && Math.abs(e.clientX - held.x) + Math.abs(e.clientY - held.y) > 10) held = null; });
  cv.addEventListener('pointerup', function (e) { var h = held; held = null; if (h && e.pointerId === h.id) act(h); });
  cv.addEventListener('pointercancel', function () { held = null; });
  var startY = null;
  cv.addEventListener('touchstart', function (e) { startY = e.touches[0].clientY; }, { passive: true });
  cv.addEventListener('touchmove', function (e) {
    if (startY == null || tourOn()) return;                           // the tour's frame stays on its row
    var dy = (e.touches[0].clientY - startY) / scr.ky;
    if (page === 'ach') { if (Math.abs(dy) >= 1) { achTop = Math.max(0, achTop - Math.round(dy)); startY = e.touches[0].clientY; draw(); } return; }   // by the pixel
    if (Math.abs(dy) > 12) { scroll = Math.max(0, scroll - Math.sign(dy)); dragged = true; startY = e.touches[0].clientY; draw(); }
  }, { passive: true });

  // ------------------------------------------------------------------ drawing
  // The backdrop (0.12): the station over SR388 (scene.js), the logo over it on the launcher; every other page, and the pause menu, has it dimmed.
  // Until 0.11 the captured title screen itself was the backdrop.
  function isLauncher() { return page === 'main' && info.mode !== 'pause'; }
  function backdrop() {
    var lay = layout();
    if (window.MFScene) MFScene.draw(ctx, W, H, tick, lay.box);
    else { ctx.fillStyle = '#080818'; ctx.fillRect(0, 0, W, H); }
    if (!isLauncher()) { ctx.fillStyle = 'rgba(6,6,20,0.625)'; ctx.fillRect(0, 0, W, H); }   // 10/16 of a dark layer, a GBA blend
  }

  // ------------------------------------------------------------------ the standard layout (0.17)
  /* Dual Playbook 05 "Launcher and pause": Portrait of Ruin Dual's layout, from Fire Emblem Dual 0.54's canvas version of it. Every page is one centred
   * column of buttons, all the same width: above it the logo with DUAL under it (the launcher and the pause menu) or the page's name (the others); under
   * it a line (which ROM is in, what a second press does, what the picked row is); at the screen's foot the version, the core and its licence, and the
   * screen mode. In this game's look: its letters, and the SAVE STATES page's buttons. A page fits in steps: the buttons closer together, then the logo
   * at half its size, then DUAL given up, then two columns (down past a column's foot goes on at the next one's top), last one column that scrolls.
   * Until 0.16 the launcher was a two-column card at the screen's foot, with the version and the screens in plates at the top corners. */
  var COLGAP = 4, STEPS = [[18, 15], [16, 14], [14, 12], [13, 11], [12, 10]];      // a row's step, a button's height
  var NAME = 'Metroid Fusion', LAUNCH_LABELS = ['Continue', 'Start game', 'Save states', 'Change ROM', 'Pick ROM', 'Settings', 'Exit'];
  /** The logo at its own size and at half (every other pixel, so each keeps the game's own colour), or null before there's one. */
  var halfOf = null, halfCv = null;
  function logoAt(half) {
    var lg = K.ok && K.logo ? K.logo() : null;
    if (!lg || !half) return lg;
    if (halfOf !== lg) {
      halfOf = lg;
      var c = document.createElement('canvas'); c.width = lg.w >> 1; c.height = lg.h >> 1;
      var s = lg.cv.getContext('2d').getImageData(0, 0, lg.w, lg.h).data, x = c.getContext('2d'), id = x.createImageData(c.width, c.height);
      for (var j = 0; j < c.height; j++) for (var i = 0; i < c.width; i++) for (var q = 0; q < 4; q++) id.data[(j * c.width + i) * 4 + q] = s[(j * 2 * lg.w + i * 2) * 4 + q];
      x.putImageData(id, 0, 0);
      halfCv = { cv: c, w: c.width, h: c.height };
    }
    return halfCv;
  }
  /** The headers a page may have, the fullest first: [{kind, w, h, dual, steps}] (steps: which of STEPS it may go with). */
  function heads(main) {
    if (!main) return [{ kind: 'page', w: 0, h: 7, dual: false, from: 0 }];
    var big = logoAt(false), half = logoAt(true), nm = { kind: 'name', w: textW(NAME) * 2, h: FE.ok ? 10 : 20 }, out = [];
    var add = function (kind, w, h, dual, from, to) { out.push({ kind: kind, w: w, h: h, dual: dual, from: from, to: to }); };
    if (big) { add('logo', big.w, big.h, true, 0, 2); add('half', half.w, half.h, true, 0, 4); add('half', half.w, half.h, false, 2, 4); }
    else { add('name', nm.w, nm.h, true, 0, 4); add('name', nm.w, nm.h, false, 2, 4); }
    return out;
  }
  /** Where a page's parts go: items [{head}] in order, labW the widest button's words, hs its headers (heads()), lines (lines held under the column),
   *  most (columns allowed). */
  function plan(items, labW, hs, lines, most) {
    var n = Math.max(1, items.length), footY = H - 8, main = hs[0].kind !== 'page', tries = [];
    var one = Math.min(W - 8, Math.max(main ? 108 : 148, labW + 20)) & ~1;
    for (var c = 1; c <= (most || 2); c++) hs.forEach(function (h) { for (var s = h.from; s <= (h.to == null ? 4 : h.to); s++) tries.push([c, h, STEPS[s]]); });
    var over = function (h) { return 2 + h.h + (h.dual ? LH : 0) + 4; }, under = lines ? 4 + lines * LH : 2;
    function flow(cols, per) {                       // each item's column and row; null if they need more than cols
      var at = [], c = 0, r = 0, deep = 0;
      for (var i = 0; i < n; i++) {
        if (r >= per || (cols > 1 && items[i] && items[i].head && r > 0)) { c++; r = 0; }
        at.push([c, r]); r++; deep = Math.max(deep, r);
      }
      return c < cols ? { at: at, cols: c + 1, deep: deep } : null;
    }
    function make(step, h, f, colW, scroll) {
      var blockW = f.cols * colW + (f.cols - 1) * COLGAP, blockH = f.deep * step[0] - (step[0] - step[1]);
      var spare = Math.max(0, footY - 2 - (over(h) + blockH + under)), headY = 2 + Math.min(spare >> 2, 16), y0 = headY - 2 + over(h);
      if (main) y0 += Math.min(spare >> 3, 6);       // a roomy screen: the column a little under its logo
      return { cols: f.cols, pitch: step[0], bh: step[1], head: h, colW: colW, at: f.at, deep: f.deep, x0: (W - blockW) >> 1, y0: y0, blockW: blockW, blockH: blockH,
               headY: headY, dualY: headY + h.h + 2, lineY: y0 + blockH + 4, footY: footY, lines: lines, scroll: scroll };
    }
    for (var t = 0; t < tries.length; t++) {
      var cols = tries[t][0], h = tries[t][1], step = tries[t][2];
      var colW = cols === 1 ? one : Math.min(one, Math.floor((W - 8 - (cols - 1) * COLGAP) / cols)) & ~1;
      if (cols > 1 && colW < labW + 8) continue;
      var most1 = Math.floor((footY - 2 - over(h) - under + step[0] - step[1]) / step[0]);
      for (var per = Math.ceil(n / cols); per <= most1; per++) { var f = flow(cols, per); if (f) return make(step, h, f, colW, false); }
    }
    var last = hs[hs.length - 1], s1 = STEPS[2], vis = Math.max(1, Math.floor((footY - 2 - over(last) - under + s1[0] - s1[1]) / s1[0]));
    var fs = { at: [], cols: 1, deep: Math.min(n, vis) };
    for (var i = 0; i < n; i++) fs.at.push([0, i]);
    var p = make(s1, last, fs, Math.min(one, W - 24) & ~1, true);       // room at its right for the arrows
    p.visible = vis;
    return p;
  }
  /** The launcher's plan, fixed for a screen size (so the scene's still layer is made once a size, and nothing moves as rows come and go): held for its
   *  most rows and widest labels. The scene's box (the station and the sunrise) goes beside the logo and column, or under them, whichever is squarer. */
  var layC = null;
  function layout() {
    // its most rows: 6 with a ROM (CONTINUE there), 5 without
    var most = (info.rom || {}).present ? 6 : 5, items = [], lg = logoAt(false), k = W + 'x' + H + (FE.ok ? 'f' : '') + (lg ? 'l' : '') + most;
    if (layC && layC.k === k) return layC;
    var labW = 0; LAUNCH_LABELS.forEach(function (s) { labW = Math.max(labW, textW(s)); });
    for (var i = 0; i < most; i++) items.push({});
    var P = plan(items, labW, heads(true), 1, 2);
    P.k = k;
    var sq = function (b) { return Math.min(b.w, b.h); }, bx = P.x0 + P.blockW + 6, hx = Math.max(bx, ((W + P.head.w) >> 1) + 4), by = P.lineY + LH + 2;
    var boxes = [{ x: bx, y: P.y0, w: W - bx - 4, h: P.footY - 3 - P.y0 },                   // beside the column
                 { x: hx, y: 4, w: W - hx - 4, h: P.footY - 7 },                             // beside the logo too
                 { x: 4, y: by, w: W - 8, h: P.footY - 3 - by }];                            // under the line
    P.box = boxes.reduce(function (a, b) { return sq(b) > sq(a) ? b : a; }); P.boxBehind = false;
    if (sq(P.box) < 40) { P.box = { x: W >> 1, y: 4, w: (W >> 1) - 4, h: Math.max(40, P.footY - 7) }; P.boxBehind = true; }      // no room: behind the right half
    layC = P;
    return P;
  }
  /** The launcher's rows in its fixed plan: the fewest of its columns that hold them, balanced; the column's top where the plan has it. */
  function arrange(items, L) {
    var n = Math.max(1, items.length), cols = 1;
    while (cols < L.cols && Math.ceil(n / cols) > L.deep) cols++;
    var per = Math.ceil(n / cols), at = [];
    for (var i = 0; i < n; i++) at.push([Math.floor(i / per), i % per]);
    var used = Math.ceil(n / per), P = {};
    for (var k in L) P[k] = L[k];
    P.at = at; P.cols = used; P.deep = per; P.blockW = used * L.colW + (used - 1) * COLGAP; P.x0 = (W - P.blockW) >> 1;
    P.blockH = per * L.pitch - (L.pitch - L.bh); P.lineY = L.y0 + P.blockH + 4;
    return P;
  }
  function rowText(s, x, y, ink) {
    if (window.__textLog) __textLog.push([s, x, y, textW(s), ink]);    // tests
    if (FE.ok) FE.write(ctx, s, x, y, ink); else sansText(s, x, y, SANS_INK[ink] || '#f8f8f8', 1);
  }
  var SANS_INK = { shade: '#101030', gold: '#f8d838', gray: '#a0a0b8', blue: '#58c8f8', green: '#10f880', red: '#f85050' };
  // Before there's a ROM there's no game font: a system font stands in, its letters cut to hard pixels (0.12, GBA pixels: no smoothed edges).
  var sansCv = null;
  function sansWidth(s, k) { ctx.font = 'bold ' + 10 * (k || 1) + 'px sans-serif'; return Math.ceil(ctx.measureText(s).width); }
  function sansText(s, x, y, col, k) {
    k = k || 1;
    var w = sansWidth(s, k) + 2, h = 16 * k;
    if (!sansCv) sansCv = document.createElement('canvas');
    sansCv.width = w; sansCv.height = h;
    var c = sansCv.getContext('2d', { willReadFrequently: true });
    c.font = 'bold ' + 10 * k + 'px sans-serif'; c.textBaseline = 'top'; c.fillStyle = col; c.fillText(s, 1, 2 * k);
    var id = c.getImageData(0, 0, w, h), d = id.data;
    for (var i = 0; i < d.length; i += 4) d[i + 3] = d[i + 3] >= 128 ? 255 : 0;
    c.putImageData(id, 0, 0);
    ctx.drawImage(sansCv, Math.round(x) - 1, Math.round(y) + 1);
  }
  function textW(s) { return FE.ok ? FE.width(s) : sansWidth(s); }
  function fitW(s, w) { s = String(s); while (s && textW(s) > w) s = s.slice(0, -1); return s; }
  function textC(s, cx, y, ink) { var w = textW(s); rowText(s, Math.round(cx - w / 2), y, ink); }
  function textR(s, rx, y, ink) { rowText(s, Math.round(rx - textW(s)), y, ink); }
  // GBA colours (0.12): every pixel a 15-bit colour as the hardware shows them (5 bits a channel, widened v << 3 | v >> 2). The scene, the logo
  // and the game's windows and letters already are; the see-through fills (the dim, the selection) land on one here, as the GBA's colour maths would.
  var Q5 = new Uint8Array(256);
  for (var qi = 0; qi < 256; qi++) { var q5 = Math.round(qi * 31 / 255); Q5[qi] = q5 << 3 | q5 >> 2; }
  function gbaColours() {
    var id = ctx.getImageData(0, 0, W, H), d = id.data;
    for (var i = 0; i < d.length; i += 4) { d[i] = Q5[d[i]]; d[i + 1] = Q5[d[i + 1]]; d[i + 2] = Q5[d[i + 2]]; d[i + 3] = 255; }
    ctx.putImageData(id, 0, 0);
  }

  function draw() {
    hit = []; pics = [];
    if (armed && now() > armed.until) armed = null;                   // 5 s and a SURE? lets go by itself
    if (isLauncher()) tourMaybeStart();
    ctx.imageSmoothingEnabled = false;
    backdrop();
    if (page === 'states') statesPage();
    else if (page === 'ach') achPage();                               // 0.12: its own heading and window
    else if (page === 'cards') cardsPage();
    else columnPage();
    finish();
  }
  function heading(p) {
    var way = '';
    for (var q = PAGES[p]; q; q = PAGES[q[1]]) { var t = way ? q[0] + ' - ' + way : q[0]; if (way && textW(t) > W - 8) break; way = t; }
    return way;
  }
  var HOW = { hinge: 'Dual screen', split: 'Split', external: '2nd display', side: 'Side panel', single: 'One screen', panel: 'Single screen', alone: 'Link off' };
  var lastPlan = null, dragged = false;
  function shownValue(r) { return r.value ? String(r.value) : ''; }
  /** How wide a row's button needs to be: "NAME: value" for a setting, the name alone for a page or an action, the key at the right on CONTROLLER BUTTONS. */
  function buttonW(r) {
    if (r.head) return textW(r.head);
    var v = shownValue(r);
    return textW(r.label || '') + (v ? (page === 'buttons' ? 10 : textW(':') + 4) + textW(v) : 0);
  }
  function valueInk(v, i) { return waiting === i ? ((tick >> 3) & 1 ? 'gold' : 'white') : v === 'Off' ? 'gray' : v === 'On' ? 'green' : 'blue'; }
  /** A button's glass: the pause computer's navy with a cyan edge, bright round the cursor's, red when a press asks first, dark when there's nothing to do. */
  function box(x, y, w, h, on, state) {
    var C = pal();
    ctx.fillStyle = state === 'armed' ? C.pink : on ? C.cyan : state === 'dim' ? C.blue3 : C.cyan4; ctx.fillRect(x, y, w, h);
    ctx.fillStyle = state === 'armed' ? C.plum : C.navy; ctx.fillRect(x + 1, y + 1, w - 2, h - 2);
    if (on && state !== 'armed') { ctx.fillStyle = C.green; ctx.fillRect(x + 1, y + 1, 2, h - 2); ctx.fillRect(x + w - 3, y + 1, 2, h - 2);     // the list cursor's green, at both ends
                                   ctx.fillStyle = 'rgba(16,248,128,0.2)'; ctx.fillRect(x + 3, y + 1, w - 6, h - 2); }
  }
  function drawButton(x, y, w, h, r, on, state, i) {
    box(x, y, w, h, on, state);
    var ty = y + ((h - 5) >> 1);
    if (state === 'armed') { txtC('Sure?', x + w / 2, ty, 'white'); return; }
    var ink = state === 'dim' ? 'gray' : on ? 'gold' : 'white', v = shownValue(r), lw = textW(r.label);
    if (!v) { txtC(fitW(r.label, w - 8), x + w / 2, ty, ink); return; }
    if (page === 'buttons') {                                    // the function at the left, its key at the right
      txt(r.label, x + 5, ty, ink);
      v = fitW(v, w - 16 - lw); txtR(v, x + w - 5, ty, valueInk(v, i));
      return;
    }
    var cw = textW(':'), vv = fitW(v, w - 8 - lw - cw - 4), tw = lw + 1 + cw + 4 + textW(vv), tx = Math.round(x + (w - tw) / 2);
    txt(r.label, tx, ty, ink); txt(':', tx + lw + 1, ty, ink);
    txt(vv, tx + lw + 1 + cw + 4, ty, state === 'dim' ? 'gray' : valueInk(vv, i));
  }
  /** The page's header: the logo (or the game's name at twice its letters' size) with DUAL under it, or the page's name. */
  function drawHead(P) {
    var h = P.head, x = (W - h.w) >> 1;
    if (h.kind === 'page') { txtC(heading(page), W / 2, P.headY + 1, 'gold'); return; }
    if (h.kind === 'name') {
      if (FE.ok) { FG.text(ctx, NAME, x + 1, P.headY + 1, FG.C.navy, 2); FG.text(ctx, NAME, x, P.headY, FG.C.yellow, 2); }
      else { sansText(NAME, (W - sansWidth(NAME, 2)) / 2 + 1, P.headY - 4, '#101030', 2); sansText(NAME, (W - sansWidth(NAME, 2)) / 2, P.headY - 5, '#f8d838', 2); }
    } else ctx.drawImage(logoAt(h.kind === 'half').cv, x, P.headY);
    if (h.dual) { txtC('D U A L', W / 2 + 1, P.dualY + 1, 'shade'); txtC('D U A L', W / 2, P.dualY, 'blue'); }
  }
  /** "v0.17 - mGBA core, MPL 2.0 - Dual screen", shorter where the screen is narrow (the game's letters have no brackets). */
  function footText() {
    var how = HOW[(info.screens || {}).how] || '', v = 'v' + (info.version || ''), core = page === 'ra' ? ['rcheevos, MIT', 'rcheevos, MIT', 'rcheevos'] : ['mGBA core, MPL 2.0', 'mGBA, MPL 2.0', 'mGBA'];
    var tries = [[v, core[0], how], [v, core[1], how], [v, core[2], how], [v, how]];
    for (var t = 0; t < tries.length; t++) {
      var s = tries[t].filter(function (p) { return p; }).join(' - ');
      if (textW(s) <= W - 8) return s;
    }
    return v;
  }
  /** The launcher's line: which ROM is in, or what it needs. */
  function romLine() {
    var rom = info.rom || {};
    if (info.kit === 'working') return ['Preparing the title' + '...'.substr(0, (tick >> 3) % 4), 'white'];
    if (!rom.present) return ['Pick your own Metroid Fusion ROM, Europe or USA', 'white'];
    return rom.ok ? ['ROM: Metroid Fusion, ' + (rom.region || 'Europe'), 'gray'] : ['Unknown ROM ' + (rom.crc || '').toUpperCase(), 'red'];
  }
  /** Every page but SAVE STATES, ACHIEVEMENTS and SIGNED CARDS: the header, the column of buttons, the lines under it, the foot. */
  function columnPage() {
    var launcher = isLauncher(), main = page === 'main', labW = 0, lineW = Math.min(W - 12, 320), lines = [], hold = 0;
    rows.forEach(function (r) { labW = Math.max(labW, buttonW(r)); });
    if (launcher) { lines.push(romLine()); hold = 1; }
    else if (page === 'ra') { lines = raLines(lineW); hold = lines.length; }
    else if (page === 'buttons') { lines.push([waiting >= 0 ? 'Press it now. Back cancels' : 'Pick one, press its new button', 'gray']); hold = 1; }
    else {                                                        // what the picked row does; as many lines as the page's longest words need, so nothing moves
      rows.forEach(function (r) { if (!r.head) hold = Math.max(hold, helpOf(r) ? wrapPx(helpOf(r), lineW, 2).length : 0, r.ask ? 1 : 0); });
      wrapPx(rows[sel] && !rows[sel].head ? helpOf(rows[sel]) : '', lineW, 2).forEach(function (t) { lines.push([t, 'gray']); });
    }
    var L = launcher ? layout() : null, P;
    if (L && !L.scroll) P = arrange(rows, L);
    else for (;;) {                                               // a long RetroAchievements text gives up lines before the rows scroll
      P = plan(rows, labW, heads(main), hold, page === 'buttons' ? 3 : 2);
      if (!P.scroll || hold <= 1 || page === 'buttons') break;
      hold--;
    }
    if (armed) lines = [[armed.line, 'gold']];
    if (lines.length > P.lines) {                                 // cut, with "..." on the last that shows
      lines = lines.slice(0, P.lines);
      if (P.lines) { var last = lines[P.lines - 1]; lines[P.lines - 1] = [fitW(last[0], lineW - textW('...')).replace(/[ ,.:;-]+$/, '') + '...', last[1]]; }
    }
    drawHead(P);
    // the buttons
    if (launcher) { tourCursor(); tourBox = { rows: {} }; }       // the row a tour step is about gets the cursor
    var first = 0;
    if (P.scroll) {
      if (!dragged) { if (sel < scroll) scroll = sel; if (sel >= scroll + P.visible) scroll = sel - P.visible + 1; if (rows[scroll - 1] && rows[scroll - 1].head && sel === scroll) scroll--; }
      first = scroll = Math.max(0, Math.min(scroll, Math.max(0, rows.length - P.visible)));
      if (dragged) {                                              // the cursor comes along, so the next draw doesn't scroll back to it
        sel = Math.max(first, Math.min(first + P.visible - 1, sel));
        if (rows[sel].head) sel += sel + 1 < first + P.visible ? 1 : -1;
      }
    }
    dragged = false;
    rows.forEach(function (r, i) {
      var a = P.at[i], ro = a[1] - first;
      if (P.scroll && (ro < 0 || ro >= P.visible)) return;
      var x = P.x0 + a[0] * (P.colW + COLGAP), y = P.y0 + ro * P.pitch;
      if (r.head) { txtC(r.head, x + P.colW / 2, y + ((P.bh - 5) >> 1), 'gold'); return; }
      drawButton(x, y, P.colW, P.bh, r, i === sel, r.dim ? 'dim' : armed && armed.label === r.label ? 'armed' : '', i);
      if (launcher) tourBox.rows[r.label.toUpperCase()] = { x: x, y: y, w: P.colW, h: P.bh };
      hit.push({ x: x, y: y - ((P.pitch - P.bh) >> 1), w: P.colW, h: P.pitch, label: r.label, fn: function (d) { sel = i; pick(r, d); } });
    });
    if (P.scroll) {                                               // more above or below: arrows at the column's right
      if (first > 0) txt('^', P.x0 + P.colW + 4, P.y0 + 3, 'gold');
      if (first + P.visible < rows.length) txt('v', P.x0 + P.colW + 4, P.y0 + (P.visible - 1) * P.pitch + 4, 'gold');
    }
    // the lines, centred, then the foot
    var drawn = [];
    lines.forEach(function (l, k) {
      if (!l[0]) return;
      var s = fitW(l[0], lineW), w = textW(s), x = Math.round(W / 2 - w / 2), y = P.lineY + k * LH;
      txt(s, x, y, l[1]); drawn.push([s, l[1], x, y, w]);
    });
    if (page === 'ra') raView = { x: 0, y: 0, w: W, h: H, lines: drawn };
    var ft = footText(), fw = textW(ft), fx = Math.round((W - fw) / 2);
    txt(ft, fx, P.footY + 1, 'gray');
    lastPlan = { P: P, idx: rows.map(function (r, i) { return i; }), lines: drawn };
    if (launcher) {
      tourBox.romLine = drawn[0] ? { x: drawn[0][2] - 2, y: P.lineY - 2, w: drawn[0][4] + 4, h: 9 } : null;
      tourBox.screens = HOW[(info.screens || {}).how] ? { x: fx - 2, y: P.footY - 1, w: fw + 4, h: 8 } : null;
    }
  }
  /** Left or right where there are columns: the same row in the next column over, or its last. */
  function sideways(d) {
    if (!lastPlan || lastPlan.P.cols < 2 || !lastPlan.P.at[sel]) return;
    var P = lastPlan.P, c = P.at[sel][0] + d, r = P.at[sel][1], best = -1;
    if (c < 0 || c >= P.cols) return;
    for (var j = 0; j < rows.length; j++) {
      if (!P.at[j] || P.at[j][0] !== c || rows[j].head) continue;
      if (best < 0 || P.at[j][1] <= r) best = j;
    }
    if (best >= 0) sel = best;
  }
  function finish() {
    if (tourOn()) drawTour();
    var cl = crashLines(); if (cl) drawCrash(cl);
    if (toastT > tick) {
      var tw = (textW(toastMsg) + 22) & ~7, C = pal(), tx = (W - tw) >> 1;
      ctx.fillStyle = C.cyan4; ctx.fillRect(tx, H - 34, tw, 24); ctx.fillStyle = C.navy; ctx.fillRect(tx + 1, H - 33, tw - 2, 22);
      textC(toastMsg, W / 2, H - 30, 'white');
    }
    gbaColours();
    drawPics();                                                  // RA's pictures over it all, sharp (0.12), or none
  }

  // ------------------------------------------------------------------ the launcher's app tour (0.12, DUAL PLAYBOOK 14, after Shantae Dual 0.62)
  // Once by itself the first time the launcher's main page shows (not while a button asks, under the crash card or in the first-start capture), then
  // from APP TOUR under SETTINGS > GAMEPLAY. Each step frames a row or line in gold, dims the rest and says what it does; the pad works it too. The mark
  // is in the menu's localStorage ('fd.menuTour'; the Link screen's tour is 'fd.tour': the two pages share the file:// origin).
  var TOUR_KEY = 'fd.menuTour', tourAsked = false, tourStep = -1, tourBox = { rows: {} }, tourCard = null, tourB = [];
  function tourSeen() { try { return !!localStorage.getItem(TOUR_KEY); } catch (e) { return false; } }
  function tourMark() { try { localStorage.setItem(TOUR_KEY, '1'); } catch (e) {} }
  function tourOn() { return tourStep >= 0 && isLauncher() && !armed && !crashLines() && waiting < 0; }
  function tourMaybeStart() {
    if (tourAsked || tourStep >= 0 || !isLauncher() || armed || crashLines() || info.kit === 'working' || tourSeen()) return;
    tourAsked = true; tourStep = 0;
  }
  /** [title, words, frame] for each step, from the rows the launcher has and the ROM's state. A row's step has its label as the title. */
  function tourSteps() {
    var rom = info.rom || {}, has = function (l) { return rows.some(function (r) { return String(r.label).toUpperCase() === l; }); }, row = function (l) { return tourBox.rows[l] || null; };
    var s = [['WELCOME', 'Fusion Dual plays Metroid Fusion with the Link screen beside it, or sliding in over it: the map, Samus\'s status and fast-forward.', null]];
    if (!rom.present) s.push(['NEEDS YOUR ROM', 'The app needs your own Metroid Fusion ROM, Europe or USA. Nothing from the game comes with it.', tourBox.romLine]);
    else if (!rom.ok) s.push(['UNKNOWN ROM', 'This file is not a Metroid Fusion ROM the app was made for, Europe or USA. CHANGE ROM picks another.', tourBox.romLine]);
    else s.push(['YOUR ROM', 'This line says which ROM is in. The menus draw with its letters and colors.', tourBox.romLine]);
    if (has('CONTINUE')) s.push(['CONTINUE', 'Carries on from where you last left the game. The app keeps your place each time you leave.', row('CONTINUE')]);
    s.push(['START GAME', !rom.present ? 'Starts the game, once your ROM is picked.' : info.auto ? 'Starts from the game\'s title screen. It asks first: CONTINUE\'s old place is lost when you next leave.'
      : 'Starts the game from its title screen, where you pick a save file.', row('START GAME')]);
    s.push(['SAVE STATES', rom.present ? 'Your four slots, each with a picture. Pick LOAD twice on one to start from it.' : 'Your four save state slots, once your ROM is picked.', row('SAVE STATES')]);
    if (has('PICK ROM')) s.push(['PICK ROM', 'Pick your ROM file. The app keeps its own copy, so you do this once.', row('PICK ROM')]);
    if (has('CHANGE ROM')) s.push(['CHANGE ROM', 'Picks another ROM file.', row('CHANGE ROM')]);
    s.push(['SETTINGS', 'The picture, the 3D view, the Link panel, the buttons and more. APP TOUR, under GAMEPLAY, shows this tour again.', row('SETTINGS')]);
    s.push(['EXIT', 'Closes the app.', row('EXIT')]);
    if (tourBox.screens) s.push(['SCREENS', 'The app\'s version, its emulator, and how it uses your screens. It works that out by itself: PICTURE, under SETTINGS, changes it.', tourBox.screens]);
    s.push(['IN PLAY', 'In play, press Back, SELECT and START together, or the button set as PAUSE MENU, to open the pause menu. In menus the pad moves and A picks.', null]);
    s.push(['THE LINK SCREEN', 'The Link screen has its own tour. It starts by itself the first time you play, and SETTINGS > LINK PANEL in the pause menu shows it again.', null]);
    return s;
  }
  /** Before the rows are drawn: the cursor on the row the step is about */
  function tourCursor() {
    if (!tourOn()) return;
    var st = tourSteps()[tourStep]; if (!st) return;
    rows.forEach(function (r, i) { if (String(r.label).toUpperCase() === st[0]) sel = i; });
  }
  function tourGo(n) {
    var N = tourSteps().length;
    if (n < 0) { tourStep = -1; return; }
    if (n >= N) { tourStep = -1; tourMark(); return; }
    tourStep = n;
  }
  function tourNext() { tourGo(tourStep + 1); }
  function tourBack() { if (tourStep === 0) { tourStep = -1; tourMark(); } else tourGo(tourStep - 1); }
  function tourPad(k) {
    if (k === 'ok' || k === 'right') tourNext(); else if (k === 'left' || k === 'back') tourBack();
  }
  /** Words on lines of width w; a word longer than a line is cut */
  function tourWrap(s, w) {
    var lines = [''];
    String(s).split(' ').forEach(function (wd) {
      wd = FE.fit(wd, w);
      var t = lines[lines.length - 1];
      if (t && textW(t + ' ' + wd) > w) lines.push(wd); else lines[lines.length - 1] = t ? t + ' ' + wd : wd;
    });
    return lines;
  }
  /** Last in the draw: the dim, the gold frame, the catch-all, the card where it fits, then its two buttons */
  function drawTour() {
    var steps = tourSteps(), st = steps[tourStep];
    if (!st) { tourStep = -1; return; }
    var fr = st[2], C = FG.C || {}, part = null;
    if (fr) { var px0 = Math.max(3, fr.x), py0 = Math.max(3, fr.y), px1 = Math.min(W - 3, fr.x + fr.w), py1 = Math.min(H - 3, fr.y + fr.h);
              part = { x: px0, y: py0, w: px1 - px0, h: py1 - py0 }; }
    // the dim: black at 0.6 over all but the part and 3 px round it
    ctx.fillStyle = 'rgba(0,0,0,0.6)';
    if (part) {
      var hx = part.x - 3, hy = part.y - 3, hw = part.w + 6, hh = part.h + 6;
      ctx.fillRect(0, 0, W, hy); ctx.fillRect(0, hy + hh, W, H - hy - hh); ctx.fillRect(0, hy, hx, hh); ctx.fillRect(hx + hw, hy, W - hx - hw, hh);
      ctx.fillStyle = '#ffd23c';                                        // the frame: 2 px of gold just outside the part, inside the 3 px clamp
      ctx.fillRect(part.x - 3, part.y - 3, part.w + 6, 2); ctx.fillRect(part.x - 3, part.y + part.h + 1, part.w + 6, 2);
      ctx.fillRect(part.x - 3, part.y - 1, 2, part.h + 2); ctx.fillRect(part.x + part.w + 1, part.y - 1, 2, part.h + 2);
    } else ctx.fillRect(0, 0, W, H);
    hit.push({ x: 0, y: 0, w: W, h: H, fn: function () {} });          // taps reach only the card's buttons
    var lh = FE.ok ? 8 : 11;                                            // the game's 5-pixel letters, or the stand-in system font before a ROM
    var cw = Math.min(W - 16, 240), lines = tourWrap(st[1], cw - 20), bh = 11, ch = 6 + 5 + 7 + lines.length * lh + 4 + bh + 6, cx = (W - cw) >> 1, cy, where;
    if (!part) { cy = (H - ch) >> 1; where = 'middle'; }
    else {
      var above = part.y - 4 - 2, below = H - (part.y + part.h + 4) - 2;
      var fitA = above >= ch + 2, fitB = below >= ch + 2;
      if (fitA && (above >= below || !fitB)) { cy = Math.round((part.y - 4 - ch) / 2); cy = Math.max(2, Math.min(cy, part.y - 6 - ch)); where = 'above'; }
      else if (fitB) { var top = part.y + part.h + 4; cy = top + Math.round((H - top - ch) / 2); cy = Math.max(top + 2, Math.min(cy, H - 2 - ch)); where = 'below'; }
      else {                                                            // beside, the wider side first, level with the part's middle
        var left = part.x - 4 - 2, right = W - (part.x + part.w + 4) - 2, side = right >= left ? 'right' : 'left', room = Math.min(240, (side === 'right' ? right : left) - 2);
        if (room < 120) { where = above >= below ? 'above' : 'below'; cy = where === 'above' ? 2 : Math.max(2, H - 2 - ch); }     // no room beside the column either: at the edge, never off the screen (0.17)
        else {
        cw = room; lines = tourWrap(st[1], cw - 20); ch = 6 + 5 + 7 + lines.length * lh + 4 + bh + 6;
        cx = side === 'right' ? part.x + part.w + 6 : part.x - 6 - cw; cy = Math.max(2, Math.min(H - 2 - ch, Math.round(part.y + part.h / 2 - ch / 2))); where = side;
        }
      }
    }
    if (FE.ok) FE.panel(ctx, cx, cy, cw, ch); else { ctx.fillStyle = '#202048'; ctx.fillRect(cx, cy, cw, ch); }
    txt(st[0], cx + 10, cy + 6, 'gold');
    txtR((tourStep + 1) + '/' + steps.length, cx + cw - 10, cy + 6, 'gray');
    lines.forEach(function (l, i) { txt(l, cx + 10, cy + 18 + i * lh, 'white'); });
    var bw = Math.max(44, textW('BACK') + 16), by = cy + ch - 7 - bh, first = tourStep === 0, last = tourStep === steps.length - 1;
    tourB = [{ x: cx + 7, y: by, w: bw, h: bh, label: first ? 'SKIP' : 'BACK', fn: tourBack }, { x: cx + cw - 7 - bw, y: by, w: bw, h: bh, label: last ? 'DONE' : 'NEXT', fn: tourNext }];
    tourB.forEach(function (b, i) {
      ctx.fillStyle = i ? '#ffd23c' : (C.cyan4 || '#3060a0'); ctx.fillRect(b.x, b.y, b.w, b.h);
      ctx.fillStyle = i ? (C.green3 || '#108048') : (C.navy || '#101038'); ctx.fillRect(b.x + 1, b.y + 1, b.w - 2, b.h - 2);
      txtC(b.label, b.x + b.w / 2, b.y + 3, i ? 'gold' : 'white');
      hit.push({ x: b.x, y: b.y, w: b.w, h: b.h, fn: function () { b.fn(); } });
    });
    tourCard = { step: tourStep, title: st[0], words: st[1], lines: lines, lh: lh, frame: part, card: { x: cx, y: cy, w: cw, h: ch }, where: where,
                 buttons: tourB.map(function (b) { return { x: b.x, y: b.y, w: b.w, h: b.h, label: b.label }; }), sel: rows[sel] ? rows[sel].label : '' };
  }
  // test hooks (DUAL PLAYBOOK 14 "Test hooks")
  window._menuTour = function () { return { on: tourOn(), card: tourOn() ? tourCard : null, steps: tourSteps().map(function (s) { return [s[0], s[1], s[2]]; }), seen: tourSeen() }; };
  window._menuTourGo = function (n) { tourGo(n); refreshInfo(); build(); draw(); };
  window._menuTourReset = function () { try { localStorage.removeItem(TOUR_KEY); } catch (e) {} tourAsked = false; tourStep = -1; };
  // ------------------------------------------------------------------ SAVE STATES (DUAL PLAYBOOK\12-save-states.md)
  // One page: four cards, each with the slot's picture, SLOT n, its date and SAVE and LOAD. SAVE on an empty slot saves at once; SAVE on a used slot and
  // every LOAD first turn into "Sure?" (the warning colours) for 3 seconds, and the same button again acts. Only one is armed at a time: any other tap
  // clears it and counts as a first tap; BACK clears it. On the launcher SAVE is dim and a load starts the game from that slot.
  var ARM = 60, st = { sel: 0, arm: null, msg: '', msgT: 0 }, stB = [], stSide = false;     // ARM: 3 s of 50 ms ticks
  var MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  /** [day, time] in local time: Today, Yesterday or Nov 3, and 14:05 */
  function slotWhen(t) {
    var d = new Date(t), n = new Date(), y = new Date(n.getFullYear(), n.getMonth(), n.getDate() - 1);
    var same = function (a, b) { return a.getFullYear() === b.getFullYear() && a.getMonth() === b.getMonth() && a.getDate() === b.getDate(); };
    return [same(d, n) ? 'Today' : same(d, y) ? 'Yesterday' : MON[d.getMonth()] + ' ' + d.getDate(), d.getHours() + ':' + (d.getMinutes() < 10 ? '0' : '') + d.getMinutes()];
  }
  function slotOf(i) { return (info.slots || [])[i] || { n: i + 1, time: 0 }; }
  function stArmed() { return st.arm && st.arm.until > tick ? st.arm : null; }
  /** buttons: 2i SAVE and 2i+1 LOAD of slot i+1, 8 BACK */
  function stDim(i) { if (i === 8) return false; return i & 1 ? !slotOf(i >> 1).time : info.mode !== 'pause'; }
  function stLabel(i) {
    if (i === 8) return 'Back';
    var a = stArmed(), act = i & 1 ? 'load' : 'save';
    return a && a.n === slotOf(i >> 1).n && a.act === act ? 'Sure?' : act === 'save' ? 'Save' : 'Load';
  }
  function stOpen() { st.arm = null; st.msg = ''; st.msgT = 0; st.sel = 0; while (st.sel < 8 && stDim(st.sel)) st.sel++; }
  function stSay(m) { st.msg = m; st.msgT = tick + 80; }
  function stPress(i) {
    var a = stArmed(); st.arm = null;
    if (i === 8) { if (!a) back(); return; }
    if (stDim(i)) return;
    var sl = slotOf(i >> 1), act = i & 1 ? 'load' : 'save', again = a && a.n === sl.n && a.act === act;
    if ((act === 'load' || sl.time) && !again) { st.arm = { n: sl.n, act: act, until: tick + ARM }; st.msgT = 0; return; }
    if (act === 'save') { var ok = H0.save(sl.n); refreshInfo(); stSay(ok ? 'Saved to slot ' + sl.n : 'Save failed'); }
    else if (!H0.load(sl.n)) stSay('Load failed');            // a load closes the menu; the game says "LOADED SLOT n"
  }
  /** What the second tap will do, else what just happened */
  function stLine() {
    var a = stArmed();
    if (a) return a.act === 'save' ? 'Tap again to save over slot ' + a.n + '.' : 'Tap again to load slot ' + a.n + '.' + (info.mode === 'pause' ? ' Play since then is lost.' : '');
    return st.msgT > tick ? st.msg : '';
  }
  /** The d-pad: the nearest button that way */
  function stMove(k) {
    var c = stB[st.sel]; if (!c) return;
    var cx = c.x + c.w / 2, cy = c.y + c.h / 2, best = -1, bs = 1e9;
    stB.forEach(function (b, i) {
      if (i === st.sel || !b) return;
      var dx = b.x + b.w / 2 - cx, dy = b.y + b.h / 2 - cy, hz = k === 'left' || k === 'right';
      var along = k === 'left' ? -dx : k === 'right' ? dx : k === 'up' ? -dy : dy, across = Math.abs(hz ? dy : dx);
      if (along <= 0 || (hz && across > Math.max(b.h, c.h))) return;
      if (along + across * 2 < bs) { bs = along + across * 2; best = i; }
    });
    if (best >= 0) st.sel = best;
  }
  /** Text with its 5-pixel glyphs' top at y */
  function txt(s, x, y, ink) { rowText(s, x, y - 5, ink); }
  function txtC(s, cx, y, ink) { textC(s, cx, y - 5, ink); }
  function txtR(s, rx, y, ink) { textR(s, rx, y - 5, ink); }
  function stPicture(sl, x, y, w, h) {
    ctx.fillStyle = '#000'; ctx.fillRect(x, y, w, h);
    if (!sl.time) { ctx.fillStyle = '#181c30'; ctx.fillRect(x, y, w, h); txtC('Empty', x + w / 2, y + ((h - 5) >> 1), 'gray'); return; }
    var k = sl.n + ':' + sl.time, im = thumbs[k];
    if (im === undefined) {
      thumbs[k] = im = null;
      var url = H0.thumb ? H0.thumb(sl.n) : '';
      if (url) { var img = new Image(); img.onload = function () { thumbs[k] = img; draw(); }; img.onerror = function () { thumbs[k] = false; draw(); }; img.src = url; }
      else thumbs[k] = im = false;
    }
    if (im) {                                                  // whole, in its own shape: a wide one (0.26) between two dark bands
      var ph = Math.min(h, Math.round(w * im.height / im.width)); ctx.drawImage(im, x, y + ((h - ph) >> 1), w, ph); return;
    }
    if (im === null) return;                                  // still loading
    var logo = K.ok && K.pic ? K.pic() : FE.ok && FE.statusArt();   // no picture: the game's title screen, dimmed
    if (logo) { ctx.drawImage(logo, x, y, w, h); ctx.fillStyle = 'rgba(8,8,32,0.6)'; ctx.fillRect(x, y, w, h); }
    else txtC('No picture', x + w / 2, y + ((h - 5) >> 1), 'gray');
  }
  function stButton(i, b) {
    stB[i] = b;
    var on = st.sel === i, dim = stDim(i), lab = stLabel(i), hot = lab === 'Sure?', C = pal();
    ctx.fillStyle = on ? C.cyan : hot ? C.pink : dim ? C.blue3 : C.cyan4; ctx.fillRect(b.x, b.y, b.w, b.h);
    ctx.fillStyle = hot ? C.plum : C.navy; ctx.fillRect(b.x + 1, b.y + 1, b.w - 2, b.h - 2);
    txtC(lab, b.x + b.w / 2, b.y + ((b.h - 5) >> 1), on ? 'gold' : dim ? 'gray' : 'white');
    hit.push({ x: b.x, y: b.y, w: b.w, h: b.h, fn: function () { st.sel = i; stPress(i); } });
  }
  function statesPage() {
    // 2 x 2; one row on a pane over 3:1; one column on a narrow portrait one. A card puts its words and buttons beside the picture or under it, whichever
    // leaves the bigger picture.
    var r = W / H, cols = r > 3 ? 4 : r < 0.65 ? 1 : 2, nr = 4 / cols, m = 4, gap = 3, top = 11, lh = 8, bh = 11, colW = Math.max(44, FE.width('Yesterday') + 2);
    var backW = 40, lineW = W - 2 * m - backW - 6;
    var foot = Math.max(18, wrapText('Tap again to load slot 4. Play since then is lost.', lineW).length * 7 + 4);   // room for the longest line under the cards
    var cw = Math.floor((W - 2 * m - gap * (cols - 1)) / cols), ch = Math.floor((H - top - foot - 2 - gap * (nr - 1)) / nr);
    var cap2 = FE.width('Slot 4 Yesterday 23:59') + 6 > cw - 6;      // under the picture: SLOT n and the date on one line, or two
    var under = Math.min(ch - 4 - (cap2 ? 2 : 1) * lh - bh - 3, Math.floor((cw - 4) * 2 / 3)), beside = Math.min(ch - 4, Math.floor((cw - colW - 6) * 2 / 3));
    var side = stSide = beside > under && ch - 4 >= 3 * lh + 2 * bh + 2;
    var ph = Math.max(8, side ? beside : under), pw = Math.round(ph * 3 / 2), C = pal();
    txtC('Save states', W / 2, 3, 'gold');
    stB = [];
    var x0 = (W - cols * cw - (cols - 1) * gap) >> 1;
    for (var i = 0; i < 4; i++) {
      var sl = slotOf(i), x = x0 + (i % cols) * (cw + gap), y = top + Math.floor(i / cols) * (ch + gap), when = sl.time ? slotWhen(sl.time) : null;
      ctx.fillStyle = st.sel >> 1 === i && st.sel < 8 ? C.cyan : C.cyan4; ctx.fillRect(x, y, cw, ch);
      ctx.fillStyle = C.navy; ctx.fillRect(x + 1, y + 1, cw - 2, ch - 2);
      if (side) {
        var px = x + 2, tx = px + pw + 4, tw = x + cw - 2 - tx;
        stPicture(sl, px, y + 2, pw, ph);
        txt('Slot ' + sl.n, tx, y + 3, 'white');
        if (when) { txt(FE.fit(when[0], tw), tx, y + 3 + lh, 'blue'); txt(when[1], tx, y + 3 + 2 * lh, 'blue'); } else txt('Empty', tx, y + 3 + lh, 'gray');
        var by = y + ch - 2 - 2 * bh - 2;
        stButton(2 * i, { x: tx, y: by, w: tw, h: bh }); stButton(2 * i + 1, { x: tx, y: by + bh + 2, w: tw, h: bh });
      } else {
        stPicture(sl, x + ((cw - pw) >> 1), y + 2, pw, ph);
        var ly = y + 2 + ph + 2, nm = 'Slot ' + sl.n;
        txt(nm, x + 3, ly, 'white');
        if (cap2) {                                          // SLOT n and the time, then the day
          if (when) txtR(when[1], x + cw - 3, ly, 'blue');
          txt(FE.fit(when ? when[0] : 'Empty', cw - 6), x + 3, ly + lh, when ? 'blue' : 'gray');
        } else txtR(when ? FE.fit(when[0] + ' ' + when[1], cw - 10 - FE.width(nm)) : 'Empty', x + cw - 3, ly, when ? 'blue' : 'gray');
        var bw = (cw - 6) >> 1, by2 = y + ch - 2 - bh;
        stButton(2 * i, { x: x + 2, y: by2, w: bw, h: bh }); stButton(2 * i + 1, { x: x + cw - 2 - bw, y: by2, w: bw, h: bh });
      }
    }
    // under the cards: what the second tap will do, or what just happened; BACK at the bottom right
    var ink = stArmed() || /failed/.test(st.msg) ? 'red' : 'green';
    wrapText(stLine(), lineW).forEach(function (l, j) { if (l) txt(l, m + 2, H - foot + 4 + j * 7, ink); });
    stButton(8, { x: W - m - backW, y: H - foot + 3, w: backW, h: 13 });
  }
  /** Words on as many lines of width w as they need */
  function wrapText(s, w) {
    var lines = [''];
    String(s).split(' ').forEach(function (wd) { var t = lines[lines.length - 1]; if (t && FE.width(t + ' ' + wd) > w) lines.push(wd); else lines[lines.length - 1] = t ? t + ' ' + wd : wd; });
    return lines;
  }

  // ------------------------------------------------------------------ the last run's crash (0.12, Crash.java)
  // On the launcher, once: what the app was doing and where it stopped; any button or tap puts it away.
  var crashShown = true;
  function crashLines() { return crashShown && info.crash && info.crash.length && info.mode === 'launcher' ? info.crash : null; }
  function crashDismiss() { crashShown = false; if (H0.crashSeen) H0.crashSeen(); draw(); }
  function drawCrash(lines) {
    hit.push({ x: 0, y: 0, w: W, h: H, fn: function () {} });
    var n = Math.min(lines.length - 1, Math.floor((H - 46) / 8)), w = W - 16, h = 34 + n * 8 + (info.crashFile ? 8 : 0), x = 8, y = (H - h) >> 1;
    if (FE.ok) FE.panel(ctx, x, y, w, h); else { ctx.fillStyle = '#202048'; ctx.fillRect(x, y, w, h); }
    textC(lines[0], W / 2, y + 4, 'red');
    for (var i = 0; i < n; i++) rowText(FE.fit(lines[i + 1], w - 12), x + 6, y + 15 + i * 8, 'white');
    if (info.crashFile) textC('All of it: last-crash.txt', W / 2, y + 15 + n * 8, 'blue');
    textC('Press any button', W / 2, y + h - 12, 'gray');
  }

  refreshInfo(); build(); resize(); music();
  // 20 ticks a second; drawn at 10 (the scene's pace, 0.12; 5 before), not at all while asleep
  setInterval(function () { if (appAsleep || docAsleep) return; tick++; if (tick % 2 === 0 || toastT >= tick) draw(); }, 50);
})();
