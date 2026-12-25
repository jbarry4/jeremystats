/* 02 Where the probe listens: the three offline spikes, from the whole brain
   down to the layers, and where each one comes from.

   One model throughout and nothing fades from one view of it to another (the
   rule from the seizure film): the brain turns, a probe goes in, a coronal cut
   sweeps from the front to the probe's plane, the camera glides square onto
   the cut face and hands over to the section. On the section: the layers the
   paper names (so, sp, sr, slm, oml, mml, iml, gcl, hil), the cells in them,
   then each event: where it comes from (the entorhinal cortex, in 3D, for the
   dentate spikes) and the layer where its current sinks, beside the paper's own
   mean profile (Fig. 1b), lined up by depth. */
import { D, h, overlay, title, el, rv, showBeats, Fig, clamp, ease, smooth, fade, span, lerp } from './kit.js';
import { S3, W3, lookCam, yaw, lerpCam, camAt, camOnSection, setSlice, cutAt, view, level, probe, paint, resetPaint, resetMemo,
  FRONT, proj, lamColor, lamKeyAt, column, cellShape, drawNeuron, drawRegion, regionCentre, PATHS, planeCentre, text, pin, hex, rgba, crowdKind } from '../stage.js';
import { rr } from '../fig.js';

const AP = 7200, ML = 7100;
const K = 2.6;                                 // um per talk pixel on the section
const X0 = 700, Y0 = 560, DV0 = 2050;          // the probe at x = 700; DV 2050 at y = 560
const FR = { C: [AP, DV0 + (1080 / 2 - Y0) * K, ML + (-1) * (1920 / 2 - X0) * K], k: K };
const secX = (ml) => X0 - (ml - ML) / K;
const secY = (dv) => Y0 + (dv - DV0) / K;
const secPx = (ap, dv, ml) => [secX(ml), secY(dv), 0];
const BRAIN_C = [0, 0.25, 0.35], BRAIN_DIR = [0.46, 0.76, 0.48];
const SHOT = {
  brain: () => lookCam(BRAIN_C, yaw(BRAIN_DIR, 8), 21.5, 0, 0.2),
  probe: () => lookCam(W3(AP + 900, 2300, ML - 300), [0.62, 0.55, -0.6], 12, -0.6, 0.35),
  section: () => camOnSection(FR),
  side: () => lookCam([2.7, 1.0, 2.2], [0.85, 0.2, -0.5], 11, -1.3, 0.1),
};
const SINK = '#d646c4', SRC = '#5ac878';
const LAYERS = [['so', 'ca1so'], ['sp', 'ca1sp'], ['sr', 'ca1sr'], ['slm', 'ca1slm'], ['oml', 'oml1'], ['mml', 'mml1'], ['iml', 'iml1'], ['gcl', 'gcl1'], ['hil', 'hil']];
// Fig. 1b (fig1ab): each profile's crop and the rows of its 'so' and 'hil' labels (the picture's own units)
const PROF = {
  spw: { view: [0.665, 0.058, 0.915, 0.305], so: 0.099, hil: 0.326, sink: [0.728, 0.146, 0.985, 0.19], extra: [0.728, 0.112, 0.985, 0.14], col: '#9aa3ad', hide: [] },
  ds1: { view: [0.665, 0.308, 0.915, 0.555], so: 0.347, hil: 0.575, sink: [0.728, 0.455, 0.985, 0.492], col: '#f2636d', hide: [[0.672, 0.309, 0.727, 0.338]] },
  ds2: { view: [0.665, 0.557, 0.915, 0.835], so: 0.595, hil: 0.821, sink: [0.728, 0.729, 0.985, 0.762], col: '#21bdb3', hide: [[0.672, 0.558, 0.727, 0.588]] },
};
const EV = { spw: 'SPW-R', ds1: 'DS1', ds2: 'DS2' };
const PERIOD = 2.8;
const evEnv = (t, t0) => { if (t < t0) return 0; const p = ((t - t0) % PERIOD); return Math.exp(-Math.pow((p - 0.45) / 0.2, 2)); };

