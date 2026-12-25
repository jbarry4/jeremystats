/* lfp.js -- a laminar recording through CA1, drawn live: the traces flow in
   from the right and the current-source density glows behind them.

   A schematic of the textbook profiles, not a recording: theta (8 Hz, its
   phase turning over between the pyramidal layer and lacunosum-moleculare,
   largest near the fissure, with gamma riding on it) for the online state;
   for the offline state, sharp-wave ripples (a sharp negative wave in
   radiatum, a 150-200 Hz ripple in the pyramidal layer). The CSD is the
   second spatial difference, sinks in magenta and sources in green as in
   Fig. 1b of the paper. */

const CH = [   // depth (0 = top of oriens), layer
  ['so', 0.00], ['so', 0.06], ['sp', 0.13], ['sp', 0.19], ['sr', 0.27], ['sr', 0.35], ['sr', 0.43], ['sr', 0.51],
  ['sr', 0.59], ['slm', 0.67], ['slm', 0.75], ['slm', 0.83], ['slm', 0.91], ['fis', 1.0]];
const N = CH.length;
const TAU = Math.PI * 2;

// deterministic noise: a few incommensurate sines per channel
function noise(t, k, amp) {
  return amp * (0.5 * Math.sin(t * 61.7 + k * 1.3) + 0.35 * Math.sin(t * 97.1 + k * 2.9) + 0.25 * Math.sin(t * 143.3 + k * 0.7) + 0.2 * Math.sin(t * 23.9 + k * 4.1));
}
/* theta: depth z in 0..1 */
export function theta(t, i, ev, clean) {
  const z = CH[i][1];
  const ph = Math.PI * Math.min(1, Math.max(0, (z - 0.18) / 0.62));          // turns over through radiatum
  const amp = 0.55 + 0.75 * Math.pow(z, 1.4);                                  // grows toward the fissure
  const mod = 0.85 + 0.15 * Math.sin(t * 0.9);
  const th = Math.sin(TAU * 7.8 * t + ph) * amp * mod;
  // gamma, strongest at the theta trough, in the pyramidal layer and lacunosum-moleculare
  const trough = 0.5 + 0.5 * Math.sin(TAU * 7.8 * t + ph + Math.PI);
  const gw = (z < 0.3 ? 0.18 : 0.06) + (z > 0.65 ? 0.12 : 0);
  const g = Math.sin(TAU * 62 * t + i * 0.4) * gw * trough;
  return clean ? th : th + g + noise(t, i, 0.05);
}
/* sharp-wave ripples at given times (s) */
export function swr(t, i, events, clean) {
  const z = CH[i][1];
  let v = clean ? 0 : noise(t, i, 0.045);
  for (const e of events) {
    const d = t - e.t;
    if (d < -0.15 || d > 0.2) continue;
    const env = Math.exp(-(d * d) / (2 * 0.024 * 0.024));
    // the sharp wave: negative in radiatum (the sink), positive above the cell layer
    const sw = Math.exp(-(d * d) / (2 * 0.032 * 0.032));
    const prof = z < 0.2 ? 0.55 * (0.2 - z) / 0.2 + 0.1 : z < 0.62 ? -1.6 * Math.sin(Math.PI * (z - 0.2) / 0.42) : -0.15 * (1 - (z - 0.62) / 0.38);
    v += sw * prof * e.a;
    // the ripple: in the pyramidal layer
    const rz = Math.exp(-Math.pow((z - 0.16) / 0.07, 2));
    v += Math.sin(TAU * 175 * d + e.p) * env * rz * 0.75 * e.a;
  }
  return v;
}
/* event times: a seeded, irregular train */
export function swrEvents(t0, t1) {
  const out = [];
  let t = Math.floor(t0 / 1.6) * 1.6;
  while (t < t1 + 0.4) {
    const k = Math.round(t / 1.6);
    const jit = 0.35 * Math.sin(k * 12.9898) * Math.cos(k * 4.1414);
    out.push({ t: t + 0.8 + jit, a: 0.85 + 0.3 * Math.abs(Math.sin(k * 7.3)), p: k * 1.7 });
    t += 1.6;
  }
  return out;
}

