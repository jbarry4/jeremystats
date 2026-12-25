/* yule.js -- Yule: the midwinter solstice, before and outside Christmas.

   A theme like the others for color (app.css, `data-theme="yule"`), plus a
   layer that only exists while it is on. Asked for on 2026-12-25 as the one
   non-Christian Christmas theme, picked from the Roman and Germanic
   midwinter traditions: Yule (Jól), the Germanic and Norse festival of
   getting through the darkest days and welcoming the sun back.

   Always there
     1  the palette: a long night, ember, evergreen and returning-sun gold
     2  an aurora along the top of the window, slowly shifting
     3  evergreen boughs with holly and ivy strung under it
     4  mistletoe hung over the hearth
     5  the Yule log burning in the bottom-right corner, sparks rising
     6  the sun's count under the log: days to the solstice, or how much
        daylight has come back since it (worked out for Burlington, VT)
   Easter eggs (5, remembered on this machine)
     7  stoke the log; stand under the mistletoe; greet the sun;
        shake the boughs; type "yule" anywhere that is not a text box

   The same rules as christmas.js: built when the theme is on and removed
   when it is not, the main window only, nothing presses anything, under
   every toast (60) and dialog (70), still for reduced motion, off under
   Jarvis Light, and a harness frame gets only the still parts. Picked by
   hand; never a seasonal default. */
