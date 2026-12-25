/* ui.js -- the words on the slides: titles, the claims column, core insights,
   and small helpers to bring things in and out with a beat. */
import { D, h } from './engine.js';

const CSS = `
.claim { transition: padding .55s cubic-bezier(.65,0,.35,1), background .55s, border-color .55s, opacity .5s, transform .55s cubic-bezier(.65,0,.35,1); }
.claim .t, .claim .k { transition: font-size .55s cubic-bezier(.65,0,.35,1), color .55s, margin .55s; }
.claim.enter { opacity: 0; transform: translateY(18px); }
.inst, .inst * { transition: none !important; }
.rv { transition: opacity .6s ease, transform .7s cubic-bezier(.2,.7,.2,1); }
.rv.off { opacity: 0; transform: translateY(16px); pointer-events: none; }
.rv.off.l { transform: translateX(-24px); }
.rv.off.r { transform: translateX(24px); }
.rv.off.z { transform: scale(.94); }
.rv.off.n { transform: none; }
`;
let styled = false;
export function ensureStyles() {
  if (styled) return;
  styled = true;
  document.head.appendChild(h('style', { text: CSS }));
}

/* the slide's title: a numbered kicker over a headline (html allowed: <em> is gold) */
export function title(root, o) {
  const e = h('div', { class: 'stitle' }, [
    h('div', { class: 'kicker', html: (o.num ? `<span class="num">${o.num}</span>` : '') + (o.kicker || '') }),
    h('h1', { html: o.title || '' }),
  ]);
  if (o.x != null) e.style.left = o.x + 'px';
  if (o.y != null) e.style.top = o.y + 'px';
  root.appendChild(e);
  return e;
}

/* a stack of claims: the newest one big, the earlier ones shrink into a list above it */
export class Claims {
  constructor(root, o) {
    this.el = h('div', { class: 'claims' });
    Object.assign(this.el.style, { left: (o.x || 1230) + 'px', top: (o.y || 200) + 'px', width: (o.w || 600) + 'px' });
    if (o.bottom != null) { this.el.style.top = 'auto'; this.el.style.bottom = o.bottom + 'px'; this.el.style.justifyContent = 'flex-end'; }
    root.appendChild(this.el);
    this.nodes = new Map();
    this.o = o;
  }
  /* items: [{id, k (kicker), t (html), s (sub html), c (color class: ds2...), core, keep (stay big)}] */
  set(items, animate) {
    const want = new Set(items.map((x) => x.id));
    for (const [id, n] of this.nodes) if (!want.has(id)) { n.remove(); this.nodes.delete(id); }
    const lastBig = items.length - 1;
    items.forEach((it, i) => {
      let n = this.nodes.get(it.id);
      const fresh = !n;
      if (fresh) {
        n = h('div', { class: 'claim' + (it.core ? ' core' : '') }, [
          h('div', { class: 'k', html: (it.c ? `<i class="c-${it.c}"></i>` : '') + (it.k || '') }),
          h('div', { class: 't', html: it.t || '' }),
          it.s ? h('div', { class: 's', html: it.s }) : null,
        ]);
        if (it.c) n.querySelector('.k').classList.add('c-' + it.c);
        if (it.w) n.style.maxWidth = it.w + 'px';
        this.nodes.set(it.id, n);
      }
      this.el.appendChild(n);              // keeps the order
      const small = !(i === lastBig || it.keep) || it.small;
      if (!animate) n.classList.add('inst');
      n.classList.toggle('small', !!small);
      if (fresh && animate) {
        n.classList.add('enter');
        void n.offsetWidth;
        requestAnimationFrame(() => n.classList.remove('enter'));
      }
      if (!animate) { void n.offsetWidth; requestAnimationFrame(() => n.classList.remove('inst')); }
    });
  }
}

/* an element that comes in (on) or goes (off) with a fade and a small move: dir 'l', 'r', 'z' or up */
export function rv(e, dir) { e.classList.add('rv', 'off'); if (dir) e.classList.add(dir); return e; }
export function show(e, on, animate) {
  if (!animate) { e.classList.add('inst'); }
  e.classList.toggle('off', !on);
  if (!animate) { void e.offsetWidth; requestAnimationFrame(() => e.classList.remove('inst')); }
}
/* show the elements whose data-b (the beat they arrive on) is <= b, and data-u (until) > b */
export function beats(root, b, animate) {
  root.querySelectorAll('[data-b]').forEach((e) => {
    const from = +e.dataset.b, until = e.dataset.u == null ? 1e9 : +e.dataset.u;
    show(e, b >= from && b < until, animate);
  });
}
export function el(tag, cls, html, style) {
  const e = h(tag, { class: cls || '' });
  if (html != null) e.innerHTML = html;
  if (style) Object.assign(e.style, style);
  return e;
}
/* absolutely placed box */
export function box(root, x, y, w, hh, cls, html) {
  const e = el('div', 'abs ' + (cls || ''), html, { left: x + 'px', top: y + 'px', width: w ? w + 'px' : 'auto', height: hh ? hh + 'px' : 'auto' });
  root.appendChild(e);
  return e;
}
export const src = (root, html) => { const e = el('div', 'src', html); root.appendChild(e); return e; };
export { D };