/* the beats: what is on screen when each one ends */
const B = [
  { key: 'brain', mode: '3d' }, { key: 'probe', mode: '3d' }, { key: 'cut', mode: 'slice' }, { key: 'layers', mode: 'slice' },
  { key: 'cells', mode: 'slice' }, { key: 'pyr', mode: 'slice' }, { key: 'spw', mode: 'slice' },
  { key: 'ds1src', mode: '3d' }, { key: 'ds1', mode: 'slice' }, { key: 'ds2src', mode: '3d' }, { key: 'ds2', mode: 'slice' }, { key: 'all', mode: 'slice' },
];

export const whereScene = {
  id: 'where', section: 'Three offline spikes', name: 'Where the probe listens (3D)', beats: B.length, uses3d: true,
  needsAtlas: (b) => b >= 1,
  /* when, after a forward click, the build looks its best (for its still picture) */
  stillAt(b) { const k = B[b].key; return k === 'spw' ? 6.85 : (k === 'ds1' || k === 'ds2') ? 6.15 : (k === 'ds1src' || k === 'ds2src') ? 5.1 : k === 'cut' ? 5.5 : 4.5; },
  mount(root) {
    overlay(this);
    this.tEl = title(root, { num: '02', kicker: 'Not all spikes are created equal', title: 'Where the probe listens' });
    this.cards = {};
    for (const k of Object.keys(PROF)) this.cards[k] = new Fig(root, 'fig1ab', { radius: 10 });
    // the words
    const cap = (b, u, html, style) => { const e = el('div', 'abs card', html, Object.assign({ width: '520px' }, style)); e.dataset.b = b; e.dataset.u = u; rv(e); root.appendChild(e); return e; };
    const L = { left: '96px', top: '820px' };
    cap(0, 1, '<div class="kicker">The atlas</div><div class="mid">A mouse brain, its hippocampus in colour</div><div class="xs" style="margin-top:8px">Allen Mouse Brain Common Coordinate Framework (CCFv3)</div>', L);
    cap(1, 2, '<div class="kicker">Fig. 1a</div><div class="mid">Silicon probes go down through dorsal CA1 and the dentate gyrus</div>', L);
    cap(2, 3, '<div class="kicker">A coronal slice</div><div class="mid">Cut at the probe: the real Allen Nissl, the layers tinted</div>', { left: '1290px', top: '300px', width: '578px' });
    const R = { left: '1290px', top: '300px', width: '578px' };
    cap(3, 4, '<div class="kicker">The layers of Fig. 1b</div><div class="mid">Each contact hears its own layer, from oriens down to the hilus</div><div class="xs" style="margin-top:10px">so oriens · sp pyramidale · sr radiatum · slm lacunosum-moleculare · oml / mml / iml outer, middle, inner molecular · gcl granule cells · hil hilus</div>', R);
    cap(4, 5, '<div class="kicker">The cells</div><div class="mid">One soma per cell, at the atlas’s density; real traced neurons in their layers</div><div class="xs" style="margin-top:8px">MouseLight AA0306 (CA1), AA0307 (CA3), AA0573 (granule cell)</div>', R);
    cap(5, 6, '<div class="kicker c-pyr">Pyramidal cells</div><div class="mid">CA1’s principal cells, packed in stratum pyramidale (sp): the hippocampus’s main output</div>', R);
    this.evText = {};
    const evCard = (k, b, u, kick, body, sub) => {
      const e = el('div', 'abs card', `<div class="kicker" style="color:${PROF[k].col}">${kick}</div><div class="mid">${body}</div>${sub ? `<div class="xs" style="margin-top:8px">${sub}</div>` : ''}`,
        { left: '1290px', top: '760px', width: '578px' });
      e.dataset.b = b; e.dataset.u = u; rv(e); root.appendChild(e); return e;
    };
    evCard('spw', 6, 7, 'SPW-R · offline replay', 'CA3 bursts → Schaffer collaterals → a <b style="color:' + SINK + '">sink in radiatum</b>, a ripple in the pyramidal layer', 'Internal memory consolidation (offline)');
    evCard('ds1', 7, 8, 'DS1 · its source', '<b class="c-lec">Lateral entorhinal cortex</b>, layer II, fires together: the lateral perforant path', 'Objects and context. MouseLight AA1047’s real axon, traced through the whole brain (Winnubst 2019)');
    evCard('ds1', 8, 9, 'DS1 · what the probe sees', 'A <b style="color:' + SINK + '">sink in the outer molecular layer</b> (oml), in both blades', 'Processing objects and context (LEC input)');
    evCard('ds2', 9, 10, 'DS2 · its source', '<b class="c-mec">Medial entorhinal cortex</b>, layer II: the medial perforant path', 'Spatial coordinates and arousal. A real MEC stellate cell (Huang 2024); its path is drawn along the atlas (no traced MEC II axon exists)');
    evCard('ds2', 10, 11, 'DS2 · what the probe sees', 'A <b style="color:' + SINK + '">sink in the middle molecular layer</b> (mml)', 'Spatial coordinates and arousal (MEC input)');
    const sum = el('div', 'abs card', '<div class="kicker c-gold">Not all spikes are created equal</div><div class="mid">Three events, three inputs, three layers: one probe tells them apart by <b>where</b> the current sinks</div>',
      { left: '1290px', top: '640px', width: '578px' });
    sum.dataset.b = 11; rv(sum); root.appendChild(sum);
    this.t0 = 0;
  },
  enter(b, dir) {
    if (!S3.ok) return;
    resetMemo(); resetPaint();
    S3.st.setDarkNow(1);
    S3.st.glowBrain(null);
    this.cells = null;
  },
  leave() {
    if (!S3.ok) return;
    probe(null); resetPaint(); S3.st.setHeat(null);
    for (const k of ['lpp', 'mpp', 'sc']) S3.st.setPath(k, null);
    if (S3.st.cellKeys) S3.st.cellKeys().forEach((k) => S3.st.setVisible('cells', k, true));
    view('3d'); cutAt(null); level('brain');
  },
  beat(b, dir) {
    showBeats(this.root, b, dir > 0);
    this.b = b; this.dir = dir;
    this.paths = false;
    // the profile cards: each one sits beside the probe, its so and hil rows on the layers they name
    const key = B[b].key;
    const show = { spw: ['spw', 'all'].includes(key), ds1: ['ds1', 'all'].includes(key), ds2: ['ds2', 'all'].includes(key) };
    for (const k of Object.keys(PROF)) {
      const P = PROF[k], f = this.cards[k];
      const st = Object.assign(this.cardAt(P), { spots: [{ r: P.sink, c: P.col }].concat(P.extra ? [{ r: P.extra, c: P.col }] : []), dim: 0.55, op: show[k] && key !== 'all' ? 1 : 0,
        marks: P.hide.map((r, i) => ({ id: 'hide' + i, t: 'box', r, fill: '#ffffff', glow: false, round: 0, under: true })) });
      f.set(st, dir > 0 ? 0.9 : 0);
    }
  },
  cardAt(P) {
    const iw = 2035, ih = 1417;
    const ySo = secY(1480), yHil = secY(2430);
    const sc = (yHil - ySo) / ((P.hil - P.so) * ih);
    const y = ySo - (P.so - P.view[1]) * ih * sc;
    const w = (P.view[2] - P.view[0]) * iw * sc, hh = (P.view[3] - P.view[1]) * ih * sc;
    return { box: [1290, y, w, hh], view: P.view, align: 'tl' };
  },
  /* ---------------------------------------------------------------- the clock */
  frame(t, dt, now) {
    if (!S3.ok) return;
    const st = S3.st;
    const b = this.b, k = B[b].key;
    const T = Math.min(t, 60);
    const full = S3.full;
    // camera, cut, view and probe, per beat
    let cam = null, mode = B[b].mode, cut = null, probeU = 1, ribbon = 0, lvl = 'brain';
    const sec = SHOT.section();
    if (k === 'brain') { cam = SHOT.brain(); probeU = 0; }
    else if (k === 'probe') { cam = lerpCam(SHOT.brain(), SHOT.probe(), ease(T / 2.6)); probeU = ease((T - 0.8) / 2.6); }
    else if (k === 'cut') {
      cut = lerp(FRONT, AP, ease((T - 0.2) / 2.6));
      const u = ease((T - 1.6) / 2.4);
      cam = lerpCam(SHOT.probe(), sec, u);
      ribbon = smooth((T - 3.4) / 0.6);
      mode = T >= 4.05 ? 'slice' : '3d';
      lvl = 'brain';
    } else if (k === 'ds1src' || k === 'ds2src') {
      cut = AP; lvl = 'hpf';
      const back = this.dir < 0 && t === Infinity;
      cam = lerpCam(sec, SHOT.side(), ease((T - 0.15) / 2.6));
      mode = '3d';
      if (back) cam = SHOT.side();
    } else if ((k === 'ds1' || k === 'ds2') && this.dir > 0) {
      // from the side, back square onto the face, then the section
      cut = AP; lvl = 'hpf';
      const u = ease(T / 2.4);
      cam = lerpCam(SHOT.side(), sec, u);
      mode = T >= 2.45 ? 'slice' : '3d';
    } else { mode = 'slice'; }
    this.mode = mode;
    if (!full && mode === 'slice') mode = '3d';
    if (mode === '3d') {
      view('3d');
      level(lvl);
      cutAt(cut);
      if (cam) camAt(cam); else camAt(sec);
    } else {
      view('slice');
      setSlice(FR);
    }
    // the probe: in 3D until the section takes over; the section draws its own
    if (mode === '3d' && full && (k === 'probe' || k === 'cut')) {
      const pitch = (2800 - 1400) / 63, tipF = 2800 + 40;
      const tipDv = lerp(-900, tipF, probeU);
      const pr = { tip: [AP, tipDv, ML], dir: [0, 1, 0], contacts: 64, pitch, first: 40, length: tipDv + 1700 };
      if (ribbon > 0) { pr.ribbon = Array.from({ length: 64 }, (_, i) => { const kk = lamKeyAt(AP, tipF - 40 - i * pitch, ML); return kk ? lamColor(kk) : '#777777'; }); pr.ribbonAlpha = Math.round(ribbon * 10) / 10; }
      probe(pr);
    } else probe(null);
    // the 3D sources: the entorhinal cortex glows, its bundle carries the volley
    if (full) {
      const src = k === 'ds1src' ? 'ENTl' : k === 'ds2src' ? 'ENTm' : null;
      if (src) {
        const e = evEnv(T, 1.6);
        const heat = {}; heat[src] = 0.35 + 0.65 * smooth(T / 1.2) * (0.55 + 0.45 * e);
        st.setHeat(heat, src === 'ENTl' ? '#9e9ff0' : '#5f8fff');
        const pk = src === 'ENTl' ? 'lpp' : 'mpp';
        if (!this.paths || this.pathKey !== pk) {
          for (const q of ['lpp', 'mpp', 'sc']) st.setPath(q, null);
          if (PATHS[pk]) st.setPath(pk, PATHS[pk], src === 'ENTl' ? '#b9b6ff' : '#7fb0ff', true);
          this.paths = true; this.pathKey = pk;
          const keep = src === 'ENTl' ? ['fan', 'gc'] : ['stel', 'gc'];
          st.cellKeys().forEach((c) => st.setVisible('cells', c, keep.includes(c)));
          this.lastPulse = -1;
        }
        const n = Math.floor((T - 1.6) / PERIOD);
        if (T > 1.6 && n !== this.lastPulse) {
          this.lastPulse = n;
          st.pulsePath(pk, 1500);
          st.pulseCell(src === 'ENTl' ? 'fan' : 'stel', 1500);
          const end = PATHS[pk] && PATHS[pk][PATHS[pk].length - 1];
          if (end) setTimeout(() => { if (this.b === b) st.flareAt(W3(end[0], end[1], end[2]), SINK, 900); }, 1200);
        }
      } else {
        if (this.paths) { for (const q of ['lpp', 'mpp', 'sc']) st.setPath(q, null); this.paths = false; }
        st.setHeat(null);
        // on the section the cells are drawn in 2D: the 3D tubes that cross the plane step aside
        const vis = mode !== 'slice';
        if (this.cellVis !== vis) { this.cellVis = vis; st.cellKeys().forEach((c) => st.setVisible('cells', c, vis)); }
      }
      if (src) this.cellVis = null;
      // the crowd of somata comes in with the cells
      const ci = B.findIndex((x) => x.key === 'cells');
      st.setCrowdK(b < ci ? 0 : b === ci && this.dir > 0 ? 2.4 * smooth((T - 0.2) / 1.4) : 2.4);
      const gk = crowdKind('gc');
      if (k === 'pyr' && gk >= 0) st.fadeCrowd(gk, 1 - 0.7 * smooth(T / 0.8)); else st.fadeCrowd(null);
      // the section's paint
      const lit = [], pul = [];
      const sinks = { spw: [['ca1sr', SINK]], ds1: [['oml1', SINK], ['oml2', SINK]], ds2: [['mml1', SINK], ['mml2', SINK]] };
      const srcs = { spw: [['ca1sp', SRC], ['ca1so', SRC]], ds1: [['mml1', SRC], ['mml2', SRC], ['gcl1', SRC], ['gcl2', SRC]], ds2: [['oml1', SRC], ['oml2', SRC], ['gcl1', SRC], ['gcl2', SRC]] };
      if (k === 'pyr') lit.push(['ca1sp', '#b6ee7c', 0.75 * smooth(T / 0.8)]);
      const evk = k === 'spw' ? 'spw' : k === 'ds1' ? 'ds1' : k === 'ds2' ? 'ds2' : null;
      let beat = null;
      if (evk) {
        const t0 = this.dir > 0 ? (evk === 'spw' ? 0.8 : 2.9) : 0.3;
        const e = evEnv(T, t0);
        for (const [l, c] of sinks[evk]) pul.push([l, c, 0.9]);
        for (const [l, c] of srcs[evk]) pul.push([l, c, 0.55]);
        beat = 0.12 + 0.88 * e;
        if (evk === 'spw') beat *= 0.75 + 0.25 * Math.sin(now * 2 * Math.PI * 11);    // the ripple's shimmer
        this.env = e;
      } else this.env = 0;
      if (k === 'all') { for (const [l, c, al] of [['ca1sr', '#aab3bd', 0.32], ['oml1', '#f2636d', 0.6], ['oml2', '#f2636d', 0.6], ['mml1', '#21bdb3', 0.6], ['mml2', '#21bdb3', 0.6]]) lit.push([l, c, al]); }
      if (mode === 'slice') paint({ lit, pulse: pul, dim: !!(evk || k === 'pyr' || k === 'all'), beat });
      else paint({});
    }
  },
  /* ---------------------------------------------------------------- the drawing over the stage */
  post(c, t, now) {
    if (!S3.ok || !S3.full) return;
    const b = this.b, k = B[b].key, T = Math.min(t, 60);
    if (this.mode === 'slice') {
      const fresh = (from) => (this.dir > 0 && B.findIndex((x) => x.key === from) === b ? smooth((T - (from === 'cut' ? 4.1 : from === 'ds1' || from === 'ds2' ? 2.5 : 0.1)) / 0.7) : 1);
      const aSh = k === 'cut' ? smooth((T - 4.1) / 0.6) : fresh(k);
      this.shank(c, aSh, b >= 3 ? (k === 'layers' ? smooth(T / 0.8) : 1) : 0);
      if (b >= 4) this.drawCells(c, k === 'cells' && this.dir > 0 ? T : 99, k, fresh(k));
      if (k === 'spw') this.schaffer(c, T, now);
      if (k === 'all') {
        const a = this.dir > 0 ? smooth(T / 0.8) : 1;
        const col = column(AP, ML, 1350, 2560, 5);
        const tag = (key, name, colr, sub, dy) => { const z = col[key]; if (!z) return; const y = secY((z[0] + z[1]) / 2); pin(c, X0 + 6, y, name, { alpha: a, color: colr, dx: 120, dy: dy, size: 26, sub }); };
        tag('ca1sr', 'SPW-R', '#c3c9d1', 'sink in radiatum', -40);
        tag('oml1', 'DS1', '#ff8189', 'sink in the outer molecular layer', -10);
        tag('mml1', 'DS2', '#4fd6cb', 'sink in the middle molecular layer', 34);
      }
    } else if (k === 'ds1src' || k === 'ds2src') {
      const a = smooth((T - 1.0) / 0.8);
      const lec = k === 'ds1src';
      drawRegion(c, lec ? 'lec' : 'mec', lec ? '#a9a9ff' : '#76a6ff', a, { fill: 0.12, cut: AP });
      drawRegion(c, 'dg', '#f0868d', a * 0.9, { fill: 0.05, cut: AP });
      const ctr = regionCentre(lec ? 'lec' : 'mec'), p = proj(ctr), dg = proj(regionCentre('dg'));
      if (p[2] < 1) pin(c, p[0], p[1], lec ? 'Lateral entorhinal cortex' : 'Medial entorhinal cortex', { alpha: a, color: lec ? '#b9b9ff' : '#8fb4ff', dx: 80, dy: 90, size: 26, sub: 'layer II fires together' });
      if (dg[2] < 1) pin(c, dg[0], dg[1], 'Dentate gyrus', { alpha: a, color: '#ffb0b5', dx: -90, dy: -80, size: 24 });
    } else if (k === 'brain') {
      const a = this.dir > 0 ? smooth((T - 0.6) / 0.8) : 1;
      const p = proj(W3(AP + 800, 2300, ML + 400));
      if (p[2] < 1) pin(c, p[0], p[1], 'Hippocampus', { alpha: a, color: '#ffd27f', dx: 70, dy: -80, size: 24 });
    }
  },
  /* the probe on the section, with the paper's layer names beside it */
  shank(c, a, names) {
    if (a <= 0.01) return;
    const x = X0, top = secY(1150), tip = secY(2900);
    c.save(); c.globalAlpha = a; c.lineCap = 'round';
    c.strokeStyle = 'rgba(3,5,8,0.7)'; c.lineWidth = 8; c.beginPath(); c.moveTo(x, top); c.lineTo(x, tip - 8); c.stroke();
    c.strokeStyle = 'rgba(226,232,238,0.95)'; c.lineWidth = 3.4; c.beginPath(); c.moveTo(x, top); c.lineTo(x, tip - 8); c.stroke();
    c.fillStyle = 'rgba(226,232,238,0.95)'; c.beginPath(); c.moveTo(x - 4.5, tip - 10); c.lineTo(x, tip + 3); c.lineTo(x + 4.5, tip - 10); c.closePath(); c.fill();
    c.fillStyle = '#f2c14e';
    for (let i = 0; i < 64; i++) { const y = lerp(secY(1400), secY(2800), i / 63); c.fillRect(x - 1.8, y - 0.9, 3.6, 1.8); }
    if (names > 0.01) {
      const col = column(AP, ML, 1350, 2560, 5);
      c.globalAlpha = a * names;
      let lastY = -1e9;
      LAYERS.forEach(([nm, key]) => {
        const z = col[key]; if (!z) return;
        const y0 = secY(z[0]), y1 = secY(z[1]);
        let ym = (y0 + y1) / 2;
        ym = Math.max(ym, lastY + 25); lastY = ym;
        c.fillStyle = lamColor(key); c.fillRect(x - 16, y0 + 1, 5, Math.max(2, y1 - y0 - 2));
        c.strokeStyle = 'rgba(220,228,235,0.45)'; c.lineWidth = 1;
        c.beginPath(); c.moveTo(x - 18, (y0 + y1) / 2); c.bezierCurveTo(x - 30, (y0 + y1) / 2, x - 38, ym, x - 46, ym); c.stroke();
        text(c, nm, x - 52, ym, { size: 21, w: 700, align: 'right', color: lamColor(key) });
      });
    }
    c.restore();
  },
  /* real neurons, drawn into their layers on the section (the film's way) */
  drawCells(c, T, k, a0) {
    if (!this.cells) {
      const mid = (key) => { const z = column(AP, ML, 1350, 2900, 5)[key]; return z ? (z[0] + z[1]) / 2 : null; };
      const put = (key, lay, dml, want, mirror) => {
        const sh = cellShape(key); if (!sh) return null;
        const mlT = ML + dml;
        const dv = (() => { const zz = column(AP, mlT, 1300, 3200, 5)[lay]; return zz ? (zz[0] + zz[1]) / 2 : mid(lay); })();
        if (dv == null) return null;
        const rot = Math.atan2(want[1], want[0]) - (mirror ? -sh.dendDir : sh.dendDir);
        return { sh, dv, ml: mlT, rot, mirror };
      };
      const ca3c = planeCentre(['ca3sp'], AP, [2600, ML + 1500]);
      this.cells = {
        ca1: [put('ca1', 'ca1sp', -520, [1, 0]), put('ca1', 'ca1sp', 300, [1, 0], true)].filter(Boolean),
        gc: [put('gc', 'gcl1', -380, [-1, 0], false), put('gc', 'gcl1', 220, [-1, 0], true), put('gc', 'gcl2', -300, [1, 0], true)].filter(Boolean),
        ca3: ca3c ? (() => { const sh = cellShape('ca3'); return sh ? { sh, dv: ca3c[1], ml: ca3c[2], rot: Math.atan2(2300 - ca3c[1], ML + 300 - ca3c[2]) - sh.dendDir, mirror: false } : null; })() : null,
      };
    }
    const L = this.cells, grow = (t0, dur, sh) => ease((T - t0) / dur) * sh.dMax * 1.02;
    const focusPyr = k === 'pyr', ev = ['spw', 'ds1', 'ds2', 'all'].includes(k);
    const kGc = (focusPyr ? 0.35 : 1) * (ev ? 0.55 : 1), kPy = ev ? (k === 'spw' ? 1 : 0.55) : 1;
    const o = (sh, t0, al, extra) => Object.assign({ alpha: al * smooth((T - t0) / 0.5), reveal: grow(t0, 2.0, sh), revealA: 0, px: secPx }, extra || {});
    L.gc.forEach((x, i) => drawNeuron(c, x.sh, AP, x.dv, x.ml, x.rot, '#f0868d', o(x.sh, 0.2 + i * 0.25, a0 * kGc, { mirror: x.mirror, px: secPx })));
    L.ca1.forEach((x, i) => drawNeuron(c, x.sh, AP, x.dv, x.ml, x.rot, '#a6d86b', o(x.sh, 0.9 + i * 0.3, a0 * kPy, { mirror: x.mirror, px: secPx, flash: focusPyr ? 0.4 + 0.3 * Math.sin(performance.now() / 300) : 0 })));
    if (L.ca3) drawNeuron(c, L.ca3.sh, AP, L.ca3.dv, L.ca3.ml, L.ca3.rot, '#5cc6bd', o(L.ca3.sh, 1.5, a0 * (k === 'spw' ? 1 : ev ? 0.5 : 1), { px: secPx }));
    const nA = (t0) => a0 * smooth((T - t0 - 0.8) / 0.6);
    if (L.ca1[0]) { const q = secPx(AP, L.ca1[0].dv, L.ca1[0].ml); pin(c, q[0], q[1], 'CA1 pyramidal cells', { alpha: nA(0.9) * (ev && k !== 'spw' ? 0.5 : 1), color: '#b6ee7c', dx: 130, dy: -64, size: 22 }); }
    if (L.gc[0]) { const q = secPx(AP, L.gc[0].dv, L.gc[0].ml); pin(c, q[0], q[1], 'Granule cells', { alpha: nA(0.2) * kGc, color: '#ffb0b5', dx: 170, dy: 96, size: 22 }); }
    if (L.ca3) { const q = secPx(AP, L.ca3.dv, L.ca3.ml); pin(c, q[0], q[1], 'CA3', { alpha: nA(1.5) * (k === 'spw' ? 1 : ev ? 0.5 : 1), color: '#5fd8cc', dx: -70, dy: 60, size: 22 }); }
  },
  /* SPW-R: a burst in CA3 sweeps along the Schaffer collaterals into CA1 radiatum */
  schaffer(c, T, now) {
    const L = this.cells;
    if (!L || !L.ca3 || !L.ca1[0]) return;
    const a = smooth((T - 0.3) / 0.6);
    if (!this.scPath) {
      // the middle of radiatum at a few points from the CA3 end toward the probe
      const pts = [secPx(AP, L.ca3.dv, L.ca3.ml)];
      for (const dml of [1250, 1000, 750, 500, 250, 0, -200]) {
        const z = column(AP, ML + dml, 1300, 3400, 10)['ca1sr'] || column(AP, ML + dml, 1300, 3400, 10)['ca3sr'];
        if (z) pts.push(secPx(AP, (z[0] + z[1]) / 2, ML + dml));
      }
      this.scPath = pts;
    }
    const P = this.scPath;
    if (P.length < 2) return;
    const seg = [], L2 = [0];
    for (let i = 1; i < P.length; i++) { const l = Math.hypot(P[i][0] - P[i - 1][0], P[i][1] - P[i - 1][1]); seg.push(l); L2.push(L2[i - 1] + l); }
    const at = (d) => { let i = 1; while (i < P.length - 1 && L2[i] < d) i++; const f = clamp((d - L2[i - 1]) / Math.max(1e-6, seg[i - 1]), 0, 1); return [lerp(P[i - 1][0], P[i][0], f), lerp(P[i - 1][1], P[i][1], f)]; };
    c.save(); c.globalAlpha = a; c.lineCap = 'round'; c.lineJoin = 'round';
    c.strokeStyle = 'rgba(4,6,9,0.6)'; c.lineWidth = 7; c.beginPath(); P.forEach((p, i) => (i ? c.lineTo(p[0], p[1]) : c.moveTo(p[0], p[1]))); c.stroke();
    c.strokeStyle = 'rgba(110,220,208,0.85)'; c.lineWidth = 3; c.beginPath(); P.forEach((p, i) => (i ? c.lineTo(p[0], p[1]) : c.moveTo(p[0], p[1]))); c.stroke();
    const tot = L2[L2.length - 1], e = P[P.length - 1], d0 = P[P.length - 2];
    const ang = Math.atan2(e[1] - d0[1], e[0] - d0[0]);
    c.fillStyle = 'rgba(110,220,208,0.95)'; c.beginPath(); c.moveTo(e[0] + Math.cos(ang) * 10, e[1] + Math.sin(ang) * 10);
    c.lineTo(e[0] + Math.cos(ang + 2.5) * 12, e[1] + Math.sin(ang + 2.5) * 12); c.lineTo(e[0] + Math.cos(ang - 2.5) * 12, e[1] + Math.sin(ang - 2.5) * 12); c.closePath(); c.fill();
    // the volley, every period
    const tp = ((T - 0.4) % PERIOD + PERIOD) % PERIOD;
    if (T > 0.4 && tp < 0.55) {
      c.globalCompositeOperation = 'lighter';
      for (let j = 0; j < 7; j++) {
        const q = at(clamp(tp / 0.5 - j * 0.035, 0, 1) * tot);
        c.fillStyle = `rgba(210,255,248,${0.95 - j * 0.12})`; c.beginPath(); c.arc(q[0], q[1], 7 - j * 0.8, 0, Math.PI * 2); c.fill();
      }
      c.globalCompositeOperation = 'source-over';
    }
    const m = at(tot * 0.42);
    text(c, 'Schaffer collaterals', m[0], m[1] - 26, { size: 20, w: 680, color: '#8eeee3', align: 'center' });
    c.restore();
  },
};
