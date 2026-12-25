/* engine.js -- the talk's clock and its controls.

   A talk is a list of scenes; a scene has beats (clicks). The engine keeps
   (scene, beat), the time since the beat began, and hands it to the scene
   every frame. Going forward plays a beat from its start; going back, or
   jumping, shows a beat as it ends (t = Infinity), as PowerPoint shows the
   build before. Scenes cross-fade into each other.

   Controls, PowerPoint's and a clicker's:
     next      Right, Down, Page Down, Space, Enter, N, a click, the wheel
     back      Left, Up, Page Up, Backspace, P
     Home/End  first / last slide;  number + Enter: that slide
     B or .    black screen;  W or ,  white screen
     F or F5   full screen (Esc leaves it);  G  all slides;  ?  this list */

export const W = 1920, H = 1080;
export const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
export const lerp = (a, b, u) => a + (b - a) * u;
export const ease = (u) => { u = clamp(u, 0, 1); return u < 0.5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2; };
export const easeOut = (u) => { u = clamp(u, 0, 1); return 1 - Math.pow(1 - u, 3); };
export const smooth = (u) => { u = clamp(u, 0, 1); return u * u * (3 - 2 * u); };
/* 0 before a, rising over fi, holding, falling over fo up to b */
export const fade = (t, a, b, fi, fo) => clamp(Math.min((t - a) / (fi || 0.5), (b - t) / (fo || 0.5)), 0, 1);
export const span = (t, a, d) => clamp((t - a) / d, 0, 1);

export const D = {
  scenes: [], i: -1, b: 0, t: 0, t0: 0, dir: 1, scale: 1, dpr: 1,
  deck: null, l3d: null, prev: null, fadeT: 0, onBeat: [], uses3d: false,
};

export function h(tag, attrs, kids) {
  const e = document.createElement(tag);
  if (attrs) for (const [k, v] of Object.entries(attrs)) {
    if (k === 'class') e.className = v;
    else if (k === 'html') e.innerHTML = v;
    else if (k === 'text') e.textContent = v;
    else if (k === 'style' && typeof v === 'object') Object.assign(e.style, v);
    else e.setAttribute(k, v);
  }
  if (kids) for (const c of [].concat(kids)) if (c != null) e.appendChild(typeof c === 'string' ? document.createTextNode(c) : c);
  return e;
}

/* ------------------------------------------------------------ scaling */
function fit() {
  const vw = window.innerWidth, vh = window.innerHeight;
  const s = Math.min(vw / W, vh / H);
  D.scale = s;
  D.dpr = Math.min(2, window.devicePixelRatio || 1);
  const x = (vw - W * s) / 2, y = (vh - H * s) / 2;
  D.deck.style.transform = `translate(${x}px, ${y}px) scale(${s})`;
  for (const sc of D.scenes) if (sc._cv) sizeCanvas(sc._cv);
}
/* a 1920 x 1080 canvas drawn in the stage's units, sharp at any screen size */
export function sizeCanvas(cv) {
  const k = D.scale * D.dpr;
  const w = Math.round(W * k), hh = Math.round(H * k);
  if (cv.width !== w || cv.height !== hh) { cv.width = w; cv.height = hh; }
  cv._k = k;
}
export function overlay(sc) {
  if (!sc._cv) {
    sc._cv = h('canvas', { class: 'ov' });
    sc.root.appendChild(sc._cv);
    sizeCanvas(sc._cv);
  }
  return sc._cv;
}