/* draw one panel: o = {x, y, w, h, now (s), start (s: when the traces began to flow), mode 'theta'|'swr', alpha, win (s)} */
const csdCan = document.createElement('canvas');
csdCan.width = 220; csdCan.height = N;
const csdCtx = csdCan.getContext('2d');
const csdImg = csdCtx.createImageData(220, N);
const SINK = [214, 70, 196], SRC = [90, 200, 120], MID = [12, 16, 22];
export function drawLFP(c, o) {
  const { x, y, w, h } = o, a = o.alpha == null ? 1 : o.alpha;
  if (a <= 0.003) return;
  const win = o.win || 2.0;
  const tNow = o.now;
  const t0 = tNow - win;
  const fn = o.mode === 'swr' ? swr : theta;
  const events = o.mode === 'swr' ? swrEvents(t0 - 0.3, tNow + 0.3) : null;
  const gap = h / (N - 1);
  const born = o.start == null ? -1e9 : o.start;          // nothing before this (it flows in)
  c.save();
  c.globalAlpha = a;
  // the panel
  c.fillStyle = 'rgba(10,14,19,0.85)';
  roundRect(c, x - 70, y - 26, w + 96, h + 64, 14); c.fill();
  c.strokeStyle = 'rgba(220,232,245,0.1)'; c.lineWidth = 1; c.stroke();
  // the CSD: second spatial difference over the channels, coarse in time, smoothed when drawn
  const cols = csdCan.width, d = csdImg.data;
  const V = new Float32Array(N);
  const scale = o.mode === 'swr' ? 1.4 : 2.2;
  for (let ci = 0; ci < cols; ci++) {
    const t = t0 + (ci + 0.5) / cols * win;
    for (let i = 0; i < N; i++) V[i] = fn(t, i, events, true);
    for (let i = 0; i < N; i++) {
      const up = V[Math.max(0, i - 1)], dn = V[Math.min(N - 1, i + 1)];
      let csd = (up - 2 * V[i] + dn) * scale;                    // > 0: sink (the potential dips here)
      if (t < born) csd = 0;
      const k = Math.max(-1, Math.min(1, csd));
      const col = k > 0 ? SINK : SRC, f = Math.pow(Math.abs(k), 0.8);
      const j = (i * cols + ci) * 4;
      d[j] = MID[0] + (col[0] - MID[0]) * f; d[j + 1] = MID[1] + (col[1] - MID[1]) * f; d[j + 2] = MID[2] + (col[2] - MID[2]) * f; d[j + 3] = 255;
    }
  }
  csdCtx.putImageData(csdImg, 0, 0);
  c.save();
  roundRect(c, x, y - gap / 2, w, h + gap, 6); c.clip();
  c.imageSmoothingEnabled = true; c.imageSmoothingQuality = 'high';
  c.globalAlpha = a * 0.92;
  c.drawImage(csdCan, x, y - gap / 2, w, h + gap);
  c.restore();
  // layer bands and names
  c.font = "600 17px 'InterDeck', sans-serif"; c.textAlign = 'right'; c.textBaseline = 'middle';
  const bands = { so: [], sp: [], sr: [], slm: [] };
  CH.forEach(([L], i) => { if (bands[L]) bands[L].push(y + i * gap); });
  for (const [L, ys] of Object.entries(bands)) {
    if (!ys.length) continue;
    const yy = (ys[0] + ys[ys.length - 1]) / 2;
    c.fillStyle = L === 'sp' ? '#a6d86b' : 'rgba(220,228,236,0.75)';
    c.fillText(L, x - 18, yy);
    c.fillStyle = 'rgba(255,255,255,0.12)';
    c.fillRect(x - 10, ys[0] - gap * 0.35, 2, ys[ys.length - 1] - ys[0] + gap * 0.7);
  }
  // the traces
  const px = Math.max(1, Math.round(w));
  const gain = (o.mode === 'swr' ? 0.42 : 0.36) * gap;
  c.lineJoin = 'round'; c.lineCap = 'round';
  for (let i = 0; i < N; i++) {
    const yb = y + i * gap;
    c.beginPath();
    let started = false;
    const step = o.mode === 'swr' ? 0.5 : 1;
    for (let xx = 0; xx <= px; xx += step) {
      const t = t0 + xx / px * win;
      if (t < born) continue;
      const v = fn(t, i, events);
      const Y = yb - v * gain;
      if (!started) { c.moveTo(x + xx, Y); started = true; } else c.lineTo(x + xx, Y);
    }
    c.strokeStyle = CH[i][0] === 'sp' ? 'rgba(230,246,214,0.95)' : 'rgba(238,242,246,0.82)';
    c.lineWidth = 1.35;
    c.stroke();
  }
  // the write head: where the signal arrives
  const g = c.createLinearGradient(x + w - 60, 0, x + w, 0);
  g.addColorStop(0, 'rgba(255,255,255,0)'); g.addColorStop(1, 'rgba(255,255,255,0.10)');
  c.fillStyle = g; c.fillRect(x + w - 60, y - gap / 2, 60, h + gap);
  // events: a mark under each ripple as it passes
  if (events) {
    for (const e of events) {
      if (e.t < Math.max(t0, born) || e.t > tNow) continue;
      const ex = x + (e.t - t0) / win * w;
      c.fillStyle = 'rgba(188,194,202,0.9)';
      c.beginPath(); c.moveTo(ex, y + h + gap * 0.9); c.lineTo(ex - 7, y + h + gap * 0.9 + 11); c.lineTo(ex + 7, y + h + gap * 0.9 + 11); c.closePath(); c.fill();
    }
  }
  // the time bar
  c.fillStyle = 'rgba(220,228,236,0.7)';
  const bar = w * (o.mode === 'swr' ? 0.25 / win : 0.25 / win);
  c.fillRect(x + w - bar, y + h + gap * 0.9 + 22, bar, 3);
  c.font = "500 15px 'InterDeck', sans-serif"; c.textAlign = 'right'; c.textBaseline = 'top';
  c.fillText('250 ms', x + w, y + h + gap * 0.9 + 30);
  c.restore();
}
export function roundRect(c, x, y, w, h, r) {
  c.beginPath(); c.moveTo(x + r, y); c.arcTo(x + w, y, x + w, y + h, r); c.arcTo(x + w, y + h, x, y + h, r);
  c.arcTo(x, y + h, x, y, r); c.arcTo(x, y, x + w, y, r); c.closePath();
}
/* the legend for the CSD colours */
export function csdLegend(c, x, y, a) {
  c.save(); c.globalAlpha = a;
  const g = c.createLinearGradient(x, 0, x + 180, 0);
  g.addColorStop(0, 'rgb(214,70,196)'); g.addColorStop(0.5, 'rgb(12,16,22)'); g.addColorStop(1, 'rgb(90,200,120)');
  c.fillStyle = g; roundRect(c, x, y, 180, 10, 5); c.fill();
  c.font = "600 15px 'InterDeck', sans-serif"; c.fillStyle = 'rgba(220,228,236,0.8)'; c.textBaseline = 'top';
  c.textAlign = 'left'; c.fillText('Sink', x, y + 16); c.textAlign = 'right'; c.fillText('Source', x + 180, y + 16);
  c.restore();
}
