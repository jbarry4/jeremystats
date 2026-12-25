/* 08 Is DS2 necessary for learning? The design of Extended Data Fig. 4,
   played out: a tone on one side of the box, the DS2 it evokes ~35 ms later,
   and light that silences the dentate gyrus either in the first 80 ms (no DS2)
   or the last 80 ms (DS2 intact). */
import { overlay, title, el, rv, showBeats, clamp, smooth, ease } from './kit.js';
import { figImage } from '../data.js';
import { rr } from '../fig.js';

const B = ['box', 'tone', 'exp', 'ctrl'];
const TONE = '#f5862a', LASER = '#3f8ee8', DS2 = '#21bdb3';

export const optoScene = {
  id: 'opto', section: 'Is DS2 needed for learning?', name: 'Silencing DS2: the design', beats: B.length, uses3d: false,
  mount(root) {
    overlay(this);
    title(root, { num: '08', kicker: 'Is DS2 necessary for learning?', title: 'Take DS2 away, keep the tone' });
    const card = (b, u, html, style) => { const e = el('div', 'abs card', html, Object.assign({ left: '96px', top: '760px', width: '760px' }, style)); e.dataset.b = b; e.dataset.u = u; rv(e); root.appendChild(e); return e; };
    card(0, 99, '<div class="kicker c-tone">Conditioned place aversion</div><div class="mid">Baseline 10 min, then pairing 10 min: a loud tone (10 kHz, 80 dB) whenever the mouse is on one side</div><div class="xs" style="margin-top:8px">pAAV-mDlx-ChR2-mCherry in both dentate gyri: blue light drives the interneurons and silences DS2</div>');
    this.start = 0;
  },
  beat(b, dir) { showBeats(this.root, b, dir > 0); this.b = b; this.dir = dir; this.t0 = performance.now() / 1000 - (dir > 0 ? 0 : 9); },
  post(c, t, now) {
    const b = this.b, T = now - this.t0;
    // the box: two sides, the mouse moving between them; the tone when it is on the striped side
    const x0 = 96, y0 = 200, w = 760, h = 520;
    c.save();
    c.fillStyle = 'rgba(14,19,26,0.92)'; rr(c, x0, y0, w, h, 18); c.fill(); c.strokeStyle = 'rgba(220,232,245,0.12)'; c.stroke();
    const half = w / 2;
    c.save(); rr(c, x0 + half + 6, y0 + 18, half - 24, h - 36, 12); c.clip();
    c.fillStyle = 'rgba(245,134,42,0.06)'; c.fillRect(x0 + half, y0, half, h);
    c.strokeStyle = 'rgba(255,255,255,0.08)'; c.lineWidth = 10;
    for (let k = -h; k < half + h; k += 34) { c.beginPath(); c.moveTo(x0 + half + k, y0); c.lineTo(x0 + half + k - h, y0 + h); c.stroke(); }
    c.restore();
    c.strokeStyle = 'rgba(255,255,255,0.18)'; c.lineWidth = 2; c.setLineDash([8, 8]);
    c.beginPath(); c.moveTo(x0 + half, y0 + 20); c.lineTo(x0 + half, y0 + h - 20); c.stroke(); c.setLineDash([]);
    c.font = "700 18px 'InterDeck', sans-serif"; c.fillStyle = 'rgba(220,228,236,0.7)'; c.textAlign = 'center';
    c.fillText('quiet side', x0 + half / 2, y0 + 46); c.fillStyle = '#ffb27a'; c.fillText('tone side', x0 + half * 1.5, y0 + 46);
    // the mouse wanders (a slow loop that crosses into the tone side)
    const u = (now * 0.11) % 1;
    const mxp = x0 + half + Math.sin(u * Math.PI * 2) * half * 0.62, myp = y0 + h / 2 + Math.sin(u * Math.PI * 4) * h * 0.22;
    const onTone = mxp > x0 + half;
    if (onTone) {
      for (let r = 0; r < 3; r++) {
        const ph = ((now * 1.6 + r / 3) % 1);
        c.strokeStyle = `rgba(245,134,42,${0.55 * (1 - ph)})`; c.lineWidth = 3;
        c.beginPath(); c.arc(x0 + w - 60, y0 + 70, 20 + ph * 140, Math.PI * 0.55, Math.PI * 1.15); c.stroke();
      }
    }
    c.fillStyle = TONE; c.beginPath(); c.moveTo(x0 + w - 70, y0 + 60); c.lineTo(x0 + w - 56, y0 + 60); c.lineTo(x0 + w - 44, y0 + 48); c.lineTo(x0 + w - 44, y0 + 92); c.lineTo(x0 + w - 56, y0 + 80); c.lineTo(x0 + w - 70, y0 + 80); c.closePath(); c.fill();
    const im = figImage('mouse_run');
    if (im) { const mw = 110, mh = mw * im.naturalHeight / im.naturalWidth; c.save(); c.translate(mxp, myp); if (Math.cos(u * Math.PI * 2) < 0) c.scale(-1, 1); c.drawImage(im, -mw / 2, -mh / 2, mw, mh); c.restore(); }
    c.restore();
    if (b < 1) return;
    // the timelines: one 350 ms tone, the DS2 that follows it, and where the light falls
    const tx = 1000, tw = 820, sc = tw / 400;           // 0..400 ms
    const row = (y, label, laser, a, kind) => {
      c.save(); c.globalAlpha = a;
      c.font = "700 20px 'InterDeck', sans-serif"; c.textAlign = 'left'; c.fillStyle = kind === 'exp' ? '#8fbfff' : kind === 'ctrl' ? '#8fbfff' : '#ffb27a';
      c.fillText(label, tx, y - 46);
      // the tone
      c.fillStyle = 'rgba(245,134,42,0.25)'; rr(c, tx, y - 26, 350 * sc, 22, 6); c.fill();
      c.fillStyle = TONE; c.font = "600 15px 'InterDeck', sans-serif"; c.fillText('tone 350 ms', tx + 8, y - 10);
      // the light
      if (laser) {
        const lx = tx + laser[0] * sc, lw = (laser[1] - laser[0]) * sc;
        c.fillStyle = 'rgba(63,142,232,0.85)'; c.shadowColor = LASER; c.shadowBlur = 16; rr(c, lx, y + 4, lw, 22, 6); c.fill(); c.shadowBlur = 0;
        c.fillStyle = '#dbe9ff'; c.font = "700 14px 'InterDeck', sans-serif"; c.textAlign = 'center'; c.fillText('light ' + laser[0] + '–' + laser[1] + ' ms', lx + lw / 2, y + 44);
      }
      // the trace: DS2 at ~35 ms, unless the light is on then
      const killed = laser && laser[0] <= 35 && laser[1] >= 35;
      c.beginPath();
      for (let ms = 0; ms <= 400; ms += 1) {
        const d = ms - 36;
        let v = Math.sin(ms * 0.37) * 1.2 + Math.sin(ms * 0.91) * 0.8;
        if (!killed) v += 34 * Math.exp(-d * d / 30);
        const X = tx + ms * sc, Y = y + 84 - v;
        if (ms === 0) c.moveTo(X, Y); else c.lineTo(X, Y);
      }
      c.strokeStyle = killed ? 'rgba(220,228,236,0.55)' : '#e8edf3'; c.lineWidth = 2; c.stroke();
      const dx = tx + 36 * sc;
      if (!killed) { c.fillStyle = DS2; c.font = "800 18px 'InterDeck', sans-serif"; c.textAlign = 'left'; c.fillText('DS2', dx + 14, y + 52); }
      else {
        c.strokeStyle = '#ff6a6a'; c.lineWidth = 5; c.lineCap = 'round';
        c.beginPath(); c.moveTo(dx - 14, y + 46); c.lineTo(dx + 14, y + 74); c.moveTo(dx + 14, y + 46); c.lineTo(dx - 14, y + 74); c.stroke();
        c.fillStyle = '#ff8a8a'; c.font = "800 18px 'InterDeck', sans-serif"; c.textAlign = 'left'; c.fillText('no DS2', dx + 24, y + 66);
      }
      c.restore();
    };
    const A = (bb) => (this.dir > 0 && b === bb ? smooth(T / 0.7) : 1);
    // the time axis
    c.save(); c.globalAlpha = A(1);
    c.strokeStyle = 'rgba(220,228,236,0.35)'; c.lineWidth = 1.5; c.beginPath(); c.moveTo(tx, 960); c.lineTo(tx + tw, 960); c.stroke();
    c.font = "500 15px 'InterDeck', sans-serif"; c.fillStyle = 'rgba(220,228,236,0.7)'; c.textAlign = 'center';
    for (let ms = 0; ms <= 400; ms += 100) { const X = tx + ms * sc; c.fillRect(X, 960, 1, 6); c.fillText(ms + ' ms', X, 986); }
    c.restore();
    row(270, 'Tone alone: DS2 follows in ~35 ms (Fig. 1k)', null, A(1), 'tone');
    if (b >= 2) row(520, 'Experimental: light in the first 80 ms', [0, 80], A(2), 'exp');
    if (b >= 3) row(770, 'Control: light in the last 80 ms', [270, 350], A(3), 'ctrl');
  },
};