/* ------------------------------------------------------------ scenes */
export function add(sc) {
  sc.n = D.scenes.length;
  sc.beats = sc.beats || 1;
  D.scenes.push(sc);
  return sc;
}
function mount(sc) {
  if (sc.root) return;
  sc.root = h('div', { class: 'scene', 'data-id': sc.id });
  D.deck.appendChild(sc.root);
  if (sc.mount) sc.mount(sc.root);
}
const FADE = 0.55;
function show(i, b, dir) {
  const old = D.i >= 0 ? D.scenes[D.i] : null;
  const sc = D.scenes[i];
  mount(sc);
  if (old !== sc) {
    if (old && old._live) {
      old._live = false;
      old.root.classList.remove('live');
      if (old.leave) old.leave(dir);
      old._leftAt = performance.now();
      old._fading = true;
    }
    sc._live = true; sc._fading = false;
    sc.root.classList.add('live');
    sc.root.style.opacity = '0';
    D.fadeT = performance.now();
    if (sc.enter) sc.enter(b, dir);
  }
  D.i = i; D.b = b; D.dir = dir;
  D.t0 = performance.now();
  D.t = dir > 0 ? 0 : Infinity;
  if (sc.beat) sc.beat(b, dir);
  set3d(!!(typeof sc.uses3d === 'function' ? sc.uses3d(b) : sc.uses3d));
  hud();
  D.onBeat.forEach((f) => f(sc, b));
  try { history.replaceState(null, '', '#' + (i + 1) + '.' + (b + 1)); } catch (e) { /* file: URLs may refuse */ }
}
export function set3d(on) {
  if (D.uses3d === on) return;
  D.uses3d = on;
  D.l3d.classList.toggle('on', on);
  if (D.stage3d && !D.lite3d) D.stage3d(on);
}
/* lite: the 3D scenes show their pre-rendered stills; the stage sleeps */
export function setLite(on) {
  D.lite3d = !!on;
  D.l3d.classList.toggle('lite', D.lite3d);
  if (D.onLite) D.onLite(D.lite3d);
  const sc = D.scenes[D.i];
  if (!sc) return;
  // back to live: the scene sets its stage up again, at the end of the build it is on
  if (!D.lite3d && sc.uses3d) { if (sc.enter) sc.enter(D.b, 0); if (sc.beat) sc.beat(D.b, 0); D.t = Infinity; }
}
export function next() {
  const sc = D.scenes[D.i];
  if (!sc) return;
  if (D.b < sc.beats - 1) show(D.i, D.b + 1, 1);
  else if (D.i < D.scenes.length - 1) show(D.i + 1, 0, 1);
}
export function back() {
  if (D.b > 0) show(D.i, D.b - 1, -1);
  else if (D.i > 0) show(D.i - 1, D.scenes[D.i - 1].beats - 1, -1);
}
export function go(i, b) {
  i = clamp(i, 0, D.scenes.length - 1);
  b = clamp(b || 0, 0, D.scenes[i].beats - 1);
  show(i, b, 0);
}

/* ------------------------------------------------------------ the clock */
let last = 0;
function loop(now) {
  requestAnimationFrame(loop);
  const dt = last ? Math.min(0.1, (now - last) / 1000) : 0.016;
  last = now;
  const sc = D.scenes[D.i];
  if (!sc) return;
  if (D.t !== Infinity) D.t = (now - D.t0) / 1000;
  // the cross-fade
  const f = clamp((now - D.fadeT) / (FADE * 1000), 0, 1);
  sc.root.style.opacity = String(smooth(f));
  // every scene that was left fades out on its own clock (a quick run of clicks can leave several fading)
  for (const p of D.scenes) {
    if (!p._fading || p === sc) continue;
    const fp = clamp((now - p._leftAt) / (FADE * 1000), 0, 1);
    p.root.style.opacity = String(1 - smooth(fp));
    if (fp >= 1) { p._fading = false; p.root.style.opacity = '0'; if (p._cv) { p._cv.width = 1; p._cv.height = 1; p._cv._k = 0; } }
  }
  if (sc._cv && !sc._cv._k) sizeCanvas(sc._cv);
  const still = D.lite3d && (typeof sc.uses3d === 'function' ? sc.uses3d(D.b) : sc.uses3d);
  try {
    if (sc.frame && !still) sc.frame(D.t, dt, now / 1000);
    if (sc.post && sc._cv && still) { const c = sc._cv.getContext('2d'); c.setTransform(1, 0, 0, 1, 0, 0); c.clearRect(0, 0, sc._cv.width, sc._cv.height); }
    else if (sc.post && sc._cv) {
      const c = sc._cv.getContext('2d');
      c.setTransform(1, 0, 0, 1, 0, 0);
      c.clearRect(0, 0, sc._cv.width, sc._cv.height);
      c.setTransform(sc._cv._k, 0, 0, sc._cv._k, 0, 0);
      sc.post(c, D.t, now / 1000);
    }
  } catch (err) {
    if (!loop.err) { loop.err = true; console.error('scene', sc.id, err); }
  }
}

