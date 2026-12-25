/* christmas.js -- Christmas.

   A theme like the others for color (app.css, `data-theme="christmas"`),
   plus a layer that only exists while it is on. Asked for on 2026-12-25.
   Warmer than Thanksgiving's: nothing here gets in your way.

   Always there
     1  the palette: pine, holly red, gold and snow
     2  a string of lights along the top of the window, blinking
     3  a Santa hat on the Jarvis mark
     4  a tree in the bottom-right corner, with a star,
        ornaments, and presents under it
     5  the days to Christmas (or "Merry Christmas") under the tree
   Coming and going
     6  snow, falling all the time
     7  a snowbank that builds along the bottom of the window
     8  Santa's sleigh across the top now and then
   Easter eggs (8, remembered on this machine)
     9  light the star; ring an ornament; open each of the three presents;
        wave at Santa; catch a snowflake (click the snowbank)
    10  type "snow" anywhere that is not a text box: a flurry
    11  all eight: the tree lights up in every color at once

   The rules thanksgiving.js keeps, kept here:
   - Built when the theme is on, and every node, timer, listener and frame
     removed when it is not. `sync` is called from applyTheme on every
     path, and from Jarvis Light.
   - The main window only. A pop-out gets the palette, not the layer.
   - Nothing presses anything. The layer is pointer-events none; only the
     things you are meant to poke take the pointer.
   - Under every toast (60) and every dialog (70).
   - Nothing moves for prefers-reduced-motion, nothing runs while the window
     is hidden, and Jarvis Light gets none of it.
   - A frame a web/_dev harness drives gets the still parts only: no snow,
     no sleigh (virtual time stalls animations).
   - Not a seasonal default: it arrived on Christmas Day. Pick it by hand. */
