/* hanukkah.js -- Hanukkah, the festival of lights.

   A theme like the others for color (app.css, `data-theme="hanukkah"`),
   plus a layer that only exists while it is on. Asked for on 2026-12-25.

   Always there
     1  the palette: deep blue night, Hanukkah blue, silver and candle gold
     2  blue and silver stars hanging along the top of the window
     3  a menorah in the bottom-right corner. During Hanukkah its candles
        are lit night by night, the shamash first; the rest of the year all
        eight burn, and the count under it says when Hanukkah next begins
     4  a dreidel beside it, and a little pile of gelt
   Easter eggs (5, remembered on this machine)
     5  light a candle with the shamash; spin the dreidel; land on gimel;
        take a coin of gelt; type "latke" anywhere that is not a text box

   The same rules as christmas.js: built when the theme is on and removed
   when it is not, the main window only, nothing presses anything, under
   every toast (60) and dialog (70), still for reduced motion, off under
   Jarvis Light, and a harness frame gets only the still parts. Picked by
   hand; never a seasonal default. */
BARRY.hanukkah = (function () {
  const THEME = 'hanukkah';
  const EGG_KEY = 'barry.hanukkah.eggs';
  const EGGS = {
    candle: 'lit a candle with the shamash',
    dreidel: 'spun the dreidel',
    gimel: 'landed on gimel',
    gelt: 'took a coin of gelt',
    latke: 'typed latke',
  };
  const N_EGGS = Object.keys(EGGS).length;
  const SVGNS = 'http://www.w3.org/2000/svg';
  // The first night: candles are lit on the evening of these dates.
  const FIRST_NIGHT = { 2026: [11, 4], 2027: [11, 24], 2028: [11, 12], 2029: [11, 1],
                        2030: [11, 20], 2031: [11, 9], 2032: [10, 27] };
  const SIDES = [
    { ch: 'נ', name: 'nun', says: 'Nun: nothing happens. Like most Mondays.' },
    { ch: 'ג', name: 'gimel', says: 'Gimel: you take the whole pot!' },
    { ch: 'ה', name: 'hei', says: 'Hei: you take half the pot.' },
    { ch: 'ש', name: 'shin', says: 'Shin: put one in. Better luck next spin.' },
  ];

  let on = false;
  let layer = null;
  let stars = null;
  let table = null;
  let lit = new Set();
  let typed = '';
  const timers = new Set();

  const reduced = () => {
    try { return matchMedia('(prefers-reduced-motion: reduce)').matches; }
    catch (e) { return false; }
  };
  const popout = () => {
    try {
      const q = new URLSearchParams(location.search);
      return q.has('role') || q.has('chrome');
    } catch (e) { return false; }
  };
  const harness = () => typeof HARNESS_FRAME !== 'undefined' && HARNESS_FRAME;
  const moving = () => !reduced() && !harness();
  const W = () => window.innerWidth;
  const rnd = (a, b) => a + Math.random() * (b - a);

  function later(fn, ms) {
    const t = setTimeout(() => { timers.delete(t); if (on) fn(); }, ms);
    timers.add(t);
    return t;
  }
  function svg(tag, attrs, kids) {
    const n = document.createElementNS(SVGNS, tag);
    for (const k in attrs || {}) n.setAttribute(k, attrs[k]);
    // app.css sizes every svg to 100% of its box; these keep their own size.
    if (tag === 'svg' && attrs && attrs.width) {
      n.style.width = attrs.width + 'px';
      n.style.height = attrs.height + 'px';
    }
    for (const c of kids || []) n.appendChild(c);
    return n;
  }
  function div(cls, text) {
    const n = document.createElement('div');
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }

  /* --------------------------------------------------------- the eggs */
  function found() {
    try { return JSON.parse(localStorage.getItem(EGG_KEY) || '{}') || {}; }
    catch (e) { return {}; }
  }
  function say(text, x, y, ms) {
    if (!layer) return;
    const b = div('hn-say', text);
    b.style.left = Math.max(8, Math.min(W() - 280, x - 130)) + 'px';
    b.style.top = Math.max(8, y) + 'px';
    layer.appendChild(b);
    later(() => b.classList.add('going'), ms || 3600);
    later(() => b.remove(), (ms || 3600) + 500);
  }
  function egg(key, x, y) {
    const got = found();
    if (got[key]) return;
    got[key] = Date.now();
    try { localStorage.setItem(EGG_KEY, JSON.stringify(got)); } catch (e) { /* private */ }
    const n = Object.keys(got).filter((k) => EGGS[k]).length;
    say('You ' + EGGS[key] + '  ·  ' + n + ' of ' + N_EGGS, x, y - 34, 3600);
    if (n === N_EGGS && typeof toast === 'function') {
      toast('All ' + N_EGGS + ' found. Chag Hanukkah sameach! 🕎', null, 9000);
    }
    paintCount();
  }

  /* --------------------------------------------- which night it is */
  function firstNight(y) {
    const f = FIRST_NIGHT[y];
    return f ? new Date(y, f[0], f[1]) : null;
  }
  /* 1-8 during Hanukkah (from the evening of the first night), else 0. */
  function night() {
    const now = new Date();
    for (const y of [now.getFullYear(), now.getFullYear() - 1]) {
      const s = firstNight(y);
      if (!s) continue;
      const start = new Date(s.getTime() + 17 * 3600e3);   // candles at dusk
      const n = Math.floor((now - start) / 864e5) + 1;
      if (n >= 1 && n <= 8) return n;
    }
    return 0;
  }
  function countText() {
    const n = night();
    if (n) return 'Hanukkah, night ' + n + ' of 8';
    const now = new Date();
    for (const y of [now.getFullYear(), now.getFullYear() + 1]) {
      const s = firstNight(y);
      if (s && s > now) {
        const days = Math.ceil((s - now) / 864e5);
        return days <= 1 ? 'Hanukkah begins tonight'
          : 'Hanukkah begins ' + s.toLocaleDateString(undefined, { month: 'long', day: 'numeric', year: 'numeric' })
            + ' (' + days + ' days)';
      }
    }
    return 'Happy Hanukkah';
  }
  function paintCount() {
    const n = table && table.querySelector('.hn-count');
    if (!n) return;
    const got = Object.keys(found()).filter((k) => EGGS[k]).length;
    n.textContent = countText() + (got ? '  ·  ' + got + ' of ' + N_EGGS + ' found' : '');
  }

  /* ------------------------------------------------- the hanging stars */
  function buildStars() {
    if (stars) stars.remove();
    const w = W();
    const s = svg('svg', { class: 'hn-stars', width: w, height: 60, viewBox: '0 0 ' + w + ' 60' });
    s.appendChild(svg('path', { d: 'M0,3 L' + w + ',3', class: 'hn-cord' }));
    const step = 74;
    for (let i = 0, x = 30; x < w; i++, x += step) {
      const len = 14 + (i % 3) * 9;
      const r = 7 + (i % 2) * 2;
      const c = i % 2 ? 'var(--hn-silver)' : 'var(--accent)';
      const tri = (rot) => {
        const pts = [0, 1, 2].map((k) => {
          const a = (rot + k * 120 - 90) * Math.PI / 180;
          return (r * Math.cos(a)).toFixed(2) + ',' + (r * Math.sin(a)).toFixed(2);
        }).join(' ');
        return svg('polygon', { points: pts, fill: 'none', stroke: c, 'stroke-width': 1.8,
                                'stroke-linejoin': 'round' });
      };
      const g = svg('g', { class: 'hn-hang', style: '--d:' + ((i * 0.6) % 4).toFixed(1) + 's;'
                                              + 'transform-origin:' + x + 'px 3px' }, [
        svg('path', { d: 'M' + x + ',3 L' + x + ',' + (3 + len), class: 'hn-thread' }),
        svg('g', { transform: 'translate(' + x + ',' + (3 + len + r) + ')' }, [tri(0), tri(180)]),
      ]);
      s.appendChild(g);
    }
    stars = s;
    layer.appendChild(s);
  }

  /* ------------------------------------- the menorah, dreidel and gelt */
  const CANDLE_X = [10, 22, 34, 46, 70, 82, 94, 106];   // left to right; 58 is the shamash
  function buildTable() {
    table = div('hn-table');
    const m = svg('svg', { class: 'hn-menorah', width: 116, height: 104, viewBox: '0 0 116 104' });
    // The branches and the stand.
    m.appendChild(svg('path', {
      d: 'M58,40 L58,92 M44,100 L72,100 L66,92 L50,92 Z '
         + 'M10,40 Q10,74 58,74 Q106,74 106,40 M22,40 Q22,66 58,66 Q94,66 94,40 '
         + 'M34,40 Q34,58 58,58 Q82,58 82,40 M46,40 Q46,50 58,50 Q70,50 70,40',
      class: 'hn-metal' }));
    const holders = CANDLE_X.concat([58]);
    for (const x of holders) {
      m.appendChild(svg('rect', { x: x - 4, y: 37, width: 8, height: 4, rx: 1, class: 'hn-cup' }));
    }
    const candles = [];
    CANDLE_X.forEach((x, i) => candles.push({ x, i, top: 18 }));
    candles.push({ x: 58, i: 'shamash', top: 8 });
    for (const c of candles) {
      const g = svg('g', { class: 'hn-candle', 'data-i': String(c.i) }, [
        svg('rect', { x: c.x - 2.2, y: c.top, width: 4.4, height: 37 - c.top, rx: 1,
                      fill: c.i === 'shamash' ? '#e8eefc' : '#cfe0ff' }),
        svg('path', { d: 'M' + c.x + ',' + (c.top - 1) + ' l0,-2', stroke: '#333', 'stroke-width': 0.8 }),
        svg('path', { d: 'M' + c.x + ',' + (c.top - 11) + ' C' + (c.x + 4) + ',' + (c.top - 6) + ' '
                        + (c.x + 3) + ',' + (c.top - 2) + ' ' + c.x + ',' + (c.top - 2) + ' C'
                        + (c.x - 3) + ',' + (c.top - 2) + ' ' + (c.x - 4) + ',' + (c.top - 6) + ' '
                        + c.x + ',' + (c.top - 11) + ' Z', class: 'hn-flame' }),
        svg('rect', { x: c.x - 6, y: c.top - 14, width: 12, height: 52 - c.top, fill: 'transparent',
                      class: 'hn-hit' }),
      ]);
      if (c.i !== 'shamash') {
        g.addEventListener('click', (e) => {
          const k = c.i;
          if (lit.has(k)) lit.delete(k); else lit.add(k);
          paintCandles();
          egg('candle', e.clientX, e.clientY);
        });
      }
      m.appendChild(g);
    }

    const dreidel = div('hn-dreidel hn-hit');
    dreidel.title = 'Spin the dreidel';
    const face = div('hn-face', 'נ');
    dreidel.appendChild(div('hn-stem'));
    dreidel.appendChild(face);
    dreidel.addEventListener('click', (e) => {
      if (dreidel.classList.contains('spinning')) return;
      const side = SIDES[Math.floor(Math.random() * SIDES.length)];
      const done = () => {
        dreidel.classList.remove('spinning');
        face.textContent = side.ch;
        const r = dreidel.getBoundingClientRect();
        say(side.says, r.left, r.top - 60, 3600);
        if (side.name === 'gimel') egg('gimel', r.left, r.top - 20);
      };
      egg('dreidel', e.clientX, e.clientY);
      if (moving()) {
        dreidel.classList.add('spinning');
        let k = 0;
        const flip = () => { face.textContent = SIDES[k++ % 4].ch; if (k < 14) later(flip, 90 + k * 12); else done(); };
        flip();
      } else {
        done();
      }
    });

    const gelt = div('hn-gelt');
    for (let i = 0; i < 4; i++) {
      const c = div('hn-coin hn-hit');
      c.title = 'Gelt';
      c.addEventListener('click', (e) => {
        c.classList.add('taken');
        say('Chocolate gelt. Do not eat it over the keyboard.', e.clientX, e.clientY - 60, 3200);
        egg('gelt', e.clientX, e.clientY);
      });
      gelt.appendChild(c);
    }

    const row = div('hn-row');
    row.appendChild(m);
    const side = div('hn-side');
    side.appendChild(dreidel);
    side.appendChild(gelt);
    row.appendChild(side);
    table.appendChild(row);
    table.appendChild(div('hn-count'));
    layer.appendChild(table);

    // Tonight's candles, added right to left and lit left to right; all
    // eight outside the festival.
    const n = night() || 8;
    lit = new Set();
    for (let k = 0; k < n; k++) lit.add(7 - k);
    paintCandles();
    placeTable();
    paintCount();
  }
  function paintCandles() {
    if (!table) return;
    for (const g of table.querySelectorAll('.hn-candle')) {
      const i = g.getAttribute('data-i');
      g.classList.toggle('lit', i === 'shamash' || lit.has(Number(i)));
    }
  }
  function placeTable() {
    if (!table) return;
    const feed = document.querySelector('#feedDock, .feed-dock, #feed');
    const fr = feed ? feed.getBoundingClientRect() : null;
    const lift = fr && fr.height && fr.top > window.innerHeight / 2 ? window.innerHeight - fr.top : 30;
    table.style.bottom = (lift + 6) + 'px';
  }

  /* -------------------------------------------------------- typing */
  function onKey(e) {
    const t = e.target;
    if (t && (t.isContentEditable || /^(input|textarea|select)$/i.test(t.tagName))) return;
    if (!e.key || e.key.length !== 1) return;
    typed = (typed + e.key.toLowerCase()).slice(-8);
    if (typed.endsWith('latke')) {
      typed = '';
      say('Latkes: crispy, golden, fried in oil, which is the whole point.', W() / 2, 90, 4200);
      egg('latke', W() / 2, 140);
    }
  }
  function onResize() {
    if (!on) return;
    buildStars();
    placeTable();
  }

  /* -------------------------------------------------- start and stop */
  function start(byHand) {
    if (on) return;
    on = true;
    document.documentElement.classList.add('hn-on');
    layer = div('');
    layer.id = 'hanukkah';
    document.body.appendChild(layer);
    buildStars();
    buildTable();
    window.addEventListener('resize', onResize);
    document.addEventListener('keydown', onKey, true);
    // Each new night lights one more candle without a reload.
    later(function tick() { paintCount(); const n = night(); if (n && !lit.has(8 - n)) { lit.add(8 - n); paintCandles(); } later(tick, 10 * 60e3); }, 10 * 60e3);
    if (byHand && typeof toast === 'function') {
      later(() => toast('Happy Hanukkah! ' + N_EGGS + ' things to find; start with the shamash.',
                        null, 8000), 600);
    }
  }
  function stop() {
    if (!on) return;
    on = false;
    for (const t of timers) clearTimeout(t);
    timers.clear();
    window.removeEventListener('resize', onResize);
    document.removeEventListener('keydown', onKey, true);
    if (layer) layer.remove();
    layer = stars = table = null;
    document.documentElement.classList.remove('hn-on');
  }
  function sync(theme, chosen) {
    const lite = BARRY.lite && BARRY.lite.on && BARRY.lite.on();
    if (theme === THEME && !popout() && !lite) start(!!chosen);
    else stop();
  }

  return {
    sync,
    state: () => ({ on, night: night(), lit: lit.size, timers: timers.size,
                    found: Object.keys(found()).length, eggs: N_EGGS, count: countText() }),
  };
})();
