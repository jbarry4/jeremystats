/* Canvas drawing for the localizer: layer rails, probability strips, CSD maps, depth curves. */
(function () {
  'use strict';
  const COLOR = {
    ctx: '#B8B8B8', wm: '#9A9A9A', alv: '#7E7E7E', ca1so: '#9ECAE1', ca1sp: '#2171B5', ca1sr: '#6BAED6',
    ca1slm: '#41B6C4', ml_up: '#A1D99B', gcl: '#D94801', hil: '#FDD049', ml_lo: '#74C476', ca3: '#9E9AC8',
    ca2: '#BCBDDC', sub: '#DADAEB', th: '#A6761D', other: '#5A5A5A'
  };
  const DARK_TEXT = new Set(['ca1sp', 'gcl', 'th', 'other', 'wm', 'alv']);

  function css(name) { return getComputedStyle(document.documentElement).getPropertyValue(name).trim(); }

  function hidpi(cv, w, h) {
    const r = window.devicePixelRatio || 1;
    cv.style.width = w + 'px'; cv.style.height = h + 'px';
    cv.width = Math.round(w * r); cv.height = Math.round(h * r);
    const g = cv.getContext('2d');
    g.setTransform(r, 0, 0, r, 0, 0);
    g.clearRect(0, 0, w, h);
    return g;
  }

  function hex(c) { const n = parseInt(c.slice(1), 16); return [(n >> 16) & 255, (n >> 8) & 255, n & 255]; }
  function mix(a, b, t) { return [0, 1, 2].map(i => Math.round(a[i] + (b[i] - a[i]) * t)); }

  /* sinks (negative) blue, sources (positive) red, a neutral middle that follows the theme */
  function diverging(v, scale) {
    const mid = hex(document.documentElement.dataset.theme === 'light' ? '#f2f2f2' : '#27322d');
    const neg = hex('#2166ac'), pos = hex('#c0392b');
    if (v === null || v === undefined || !isFinite(v)) return null;
    let t = Math.max(-1, Math.min(1, v / (scale || 1)));
    const c = t < 0 ? mix(mid, neg, Math.pow(-t, 0.8)) : mix(mid, pos, Math.pow(t, 0.8));
    return c;
  }

  /* rows: [{y0, y1}] in pixels; M: rows x cols */
  function heat(g, M, rows, x0, x1, scale) {
    const nc = M[0] ? M[0].length : 0;
    if (!nc) return;
    const w = (x1 - x0) / nc;
    for (let i = 0; i < M.length; i++) {
      const r = rows[i]; if (!r) continue;
      for (let j = 0; j < nc; j++) {
        const c = diverging(M[i][j], scale);
        if (!c) continue;
        g.fillStyle = 'rgb(' + c.join(',') + ')';
        g.fillRect(x0 + j * w, r.y0, Math.ceil(w) + 0.5, Math.max(1, r.y1 - r.y0) + 0.5);
      }
    }
  }

  function rail(g, cls, rows, x0, w, names, labels) {
    for (let i = 0; i < cls.length; i++) {
      const r = rows[i]; if (!r) continue;
      g.fillStyle = COLOR[names[cls[i]]] || '#888';
      g.fillRect(x0, r.y0, w, Math.max(1, r.y1 - r.y0) + 0.5);
    }
    if (!labels) return;
    g.font = '11px ' + css('--sans');
    g.textAlign = 'center'; g.textBaseline = 'middle';
    let i = 0;
    while (i < cls.length) {
      let j = i;
      while (j + 1 < cls.length && cls[j + 1] === cls[i]) j++;
      const ya = rows[i].y0, yb = rows[j].y1;
      if (yb - ya >= 14) {
        const nm = names[cls[i]];
        g.fillStyle = DARK_TEXT.has(nm) ? '#ffffff' : '#10201a';
        g.fillText(labels[nm] || nm, x0 + w / 2, (ya + yb) / 2);
      }
      i = j + 1;
    }
  }

  function probStack(g, P, rows, x0, w, names) {
    for (let i = 0; i < P.length; i++) {
      const r = rows[i]; if (!r) continue;
      let x = x0;
      const order = P[i].map((p, k) => [p, k]).sort((a, b) => b[0] - a[0]);
      for (const [p, k] of order) {
        if (p < 0.01) continue;
        const ww = p * w;
        g.fillStyle = COLOR[names[k]] || '#888';
        g.fillRect(x, r.y0, ww + 0.5, Math.max(1, r.y1 - r.y0) + 0.5);
        x += ww;
      }
    }
  }

  function curve(g, vals, rows, x0, w, color, opts) {
    opts = opts || {};
    const v = vals.filter(x => x !== null && isFinite(x));
    if (!v.length) return null;
    let lo = opts.lo !== undefined ? opts.lo : Math.min(...v), hi = opts.hi !== undefined ? opts.hi : Math.max(...v);
    if (hi - lo < 1e-12) { hi = lo + 1; }
    g.strokeStyle = color; g.lineWidth = 1.6; g.beginPath();
    let pen = false;
    for (let i = 0; i < vals.length; i++) {
      const x = vals[i];
      if (x === null || !isFinite(x) || !rows[i]) { pen = false; continue; }
      const px = x0 + 3 + (w - 6) * (x - lo) / (hi - lo), py = (rows[i].y0 + rows[i].y1) / 2;
      if (pen) g.lineTo(px, py); else g.moveTo(px, py);
      pen = true;
    }
    g.stroke();
    return [lo, hi];
  }

  window.Plot = { COLOR, hidpi, heat, rail, probStack, curve, diverging, css };
})();
