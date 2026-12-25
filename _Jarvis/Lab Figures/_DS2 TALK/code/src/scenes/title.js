/* The title: the mouse brain from the Allen atlas turning slowly, its
   hippocampus in colour, and the paper. */
import { D, h, overlay, fade, smooth, ease, el, S3 } from './kit.js';
import { lookCam, yaw, camAt, cutAt, level, view, probe, resetPaint, hpfW, proj, pin, resetMemo } from '../stage.js';

const BRAIN_C = [0, 0.25, 0.35], BRAIN_DIR = [0.46, 0.76, 0.48];

export const titleScene = {
  id: 'title', section: 'Opening', name: 'Title', beats: 1, uses3d: true,
  mount(root) {
    overlay(this);
    const t = el('div', 'abs', `
      <div class="kicker" style="color:var(--gold);letter-spacing:.24em">Journal club &nbsp;·&nbsp; Farrell et al., <i>Nature</i> 2024</div>
      <h1 style="margin:26px 0 0;font-size:88px;line-height:1.0;font-weight:780;letter-spacing:-.035em">Beyond the<br>“online / offline”<br>binary</h1>
      <div style="margin-top:28px;font-size:34px;line-height:1.3;color:var(--ink2);font-weight:450;letter-spacing:-.01em">How the brain grounds itself in reality</div>
      <div style="margin-top:54px;font-size:21px;line-height:1.45;color:var(--ink3);max-width:640px">
        <span style="color:var(--ink2);font-weight:600">Neural and behavioral state switching during hippocampal dentate spikes</span><br>
        Analysis of Farrell et al., <i>Nature</i> (2024)</div>
      <div style="margin-top:34px;font-size:20px;color:var(--ink2)">Presented by <b style="color:var(--ink)">Shahriar Tafti</b></div>`,
    { left: '120px', top: '220px', width: '820px' });
    root.appendChild(t);
    this.t = t;
    this.cap = el('div', 'abs xs', 'The mouse brain and its hippocampus, from the Allen Mouse Brain Common Coordinate Framework (CCFv3)', { right: '70px', bottom: '40px', textAlign: 'right' });
    root.appendChild(this.cap);
  },
  enter() {
    if (!S3.ok) return;
    resetMemo(); resetPaint();
    view('3d'); level('brain'); cutAt(null); probe(null);
    S3.st.setDarkNow(1);
    S3.st.glowBrain(null);
  },
  frame(t, dt, now) {
    if (!S3.ok) return;
    camAt(lookCam(BRAIN_C, yaw(BRAIN_DIR, -18 + now * 2.2), 23.5, 3.7, 0.25));
  },
  post(c, t, now) {
    if (!S3.ok) return;
    const a = fade(Math.min(t, 99), 1.2, 1e9, 1.2);
    const dg = hpfW('DG');
    if (dg) { const p = proj(dg); if (p[2] < 1) pin(c, p[0], p[1], 'Hippocampus', { alpha: a, color: '#ffd27f', dx: 70, dy: -70, size: 24 }); }
  },
};
