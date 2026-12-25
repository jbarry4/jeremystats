/* 06 The global hypothesis, shown before it is tested: a ripple stays in the
   hippocampus; a DS2 reaches the whole brain. An illustration of what Fig. 2
   reports (the regions and their rates are in the figure), on the Allen brain. */
import { overlay, title, el, rv, showBeats, smooth, ease, clamp } from './kit.js';
import { S3, lookCam, yaw, camAt, cutAt, view, level, probe, resetPaint, resetMemo, proj, pin, hpfW, W3 } from '../stage.js';

const BRAIN_C = [0, 0.25, 0.35], BRAIN_DIR = [0.46, 0.76, 0.48];
const B = ['hyp', 'spw', 'ds2'];
// where the wave goes after DS2, and when (s after the dentate gyrus): an illustration of the order, not a measurement
const WAVE = [['TH', 0.25, '#4fd6cb'], ['MB', 0.4, '#4fd6cb'], ['STR', 0.45, '#4fd6cb'], ['Isocortex', 0.6, '#4fd6cb'], ['PAL', 0.55, '#4fd6cb'], ['HY', 0.7, '#4fd6cb'], ['OLF', 0.8, '#4fd6cb']];
const HPF = ['DG', 'CA1', 'CA2', 'CA3', 'SUB', 'ProS', 'ENTl', 'ENTm'];
const PERIOD = 3.2;

export const globalScene = {
  id: 'global', section: 'Global hypothesis', name: 'Global hypothesis (3D)', beats: B.length, uses3d: true,
  stillAt(b) { return B[b] === 'ds2' ? 4.55 : B[b] === 'spw' ? 4.15 : 3; },
  mount(root) {
    overlay(this);
    const d = el('div', 'abs', `<div class="kicker c-gold" style="letter-spacing:.3em">06 · Global hypothesis</div>
      <h2 style="margin:18px 0 0;font-size:72px;line-height:1.02;font-weight:770;letter-spacing:-.03em">Does DS2 reach<br>the whole brain?</h2>
      <div style="margin-top:26px;font-size:28px;line-height:1.38;color:var(--ink2);max-width:640px">Because DS2 marks transient arousal, the authors predicted it would drive a distinct, <b style="color:var(--ink)">global</b> brain state, unlike the local, offline ripple.</div>`,
    { left: '110px', top: '250px', width: '700px' });
    root.appendChild(d);
    const s1 = el('div', 'abs card', '<div class="kicker c-spw">SPW-R · offline</div><div class="mid">Replay stays home: the hippocampus talks to itself</div>', { left: '110px', top: '770px', width: '600px' });
    s1.dataset.b = 1; s1.dataset.u = 2; rv(s1); root.appendChild(s1);
    const s2 = el('div', 'abs card', '<div class="kicker c-ds2">DS2 · spoiler</div><div class="mid">DS2 is a <b class="c-ds2">global spike</b>: neurons across the brain fire with it</div><div class="xs" style="margin-top:8px">Drawn here to preview Fig. 2; the regions and their rates are in the figure</div>',
      { left: '110px', top: '770px', width: '600px' });
    s2.dataset.b = 2; rv(s2); root.appendChild(s2);
  },
  enter() { if (!S3.ok) return; resetMemo(); resetPaint(); S3.st.setDarkNow(1); },
  leave() { if (!S3.ok) return; S3.st.glowBrain(null); S3.st.setHeat(null); },
  beat(b, dir) { showBeats(this.root, b, dir > 0); this.b = b; this.dir = dir; },
  frame(t, dt, now) {
    if (!S3.ok) return;
    const st = S3.st, k = B[this.b], T = Math.min(t, 60);
    view('3d'); level('brain'); cutAt(null); probe(null);
    camAt(lookCam(BRAIN_C, yaw(BRAIN_DIR, -4 + now * 1.6), 19.5, 3.3, 0.1));
    if (!S3.full) return;
    const p = T > 0.6 ? ((T - 0.6) % PERIOD) : -1;
    const env = (d) => (p < 0 ? 0 : Math.exp(-Math.pow((p - d - 0.35) / 0.28, 2)));
    if (k === 'spw') {
      const e = env(0);
      const heat = {}; HPF.forEach((r) => { heat[r] = (r === 'CA1' || r === 'CA3' ? 1 : 0.35) * e; });
      st.setHeat(heat, '#e6ebf2');
      st.glowBrain(null);
    } else if (k === 'ds2') {
      const e0 = env(0);
      const heat = {}; HPF.forEach((r) => { heat[r] = (r === 'DG' ? 1 : 0.6) * e0; });
      st.setHeat(heat, '#38d9cc');
      const g = {};
      for (const [r, d, col] of WAVE) { const e = env(d); if (e > 0.01) g[r] = { color: col, a: 0.8 * e, from0: true }; }
      st.glowBrain(Object.keys(g).length ? g : null);
    } else { st.setHeat(null); st.glowBrain(null); }
  },
  post(c, t) {
    if (!S3.ok || !S3.full) return;
    const k = B[this.b], T = Math.min(t, 60);
    const a = this.dir > 0 ? smooth((T - 0.4) / 0.7) : 1;
    const dg = hpfW('DG');
    if (dg) { const p = proj(dg); if (p[2] < 1) pin(c, p[0], p[1], 'Hippocampus', { alpha: a, color: k === 'ds2' ? '#5fe0d4' : '#e6ebf2', dx: 90, dy: -90, size: 24 }); }
  },
};