/* ------------------------------------------------------------ the HUD and the controls */
let hudBar, numEl, gotoEl, helpEl, ovEl, blankEl;
function hud() {
  const total = D.scenes.reduce((a, s) => a + s.beats, 0);
  let done = 0;
  for (let k = 0; k < D.i; k++) done += D.scenes[k].beats;
  done += D.b + 1;
  hudBar.style.width = (100 * done / total).toFixed(2) + '%';
  numEl.textContent = (D.i + 1) + ' / ' + D.scenes.length + (D.scenes[D.i].beats > 1 ? '  ·  ' + (D.b + 1) + '/' + D.scenes[D.i].beats : '');
}
let typed = '', typedT = 0;
function keydown(e) {
  if (e.altKey || e.ctrlKey || e.metaKey) return;
  const k = e.key;
  if (helpEl.classList.contains('on') && k !== 'F5') { helpEl.classList.remove('on'); e.preventDefault(); return; }
  if (ovEl.classList.contains('on')) { if (k === 'Escape' || k === 'g' || k === 'G') ovEl.classList.remove('on'); e.preventDefault(); return; }
  if (/^[0-9]$/.test(k)) { typed += k; typedT = performance.now(); gotoEl.style.display = 'block'; gotoEl.textContent = typed; e.preventDefault(); return; }
  if (k === 'Enter' && typed) { go(parseInt(typed, 10) - 1, 0); typed = ''; gotoEl.style.display = 'none'; e.preventDefault(); return; }
  typed = ''; gotoEl.style.display = 'none';
  const blankOn = blankEl.classList.contains('on');
  if (blankOn && !['b', 'B', '.', 'w', 'W', ','].includes(k)) { blankEl.classList.remove('on', 'white'); e.preventDefault(); return; }
  switch (k) {
    case 'ArrowRight': case 'ArrowDown': case 'PageDown': case ' ': case 'Enter': case 'n': case 'N': next(); break;
    case 'ArrowLeft': case 'ArrowUp': case 'PageUp': case 'Backspace': case 'p': case 'P': back(); break;
    case 'Home': go(0, 0); break;
    case 'End': go(D.scenes.length - 1, D.scenes[D.scenes.length - 1].beats - 1); break;
    case 'b': case 'B': case '.': blankEl.classList.toggle('on', !blankOn || blankEl.classList.contains('white')); blankEl.classList.remove('white'); break;
    case 'w': case 'W': case ',': if (blankOn && blankEl.classList.contains('white')) blankEl.classList.remove('on', 'white'); else blankEl.classList.add('on', 'white'); break;
    case 'f': case 'F': case 'F5': toggleFull(); break;
    case 'g': case 'G': openOverview(); break;
    case 'l': case 'L': if (D.canLite) setLite(!D.lite3d); break;
    case '?': case 'h': case 'H': helpEl.classList.add('on'); break;
    case 'Escape': return;     // the browser leaves full screen itself
    default: return;
  }
  e.preventDefault();
}
function toggleFull() {
  const d = document;
  if (!d.fullscreenElement) { const r = d.documentElement.requestFullscreen; if (r) r.call(d.documentElement).catch(() => {}); }
  else if (d.exitFullscreen) d.exitFullscreen().catch(() => {});
}
function openOverview() {
  ovEl.innerHTML = '';
  let sec = null, row = null;
  D.scenes.forEach((s, i) => {
    if (s.section !== sec) { sec = s.section; ovEl.appendChild(h('div', { class: 'sec', text: sec || '' })); row = h('div', { class: 'row' }); ovEl.appendChild(row); }
    const it = h('div', { class: 'it' + (i === D.i ? ' cur' : '') }, [h('b', { text: String(i + 1) }), s.name || s.title || s.id]);
    it.onclick = (e) => { e.stopPropagation(); ovEl.classList.remove('on'); go(i, 0); };
    row.appendChild(it);
  });
  ovEl.classList.add('on');
}

