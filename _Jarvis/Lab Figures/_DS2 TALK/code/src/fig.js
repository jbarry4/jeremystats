/* fig.js -- the paper's figures, kept as they are, with a camera and a spotlight.

   A figure is a paper card on the dark stage. Each beat names the part of the
   picture to look at (view, in the picture's own 0..1 units), where on the
   stage the card may sit (box), and what to light (spots, same units). The
   card glides and zooms between beats (the morph the PowerPoint did with copies
   of the slide), the rest of the paper steps back under a soft dark veil, and
   each lit region gets a ring that glows. Marks (dashed guides, arrows, words)
   are drawn in the picture's units too, so they zoom with it and draw in.

   The highlight boxes of the original slides were read out of the .pptx and
   turned into these units (code/notes/pptx_geometry.txt), so every spotlight
   sits where the speaker put it. */
import { D, h, clamp, lerp, ease } from './engine.js';
import { figSrc, FIGS } from './data.js';

const ALL = new Set();
let ticking = false;
function tick(now) {
  ticking = false;
  let more = false;
  for (const f of ALL) if (f.update(now)) more = true;
  if (more) { ticking = true; requestAnimationFrame(tick); }
}
function kick() { if (!ticking) { ticking = true; requestAnimationFrame(tick); } }
window.addEventListener('resize', () => { for (const f of ALL) { f.drawn = ''; f.update(performance.now(), true); } });

