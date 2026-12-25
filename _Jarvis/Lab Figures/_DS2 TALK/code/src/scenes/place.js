/* 07 What does DS2 encode? Place cells on the treadmill, live: running draws
   the diagonal (Fig. 3a); at rest a ripple replays other places in a fast
   sweep (mental travel), and a DS2 lights only the cells for where the mouse
   is (a snapshot, zero slope; Fig. 3c-f). A schematic of the paper's result:
   the data are in Fig. 3. */
import { overlay, title, el, rv, showBeats, clamp, ease, smooth, lerp } from './kit.js';
import { figImage } from '../data.js';
import { rr } from '../fig.js';

const NC = 28;                       // place cells, sorted by field
const L = 120;                       // belt length (cm)
const CELLS = Array.from({ length: NC }, (_, i) => (i + 0.5) / NC * L);
const B = ['run', 'ripple', 'ds2', 'slope'];
const hash = (a, b) => { let h = (a * 374761393 + b * 668265263) | 0; h = (h ^ (h >>> 13)) * 1274126177; return ((h ^ (h >>> 16)) >>> 0) / 4294967296; };
const fieldCol = (c) => { const u = c / L; const a = [52, 200, 190], b = [255, 198, 90]; return 'rgb(' + a.map((x, i) => Math.round(x + (b[i] - x) * u)).join(',') + ')'; };
const REST = 42;                     // where the mouse rests (cm)
const LAP = 4.4;                     // s per lap while running

/* spikes in [t0, t1) for a mode: [cell, time] */
function spikes(mode, t0, t1, start) {
  const out = [];
  const dt = 0.01;
  for (let b = Math.floor(t0 / dt); b < t1 / dt; b++) {
    const t = b * dt;
    if (t < start) continue;
    if (mode === 'run') {
      const pos = ((t - start) / LAP % 1) * L;
      for (let i = 0; i < NC; i++) {
        let d = Math.abs(pos - CELLS[i]); d = Math.min(d, L - d);
        const r = 26 * Math.exp(-d * d / (2 * 7 * 7)) + 0.3;
        if (hash(i, b) < r * dt) out.push([i, t]);
      }
    } else {
      for (let i = 0; i < NC; i++) if (hash(i, b) < 0.25 * dt) out.push([i, t]);
    }
  }
  // the events at rest
  if (mode === 'ripple' || mode === 'ds2') {
    for (let k = Math.floor((t0 - start) / 1.7); k <= (t1 - start) / 1.7; k++) {
      const te = start + 0.9 + k * 1.7;
      if (te < start + 0.5) continue;
      if (mode === 'ripple') {
        // a replay: a sweep through distant places, forward or backward, in ~140 ms
        const a = hash(k, 7) < 0.5 ? 80 + hash(k, 3) * 35 : 5 + hash(k, 3) * 25, bE = a > 60 ? a - 70 - hash(k, 5) * 10 : a + 70 + hash(k, 5) * 10;
        for (let i = 0; i < NC; i++) {
          const c = CELLS[i];
          const u = (c - a) / (bE - a);
          if (u < 0 || u > 1) continue;
          const ts = te + u * 0.14 + (hash(i, k) - 0.5) * 0.012;
          if (ts >= t0 && ts < t1) out.push([i, ts, 'rip']);
        }
      } else {
        // a DS2: the cells for here, together
        for (let i = 0; i < NC; i++) {
          if (Math.abs(CELLS[i] - REST) > 11) continue;
          for (let s = 0; s < 2; s++) { const ts = te + (hash(i, k * 3 + s) - 0.5) * 0.03; if (ts >= t0 && ts < t1) out.push([i, ts, 'ds2']); }
        }
      }
    }
  }
  return out;
}