BARRY.christmas = (function () {
  const THEME = 'christmas';
  const EGG_KEY = 'barry.xmas.eggs';
  const EGGS = {
    star: 'lit the star',
    bell: 'rang an ornament',
    gift1: 'opened the red present',
    gift2: 'opened the green present',
    gift3: 'opened the gold present',
    santa: 'waved at Santa',
    flake: 'caught a snowflake',
    snow: 'typed snow',
  };
  const N_EGGS = Object.keys(EGGS).length;
  const SVGNS = 'http://www.w3.org/2000/svg';
  const GIFTS = {
    gift1: 'Inside: one perfectly clean recording. No head bumps. No 60 Hz.',
    gift2: 'Inside: a dentate spike, gift-wrapped, sinks in blue.',
    gift3: 'Inside: a note. "Thank you for a year of careful work." -- Jarvis',
  };

  let on = false;
  let layer = null;
  let lights = null;
  let tree = null;
  let bank = null;
  let canvas = null;
  let raf = 0;
  let flakes = [];
  let bankH = 0;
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
  const rnd = (a, b) => a + Math.random() * (b - a);
  const W = () => window.innerWidth;
  const H = () => window.innerHeight;
  const moving = () => !reduced() && !harness();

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
    const b = div('xm-say', text);
    b.style.left = Math.max(8, Math.min(W() - 280, x - 130)) + 'px';
    b.style.top = Math.max(8, y) + 'px';
    layer.appendChild(b);
    later(() => b.classList.add('going'), ms || 3200);
    later(() => b.remove(), (ms || 3200) + 500);
  }
  function egg(key, x, y) {
    const got = found();
    if (got[key]) return;
    got[key] = Date.now();
    try { localStorage.setItem(EGG_KEY, JSON.stringify(got)); } catch (e) { /* private */ }
    const n = Object.keys(got).filter((k) => EGGS[k]).length;
    say('You ' + EGGS[key] + '  ·  ' + n + ' of ' + N_EGGS, x, y - 30, 3600);
    if (n === N_EGGS) finale();
    paintCount();
  }
  function finale() {
    if (tree) tree.classList.add('xm-all');
    if (typeof toast === 'function') {
      toast('You found all ' + N_EGGS + '. Merry Christmas from Jarvis 🎄', null, 9000);
    }
  }

  /* -------------------------------------------------------- the lights */
  const BULBS = ['#ff4d4d', '#ffd23f', '#3ddc84', '#4da3ff', '#ff8adf'];
  function buildLights() {
    if (lights) lights.remove();
    const w = W();
    const step = 34;
    const n = Math.ceil(w / step) + 1;
    const pts = [];
    for (let i = 0; i <= n; i++) pts.push([i * step, 6 + 5 * Math.sin(i * Math.PI / 3) ** 2]);
    let d = 'M0,6';
    for (let i = 1; i < pts.length; i++) {
      const [x0] = pts[i - 1];
      const [x1, y1] = pts[i];
      d += ' Q' + ((x0 + x1) / 2) + ',' + (y1 + 7) + ' ' + x1 + ',' + y1;
    }
    const s = svg('svg', { class: 'xm-lights', width: w, height: 30, viewBox: '0 0 ' + w + ' 30' },
      [svg('path', { d, class: 'xm-wire' })]);
    for (let i = 0; i < n; i++) {
      const x = i * step + step / 2;
      const y = 6 + 5 * Math.sin((i + 0.5) * Math.PI / 3) ** 2 + 6;
      const c = BULBS[i % BULBS.length];
      const g = svg('g', { transform: 'translate(' + x + ',' + y + ')' }, [
        svg('rect', { x: -2.5, y: -3, width: 5, height: 4, rx: 1, class: 'xm-cap' }),
        svg('ellipse', { cx: 0, cy: 5, rx: 3.6, ry: 5.4, fill: c, class: 'xm-bulb',
                         style: '--d:' + ((i * 0.37) % 2.4).toFixed(2) + 's;--c:' + c }),
      ]);
      s.appendChild(g);
    }
    lights = s;
    layer.appendChild(s);
  }

  /* The Santa hat on the mark is CSS (app.css, html.xm-on .brand-mark). */

  /* -------------------------------------------------------- the tree */
  function buildTree() {
    tree = div('xm-tree');
    const s = svg('svg', { width: 96, height: 132, viewBox: '0 0 96 132' }, [
      svg('rect', { x: 42, y: 104, width: 12, height: 14, fill: '#6b4226' }),
      svg('path', { d: 'M48,14 L82,104 L14,104 Z', fill: 'var(--xm-pine)' }),
      svg('path', { d: 'M48,14 L72,70 L24,70 Z', fill: 'var(--xm-pine-2)' }),
      svg('path', { d: 'M48,14 L62,44 L34,44 Z', fill: 'var(--xm-pine)' }),
      svg('path', { d: 'M24,66 Q48,80 72,62 M20,92 Q48,106 78,88', class: 'xm-tinsel' }),
    ]);
    const orn = [[36, 56, '#ff4d4d'], [58, 50, '#ffd23f'], [30, 84, '#4da3ff'],
                 [52, 78, '#ff8adf'], [68, 90, '#3ddc84'], [44, 96, '#ffd23f']];
    orn.forEach(([x, y, c], i) => {
      const o = svg('circle', { cx: x, cy: y, r: 4.2, fill: c, class: 'xm-orn xm-hit',
                                style: '--d:' + (i * 0.5) + 's' });
      o.addEventListener('click', (e) => {
        o.classList.remove('ring'); void o.getBBox(); o.classList.add('ring');
        egg('bell', e.clientX, e.clientY);
      });
      s.appendChild(o);
    });
    const star = svg('path', {
      d: 'M48,2 L51.5,10 L60,10.5 L53.5,16 L55.5,24.5 L48,20 L40.5,24.5 L42.5,16 L36,10.5 L44.5,10 Z',
      class: 'xm-star xm-hit' });
    star.addEventListener('click', (e) => {
      tree.classList.toggle('xm-lit');
      egg('star', e.clientX, e.clientY);
    });
    s.appendChild(star);
    tree.appendChild(s);

    const gifts = div('xm-gifts');
    [['gift1', '#c62828', '#ffd23f'], ['gift2', '#2e7d32', '#ff4d4d'], ['gift3', '#e0a91b', '#c62828']]
      .forEach(([k, box, ribbon]) => {
        const g = div('xm-gift xm-hit');
        g.style.setProperty('--box', box);
        g.style.setProperty('--ribbon', ribbon);
        g.title = 'A present';
        g.addEventListener('click', (e) => {
          g.classList.add('open');
          const r = g.getBoundingClientRect();
          say(GIFTS[k], r.left + 60, r.top - 60, 5200);
          egg(k, e.clientX, e.clientY);
        });
        gifts.appendChild(g);
      });
    tree.appendChild(gifts);
    tree.appendChild(div('xm-count'));
    layer.appendChild(tree);
    placeTree();
    paintCount();
  }
  /* Bottom right, above the feed bar: out of the way of the rail and lists. */
  function placeTree() {
    if (!tree) return;
    const feed = document.querySelector('#feedDock, .feed-dock, #feed');
    const fr = feed ? feed.getBoundingClientRect() : null;
    const lift = fr && fr.height && fr.top > H() / 2 ? H() - fr.top : 30;
    tree.style.bottom = (lift + 6) + 'px';
  }
  function paintCount() {
    const n = tree && tree.querySelector('.xm-count');
    if (!n) return;
    const now = new Date();
    const xmas = new Date(now.getFullYear(), 11, 25);
    let d = Math.round((xmas - new Date(now.getFullYear(), now.getMonth(), now.getDate())) / 864e5);
    let t;
    if (d === 0) t = 'Merry Christmas!';
    else if (d === 1) t = 'Christmas is tomorrow';
    else if (d > 1) t = d + ' days to Christmas';
    else t = 'Happy holidays';
    const got = Object.keys(found()).filter((k) => EGGS[k]).length;
    n.textContent = t + (got ? '  ·  ' + got + ' of ' + N_EGGS + ' found' : '');
  }

  /* -------------------------------------------------- snow and the bank */
  function buildSnow() {
    bank = div('xm-bank xm-hit');
    bank.addEventListener('click', (e) => {
      say('A snowflake. No two alike, like recordings.', e.clientX, e.clientY - 40);
      egg('flake', e.clientX, e.clientY);
    });
    layer.appendChild(bank);
    paintBank();
    if (!moving()) return;
    canvas = document.createElement('canvas');
    canvas.className = 'xm-snow';
    layer.insertBefore(canvas, layer.firstChild);
    sizeSnow();
    flakes = [];
    const n = Math.round(Math.min(140, W() * H() / 14000));
    for (let i = 0; i < n; i++) flakes.push(flake(true));
    let last = performance.now();
    const tick = (t) => {
      raf = 0;
      if (!on || !canvas) return;
      const dt = Math.min(0.05, (t - last) / 1000);
      last = t;
      if (!document.hidden) drawSnow(dt, t / 1000);
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    later(growBank, 20000);
  }
  function flake(anywhere) {
    return { x: rnd(0, W()), y: anywhere ? rnd(0, H()) : rnd(-20, -4), r: rnd(1, 3.2),
             v: rnd(18, 48), sway: rnd(8, 26), ph: rnd(0, 6.3), a: rnd(0.45, 0.95) };
  }
  function sizeSnow() {
    if (!canvas) return;
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    canvas.width = W() * dpr;
    canvas.height = H() * dpr;
    canvas.getContext('2d').setTransform(dpr, 0, 0, dpr, 0, 0);
  }
  function drawSnow(dt, t) {
    const g = canvas.getContext('2d');
    g.clearRect(0, 0, W(), H());
    g.fillStyle = '#ffffff';
    const ground = H() - bankH;
    for (let i = 0; i < flakes.length; i++) {
      const f = flakes[i];
      f.y += f.v * dt;
      const x = f.x + Math.sin(t * 0.8 + f.ph) * f.sway;
      if (f.y > ground) { flakes[i] = flake(false); continue; }
      g.globalAlpha = f.a;
      g.beginPath();
      g.arc(x, f.y, f.r, 0, 6.2832);
      g.fill();
    }
    g.globalAlpha = 1;
  }
  function paintBank() {
    if (bank) bank.style.height = (6 + bankH) + 'px';
  }
  function growBank() {
    if (bankH < 16) { bankH += 1; paintBank(); }
    later(growBank, 45000);
  }
  function flurry() {
    const n = moving() ? 220 : 0;
    for (let i = 0; i < n; i++) flakes.push(flake(false));
    later(() => { flakes.splice(0, Math.max(0, flakes.length - 140)); }, 14000);
  }

  /* -------------------------------------------------------- the sleigh */
  function sleigh() {
    if (!layer || !moving() || document.hidden) { later(sleigh, 60000); return; }
    const s = svg('svg', { class: 'xm-sleigh xm-hit', width: 190, height: 46, viewBox: '0 0 190 46' }, [
      svg('path', { d: 'M8,26 q6,-10 14,-8 l8,-6 l2,4 l-6,6 q4,6 -2,10 l-14,0 z', class: 'xm-deer' }),
      svg('path', { d: 'M48,26 q6,-10 14,-8 l8,-6 l2,4 l-6,6 q4,6 -2,10 l-14,0 z', class: 'xm-deer' }),
      svg('circle', { cx: 31, cy: 17, r: 2, fill: '#ff4d4d' }),
      svg('path', { d: 'M36,26 L130,30', class: 'xm-rein' }),
      svg('path', { d: 'M118,22 L168,22 Q176,22 176,30 L176,34 L124,34 Q116,34 118,22 Z', fill: '#c62828' }),
      svg('path', { d: 'M114,40 L180,40 Q186,40 186,34', class: 'xm-runner' }),
      svg('circle', { cx: 150, cy: 14, r: 7, fill: '#c62828' }),
      svg('circle', { cx: 150, cy: 8, r: 4, fill: '#f3d2b3' }),
      svg('path', { d: 'M146,6 L156,6 L160,0 Z', fill: '#c62828' }),
      svg('rect', { x: 158, y: 12, width: 12, height: 10, rx: 2, fill: '#3ddc84' }),
    ]);
    const y = rnd(36, 120);
    s.style.top = y + 'px';
    s.addEventListener('click', (e) => {
      say('Ho ho ho! Merry Christmas!', e.clientX, e.clientY + 20);
      egg('santa', e.clientX, e.clientY);
    });
    layer.appendChild(s);
    const dur = rnd(14000, 20000);
    const a = s.animate([
      { transform: 'translate(' + W() + 'px, 0)' },
      { transform: 'translate(' + (W() / 2) + 'px, -14px)' },
      { transform: 'translate(-220px, 6px)' },
    ], { duration: dur, easing: 'linear', fill: 'forwards' });
    const gone = () => { try { a.cancel(); } catch (e) { /* gone */ } s.remove(); };
    a.finished.then(gone).catch(() => {});
    later(gone, dur + 800);
    later(sleigh, rnd(4, 8) * 60000);
  }

  /* -------------------------------------------------------- typing */
  function onKey(e) {
    const t = e.target;
    if (t && (t.isContentEditable || /^(input|textarea|select)$/i.test(t.tagName))) return;
    if (!e.key || e.key.length !== 1) return;
    typed = (typed + e.key.toLowerCase()).slice(-8);
    if (typed.endsWith('snow')) {
      typed = '';
      flurry();
      egg('snow', W() / 2, 80);
    }
  }
  function onResize() {
    if (!on) return;
    buildLights();
    placeTree();
    sizeSnow();
  }

  /* -------------------------------------------------- start and stop */
  function start(byHand) {
    if (on) return;
    on = true;
    document.documentElement.classList.add('xm-on');
    layer = div('');
    layer.id = 'xmas';
    document.body.appendChild(layer);
    buildLights();
    buildTree();
    buildSnow();
    window.addEventListener('resize', onResize);
    document.addEventListener('keydown', onKey, true);
    if (!harness()) later(sleigh, moving() ? rnd(20000, 50000) : 600000);
    if (byHand && typeof toast === 'function') {
      later(() => toast('Merry Christmas! There are ' + N_EGGS + ' things to find. Start with the star.',
                        null, 8000), 600);
    }
  }
  function stop() {
    if (!on) return;
    on = false;
    for (const t of timers) clearTimeout(t);
    timers.clear();
    if (raf) cancelAnimationFrame(raf);
    raf = 0;
    window.removeEventListener('resize', onResize);
    document.removeEventListener('keydown', onKey, true);
    if (layer) layer.remove();
    layer = lights = tree = bank = canvas = null;
    flakes = [];
    document.documentElement.classList.remove('xm-on');
  }
  function sync(theme, chosen) {
    const lite = BARRY.lite && BARRY.lite.on && BARRY.lite.on();
    if (theme === THEME && !popout() && !lite) start(!!chosen);
    else stop();
  }

  return {
    sync,
    state: () => ({ on, flakes: flakes.length, bank: bankH, timers: timers.size,
                    found: Object.keys(found()).length, eggs: N_EGGS }),
    spawn: (what) => { if (what === 'sleigh') sleigh(); else if (what === 'snow') flurry(); },
  };
})();