const lerpR = (a, b, u) => a.map((x, i) => lerp(x, b[i], u));
const rgbOf = (c) => {
  const m = /^#?([0-9a-f]{6})$/i.exec(c || '');
  if (!m) return [255, 198, 90];
  const n = parseInt(m[1], 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
};
export const COL = { gold: '#ffc65a', ds1: '#f2636d', ds2: '#21bdb3', spw: '#9aa3ad', aac: '#ff9b42', toro: '#ff7a59', tone: '#f5862a', puff: '#22a984', blue: '#3f8ee8', white: '#ffffff' };
const colOf = (c) => COL[c] || c || COL.gold;

export class Fig {
  /* name: the picture; o: {radius, bg ('paper' | 'dark' | 'clear'), shadow} */
  constructor(parent, name, o) {
    o = o || {};
    this.name = name;
    this.iw = (FIGS[name] || {}).w || 1000;
    this.ih = (FIGS[name] || {}).h || 1000;
    this.el = h('div', { class: 'fig' + (o.bg === 'dark' ? ' dark' : o.bg === 'clear' ? ' clear' : '') });
    if (o.radius != null) this.el.style.borderRadius = o.radius + 'px';
    this.img = h('img', { src: figSrc(name), draggable: 'false', alt: '' });
    this.img.style.width = this.iw + 'px';
    this.img.style.height = this.ih + 'px';
    this.cv = h('canvas');
    this.cv2 = h('canvas');           // the moving marks (a playhead), drawn on their own every frame
    this.el.appendChild(this.img);
    this.el.appendChild(this.cv);
    this.el.appendChild(this.cv2);
    parent.appendChild(this.el);
    this.cur = null;            // the state shown
    this.from = null; this.to = null; this.t0 = 0; this.dur = 0;
    this.drawn = '';
    this.el.style.opacity = '0';
    ALL.add(this);
  }
  norm(s) {
    const st = Object.assign({ box: [460, 170, 1000, 820], align: 'c', view: [0, 0, 1, 1], spots: [], dim: 0, op: 1, marks: [], ring: 'gold', pad: 0 }, s || {});
    st.spots = (st.spots || []).map((r) => (Array.isArray(r) ? { r, c: st.ring } : Object.assign({ c: st.ring }, r)));
    return st;
  }
  /* move to a state over dur seconds (0: at once) */
  set(s, dur) {
    const st = this.norm(s);
    if (!this.cur || !dur) {
      this.cur = this.snapshot(st, 1, st);
      this.from = this.to = null;
      this.drawn = '';
      this.update(performance.now(), true);
      kick();
      return;
    }
    this.from = this.cur;
    this.to = st;
    this.t0 = performance.now();
    this.dur = dur * 1000;
    kick();
  }
  snapshot(st, u, src) {
    // a plain copy of a state, its marks' draw-in held at u
    return { box: st.box.slice(), align: st.align, view: st.view.slice(), spots: st.spots.map((p) => ({ r: p.r.slice(), c: p.c, a: p.a == null ? 1 : p.a, round: p.round })),
             dim: st.dim, op: st.op, marks: (src.marks || []).map((m) => Object.assign({}, m, { k: m.k == null ? u : m.k })), pad: st.pad || 0 };
  }
  update(now, force) {
    let st = this.cur;
    let more = false;
    if (this.to) {
      const u0 = clamp((now - this.t0) / this.dur, 0, 1), u = ease(u0);
      const A = this.from, B = this.to;
      const same = A.spots.length === B.spots.length;
      st = {
        box: lerpR(A.box, B.box, u), align: B.align, view: lerpR(A.view, B.view, u), dim: lerp(A.dim, B.dim, u), op: lerp(A.op, B.op, u), pad: lerp(A.pad || 0, B.pad || 0, u),
        spots: same ? B.spots.map((p, i) => ({ r: lerpR(A.spots[i].r, p.r, u), c: p.c, a: lerp(A.spots[i].a == null ? 1 : A.spots[i].a, p.a == null ? 1 : p.a, u), round: p.round }))
          : A.spots.map((p) => ({ r: p.r, c: p.c, a: (p.a == null ? 1 : p.a) * (1 - u) })).concat(B.spots.map((p) => ({ r: p.r, c: p.c, a: (p.a == null ? 1 : p.a) * u }))),
        marks: [],
      };
      // marks: those in both stay; new ones draw in after the move; old ones fade
      const ids = new Set(B.marks.map((m) => m.id));
      for (const m of A.marks) if (!m.id || !ids.has(m.id)) st.marks.push(Object.assign({}, m, { fadeOut: u }));
      const tm = (now - this.t0) / 1000;
      for (const m of B.marks) {
        const had = A.marks.find((x) => x.id && x.id === m.id);
        const k = had ? 1 : clamp((tm - (m.delay == null ? this.dur / 1000 * 0.6 : m.delay)) / (m.draw || 0.7), 0, 1);
        st.marks.push(Object.assign({}, m, { k }));
        if (k < 1) more = true;
      }
      if (u0 >= 1 && !more) { this.cur = this.snapshot(this.to, 1, this.to); this.to = null; st = this.cur; }
      else more = true;
    }
    if (!st) return false;
    // a sweeping playhead keeps the card drawing every frame (while it can be seen)
    const live = st.marks.some((m) => m.t === 'sweep') && st.op > 0.01 && this.el.isConnected && this.el.parentNode && this.el.parentNode.style.opacity !== '0';
    this.apply(st, force, now);
    if (live || this.sweeping) this.drawLive(st, now);
    return more || live;
  }
  geom(st) {
    const [u0, v0, u1, v1] = st.view;
    const vw = Math.max(1e-6, (u1 - u0) * this.iw), vh = Math.max(1e-6, (v1 - v0) * this.ih);
    const [bx, by, bw, bh] = st.box;
    const pad = st.pad || 0;
    const sc = Math.min((bw - 2 * pad) / vw, (bh - 2 * pad) / vh);
    const cw = vw * sc + 2 * pad, ch = vh * sc + 2 * pad;
    const al = st.align || 'c';
    const x = al.includes('l') ? bx : al.includes('r') ? bx + bw - cw : bx + (bw - cw) / 2;
    const y = al.includes('t') ? by : al.includes('b') ? by + bh - ch : by + (bh - ch) / 2;
    return { x, y, w: cw, h: ch, sc, ox: pad - u0 * this.iw * sc, oy: pad - v0 * this.ih * sc };
  }
  /* a point in the picture's units -> the card's pixels (and the stage's) */
  pt(u, v, g) { g = g || this.g; return [g.ox + u * this.iw * g.sc, g.oy + v * this.ih * g.sc]; }
  stagePt(u, v) { const g = this.g; const p = this.pt(u, v, g); return [g.x + p[0], g.y + p[1]]; }
  apply(st, force, now) {
    this.now = now || performance.now();
    const g = this.g = this.geom(st);
    const key = [g.x, g.y, g.w, g.h, g.sc, st.dim, st.op].map((x) => x.toFixed(2)).join(',') + JSON.stringify(st.spots) + JSON.stringify(st.marks.filter((m) => m.t !== 'sweep')) + (D.scale * D.dpr).toFixed(3);
    if (key === this.drawn && !force) return;
    this.drawn = key;
    const e = this.el;
    e.style.left = g.x + 'px'; e.style.top = g.y + 'px'; e.style.width = g.w + 'px'; e.style.height = g.h + 'px';
    e.style.opacity = String(st.op);
    e.style.visibility = st.op < 0.003 ? 'hidden' : 'visible';
    this.img.style.transform = `translate(${g.ox}px, ${g.oy}px) scale(${g.sc})`;
    // the veil, the holes and the rings
    const k = (D.scale || 1) * (D.dpr || 1);
    const cw = Math.max(1, Math.round(g.w * k)), ch = Math.max(1, Math.round(g.h * k));
    const cv = this.cv;
    if (cv.width !== cw || cv.height !== ch) { cv.width = cw; cv.height = ch; }
    cv.style.width = g.w + 'px'; cv.style.height = g.h + 'px';
    const c = cv.getContext('2d');
    c.setTransform(1, 0, 0, 1, 0, 0);
    c.clearRect(0, 0, cw, ch);
    c.setTransform(k, 0, 0, k, 0, 0);
    const rects = st.spots.map((p) => {
      const a = this.pt(p.r[0], p.r[1], g), b = this.pt(p.r[2], p.r[3], g);
      return { x: Math.min(a[0], b[0]), y: Math.min(a[1], b[1]), w: Math.abs(b[0] - a[0]), h: Math.abs(b[1] - a[1]), c: colOf(p.c), a: p.a == null ? 1 : p.a, round: p.round };
    });
    // marks that belong to the paper (patches over its own labels) go under the veil
    for (const m of st.marks) if (m.under) this.mark(c, m, g);
    if (st.dim > 0.003) {
      c.save();
      c.fillStyle = `rgba(8,11,15,${(0.7 * st.dim).toFixed(3)})`;
      c.fillRect(0, 0, g.w, g.h);
      c.globalCompositeOperation = 'destination-out';
      for (const r of rects) {
        if (r.a <= 0.003) continue;
        c.globalAlpha = r.a;
        c.shadowColor = 'rgba(0,0,0,1)'; c.shadowBlur = 14 * (D.scale || 1) * (D.dpr || 1);
        c.fillStyle = '#000';
        rr(c, r.x, r.y, r.w, r.h, r.round == null ? 8 : r.round);
        c.fill();
      }
      c.restore();
    }
    for (const r of rects) {
      if (r.a <= 0.003) continue;
      const col = rgbOf(r.c);
      c.save();
      c.globalAlpha = r.a;
      c.shadowColor = `rgba(${col[0]},${col[1]},${col[2]},0.85)`; c.shadowBlur = 16;
      c.strokeStyle = `rgba(${col[0]},${col[1]},${col[2]},1)`; c.lineWidth = 3;
      rr(c, r.x - 2, r.y - 2, r.w + 4, r.h + 4, (r.round == null ? 8 : r.round) + 2);
      c.stroke();
      c.restore();
    }
    for (const m of st.marks) if (!m.under && m.t !== 'sweep') this.mark(c, m, g);
  }
  /* the moving marks, on the second canvas */
  drawLive(st, now) {
    const g = this.g || this.geom(st);
    this.now = now || performance.now();
    const k = (D.scale || 1) * (D.dpr || 1);
    const cw = Math.max(1, Math.round(g.w * k)), ch = Math.max(1, Math.round(g.h * k));
    const cv = this.cv2;
    if (cv.width !== cw || cv.height !== ch) { cv.width = cw; cv.height = ch; }
    cv.style.width = g.w + 'px'; cv.style.height = g.h + 'px';
    const c = cv.getContext('2d');
    c.setTransform(1, 0, 0, 1, 0, 0);
    c.clearRect(0, 0, cw, ch);
    c.setTransform(k, 0, 0, k, 0, 0);
    const sw = st.marks.filter((m) => m.t === 'sweep');
    for (const m of sw) this.mark(c, m, g);
    this.sweeping = sw.length > 0;
  }
  mark(c, m, g) {
    const k = m.k == null ? 1 : m.k, fo = m.fadeOut || 0;
    if (k <= 0.002 || fo >= 0.998) return;
    const col = colOf(m.c);
    c.save();
    c.globalAlpha = (m.a == null ? 1 : m.a) * (1 - fo);
    c.strokeStyle = col; c.fillStyle = col; c.lineWidth = m.lw || 3; c.lineCap = 'round'; c.lineJoin = 'round';
    if (m.dash) c.setLineDash(m.dash);
    if (m.glow !== false) { c.shadowColor = col; c.shadowBlur = 10; }
    if (m.t === 'line' || m.t === 'arrow') {
      const pts = m.pts.map((p) => this.pt(p[0], p[1], g));
      // drawn in along its length
      let L = 0;
      const segs = [];
      for (let i = 1; i < pts.length; i++) { const l = Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]); segs.push(l); L += l; }
      let left = L * k;
      c.beginPath(); c.moveTo(pts[0][0], pts[0][1]);
      let end = pts[0], dir = [1, 0];
      for (let i = 1; i < pts.length && left > 0; i++) {
        const f = Math.min(1, left / Math.max(1e-6, segs[i - 1]));
        end = [lerp(pts[i - 1][0], pts[i][0], f), lerp(pts[i - 1][1], pts[i][1], f)];
        dir = [pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]];
        c.lineTo(end[0], end[1]);
        left -= segs[i - 1];
      }
      c.stroke();
      if (m.t === 'arrow' && k > 0.9) {
        const n = Math.hypot(dir[0], dir[1]) || 1, ux = dir[0] / n, uy = dir[1] / n, s = m.head || 14;
        c.setLineDash([]);
        c.beginPath(); c.moveTo(end[0], end[1]); c.lineTo(end[0] - ux * s - uy * s * 0.6, end[1] - uy * s + ux * s * 0.6);
        c.lineTo(end[0] - ux * s + uy * s * 0.6, end[1] - uy * s - ux * s * 0.6); c.closePath(); c.fill();
      }
    } else if (m.t === 'dot') {
      const p = this.pt(m.at[0], m.at[1], g);
      c.beginPath(); c.arc(p[0], p[1], (m.r || 7) * (0.4 + 0.6 * k), 0, Math.PI * 2); c.fill();
    } else if (m.t === 'ring') {
      const p = this.pt(m.at[0], m.at[1], g);
      c.beginPath(); c.arc(p[0], p[1], m.r || 20, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * k); c.stroke();
    } else if (m.t === 'text') {
      const p = this.pt(m.at[0], m.at[1], g);
      c.globalAlpha *= k;
      c.shadowBlur = 0;
      c.font = (m.w || 700) + ' ' + (m.size || 22) + "px 'InterDeck', 'Segoe UI', sans-serif";
      c.textAlign = m.align || 'left'; c.textBaseline = 'middle';
      if (m.bg) { const tw = c.measureText(m.s).width, ax = m.align === 'center' ? p[0] - tw / 2 : m.align === 'right' ? p[0] - tw : p[0];
        c.fillStyle = m.bg; rr(c, ax - 8, p[1] - (m.size || 22) * 0.75, tw + 16, (m.size || 22) * 1.5, 6); c.fill(); c.fillStyle = col; }
      c.fillText(m.s, p[0], p[1]);
    } else if (m.t === 'sweep') {
      // a playhead running across [u0..u1] every m.period s, lighting a band of the figure
      const ph = ((this.now / 1000) / (m.period || 4)) % 1;
      const u = m.r[0] + (m.r[2] - m.r[0]) * ph;
      const a = this.pt(u, m.r[1], g), b = this.pt(u, m.r[3], g);
      const bw = (m.w || 0.02) * this.iw * g.sc;
      const col = rgbOf(colOf(m.c));
      const gr = c.createLinearGradient(a[0] - bw, 0, a[0] + bw * 0.3, 0);
      gr.addColorStop(0, `rgba(${col[0]},${col[1]},${col[2]},0)`); gr.addColorStop(0.85, `rgba(${col[0]},${col[1]},${col[2]},0.28)`); gr.addColorStop(1, `rgba(${col[0]},${col[1]},${col[2]},0)`);
      c.shadowBlur = 0; c.globalAlpha *= k;
      c.fillStyle = gr; c.fillRect(a[0] - bw, a[1], bw * 1.3, b[1] - a[1]);
      c.strokeStyle = `rgba(${col[0]},${col[1]},${col[2]},0.95)`; c.lineWidth = 2.5; c.setLineDash([]);
      c.beginPath(); c.moveTo(a[0], a[1]); c.lineTo(a[0], b[1]); c.stroke();
    } else if (m.t === 'box') {
      const a = this.pt(m.r[0], m.r[1], g), b = this.pt(m.r[2], m.r[3], g);
      c.globalAlpha *= k;
      rr(c, a[0], a[1], b[0] - a[0], b[1] - a[1], m.round || 6);
      if (m.fill) { c.fillStyle = m.fill; c.fill(); } else c.stroke();
    }
    c.restore();
  }
  destroy() { ALL.delete(this); this.el.remove(); }
}
export function rr(c, x, y, w, hh, r) {
  r = Math.max(0, Math.min(r, w / 2, hh / 2));
  c.beginPath(); c.moveTo(x + r, y); c.arcTo(x + w, y, x + w, y + hh, r); c.arcTo(x + w, y + hh, x, y + hh, r);
  c.arcTo(x, y + hh, x, y, r); c.arcTo(x, y, x + w, y, r); c.closePath();
}
