/* Cube's mini games on the website: click a game picture to play it. No libraries, nothing is sent anywhere. */
(function () {
  'use strict';
  var AR = '٠١٢٣٤٥٦٧٨٩';
  function ar(n) { return String(n).replace(/\d/g, function (d) { return AR[d]; }); }
  function rnd(n) { return Math.floor(Math.random() * n); }
  function shuffle(a) { for (var i = a.length - 1; i > 0; i--) { var j = rnd(i + 1), t = a[i]; a[i] = a[j]; a[j] = t; } return a; }
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  var faces = {};
  ['hero', 'joy', 'oh', 'angry', 'sleepy', 'think'].forEach(function (n) { var i = new Image(); i.src = 'img/face-' + n + '.webp'; faces[n] = i; });

  var css = '.g[role=button]{cursor:pointer;position:relative}.g[role=button]::after{content:"▶ جرّبها";position:absolute;top:18px;inset-inline-start:18px;background:#ffc933;color:#3a2800;font-weight:800;font-size:14px;padding:3px 12px;border-radius:99px}' +
    '#play{width:min(460px,96vw);max-height:96vh;padding:0;border:1px solid var(--line);border-radius:22px;background:#121c3a;color:var(--text);margin:auto}#play::backdrop{background:rgba(4,8,20,.78)}' +
    '#play header{display:flex;align-items:center;gap:10px;padding:12px 16px}#play h3{font-size:24px;margin-inline-end:auto}' +
    '.pbtn{font:inherit;font-weight:800;font-size:15px;cursor:pointer;border:1px solid var(--line);background:#1a2750;color:var(--text);border-radius:12px;padding:6px 14px}.pbtn:hover{border-color:var(--cyan)}.pbtn.sun{background:#ffc933;color:#3a2800;border:0}' +
    '#play .body{padding:0 16px 16px;text-align:center}#play .status{min-height:2em;font-weight:700;color:var(--sun)}#play canvas{width:100%;max-width:360px;margin:0 auto;display:block;border-radius:16px;background:#0b1226;touch-action:none}' +
    '.mem{display:grid;grid-template-columns:repeat(4,1fr);gap:8px}.mem button{aspect-ratio:1;font-size:34px;border:0;border-radius:14px;background:linear-gradient(135deg,#19c3d8,#4b8bff);cursor:pointer;color:#fff}.mem button.up{background:#fff}.mem button.won{background:#4fd67f}' +
    '.xo{display:grid;grid-template-columns:repeat(3,96px);gap:8px;justify-content:center;direction:ltr}.xo button{height:96px;font-size:52px;font-weight:800;border:0;border-radius:16px;background:#1a2750;color:#4fe3f5;cursor:pointer}.xo button.o{color:#ff7aa0}' +
    '.row{display:flex;gap:10px;justify-content:center;flex-wrap:wrap;margin-top:12px}.rps button{font-size:44px;width:96px;height:96px;border-radius:20px}.big{font-size:64px;line-height:1.3}' +
    '.chain{direction:ltr;display:flex;flex-wrap:wrap;gap:3px;justify-content:center;align-content:center;min-height:130px;background:#0f5c45;border-radius:16px;padding:10px}' +
    '.tile{direction:ltr;display:inline-flex;gap:2px;background:#fffaf0;border:1px solid #8d94a8;border-radius:7px;padding:3px;color:#1d2a44}.tile i{display:grid;grid-template:repeat(3,7px)/repeat(3,7px);width:21px}.tile i+i{border-inline-start:1px solid #b9c0d0;padding-inline-start:2px;width:24px}.tile b{width:5px;height:5px;margin:1px;border-radius:50%;background:#1d2a44}' +
    'button.tile{flex-direction:column;cursor:pointer;padding:5px}button.tile i+i{border-inline-start:0;border-top:1px solid #b9c0d0;padding:2px 0 0;width:21px}button.tile:disabled{opacity:.4;cursor:default}button.tile.pick{outline:3px solid #ffc933}';
  document.head.appendChild(el('style', '', css));

  var dlg = el('dialog'); dlg.id = 'play'; dlg.setAttribute('aria-labelledby', 'play-title');
  var head = el('header'), title = el('h3'), again = el('button', 'pbtn sun', 'من الأول'), close = el('button', 'pbtn', '✕');
  title.id = 'play-title'; close.setAttribute('aria-label', 'اقفل اللعبة'); again.type = close.type = 'button';
  head.append(title, again, close);
  var body = el('div', 'body'); dlg.append(head, body); document.body.appendChild(dlg);

  /* everything a running game starts is stopped when the window closes or it restarts */
  var life = null;
  function newLife() {
    endLife();
    var timers = [], stop = new AbortController(), dead = false;
    life = {
      later: function (f, ms) { timers.push(setTimeout(function () { if (!dead) f(); }, ms)); },
      every: function (f, ms) { timers.push(setInterval(function () { if (!dead) f(); }, ms)); },
      frames: function (f) { var last = performance.now(); (function step(now) { if (dead) return; var dt = Math.min((now - last) / 1000, .05); last = now; if (f(Math.max(dt, 0)) !== false) requestAnimationFrame(step); })(last); },
      on: function (target, type, f) { target.addEventListener(type, f, { signal: stop.signal, passive: false }); },
      end: function () { dead = true; timers.forEach(clearTimeout); stop.abort(); }
    };
    return life;
  }
  function endLife() { if (life) { life.end(); life = null; } }
  function say(text) { var s = body.querySelector('.status'); if (s) s.textContent = text; }
  function status(text) { var s = el('p', 'status', text); s.setAttribute('aria-live', 'polite'); body.appendChild(s); }
  function canvas() { var c = el('canvas'); c.width = 360; c.height = 440; body.appendChild(c); return c.getContext('2d'); }
  function face(g, name, x, y, s) { var i = faces[name]; if (i.complete && i.naturalWidth) g.drawImage(i, x - s / 2, y - s / 2, s, s * i.naturalHeight / i.naturalWidth); }
  function box(g, x, y, w, h, color) { g.fillStyle = color; g.beginPath(); if (g.roundRect) g.roundRect(x, y, w, h, 7); else g.rect(x, y, w, h); g.fill(); }
  function write(g, text, x, y, size, color) { g.fillStyle = color || '#fff'; g.font = '800 ' + (size || 18) + 'px Tajawal,sans-serif'; g.textAlign = 'center'; g.fillText(text, x, y); }
  /* arrows and swipes give a direction; used by the snake and the car */
  function steer(L, target, turn) {
    var keys = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }, from = null;
    L.on(dlg, 'keydown', function (e) { if (keys[e.key]) { e.preventDefault(); turn(keys[e.key][0], keys[e.key][1]); } });
    L.on(target, 'pointerdown', function (e) { from = [e.clientX, e.clientY]; });
    L.on(target, 'pointerup', function (e) {
      if (!from) return; var dx = e.clientX - from[0], dy = e.clientY - from[1]; from = null;
      if (Math.abs(dx) < 12 && Math.abs(dy) < 12) { var r = target.getBoundingClientRect(); turn(e.clientX < r.left + r.width / 2 ? -1 : 1, 0, true); return; }
      if (Math.abs(dx) > Math.abs(dy)) turn(Math.sign(dx), 0); else turn(0, Math.sign(dy));
    });
  }

  var games = {};

  games.memory = function (L) {
    var cards = shuffle('☕🍕🎮📎💧🌙🐫⚽'.match(/./gu).flatMap(function (c) { return [c, c]; }));
    var grid = el('div', 'mem'), seen = {}, open = [], mine = 0, his = 0, turn = 'me', left = 8;
    body.appendChild(grid); status('دورك.. اقلب كارتين.');
    var btns = cards.map(function (c, i) { var b = el('button'); b.type = 'button'; b.setAttribute('aria-label', 'كارت ' + ar(i + 1)); b.onclick = function () { if (turn === 'me') flip(i); }; grid.appendChild(b); return b; });
    function show(i, up) { btns[i].textContent = up ? cards[i] : ''; btns[i].classList.toggle('up', up); }
    function flip(i) {
      if (open.length > 1 || open.indexOf(i) > -1 || btns[i].classList.contains('won')) return;
      open.push(i); show(i, true); if (Math.random() < .62) seen[i] = cards[i];
      if (open.length < 2) return;
      var a = open[0], b = open[1];
      L.later(function () {
        open = [];
        if (cards[a] === cards[b]) { btns[a].classList.add('won'); btns[b].classList.add('won'); delete seen[a]; delete seen[b]; left--; if (turn === 'me') mine++; else his++; }
        else { show(a, false); show(b, false); turn = turn === 'me' ? 'cube' : 'me'; }
        if (!left) { turn = ''; say((mine > his ? 'كسبتني! ' : mine < his ? 'كسبتك! ' : 'تعادل! ') + ar(mine) + ' ليك و' + ar(his) + ' ليا'); return; }
        say((turn === 'me' ? 'دورك' : 'دوري..') + '  (إنت ' + ar(mine) + ' · كيوب ' + ar(his) + ')');
        if (turn === 'cube') cube();
      }, 800);
    }
    function cube() {
      var hidden = cards.map(function (_, i) { return i; }).filter(function (i) { return !btns[i].classList.contains('won'); });
      function mate(i) { return hidden.filter(function (j) { return j !== i && seen[j] === cards[i]; })[0]; }
      var known = hidden.filter(function (i) { return seen[i] && mate(i) !== undefined; })[0];
      var first = known !== undefined ? known : shuffle(hidden.slice())[0];
      L.later(function () {
        flip(first);
        L.later(function () {
          var second = mate(first);
          if (second === undefined) second = shuffle(hidden.filter(function (j) { return j !== first; }))[0];
          flip(second);
        }, 600);
      }, 500);
    }
  };

  games.xo = function (L) {
    var b = Array(9).fill(''), over = false, busy = false, grid = el('div', 'xo'); body.appendChild(grid); status('إنت X.. ابدأ.');
    var cells = b.map(function (_, i) { var c = el('button'); c.type = 'button'; c.setAttribute('aria-label', 'خانة ' + ar(i + 1)); c.onclick = function () { if (over || busy || b[i]) return; put(i, 'X'); if (!over) { busy = true; L.later(cube, 450); } }; grid.appendChild(c); return c; });
    var lines = [[0, 1, 2], [3, 4, 5], [6, 7, 8], [0, 3, 6], [1, 4, 7], [2, 5, 8], [0, 4, 8], [2, 4, 6]];
    function won(p) { return lines.some(function (l) { return l.every(function (i) { return b[i] === p; }); }); }
    function put(i, p) {
      b[i] = p; cells[i].textContent = p; cells[i].classList.toggle('o', p === 'O');
      if (won(p)) { over = true; say(p === 'X' ? 'كسبتني! هو أنا كنت سرحان؟' : 'أنا كسبت! تعيش وتاخد غيرها.'); }
      else if (b.every(Boolean)) { over = true; say('تعادل.. محدش أحسن من حد.'); }
    }
    function cube() {
      var free = b.map(function (v, i) { return v ? -1 : i; }).filter(function (i) { return i >= 0; });
      function finds(p) { return free.filter(function (i) { b[i] = p; var w = won(p); b[i] = ''; return w; })[0]; }
      var i = finds('O'); if (i === undefined) i = finds('X');
      if (i === undefined || Math.random() < .2) i = !b[4] && Math.random() < .6 ? 4 : free[rnd(free.length)];
      busy = false; put(i, 'O');
    }
  };

  games.rps = function () {
    var kinds = ['✊', '✋', '✌️'], names = ['حجر', 'ورقة', 'مقص'], mine = 0, his = 0;
    var vs = el('div', 'big', '🤜 🤛'), row = el('div', 'row rps'); body.append(vs, row); status('اختار.. أول واحد يوصل ٥ يكسب.');
    kinds.forEach(function (k, i) {
      var b = el('button', 'pbtn', k); b.type = 'button'; b.setAttribute('aria-label', names[i]);
      b.onclick = function () {
        if (mine >= 5 || his >= 5) return;
        var c = rnd(3), r = (i - c + 3) % 3; if (r === 1) mine++; if (r === 2) his++;
        vs.textContent = k + '  ×  ' + kinds[c];
        say((mine >= 5 ? 'كسبت الماتش!' : his >= 5 ? 'الماتش بتاعي!' : r === 1 ? 'ليك دي.' : r === 2 ? 'ليا دي.' : 'زي بعض.') + '  إنت ' + ar(mine) + ' · كيوب ' + ar(his));
      };
      row.appendChild(b);
    });
  };

  games.snake = function (L) {
    var g = canvas(), S = 20, W = 18, H = 22, snake = [[9, 11], [9, 12], [9, 13]], dir = [0, -1], next = dir, food, score = 0, over = false;
    status('الأسهم أو اسحب بصباعك.');
    function place() { do food = [rnd(W), rnd(H)]; while (snake.some(function (p) { return p[0] === food[0] && p[1] === food[1]; })); }
    function turn(x, y, tap) { if (tap) { var t = x < 0 ? [dir[1], -dir[0]] : [-dir[1], dir[0]]; x = t[0]; y = t[1]; } if (x !== -dir[0] || y !== -dir[1]) next = [x, y]; }
    function draw() {
      g.clearRect(0, 0, 360, 440); box(g, food[0] * S + 3, food[1] * S + 3, 14, 14, '#ffc933');
      snake.forEach(function (p, i) { box(g, p[0] * S + 1, p[1] * S + 1, 18, 18, i ? '#4fd67f' : '#4fe3f5'); });
      write(g, ar(score), 30, 26, 22);
      if (over) write(g, 'خبطت! ' + ar(score), 180, 220, 34, '#ff7aa0');
    }
    place(); steer(L, g.canvas, turn);
    var wait = 0;
    L.frames(function (dt) {
      wait += dt; if (wait < Math.max(.07, .16 - score * .004)) return; wait = 0; dir = next;
      var h = [snake[0][0] + dir[0], snake[0][1] + dir[1]];
      if (h[0] < 0 || h[1] < 0 || h[0] >= W || h[1] >= H || snake.slice(0, -1).some(function (p) { return p[0] === h[0] && p[1] === h[1]; })) { over = true; draw(); say('دوس «من الأول» وجرّب تاني.'); return false; }
      snake.unshift(h); if (h[0] === food[0] && h[1] === food[1]) { score++; place(); } else snake.pop();
      draw();
    });
    draw();
  };

  games.whack = function (L) {
    var g = canvas(), spot = 4, hit = 0, score = 0, time = 30, next = 0;
    status('دوس على كيوب قبل ما يهرب!');
    function xy(i) { return [70 + (i % 3) * 110, 110 + Math.floor(i / 3) * 120]; }
    L.on(g.canvas, 'pointerdown', function (e) {
      var r = g.canvas.getBoundingClientRect(), x = (e.clientX - r.left) * 360 / r.width, y = (e.clientY - r.top) * 440 / r.height, p = xy(spot);
      if (time > 0 && !hit && Math.abs(x - p[0]) < 48 && Math.abs(y - p[1]) < 52) { score++; hit = .25; }
    });
    L.frames(function (dt) {
      time -= dt; next -= dt;
      if (hit) { hit -= dt; if (hit <= 0) { hit = 0; next = 0; } }
      if (next <= 0 && !hit) { spot = (spot + 1 + rnd(8)) % 9; next = Math.max(.55, 1.2 - score * .025); }
      g.clearRect(0, 0, 360, 440);
      for (var i = 0; i < 9; i++) { var p = xy(i); g.fillStyle = '#1a2750'; g.beginPath(); g.ellipse(p[0], p[1] + 36, 44, 16, 0, 0, 7); g.fill(); }
      var q = xy(spot); face(g, hit ? 'oh' : 'hero', q[0], q[1], 84);
      write(g, 'ضربات: ' + ar(score), 90, 34); write(g, 'وقت: ' + ar(Math.max(0, Math.ceil(time))), 280, 34);
      if (time <= 0) { write(g, 'خلص الوقت! ' + ar(score), 180, 230, 30, '#ffc933'); say(score > 20 ? 'إنت صاحي أوي!' : 'المرة الجاية هتمسكني أكتر.'); return false; }
    });
  };

  games.rocks = function (L) {
    var g = canvas(), pad = 180, ball, rocks = [], score = 0, lives = 3, held = true, colors = ['#ff7aa0', '#ffc933', '#4fd67f', '#4fe3f5', '#7a5cff'];
    status('حرّك الماوس أو صباعك، ودوس علشان تبدأ.');
    for (var r = 0; r < 5; r++) for (var c = 0; c < 7; c++) rocks.push({ x: 10 + c * 49, y: 50 + r * 24, c: colors[r] });
    function reset() { held = true; ball = { x: pad, y: 392, vx: 150 * (Math.random() < .5 ? -1 : 1), vy: -240 }; }
    function move(e) { var rc = g.canvas.getBoundingClientRect(); pad = Math.max(40, Math.min(320, (e.clientX - rc.left) * 360 / rc.width)); }
    L.on(g.canvas, 'pointermove', move);
    L.on(g.canvas, 'pointerdown', function (e) { move(e); held = false; });
    L.on(dlg, 'keydown', function (e) { if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') { e.preventDefault(); pad = Math.max(40, Math.min(320, pad + (e.key === 'ArrowLeft' ? -30 : 30))); } if (e.key === 'ArrowUp') { e.preventDefault(); held = false; } });
    reset();
    L.frames(function (dt) {
      if (held) ball.x = pad;
      else {
        ball.x += ball.vx * dt; ball.y += ball.vy * dt;
        if (ball.x < 8 || ball.x > 352) { ball.vx *= -1; ball.x = Math.max(8, Math.min(352, ball.x)); }
        if (ball.y < 8) { ball.vy *= -1; ball.y = 8; }
        if (ball.vy > 0 && ball.y > 396 && ball.y < 412 && Math.abs(ball.x - pad) < 46) { ball.vy = -Math.abs(ball.vy) * 1.02; ball.vx = (ball.x - pad) * 6; }
        for (var i = 0; i < rocks.length; i++) { var k = rocks[i]; if (ball.x > k.x - 7 && ball.x < k.x + 52 && ball.y > k.y - 7 && ball.y < k.y + 25) { rocks.splice(i, 1); score++; ball.vy *= -1; break; } }
        if (ball.y > 450) { lives--; reset(); }
      }
      g.clearRect(0, 0, 360, 440);
      rocks.forEach(function (k) { box(g, k.x, k.y, 45, 18, k.c); });
      box(g, pad - 40, 404, 80, 12, '#4fe3f5'); face(g, 'joy', pad, 428, 30);
      g.fillStyle = '#fff'; g.beginPath(); g.arc(ball.x, ball.y, 7, 0, 7); g.fill();
      write(g, ar(score), 30, 30); write(g, '♥'.repeat(Math.max(0, lives)), 320, 30, 20, '#ff7aa0');
      if (!lives || !rocks.length) { write(g, rocks.length ? 'خلصت المحاولات' : 'كسّرتهم كلهم!', 180, 250, 30, '#ffc933'); return false; }
    });
  };

  games.race = function (L) {
    var g = canvas(), lane = 1, x = 180, cars = [], t = 0, spawn = 0, speed = 170, lines = 0;
    status('الأسهم أو دوس يمين وشمال.');
    function lx(i) { return 80 + i * 100; }
    steer(L, g.canvas, function (dx) { if (dx) lane = Math.max(0, Math.min(2, lane + dx)); });
    function car(cx, cy, color) { box(g, cx - 26, cy - 40, 52, 80, color); box(g, cx - 18, cy - 20, 36, 22, '#0b1226'); [-30, 22].forEach(function (w) { box(g, cx + w, cy - 32, 8, 20, '#000'); box(g, cx + w, cy + 14, 8, 20, '#000'); }); }
    L.frames(function (dt) {
      t += dt; speed = 170 + t * 6; spawn -= dt; lines = (lines + speed * dt) % 60; x += (lx(lane) - x) * Math.min(1, dt * 14);
      if (spawn <= 0) { cars.push({ l: rnd(3), y: -60 }); spawn = Math.max(.55, 190 / speed); }
      cars.forEach(function (c) { c.y += speed * dt; }); cars = cars.filter(function (c) { return c.y < 500; });
      var crash = cars.some(function (c) { return Math.abs(c.y - 370) < 72 && Math.abs(lx(c.l) - x) < 50; });
      g.clearRect(0, 0, 360, 440); box(g, 25, 0, 310, 440, '#26335c');
      g.fillStyle = '#8fa3d0'; [130, 230].forEach(function (lnx) { for (var y = -60 + lines; y < 440; y += 60) g.fillRect(lnx - 3, y, 6, 30); });
      cars.forEach(function (c) { car(lx(c.l), c.y, '#ff6b6b'); }); car(x, 370, '#4fe3f5'); face(g, crash ? 'angry' : 'hero', x, 374, 34);
      write(g, ar(Math.floor(t * 10)) + ' متر', 180, 30);
      if (crash) { write(g, 'خبطة!', 180, 210, 40, '#ffc933'); say('مشيت ' + ar(Math.floor(t * 10)) + ' متر. دوس «من الأول».'); return false; }
    });
  };

  games.domino = function (L) {
    var PIPS = [[], [4], [0, 8], [0, 4, 8], [0, 2, 6, 8], [0, 2, 4, 6, 8], [0, 2, 3, 5, 6, 8]];
    function half(n) { var i = el('i'); for (var k = 0; k < 9; k++) { var s = el('span'); if (PIPS[n].indexOf(k) > -1) s = el('b'); i.appendChild(s); } return i; }
    function tile(t, tag) { var d = el(tag || 'span', 'tile'); d.append(half(t[0]), half(t[1])); return d; }
    var pick = el('div', 'row'); body.appendChild(pick); status('هتلعب ضد مين؟');
    [['كيوب لوحده', 1], ['كيوب وإخواته', 3]].forEach(function (o) { var b = el('button', 'pbtn sun', o[0]); b.type = 'button'; b.onclick = function () { start(o[1]); }; pick.appendChild(b); });
    function start(n) {
      body.textContent = '';
      var deck = []; for (var a = 0; a < 7; a++) for (var b = a; b < 7; b++) deck.push([a, b]); shuffle(deck);
      var names = ['إنت', 'كيوب', 'Cube-1', 'Cube-2'].slice(0, n + 1), hands = names.map(function () { return deck.splice(0, 7); });
      var chain = [], who = 0, passes = 0, over = false, choose = null;
      var others = el('p'), table = el('div', 'chain'), hand = el('div', 'row'), ends = el('div', 'row'); body.append(others, table); status(''); body.append(hand, ends);
      function fits(t) { if (!chain.length) return ['r']; var l = chain[0][0], r = chain[chain.length - 1][1], s = []; if (t[0] === r || t[1] === r) s.push('r'); if ((t[0] === l || t[1] === l) && l !== r) s.push('l'); return s; }
      function play(p, t, side) {
        hands[p].splice(hands[p].indexOf(t), 1);
        if (!chain.length) chain.push(t.slice());
        else if (side === 'r') { var r = chain[chain.length - 1][1]; chain.push(t[0] === r ? [t[0], t[1]] : [t[1], t[0]]); }
        else { var l = chain[0][0]; chain.unshift(t[1] === l ? [t[0], t[1]] : [t[1], t[0]]); }
        passes = 0; choose = null;
        if (!hands[p].length) { over = true; draw(); say(p ? names[p] + ' خلّص ورقه وكسب!' : 'دومينو! إنت كسبت!'); return; }
        turnOver();
      }
      function turnOver() { who = (who + 1) % hands.length; draw(); if (who) L.later(cube, 800); }
      function pass() {
        if (deck.length) { hands[who].push(deck.pop()); draw(); if (who) L.later(cube, 600); return; }
        if (++passes >= hands.length) {
          over = true; draw();
          var sums = hands.map(function (h) { return h.reduce(function (s, t) { return s + t[0] + t[1]; }, 0); }), best = sums.indexOf(Math.min.apply(null, sums));
          say('قفلت! ' + (best ? names[best] + ' كسب' : 'إنت كسبت') + ' بأقل نقط (' + ar(sums[best]) + ').'); return;
        }
        turnOver();
      }
      function cube() {
        var can = hands[who].filter(function (t) { return fits(t).length; }).sort(function (x, y) { return y[0] + y[1] - x[0] - x[1]; });
        if (can.length) play(who, can[0], fits(can[0])[0]); else pass();
      }
      function draw() {
        others.textContent = names.slice(1).map(function (nm, i) { return nm + ': ' + ar(hands[i + 1].length); }).join('  ·  ') + (deck.length ? '  ·  السحب: ' + ar(deck.length) : '');
        table.textContent = ''; chain.forEach(function (t) { table.appendChild(tile(t)); });
        hand.textContent = ''; ends.textContent = '';
        var stuck = true;
        hands[0].forEach(function (t) {
          var b = tile(t, 'button'), s = fits(t); b.type = 'button'; b.setAttribute('aria-label', ar(t[0]) + ' و' + ar(t[1])); b.disabled = over || who !== 0 || !s.length; if (s.length) stuck = false;
          if (choose === t) b.classList.add('pick');
          b.onclick = function () { if (s.length > 1) { choose = t; draw(); } else play(0, t, s[0]); };
          hand.appendChild(b);
        });
        if (over) return;
        if (choose) [['l', 'حطّها شمال'], ['r', 'حطّها يمين']].forEach(function (o) { var b = el('button', 'pbtn sun', o[1]); b.type = 'button'; b.onclick = function () { play(0, choose, o[0]); }; ends.appendChild(b); });
        if (who === 0 && stuck) { var p = el('button', 'pbtn', deck.length ? 'اسحب' : 'عدّي'); p.type = 'button'; p.onclick = pass; ends.appendChild(p); }
        say(who ? 'دور ' + names[who] + '..' : 'دورك.');
      }
      var top = null; hands.forEach(function (h, p) { h.forEach(function (t) { if (t[0] === t[1] && (!top || t[0] > top.t[0])) top = { p: p, t: t }; }); });
      if (top) { who = top.p; play(top.p, top.t, 'r'); } else draw();
    }
  };

  var current = null;
  function run() { body.textContent = ''; games[current](newLife()); }
  again.onclick = run;
  close.onclick = function () { dlg.close(); };
  dlg.addEventListener('close', function () { endLife(); body.textContent = ''; });
  dlg.addEventListener('click', function (e) { if (e.target === dlg) dlg.close(); });
  document.querySelectorAll('.g img[src*="img/game-"]').forEach(function (img) {
    var card = img.parentNode, name = (img.getAttribute('src').match(/game-(\w+)\./) || [])[1];
    if (!games[name] || !dlg.showModal) return;
    function open() { current = name; title.textContent = card.querySelector('b').textContent; dlg.showModal(); run(); }
    card.setAttribute('role', 'button'); card.tabIndex = 0; card.setAttribute('aria-label', 'العب ' + card.querySelector('b').textContent);
    card.addEventListener('click', open);
    card.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); open(); } });
  });
})();

