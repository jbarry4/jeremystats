/* kit.js -- shared pieces for the scenes: a figure scene built from beats,
   and small helpers every scene uses. */
import { D, h, overlay, clamp, ease, smooth, fade, span, lerp } from '../engine.js';
import { Fig } from '../fig.js';
import { title, Claims, beats as showBeats, rv, show, el, box } from '../ui.js';
import { S3 } from '../stage.js';
import { figSrc } from '../data.js';

export { D, h, overlay, clamp, ease, smooth, fade, span, lerp, Fig, title, Claims, showBeats, rv, show, el, box, S3 };

/* A scene of the paper's figures: cfg.beats is a list of
     { figs: {name: state | null}, claims: [items to add], clear: true (start the column afresh),
       dur (s, the move), on(scene, b, animate) }
   A figure's state: {box, align, view, spots, dim, marks, op}. A figure left out of a beat keeps
   the state it had (so a beat can just add a claim); null hides it. */
export function figScene(cfg) {
  const sc = {
    id: cfg.id, section: cfg.section, name: cfg.name || cfg.title.replace(/<[^>]+>/g, ''), title: cfg.title,
    beats: cfg.beats.length, uses3d: false,
    mount(root) {
      if (cfg.title) this.tEl = title(root, { num: cfg.num, kicker: cfg.kicker, title: cfg.title });
      this.figs = {};
      const names = new Set();
      cfg.beats.forEach((b) => Object.keys(b.figs || {}).forEach((n) => names.add(n)));
      for (const n of names) this.figs[n] = new Fig(root, n, (cfg.figOpts || {})[n]);
      this.claims = new Claims(root, cfg.claimsAt || { x: 1290, y: 190, w: 560 });
      if (cfg.mount) cfg.mount.call(this, root);
      // each beat's full figure state: a figure keeps its last state until a beat changes it
      this.states = [];
      let last = {};
      cfg.beats.forEach((b) => {
        const s = Object.assign({}, last);
        for (const [n, st] of Object.entries(b.figs || {})) s[n] = st;
        this.states.push(s); last = s;
      });
    },
    beat(b, dir) {
      const anim = dir > 0;
      const B = cfg.beats[b];
      const S = this.states[b];
      for (const [n, f] of Object.entries(this.figs)) {
        const st = S[n];
        f.set(st ? st : Object.assign({}, f.cur || {}, { op: 0 }), anim ? (B.dur || 0.95) : 0);
      }
      // the claims column: everything said since the last clear, up to this beat
      let items = [];
      for (let k = 0; k <= b; k++) {
        if (cfg.beats[k].clear) items = [];
        if (cfg.beats[k].claims) items = items.concat(cfg.beats[k].claims);
        if (cfg.beats[k].drop) items = items.filter((x) => !cfg.beats[k].drop.includes(x.id));
      }
      this.claims.set(items, anim);
      showBeats(this.root, b, anim);
      if (B.on) B.on(this, b, anim);
      if (cfg.beat) cfg.beat.call(this, b, anim);
    },
    frame: cfg.frame, post: cfg.post,
  };
  if (cfg.post) sc.mountCanvas = true;
  const m = sc.mount;
  sc.mount = function (root) { m.call(this, root); if (cfg.post) overlay(this); };
  return sc;
}
/* a picture as a plain element: an outer box (for coming in and out) round the image (for its own motion:
   'run' bobs, 'rest' breathes, 'float' drifts) */
export function figImg(name, style, anim) {
  const outer = h('div', { class: 'abs' });
  Object.assign(outer.style, style || {});
  const im = h('img', { src: figSrc(name), draggable: 'false', alt: '' });
  im.style.width = '100%'; im.style.display = 'block';
  if (anim) im.classList.add('anim-' + anim);
  outer.appendChild(im);
  return outer;
}
/* figure geometry helpers: a box [x, y, w, h] on the stage */
export const BOX = {
  left: [96, 190, 1110, 830], wide: [96, 190, 1728, 830], right: [700, 190, 1124, 830], center: [360, 180, 1200, 840],
  full: [60, 150, 1800, 900], leftTall: [96, 170, 1060, 870],
};
