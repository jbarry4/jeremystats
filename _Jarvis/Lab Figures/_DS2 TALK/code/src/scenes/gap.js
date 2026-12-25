/* 01 The online vs. offline gap: theta and sharp-wave ripples, live. */
import { overlay, title, el, fade, smooth, rv, show, showBeats, figImg } from './kit.js';
import { drawLFP, csdLegend } from '../lfp.js';

export const gapScene = {
  id: 'gap', section: 'The question', name: 'The online vs. offline gap', beats: 5, uses3d: false,
  mount(root) {
    overlay(this);
    title(root, { num: '01', kicker: 'The question', title: 'The “online” vs. “offline” gap' });
    const head = (x, cls, k, t) => {
      const e = el('div', 'abs', `<div class="kicker ${cls}" style="letter-spacing:.2em">${k}</div><div style="font-size:40px;font-weight:720;letter-spacing:-.02em;margin-top:6px">${t}</div>`, { left: x + 'px', top: '200px' });
      root.appendChild(e); return e;
    };
    this.hl = head(230, 'c-gold', 'Online', 'Theta state');
    this.hr = head(1130, 'c-spw', 'Offline', 'Sharp-wave ripple');
    this.ml = figImg('mouse_run', { left: '620px', top: '178px', width: '236px' }, 'run');
    this.mr = figImg('mouse_rest', { left: '1500px', top: '200px', width: '250px' }, 'rest');
    root.appendChild(this.ml); root.appendChild(this.mr);
    this.cl = el('div', 'abs xs', 'Running, exploring: an 8 Hz rhythm sweeps every layer', { left: '230px', top: '782px' });
    this.cr = el('div', 'abs xs', 'Resting, sleeping: brief, fast bursts of replay', { left: '1130px', top: '782px' });
    root.appendChild(this.cl); root.appendChild(this.cr);
    this.sep = el('div', 'abs', '', { left: '958px', top: '220px', width: '1px', height: '520px', background: 'linear-gradient(180deg, rgba(255,255,255,0), rgba(255,255,255,0.18), rgba(255,255,255,0))' });
    root.appendChild(this.sep);
    // the cards
    const card = (x, w, k, t, cls, b) => {
      const e = el('div', 'abs claim' + (cls || ''), `<div class="k">${k}</div><div class="t" style="font-size:25px">${t}</div>`, { left: x + 'px', top: '812px', width: w + 'px' });
      e.dataset.b = b; rv(e); root.appendChild(e); return e;
    };
    card(96, 410, 'Well characterized', 'High arousal (<span class="c-gold">online</span>) and rest (<span class="c-spw">offline</span>) each have a signature.', '', 2);
    card(526, 420, 'The paradox', 'Offline, during ripples, the brain is disconnected from sensory input.', '', 2);
    card(966, 420, 'The missing gap', 'How does a resting brain <b>switch</b> back online, to check for threats or update where it is?', '', 3);
    card(1406, 418, 'The authors’ goal', 'Find the neural mechanism of the shift from <span class="c-spw">offline</span> to <span class="c-gold">online</span>.', ' core', 4);
    [this.hr, this.mr, this.cr].forEach((e) => { e.dataset.b = 1; rv(e, 'r'); });
    [this.hl, this.ml, this.cl].forEach((e) => { e.dataset.b = 0; rv(e, 'l'); });
    const note = el('div', 'abs xs', 'Schematic traces, drawn from the textbook laminar profiles of theta and sharp-wave ripples. CSD: sinks magenta, sources green, as in Fig. 1b.', { left: '96px', top: '1036px' });
    root.appendChild(note);
    this.start = [null, null];
  },
  enter(b, dir) { this.start = [null, null]; },
  beat(b, dir) {
    showBeats(this.root, b, dir > 0);
    const now = performance.now() / 1000;
    // a panel that just arrives flows in from empty; one that was there keeps flowing
    if (this.start[0] == null) this.start[0] = dir > 0 && b === 0 ? now : -1e9;
    if (b >= 1 && this.start[1] == null) this.start[1] = dir > 0 && b === 1 ? now : -1e9;
    if (b < 1) this.start[1] = null;
  },
  post(c, t, now) {
    const T = Math.min(t, 50);
    const aL = smooth(T / 0.6), aR = this.start[1] != null ? smooth((now - Math.max(this.start[1], now - 9)) / 0.6) : 0;
    const shrink = 1;   // the panels keep their size; the cards sit under them
    drawLFP(c, { x: 230, y: 330, w: 620, h: 380 * shrink, now, start: this.start[0], mode: 'theta', alpha: aL, win: 1.6 });
    if (this.start[1] != null) drawLFP(c, { x: 1130, y: 330, w: 620, h: 380 * shrink, now, start: this.start[1], mode: 'swr', alpha: aR, win: 1.6 });
    csdLegend(c, 1640, 136, aL * 0.9);
  },
};