export function layer3d(deckEl) {
  D.deck = deckEl;
  if (!D.l3d) { D.l3d = h('div', { id: 'l3d' }); deckEl.appendChild(D.l3d); }
  return D.l3d;
}
export function start(deckEl) {
  layer3d(deckEl);
  hudBar = h('div', { class: 'bar' });
  document.body.appendChild(h('div', { id: 'hud' }, [hudBar]));
  numEl = h('div', { id: 'num' }); document.body.appendChild(numEl);
  gotoEl = h('div', { id: 'goto' }); document.body.appendChild(gotoEl);
  blankEl = document.getElementById('blank');
  ovEl = h('div', { id: 'overview' }); document.body.appendChild(ovEl);
  ovEl.addEventListener('click', () => ovEl.classList.remove('on'));
  helpEl = h('div', { id: 'help', html: `<div class="box"><h3>Presenting</h3>
    <span><kbd>→</kbd> <kbd>Space</kbd> <kbd>PgDn</kbd> click</span><span>next</span>
    <span><kbd>←</kbd> <kbd>PgUp</kbd> <kbd>Backspace</kbd></span><span>back</span>
    <span><kbd>F</kbd> or <kbd>F5</kbd></span><span>full screen (<kbd>Esc</kbd> leaves it)</span>
    <span><kbd>12</kbd> then <kbd>Enter</kbd></span><span>go to slide 12</span>
    <span><kbd>G</kbd></span><span>all slides</span>
    <span><kbd>B</kbd> / <kbd>W</kbd></span><span>black / white screen</span>
    <span><kbd>Home</kbd> / <kbd>End</kbd></span><span>first / last slide</span>
    <span><kbd>L</kbd></span><span>lite mode: the 3D as still pictures (for a slow computer)</span></div>` });
  document.body.appendChild(helpEl);
  helpEl.addEventListener('click', () => helpEl.classList.remove('on'));
  window.addEventListener('resize', fit);
  document.addEventListener('fullscreenchange', fit);
  fit();
  window.addEventListener('keydown', keydown, true);
  // a click moves on (not a drag, not on the controls)
  let downAt = null;
  window.addEventListener('pointerdown', (e) => { downAt = { x: e.clientX, y: e.clientY, b: e.button }; });
  window.addEventListener('pointerup', (e) => {
    if (!downAt || e.button !== 0 || downAt.b !== 0) return;
    const moved = Math.hypot(e.clientX - downAt.x, e.clientY - downAt.y) > 6;
    downAt = null;
    if (moved || ovEl.classList.contains('on') || helpEl.classList.contains('on')) return;
    if (blankEl.classList.contains('on')) { blankEl.classList.remove('on', 'white'); return; }
    next();
  });
  // the wheel: one notch (or one swipe) is one step
  let wheelQuiet = 0, wheelArmed = true;
  window.addEventListener('wheel', (e) => {
    const now = performance.now();
    if (now - wheelQuiet > 450) wheelArmed = true;
    wheelQuiet = now;
    if (!wheelArmed || Math.abs(e.deltaY) < 4) return;
    wheelArmed = false;
    if (e.deltaY > 0) next(); else back();
  }, { passive: true });
  // touch: swipe
  let tx = null;
  window.addEventListener('touchstart', (e) => { tx = e.touches[0].clientX; }, { passive: true });
  window.addEventListener('touchend', (e) => { if (tx == null) return; const dx = e.changedTouches[0].clientX - tx; tx = null; if (Math.abs(dx) > 50) { if (dx < 0) next(); else back(); } }, { passive: true });
  // the cursor hides when still; the slide number shows when the mouse moves
  let idle = setTimeout(() => document.body.classList.add('nocursor'), 2500);
  window.addEventListener('mousemove', () => {
    document.body.classList.remove('nocursor'); numEl.classList.add('show');
    clearTimeout(idle); idle = setTimeout(() => { document.body.classList.add('nocursor'); numEl.classList.remove('show'); }, 1800);
  });
  setInterval(() => { if (typed && performance.now() - typedT > 3000) { typed = ''; gotoEl.style.display = 'none'; } }, 500);
  // where to begin: #12.3 is slide 12, build 3
  const m = /^#(\d+)(?:\.(\d+))?/.exec(location.hash || '');
  if (m) go(parseInt(m[1], 10) - 1, (parseInt(m[2] || '1', 10)) - 1);
  else show(0, 0, 1);
  requestAnimationFrame(loop);
}