BARRY.yule = (function () {
  const THEME = 'yule';
  const EGG_KEY = 'barry.yule.eggs';
  const EGGS = {
    log: 'stoked the Yule log',
    mistletoe: 'stood under the mistletoe',
    sun: 'greeted the returning sun',
    boughs: 'shook the evergreen boughs',
    word: 'typed yule',
  };
  const N_EGGS = Object.keys(EGGS).length;
  const SVGNS = 'http://www.w3.org/2000/svg';
  const LAT = 44.48;   // Burlington, VT

  let on = false;
  let layer = null;
  let boughs = null;
  let hearth = null;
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
    const b = div('yu-say', text);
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
      toast('All ' + N_EGGS + ' found. The light is coming back. Happy Yule 🔥', null, 9000);
      if (hearth) hearth.classList.add('yu-roar');
    }
    paintSun();
  }

  /* ------------------------------------------------- the sun's count */
  function dayLength(d) {
    const start = new Date(d.getFullYear(), 0, 0);
    const n = Math.floor((d - start) / 864e5);
    const decl = -23.44 * Math.cos(2 * Math.PI / 365 * (n + 10)) * Math.PI / 180;
    const x = -Math.tan(LAT * Math.PI / 180) * Math.tan(decl);
    return 24 / Math.PI * Math.acos(Math.max(-1, Math.min(1, x)));   // hours
  }
  function sunText() {
    const now = new Date();
    const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
    let sol = new Date(now.getFullYear(), 11, 21);
    if (today < sol && now.getMonth() < 6) sol = new Date(now.getFullYear() - 1, 11, 21);
    const days = Math.round((today - sol) / 864e5);
    if (days < 0) return -days === 1 ? 'The solstice is tomorrow' : -days + ' days to the solstice';
    if (days === 0) return 'The solstice: the longest night';
    const mins = Math.round((dayLength(today) - dayLength(sol)) * 60);
    return mins >= 1 ? 'The sun is returning: ' + mins + ' more minute' + (mins === 1 ? '' : 's')
                       + ' of daylight than on the solstice'
                     : 'The sun is turning back';
  }
  function paintSun() {
    const n = hearth && hearth.querySelector('.yu-count');
    if (!n) return;
    const got = Object.keys(found()).filter((k) => EGGS[k]).length;
    n.textContent = sunText() + (got ? '  ·  ' + got + ' of ' + N_EGGS + ' found' : '');
  }

  /* ---------------------------------------------- the aurora and boughs */
  function buildSky() {
    layer.appendChild(div('yu-aurora'));
    if (boughs) boughs.remove();
    const w = W();
    const s = svg('svg', { class: 'yu-boughs', width: w, height: 34, viewBox: '0 0 ' + w + ' 34' });
    s.appendChild(svg('path', { d: 'M0,8 Q' + (w / 4) + ',18 ' + (w / 2) + ',9 T' + w + ',8',
                                class: 'yu-twine' }));
    for (let x = 6; x < w; x += 22) {
      const y = 8 + 5 * Math.sin(x / w * Math.PI * 2) ** 2;
      const g = svg('g', { transform: 'translate(' + x + ',' + y + ') rotate(' + rnd(-25, 25).toFixed(0) + ')' }, [
        svg('path', { d: 'M0,0 L-9,10 M0,0 L-4,13 M0,0 L3,13 M0,0 L9,9 M0,0 L0,15', class: 'yu-needle' }),
      ]);
      if (Math.round(x / 22) % 3 === 0) {
        g.appendChild(svg('circle', { cx: 2, cy: 6, r: 2.2, fill: '#d8322a' }));
        g.appendChild(svg('circle', { cx: -2, cy: 7, r: 2.2, fill: '#e4473a' }));
      }
      s.appendChild(g);
    }
    const hit = svg('rect', { x: 0, y: 0, width: w, height: 22, fill: 'transparent', class: 'yu-hit' });
    hit.addEventListener('click', (e) => {
      s.classList.remove('shake'); void s.getBBox(); s.classList.add('shake');
      egg('boughs', e.clientX, e.clientY + 60);
    });
    s.appendChild(hit);
    boughs = s;
    layer.appendChild(s);

  }

  /* -------------------------------------------------- the Yule log */
  function buildHearth() {
    hearth = div('yu-hearth');
    const sun = svg('svg', { class: 'yu-sun yu-hit', width: 34, height: 34, viewBox: '0 0 34 34' }, [
      svg('circle', { cx: 17, cy: 17, r: 8, fill: '#f6c445' }),
      svg('path', { d: 'M17,1 L17,6 M17,28 L17,33 M1,17 L6,17 M28,17 L33,17 M5.7,5.7 L9.2,9.2 '
                       + 'M24.8,24.8 L28.3,28.3 M5.7,28.3 L9.2,24.8 M24.8,9.2 L28.3,5.7',
                    stroke: '#f6c445', 'stroke-width': 2.2, 'stroke-linecap': 'round' }),
    ]);
    sun.addEventListener('click', (e) => {
      say(sunText() + '. Sol Invictus, the unconquered sun.', e.clientX, e.clientY - 70, 5000);
      egg('sun', e.clientX, e.clientY);
    });
    const fire = div('yu-fire yu-hit');
    for (let i = 0; i < 5; i++) {
      const f = div('yu-flame');
      f.style.setProperty('--i', i);
      fire.appendChild(f);
    }
    const log = svg('svg', { width: 120, height: 34, viewBox: '0 0 120 34' }, [
      svg('rect', { x: 6, y: 8, width: 104, height: 20, rx: 10, fill: '#6b4226' }),
      svg('ellipse', { cx: 110, cy: 18, rx: 7, ry: 10, fill: '#c89a62' }),
      svg('ellipse', { cx: 110, cy: 18, rx: 4, ry: 6, fill: 'none', stroke: '#8a5a34', 'stroke-width': 1.2 }),
      svg('path', { d: 'M20,12 L44,14 M56,22 L84,20 M30,24 L50,23', stroke: '#4e2f1a', 'stroke-width': 1.4 }),
      svg('path', { d: 'M40,8 C38,2 46,0 48,4 M72,8 C74,3 82,3 80,8', fill: 'none', stroke: '#2f6b3a', 'stroke-width': 2.4 }),
      svg('circle', { cx: 47, cy: 5, r: 1.8, fill: '#d8322a' }),
    ]);
    fire.addEventListener('click', (e) => {
      sparks(14);
      hearth.classList.add('yu-stoked');
      later(() => hearth && hearth.classList.remove('yu-stoked'), 2400);
      egg('log', e.clientX, e.clientY);
    });
    const stack = div('yu-stack');
    stack.appendChild(fire);
    stack.appendChild(log);
    // Mistletoe hung over the hearth, beside the sun.
    const m = svg('svg', { class: 'yu-mistletoe yu-hit', width: 40, height: 62, viewBox: '0 0 40 62' }, [
      svg('path', { d: 'M20,14 L20,30', stroke: '#c9a24a', 'stroke-width': 1.4 }),
      svg('path', { d: 'M20,30 C8,28 4,38 6,46 C14,44 18,38 20,30 Z', fill: '#6f9a4a' }),
      svg('path', { d: 'M20,30 C32,28 36,38 34,46 C26,44 22,38 20,30 Z', fill: '#7fae55' }),
      svg('path', { d: 'M20,32 C16,40 16,50 20,56 C24,50 24,40 20,32 Z', fill: '#5d8a3c' }),
      svg('circle', { cx: 17, cy: 34, r: 2.6, fill: '#f4f1e2' }),
      svg('circle', { cx: 23, cy: 35, r: 2.6, fill: '#f4f1e2' }),
      svg('circle', { cx: 20, cy: 38, r: 2.6, fill: '#f4f1e2' }),
    ]);
    m.addEventListener('click', (e) => {
      say('Under the mistletoe: an old sign of peace. Make up with whoever broke the build.',
          e.clientX, e.clientY - 80, 5000);
      egg('mistletoe', e.clientX, e.clientY);
    });
    hearth.appendChild(m);
    hearth.appendChild(sun);
    hearth.appendChild(stack);
    hearth.appendChild(div('yu-count'));
    layer.appendChild(hearth);
    placeHearth();
    paintSun();
    if (moving()) drift();
  }
  function placeHearth() {
    if (!hearth) return;
    const feed = document.querySelector('#feedDock, .feed-dock, #feed');
    const fr = feed ? feed.getBoundingClientRect() : null;
    const lift = fr && fr.height && fr.top > window.innerHeight / 2 ? window.innerHeight - fr.top : 30;
    hearth.style.bottom = (lift + 6) + 'px';
  }
  function sparks(n) {
    if (!hearth || !moving() || document.hidden) return;
    const r = hearth.querySelector('.yu-fire').getBoundingClientRect();
    for (let i = 0; i < n; i++) {
      const s = div('yu-spark');
      s.style.left = (r.left + rnd(10, r.width - 10)) + 'px';
      s.style.top = (r.top + rnd(4, 18)) + 'px';
      layer.appendChild(s);
      const dur = rnd(1600, 3200);
      const a = s.animate([
        { transform: 'translate(0,0)', opacity: 1 },
        { transform: 'translate(' + rnd(-30, 30) + 'px,' + rnd(-160, -70) + 'px)', opacity: 0 },
      ], { duration: dur, easing: 'ease-out', fill: 'forwards' });
      const gone = () => s.remove();
      a.finished.then(gone).catch(gone);
      later(gone, dur + 400);
    }
  }
  function drift() {
    sparks(2);
    later(drift, rnd(1400, 3000));
  }

  /* -------------------------------------------------------- typing */
  function onKey(e) {
    const t = e.target;
    if (t && (t.isContentEditable || /^(input|textarea|select)$/i.test(t.tagName))) return;
    if (!e.key || e.key.length !== 1) return;
    typed = (typed + e.key.toLowerCase()).slice(-8);
    if (typed.endsWith('yule')) {
      typed = '';
      sparks(30);
      egg('word', W() / 2, 90);
    }
  }
  function onResize() {
    if (!on) return;
    const a = layer.querySelector('.yu-aurora');
    if (a) a.remove();
    buildSky();
    placeHearth();
  }

  /* -------------------------------------------------- start and stop */
  function start(byHand) {
    if (on) return;
    on = true;
    document.documentElement.classList.add('yu-on');
    layer = div('');
    layer.id = 'yule';
    document.body.appendChild(layer);
    buildSky();
    buildHearth();
    window.addEventListener('resize', onResize);
    document.addEventListener('keydown', onKey, true);
    if (byHand && typeof toast === 'function') {
      later(() => toast('Happy Yule. The longest night is past and the sun is coming back. '
                        + N_EGGS + ' things to find; start with the log.', null, 8000), 600);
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
    layer = boughs = hearth = null;
    document.documentElement.classList.remove('yu-on');
  }
  function sync(theme, chosen) {
    const lite = BARRY.lite && BARRY.lite.on && BARRY.lite.on();
    if (theme === THEME && !popout() && !lite) start(!!chosen);
    else stop();
  }

  return {
    sync,
    state: () => ({ on, timers: timers.size, found: Object.keys(found()).length, eggs: N_EGGS,
                    sun: sunText() }),
  };
})();