export const placeScene = {
  id: 'place', section: 'What does DS2 encode?', name: 'Place cells: replay vs. snapshot', beats: B.length, uses3d: false,
  mount(root) {
    overlay(this);
    title(root, { num: '07', kicker: 'What does DS2 encode?', title: 'Mental travel, or <em>here and now</em>?' });
    const card = (b, u, html) => { const e = el('div', 'abs card', html, { left: '1300px', top: '560px', width: '568px' }); e.dataset.b = b; e.dataset.u = u; rv(e); this.root.appendChild(e); return e; };
    this.root = root;
    card(0, 1, '<div class="kicker c-gold">Running · Fig. 3a</div><div class="mid">Each CA1 place cell fires at its own spot on the 120 cm belt. Sorted by spot, a lap draws a <b>diagonal</b>.</div>');
    card(1, 2, '<div class="kicker c-spw">At rest · SPW-R</div><div class="mid">A ripple <b>replays</b> other places in a fast sweep: a steep slope, mental travel (Fig. 3b)</div>');
    card(2, 3, '<div class="kicker c-ds2">At rest · DS2</div><div class="mid">A DS2 lights only the cells for <b>where the mouse is</b>: a snapshot of the current location (Fig. 3c, d)</div>');
    card(3, 4, '<div class="kicker c-gold">The slope · Fig. 3f</div><div class="mid">Ripples: high slope, a moving sequence of distant places. DS2: <b>zero slope</b>, a stationary snapshot of here.</div>');
    const note = el('div', 'abs xs', 'A schematic of the paper’s result (28 model place cells); the recorded data are in Fig. 3', { left: '96px', top: '1030px' });
    root.appendChild(note);
    this.start = 0;
  },
  beat(b, dir) {
    showBeats(this.root, b, dir > 0);
    this.b = b; this.dir = dir;
    this.start = performance.now() / 1000 - (dir > 0 ? 0 : 6);
  },
  post(c, t, now) {
    const k = B[this.b];
    const mode = k === 'run' ? 'run' : k === 'ripple' ? 'ripple' : k === 'ds2' ? 'ds2' : 'slope';
    // the belt
    const bx = 96, by = 200, bw = 1150, bh = 120;
    c.save();
    c.fillStyle = 'rgba(14,19,26,0.92)'; rr(c, bx, by, bw, bh, 16); c.fill();
    c.strokeStyle = 'rgba(220,232,245,0.12)'; c.stroke();
    const run = mode === 'run';
    const pos = run ? ((now - this.start) / LAP % 1) * L : REST;
    // the belt's cues, moving under a running mouse
    const shift = run ? (now - this.start) / LAP * bw : 0;
    c.save(); rr(c, bx + 10, by + 78, bw - 20, 30, 8); c.clip();
    c.fillStyle = 'rgba(255,255,255,0.05)'; c.fillRect(bx + 10, by + 78, bw - 20, 30);
    for (let x = -bw; x < bw * 2; x += 46) { const X = bx + 10 + ((x - shift) % bw + bw) % bw; c.fillStyle = (Math.floor(x / 46) % 3 === 0) ? 'rgba(255,255,255,0.22)' : 'rgba(255,255,255,0.08)'; c.fillRect(X, by + 80, 18, 26); }
    c.restore();
    // where the mouse is
    const mx = bx + 20 + pos / L * (bw - 40);
    const im = figImage(run ? 'mouse_run' : 'mouse_rest');
    if (im) { const w = 120, h = w * im.naturalHeight / im.naturalWidth; c.drawImage(im, mx - w / 2, by + 74 - h + (run ? Math.sin(now * 17) * 2 : 0), w, h); }
    c.font = "600 16px 'InterDeck', sans-serif"; c.fillStyle = 'rgba(220,228,236,0.7)'; c.textAlign = 'left';
    c.fillText('0 cm', bx + 14, by + 22); c.textAlign = 'right'; c.fillText('120 cm', bx + bw - 14, by + 22);
    c.textAlign = 'center'; c.fillStyle = run ? '#ffd98a' : '#e6ebf2'; c.font = "700 18px 'InterDeck', sans-serif";
    c.fillText(run ? 'running' : 'resting here', mx, by + 22);
    c.restore();
    // the raster: cells (sorted by place) against time, the last 6 s
    const rx = 150, ry = 380, rw = 1096, rh = 600, win = 6;
    c.save();
    c.fillStyle = 'rgba(10,14,19,0.85)'; rr(c, rx - 54, ry - 20, rw + 74, rh + 64, 14); c.fill();
    c.strokeStyle = 'rgba(220,232,245,0.1)'; c.stroke();
    const tNow = now, t0 = tNow - win;
    const rowH = rh / NC;
    // the place-field colour bar on the left
    for (let i = 0; i < NC; i++) { c.fillStyle = fieldCol(CELLS[i]); c.fillRect(rx - 40, ry + rh - (i + 1) * rowH + 1, 10, rowH - 2); }
    c.save(); c.translate(rx - 64, ry + rh / 2); c.rotate(-Math.PI / 2); c.font = "600 16px 'InterDeck', sans-serif"; c.fillStyle = 'rgba(220,228,236,0.7)'; c.textAlign = 'center'; c.fillText('place cells, sorted by their spot', 0, 0); c.restore();
    if (mode !== 'slope') {
      // the current position, as a band
      if (!run) { const yb = ry + rh - REST / L * rh; c.fillStyle = 'rgba(33,189,179,0.07)'; c.fillRect(rx, yb - 11 / L * rh, rw, 22 / L * rh); }
      const sp = spikes(mode, t0, tNow, this.start);
      for (const [i, ts, kind] of sp) {
        const x = rx + (ts - t0) / win * rw, y = ry + rh - (i + 0.5) * rowH;
        if (kind === 'rip') { c.fillStyle = '#e8edf3'; c.fillRect(x - 2, y - rowH * 0.42, 4, rowH * 0.84); }
        else if (kind === 'ds2') { c.fillStyle = '#3fe3d5'; c.shadowColor = '#21bdb3'; c.shadowBlur = 10; c.fillRect(x - 2, y - rowH * 0.42, 4, rowH * 0.84); c.shadowBlur = 0; }
        else { c.fillStyle = fieldCol(CELLS[i]); c.globalAlpha = 0.85; c.fillRect(x - 1.5, y - rowH * 0.38, 3, rowH * 0.76); c.globalAlpha = 1; }
      }
      // the event markers on the time axis
      if (mode !== 'run') {
        for (let kk = Math.floor((t0 - this.start) / 1.7); kk <= (tNow - this.start) / 1.7; kk++) {
          const te = this.start + 0.9 + kk * 1.7;
          if (te < t0 || te > tNow || te < this.start + 0.5) continue;
          const x = rx + (te - t0) / win * rw;
          c.fillStyle = mode === 'ripple' ? '#bcc2ca' : '#21bdb3';
          c.beginPath(); c.moveTo(x, ry + rh + 8); c.lineTo(x - 8, ry + rh + 22); c.lineTo(x + 8, ry + rh + 22); c.closePath(); c.fill();
          c.font = "700 15px 'InterDeck', sans-serif"; c.textAlign = 'center'; c.fillText(mode === 'ripple' ? 'SPW-R' : 'DS2', x, ry + rh + 38);
        }
      }
    } else {
      // the slope comparison: one replay against one DS2, in decoded position over the event
      const ax = rx + 60, ay = ry + 40, aw = 420, ah = rh - 100;
      const draw = (x0, label, col, kind) => {
        c.strokeStyle = 'rgba(220,228,236,0.4)'; c.lineWidth = 1.5;
        c.beginPath(); c.moveTo(x0, ay); c.lineTo(x0, ay + ah); c.lineTo(x0 + aw, ay + ah); c.stroke();
        c.font = "700 20px 'InterDeck', sans-serif"; c.fillStyle = col; c.textAlign = 'center'; c.fillText(label, x0 + aw / 2, ay - 10);
        c.font = "500 15px 'InterDeck', sans-serif"; c.fillStyle = 'rgba(220,228,236,0.7)'; c.fillText('time within the event', x0 + aw / 2, ay + ah + 26);
        const u = smooth(((now - this.start) % 3) / 1.4);
        for (let j = 0; j < 9; j++) {
          const f = j / 8;
          if (f > u) break;
          const y = kind === 'rip' ? ay + ah * (0.88 - 0.78 * f) : ay + ah * (1 - REST / L) + (hash(j, 11) - 0.5) * 18;
          c.fillStyle = col; c.shadowColor = col; c.shadowBlur = 10;
          c.beginPath(); c.arc(x0 + 30 + f * (aw - 60), y, 8, 0, Math.PI * 2); c.fill(); c.shadowBlur = 0;
        }
        c.font = "800 22px 'InterDeck', sans-serif"; c.fillStyle = col; c.textAlign = 'left';
        c.fillText(kind === 'rip' ? 'high slope' : 'zero slope', x0 + 20, ay + 30);
      };
      draw(ax, 'SPW-R replay', '#e6ebf2', 'rip');
      draw(ax + aw + 80, 'DS2', '#3fe3d5', 'ds2');
      c.save(); c.translate(ax - 26, ay + ah / 2); c.rotate(-Math.PI / 2); c.font = "600 15px 'InterDeck', sans-serif"; c.fillStyle = 'rgba(220,228,236,0.7)'; c.textAlign = 'center'; c.fillText('decoded position', 0, 0); c.restore();
    }
    c.font = "600 16px 'InterDeck', sans-serif"; c.fillStyle = 'rgba(220,228,236,0.6)'; c.textAlign = 'right';
    if (mode !== 'slope') c.fillText('time →', rx + rw, ry + rh + 50);
    c.restore();
  },
};
