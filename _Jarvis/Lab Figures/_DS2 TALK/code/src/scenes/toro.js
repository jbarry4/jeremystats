/* 05b Meet the TORO cells, and the switch they make: arousal floods CA1 with
   acetylcholine, M2 receptors silence the TORO cells, theta runs; at rest, no
   acetylcholine, the TORO cells fire, ripples come. The paper's figure (Szabo
   et al., Neuron 2022) stays on screen and lights up with each step. */
import { overlay, title, el, rv, showBeats, clamp, ease, smooth, fade, lerp, Fig, figImg } from './kit.js';
import { figImage } from '../data.js';
import { text } from '../stage.js';
import { rr } from '../fig.js';

const ACH = '#c08cff', TORO = '#ff8a5c', THETA = '#ffc65a', RIP = '#bcc2ca';
const B = ['intro', 'm2', 'arousal', 'rest', 'switch'];

export const toroScene = {
  id: 'toro', section: 'The gatekeepers', name: 'Meet the TORO cells', beats: B.length, uses3d: false,
  mount(root) {
    overlay(this);
    title(root, { num: '05', kicker: 'The gatekeepers', title: 'Meet the <em>TORO</em> cells: “theta off, ripple on”' });
    this.morph = new Fig(root, 'toro_morph', { radius: 12 });
    this.circ = new Fig(root, 'toro_circuit', { radius: 12 });
    // the paper that found them
    const paper = el('div', 'abs card', '', { left: '1010px', top: '200px', width: '860px', padding: '22px 26px' });
    paper.innerHTML = `<div class="kicker">The paper that found them</div>
      <div style="font-size:30px;font-weight:700;line-height:1.2;margin:8px 0 6px">Ripple-selective GABAergic projection cells in the hippocampus</div>
      <div class="sm">Szabo, <b style="color:var(--gold)">Farrell</b>, Dudok, … Soltesz · <i>Neuron</i> 2022</div>`;
    paper.dataset.b = 0; paper.dataset.u = 1; rv(paper); root.appendChild(paper);
    const jf = figImg('farrell_photo', { left: '1010px', top: '440px', width: '200px', borderRadius: '12px', overflow: 'hidden' });
    jf.dataset.b = 0; jf.dataset.u = 1; rv(jf); root.appendChild(jf);
    const jt = el('div', 'abs', '<div style="font-size:26px;font-weight:700">Jordan S. Farrell</div><div class="sm">Second author of the TORO paper, first author of the DS2 paper; Assistant Professor of Neurology at Harvard</div>', { left: '1236px', top: '470px', width: '620px' });
    jt.dataset.b = 0; jt.dataset.u = 1; rv(jt); root.appendChild(jt);
    const what = el('div', 'abs card', '<div class="kicker c-toro">The identity</div><div class="mid">A class of GABAergic <b>projection</b> neurons in CA1: they fire during ripples and fall silent during theta</div>',
      { left: '1010px', top: '700px', width: '860px' });
    what.dataset.b = 0; what.dataset.u = 1; rv(what); root.appendChild(what);
    const m2 = el('div', 'abs card', '<div class="kicker c-ach">The lever</div><div class="mid"><b class="c-ach">M2 receptors</b>: sensitive to acetylcholine, the arousal transmitter</div>',
      { left: '96px', top: '850px', width: '820px' });
    m2.dataset.b = 1; rv(m2); root.appendChild(m2);
    this.lanes = { a: 0, r: 0 };
  },
  beat(b, dir) {
    showBeats(this.root, b, dir > 0);
    this.b = b; this.dir = dir;
    const anim = dir > 0 ? 0.9 : 0;
    this.morph.set({ box: [96, 190, 860, 620], view: [0, 0, 1, 1], op: b === 0 ? 1 : 0, spots: [] }, anim);
    // the circuit figure, lit at each step of the switch
    const k = B[b];
    const spots = { m2: [{ r: [0.47, 0.075, 0.633, 0.367], c: ACH }], arousal: [], rest: [], switch: [], intro: [] }[k];
    this.circ.set({ box: [96, 210, 820, 560], view: [0, 0, 1, 1], op: b >= 1 ? 1 : 0, dim: b === 1 ? 1 : 0, spots }, anim);
  },
  frame(t) {
    // the figure follows the lane that is playing
    const k = B[this.b], T = Math.min(t, 60);
    if (k === 'arousal' || k === 'rest') {
      const step = Math.floor(clamp((T - 0.4) / 1.0, 0, 3.99));
      const key = k + step;
      if (this.lit !== key) {
        this.lit = key;
        const S = {
          arousal: [[0.657, 0.0, 0.755, 0.45, ACH], [0.425, 0.1, 0.614, 0.62, ACH], [0.425, 0.1, 0.614, 0.62, '#9aa3ad'], [0.012, 0.21, 0.41, 0.99, THETA]],
          rest: [[0.657, 0.0, 0.755, 0.45, '#9aa3ad'], [0.425, 0.1, 0.614, 0.62, TORO], [0.425, 0.1, 0.614, 0.62, TORO], [0.012, 0.21, 0.41, 0.99, RIP]],
        }[k][step];
        this.circ.set({ box: [96, 210, 820, 560], view: [0, 0, 1, 1], op: 1, dim: 1, spots: [{ r: S.slice(0, 4), c: S[4] }] }, this.dir > 0 ? 0.6 : 0);
      }
    } else this.lit = null;
  },
  post(c, t, now) {
    const k = B[this.b], T = Math.min(t, 60);
    if (this.b < 2) return;
    const fresh = (lane) => (this.dir > 0 && k === lane ? T : 99);
    const aT = k === 'arousal' ? fresh('arousal') : 99, rT = k === 'rest' ? fresh('rest') : 99;
    if (k === 'switch') {
      this.lane(c, 'arousal', 1000, 250, 99, now, 1);
      this.lane(c, 'rest', 1000, 560, 99, now, 1);
      const a = this.dir > 0 ? smooth(T / 0.8) : 1;
      c.save(); c.globalAlpha = a;
      c.font = "800 30px 'InterDeck', sans-serif"; c.fillStyle = '#ffc65a'; c.textAlign = 'left';
      c.fillText('One switch, two states', 1000, 900);
      c.font = "500 21px 'InterDeck', sans-serif"; c.fillStyle = 'rgba(220,228,236,0.85)';
      c.fillText('Acetylcholine decides which gate is open: theta (online) or ripples (offline)', 1000, 936);
      c.restore();
    } else {
      this.lane(c, 'arousal', 1000, 250, aT, now, 1);
      if (this.b >= 3) this.lane(c, 'rest', 1000, 560, rT, now, 1);
    }
  },
  /* one row of the switch: state -> acetylcholine -> TORO -> rhythm; t0: seconds since it began (99: all on) */
  lane(c, which, x, y, tt, now, a) {
    const up = which === 'arousal';
    const W = 190, H = 210, G = 34;
    const on = (i) => smooth((tt - 0.4 - i * 1.0) / 0.5);
    c.save(); c.globalAlpha = a;
    c.font = "700 17px 'InterDeck', sans-serif"; c.fillStyle = up ? '#ffc65a' : '#bcc2ca'; c.textAlign = 'left';
    c.fillText(up ? 'AROUSAL · ONLINE' : 'REST · OFFLINE', x, y - 18);
    const boxes = [0, 1, 2, 3].map((i) => [x + i * (W + G), y, W, H]);
    boxes.forEach((bx, i) => {
      const k = on(i);
      if (k <= 0.01) return;
      c.save(); c.globalAlpha = a * k;
      c.fillStyle = 'rgba(14,19,26,0.92)'; rr(c, bx[0], bx[1], bx[2], bx[3], 14); c.fill();
      c.strokeStyle = 'rgba(220,232,245,0.12)'; c.lineWidth = 1; c.stroke();
      c.restore();
      if (i < 3 && on(i + 1) > 0.01) {
        // the arrow, with a pulse running along it
        const ax = bx[0] + W + 4, ay = bx[1] + H / 2;
        c.save(); c.globalAlpha = a * on(i + 1);
        c.strokeStyle = 'rgba(255,255,255,0.35)'; c.lineWidth = 2.5; c.beginPath(); c.moveTo(ax, ay); c.lineTo(ax + G - 10, ay); c.stroke();
        c.fillStyle = 'rgba(255,255,255,0.5)'; c.beginPath(); c.moveTo(ax + G - 4, ay); c.lineTo(ax + G - 13, ay - 6); c.lineTo(ax + G - 13, ay + 6); c.closePath(); c.fill();
        const p = (now * 0.9 + i * 0.2) % 1;
        c.fillStyle = up ? '#ffd98a' : '#e0e6ec'; c.beginPath(); c.arc(ax + p * (G - 12), ay, 3.5, 0, Math.PI * 2); c.fill();
        c.restore();
      }
    });
    const cx = (i) => boxes[i][0] + W / 2, cy = boxes[0][1] + H / 2;
    // 1 the state: the mouse
    if (on(0) > 0.01) {
      c.save(); c.globalAlpha = a * on(0);
      const im = figImage(up ? 'mouse_run' : 'mouse_rest');
      if (im) { const w = 168, hh = w * im.naturalHeight / im.naturalWidth; const bob = up ? Math.sin(now * 17) * 3 : 0; c.drawImage(im, cx(0) - w / 2, cy - hh / 2 - 22 + bob, w, hh); }
      c.font = "700 22px 'InterDeck', sans-serif"; c.fillStyle = '#eef2f6'; c.textAlign = 'center'; c.fillText(up ? 'Arousal' : 'Rest', cx(0), cy + 72);
      c.restore();
    }
    // 2 acetylcholine: a flood of particles into the receptor, or almost none
    if (on(1) > 0.01) {
      c.save(); c.globalAlpha = a * on(1);
      const n = up ? 46 : 4;
      for (let j = 0; j < n; j++) {
        const s = (j * 0.618 + now * (0.35 + (j % 5) * 0.05)) % 1;
        const px = boxes[1][0] + 24 + s * (W - 48), py = cy - 40 + Math.sin(j * 7.1 + now * 2) * 46;
        c.fillStyle = ACH; c.globalAlpha = a * on(1) * (0.45 + 0.55 * Math.sin(s * Math.PI));
        c.beginPath(); c.arc(px, py, 4, 0, Math.PI * 2); c.fill();
      }
      c.globalAlpha = a * on(1);
      c.font = "700 22px 'InterDeck', sans-serif"; c.fillStyle = up ? '#d9b8ff' : '#8b95a1'; c.textAlign = 'center';
      c.fillText(up ? 'ACh flood' : 'No ACh', cx(1), cy + 72);
      c.font = "500 15px 'InterDeck', sans-serif"; c.fillStyle = 'rgba(220,228,236,0.6)'; c.fillText('acetylcholine', cx(1), cy + 94);
      c.restore();
    }
    // 3 the TORO cell: silenced, or firing
    if (on(2) > 0.01) {
      c.save(); c.globalAlpha = a * on(2);
      const X = cx(2), Y = cy - 22;
      const firing = !up;
      const pulse = firing ? 0.5 + 0.5 * Math.sin(now * 14) : 0;
      c.strokeStyle = firing ? TORO : '#5b6470'; c.lineWidth = 3; c.lineCap = 'round';
      [[-40, -46], [36, -50], [-48, 22], [44, 28], [0, 58]].forEach(([dx, dy]) => { c.beginPath(); c.moveTo(X, Y); c.quadraticCurveTo(X + dx * 0.4, Y + dy * 0.7, X + dx, Y + dy); c.stroke(); });
      if (firing) { c.shadowColor = TORO; c.shadowBlur = 18 + 16 * pulse; }
      c.fillStyle = firing ? TORO : '#3a424c'; c.beginPath(); c.arc(X, Y, 17 + 2 * pulse, 0, Math.PI * 2); c.fill();
      c.shadowBlur = 0;
      if (!firing) { c.strokeStyle = '#ff6a6a'; c.lineWidth = 5; c.beginPath(); c.moveTo(X - 13, Y - 13); c.lineTo(X + 13, Y + 13); c.moveTo(X + 13, Y - 13); c.lineTo(X - 13, Y + 13); c.stroke(); }
      else {
        // its spikes, as ticks
        for (let j = 0; j < 9; j++) { const ph = (now * 2.3 + j * 0.113) % 1; const x = boxes[2][0] + 24 + j * 18; if (ph < 0.5) { c.fillStyle = TORO; c.fillRect(x, Y + 64, 3, 16); } }
      }
      c.font = "700 22px 'InterDeck', sans-serif"; c.fillStyle = firing ? '#ffb08f' : '#8b95a1'; c.textAlign = 'center';
      c.fillText(firing ? 'TORO on' : 'TORO off', X, cy + 72 + (firing ? 22 : 0));
      c.restore();
    }
    // 4 the rhythm: theta, or ripples
    if (on(3) > 0.01) {
      c.save(); c.globalAlpha = a * on(3);
      const x0 = boxes[3][0] + 16, x1 = boxes[3][0] + W - 16, Y = cy - 22;
      c.beginPath();
      for (let x = x0; x <= x1; x++) {
        const u = (x - x0) / (x1 - x0), tt2 = now * 1.0 - (1 - u) * 1.2;
        let v;
        if (up) v = Math.sin(tt2 * 2 * Math.PI * 7.8) * 22 + Math.sin(tt2 * 2 * Math.PI * 60) * 3;
        else {
          const ph = ((tt2 % 1.1) + 1.1) % 1.1, d = ph - 0.55;
          v = -Math.exp(-d * d / 0.003) * 26 + Math.sin(tt2 * 2 * Math.PI * 170) * Math.exp(-d * d / 0.0012) * 14 + Math.sin(tt2 * 97) * 1.5;
        }
        if (x === x0) c.moveTo(x, Y - v); else c.lineTo(x, Y - v);
      }
      c.strokeStyle = up ? THETA : '#e4e8ee'; c.lineWidth = 2.2; c.stroke();
      c.font = "700 22px 'InterDeck', sans-serif"; c.fillStyle = up ? '#ffd98a' : '#e4e8ee'; c.textAlign = 'center';
      c.fillText(up ? 'Theta' : 'SPW-R', cx(3), cy + 72);
      c.restore();
    }
    c.restore();
  },
};