/* The brothers' games: hover (or focus, or tap) a picture to watch a short sample of the real game. */
(function () {
  'use strict';
  var css = document.createElement('style');
  css.textContent = '.g.peek{position:relative;cursor:pointer}.g.peek::after{content:"▶ شوفهم بيلعبوا";position:absolute;top:26%;inset-inline-start:18px;background:rgba(11,18,38,.85);color:#fff;font-weight:700;font-size:13px;padding:2px 12px;border-radius:99px;pointer-events:none}.g.peek.on::after{display:none}';
  document.head.appendChild(css);
  document.querySelectorAll('.g img[src*="img/family-"]').forEach(function (img) {
    var name = (img.getAttribute('src').match(/family-(\w+)\./) || [])[1];
    if (['pingpong', 'rope', 'tug', 'pillow', 'chairs'].indexOf(name) < 0) return;
    var card = img.parentNode, still = img.getAttribute('src'), moving = 'img/play-' + name + '.webp';
    function play(on) { if (card.classList.contains('on') === on) return; card.classList.toggle('on', on); card.setAttribute('aria-pressed', on); img.src = on ? moving : still; }
    card.classList.add('peek'); card.tabIndex = 0; card.setAttribute('role', 'button'); card.setAttribute('aria-pressed', false);
    card.setAttribute('aria-label', 'شوف عينة من ' + card.querySelector('b').textContent);
    card.addEventListener('pointerenter', function (e) { if (e.pointerType === 'mouse') play(true); });
    card.addEventListener('pointerleave', function (e) { if (e.pointerType === 'mouse') play(false); });
    card.addEventListener('click', function (e) { play(e.pointerType === 'mouse' ? true : !card.classList.contains('on')); });
    card.addEventListener('focus', function () { if (card.matches(':focus-visible')) play(true); });
    card.addEventListener('blur', function () { play(false); });
    card.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); play(!card.classList.contains('on')); } });
  });
})();
