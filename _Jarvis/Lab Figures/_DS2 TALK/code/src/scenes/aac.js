/* 05 Meet the chandelier cells: a real CA1 axo-axonic cell (TF35, labelled in
   vivo; Forró et al. 2015) placed by Seahorse's rule beside a real CA1
   pyramidal cell (MouseLight AA0306), its cartridges on the pyramidal cell's
   axon initial segment. "You are here" in the brain, the cell itself, the
   choke point, the output it guards (CA1 -> subiculum -> entorhinal cortex ->
   neocortex), and the mute button. */
import { D, overlay, title, el, rv, showBeats, clamp, ease, smooth, fade, lerp, Fig } from './kit.js';
import { S3, W3, lookCam, yaw, lerpCam, camAt, cutAt, view, level, probe, paint, resetPaint, resetMemo, proj, pin, text, hpfW, hex, rgba, camUp, cellShape } from '../stage.js';

const BRAIN_C = [0, 0.25, 0.35], BRAIN_DIR = [0.46, 0.76, 0.48];
const AIS = [7812.1, 2661.1, 9103.2];
const AAC_COL = '#ff9b42', PYR_COL = '#a6d86b';
const CORTEX = [3.6, 2.9, 1.2];          // world mm: lateral (temporal/parietal) neocortex above the hippocampus
const B = ['here', 'cell', 'choke', 'output', 'flow', 'mute'];

export const aacScene = {
  id: 'aac', section: 'The gatekeepers', name: 'Meet the AACs (3D)', beats: B.length, uses3d: true, needsAtlas: true,
  stillAt(b) { return B[b] === 'mute' ? 7.0 : B[b] === 'output' ? 5.3 : B[b] === 'flow' ? 6.6 : 4.5; },
  mount(root) {
    overlay(this);
    this.tEl = title(root, { num: '05', kicker: 'The gatekeepers', title: 'Meet the <em>chandelier</em> cells' });
    this.sch = new Fig(root, 'aac_schematic', { radius: 12 });
    const R = { left: '1290px', top: '300px', width: '578px' };
    const card = (b, u, html, style) => { const e = el('div', 'abs card', html, Object.assign({}, R, style || {})); e.dataset.b = b; e.dataset.u = u; rv(e); root.appendChild(e); return e; };
    card(0, 1, '<div class="kicker c-gold">You are here</div><div class="mid">CA1, in the hippocampus: the paper imaged its axo-axonic cells through a window over dorsal CA1</div>');
    card(1, 2, '<div class="kicker c-aac">The identity</div><div class="mid">An inhibitory interneuron, famous for its <b class="c-aac">chandelier-like</b> axon: rows of “candles” along the pyramidal layer</div><div class="xs" style="margin-top:10px">A real tracing: rat CA1 axo-axonic cell TF35, recorded and filled in vivo (Forró et al., <i>Cereb Cortex</i> 2015; NeuroMorpho.Org). Placed in the mouse atlas by its layers, beside MouseLight’s CA1 pyramidal cell AA0306. New in Seahorse.</div>');
    card(2, 3, '<div class="kicker c-aac">The choke point</div><div class="mid">Its synapses sit on the <b>axon initial segment</b>, where the pyramidal cell’s spike begins: veto power over the output</div><div class="xs" style="margin-top:10px">One axo-axonic cell reaches over a thousand pyramidal cells</div>');
    card(3, 4, '<div class="kicker c-pyr">The main output</div><div class="mid">CA1 pyramidal cells broadcast the hippocampus’s navigation and memory signals (place cells)</div>');
    card(4, 5, '<div class="kicker c-pyr">Where the output goes</div><div class="mid">CA1 → subiculum → entorhinal cortex → the neocortex</div>');
    card(5, 6, '<div class="kicker c-aac">The mute button</div><div class="mid">When AACs fire, the spike stops at the initial segment: they decide when CA1 may <b>update its map</b> or <b>store a memory</b></div>');
    this.flow = el('div', 'abs', '', { left: '96px', top: '860px' }); root.appendChild(this.flow);
    this.lastAac = -1;
  },
  enter() {
    if (!S3.ok) return;
    resetMemo(); resetPaint();
    S3.st.setDarkNow(1);
    this.hpfShown = null;
  },
  leave() {
    if (!S3.ok) return;
    const st = S3.st;
    st.groups.hpf.visible = true;
    st.cellKeys().forEach((k) => st.setVisible('cells', k, true));
    st.setHeat(null); st.glowBrain(null); st.markArbor('aac1', null); st.clearBeacons();
    const c = st.cell('ca1'); if (c) { c.mesh.material.uniforms.pulseT.value = -1; c.mesh.material.uniforms.flash.value = 0; }
    st.setCut({ kind: 'none' }); resetMemo(); st.setCrowdK(1); st.showCrowd(true); resetPaint(); st.setCellColor('ca1', '#5f9e2f'); camUp(null);
    level('brain');
  },
  beat(b, dir) {
    showBeats(this.root, b, dir > 0);
    this.b = b; this.dir = dir; this.lastAac = -1; this.lastFlow = -1;
    // the paper's own drawing of the cell stays with us, small, in the corner
    const show = b >= 1;
    this.sch.set({ box: [96, 650, 360, 300], view: [0.08, 0.08, 0.93, 0.95], align: 'bl', op: show ? 1 : 0, dim: b === 2 || b === 5 ? 1 : 0,
      spots: b === 2 || b === 5 ? [{ r: [0.6, 0.47, 0.72, 0.74], c: 'aac' }] : [] }, dir > 0 ? 0.8 : 0);
    if (S3.ok && S3.full) {
      const st = S3.st;
      if (B[b] === 'choke' || B[b] === 'mute') {
        const near = (ccf) => Math.hypot(ccf[0] - AIS[0], ccf[1] - AIS[1], ccf[2] - AIS[2]) < 70;
        st.markArbor('aac1', near, 'axon');
      } else st.markArbor('aac1', null);
    }
  },
  frame(t, dt, now) {
    if (!S3.ok || !S3.full) return;
    const st = S3.st, k = B[this.b], T = Math.min(t, 60);
    view('3d'); probe(null);
    const close = k === 'cell' || k === 'choke' || k === 'output' || k === 'mute';
    // up close, a slab of CA1 around the two cells: its cut faces show the layers behind them
    const want = close ? 'slab' : k === 'flow' ? 'flow' : 'brain';
    if (this.hpfShown !== want) {
      this.hpfShown = want;
      if (want === 'slab') { level('slab'); st.setCut({ kind: 'slab', pos: 7822, thick: 320 }); resetMemo(); }
      else { cutAt(null); st.setCut({ kind: 'none' }); resetMemo(); level(want === 'flow' ? 'hpf' : 'brain'); }
      // up close only the slab's cut faces (the layers, painted) stay: the regions' clay walls between them would crowd the cells
      st.groups.hpf.visible = want !== 'slab';
      st.cellKeys().forEach((c) => st.setVisible('cells', c, want === 'slab' ? (c === 'ca1' || c === 'aac1') : false));
      // no crowd up close: a slab of somata a third of a millimetre thick, seen from half a millimetre, is a
      // wall of overdraw (it stalled the headless renderer for seconds a frame); the cut faces show the layers instead
      st.showCrowd(false);
      // up close the section steps back (the pyramidal layer stays faintly lit) and the pyramidal cell brightens, so the cells read
      if (want === 'slab') { paint({ lit: [['ca1sp', '#b6ee7c', 0.3]], dim: true }); st.setCellColor('ca1', '#d2f7a8'); }
      else { resetPaint(); st.setCellColor('ca1', '#5f9e2f'); }
    }
    const ais = W3(AIS[0], AIS[1], AIS[2]);
    const sway = (d) => yaw([0.16, 0.1, -1], Math.sin(now * 0.16) * d);
    const closeCam = lookCam(W3(7822, 2700, 9060), sway(10), 1.25, 0.18, 0.02);
    const chokeCam = lookCam(ais, sway(6), 0.5, 0.06, 0);
    const brainCam = lookCam(BRAIN_C, yaw(BRAIN_DIR, 6 + now * 1.2), 20, 0, 0.2);
    const hereCam = lookCam(W3(7822, 2700, 9083), yaw([0.55, 0.62, -0.62], Math.sin(now * 0.2) * 6), 12.5, 1.2, 0.2);
    const flowCam = lookCam([2.4, 1.6, 2.0], [0.7, 0.62, -0.42], 16, -1.4, 0.2);
    let cam;
    if (k === 'here') cam = this.dir > 0 ? lerpCam(brainCam, hereCam, ease((T - 0.3) / 2.8)) : hereCam;
    else if (k === 'cell') cam = this.dir > 0 ? lerpCam(hereCam, closeCam, ease(T / 3.0)) : closeCam;
    else if (k === 'choke') cam = this.dir > 0 ? lerpCam(closeCam, chokeCam, ease(T / 2.2)) : chokeCam;
    else if (k === 'output') cam = this.dir > 0 ? lerpCam(chokeCam, closeCam, ease(T / 2.2)) : closeCam;
    else if (k === 'flow') cam = this.dir > 0 ? lerpCam(closeCam, flowCam, ease(T / 2.6)) : flowCam;
    else if (k === 'mute') cam = this.dir > 0 ? lerpCam(flowCam, chokeCam, ease(T / 2.4)) : chokeCam;
    else cam = closeCam;
    // up close the view rolls so the pyramidal cell stands upright (apical dendrite down, as slices are drawn)
    camUp(close ? this.upright(cam) : null);
    camAt(cam);
    // the beacon on CA1 (you are here)
    if (k === 'here') { if (!this.beacon) { st.beacon('here', W3(7822, 2700, 9083), '#ffd27f', { hz: 0.8, size: 1.4 }); this.beacon = true; } }
    else if (this.beacon) { st.beacon('here', null); this.beacon = false; }
    // the output: CA1's spike runs out along its axon
    const pyr = st.cell('ca1');
    if (pyr) {
      const u = pyr.mesh.material.uniforms;
      if (k === 'output') {
        const p = ((T - 0.8) % 3.2 + 3.2) % 3.2;
        if (T > 0.8) { u.flash.value = Math.max(0, 1 - p * 3); u.pulseT.value = p < 2.6 ? p / 2.6 * 2600 : -1; u.pulseW.value = 90; u.tail.value = 500; u.axonAlpha.value = 1; }
      } else if (k === 'mute') {
        // the pyramidal cell tries: its soma lights, the spike starts, and dies at the initial segment
        const t0 = this.dir > 0 ? 2.6 : 0.4, p = ((T - t0) % 3.4 + 3.4) % 3.4;
        if (T > t0) {
          u.flash.value = p < 0.5 ? Math.sin(p / 0.5 * Math.PI) : 0;
          u.pulseT.value = p > 0.25 && p < 1.25 ? Math.min(28, (p - 0.25) * 70) : -1;
          u.pulseW.value = 14; u.tail.value = 30; u.axonAlpha.value = 0.9;
          const n = Math.floor((T - t0) / 3.4);
          if (n !== this.lastAac) { this.lastAac = n; st.pulseCell('aac1', 900); setTimeout(() => { if (this.b === B.indexOf('mute')) st.flareAt(W3(AIS[0], AIS[1], AIS[2]), '#ff5a5a', 900); }, 380); }
          this.blocked = p > 0.6 && p < 2.2 ? smooth((p - 0.6) / 0.3) * (1 - smooth((p - 1.8) / 0.4)) : 0;
        }
      } else { u.pulseT.value = -1; u.flash.value = 0; u.axonAlpha.value = 0.3; this.blocked = 0; }
    }
    // the flow out of the hippocampus, region by region
    if (k === 'flow') {
      const steps = ['CA1', 'SUB', 'ENTl'];
      const heat = {};
      const tt = this.dir > 0 ? T - 2.2 : 99;
      // the signal's head lights each stage as it passes, and each stays softly lit behind it
      steps.forEach((r, i) => { const on = smooth((tt - i * 1.1) / 0.5); const head = Math.exp(-Math.pow((tt - i * 1.1 - 0.4) / 0.5, 2)); heat[r] = on * 0.32 + head * 0.5; });
      heat.ENTm = heat.ENTl;
      st.setHeat(heat, '#ffe2a0');
      const ctx = smooth((tt - 3.3) / 0.9);
      st.glowBrain(ctx > 0.01 ? { Isocortex: { color: '#ffcf70', a: 0.55 * ctx, from0: true } } : null);
      const n = Math.floor(tt / 1.1);
      if (tt > 0 && n !== this.lastFlow && n < 3) {
        this.lastFlow = n;
        const pts = [hpfW('CA1'), hpfW('SUB'), hpfW('ENTl'), CORTEX];
        st.volley(pts[n], pts[n + 1], '#ffe2a0', 1100, { lift: 0.6 });
      }
    } else { st.setHeat(null); st.glowBrain(null); }
  },
  /* the up vector that points the CA1 cell's apical tree straight down the screen, for a camera */
  upright(cam) {
    if (!this.apical) {
      const sh = cellShape('ca1');
      if (!sh) return null;
      let a = [0, 0, 0];
      for (let i = 0; i < sh.n; i++) if (sh.ty[i] === 4 || sh.ty[i] === 3) { a[0] += sh.p[i * 3] - sh.soma[0]; a[1] += sh.p[i * 3 + 1] - sh.soma[1]; a[2] += sh.p[i * 3 + 2] - sh.soma[2]; }
      this.apical = [a[2], -a[1], a[0]];                      // CCF (AP, DV, ML) -> world (x = ML, y = -DV, z = AP)
    }
    const f = [cam.target[0] - cam.pos[0], cam.target[1] - cam.pos[1], cam.target[2] - cam.pos[2]];
    const fl = Math.hypot(...f); f[0] /= fl; f[1] /= fl; f[2] /= fl;
    const a = this.apical, d = a[0] * f[0] + a[1] * f[1] + a[2] * f[2];
    const u = [-(a[0] - d * f[0]), -(a[1] - d * f[1]), -(a[2] - d * f[2])];
    const ul = Math.hypot(...u);
    return ul > 1e-6 ? u.map((x) => x / ul) : null;
  },
  post(c, t, now) {
    if (!S3.ok || !S3.full) return;
    const k = B[this.b], T = Math.min(t, 60), st = S3.st;
    const a0 = this.dir > 0 ? smooth((T - 2.2) / 0.8) : 1;
    if (k === 'here') {
      const p = proj(W3(7822, 2700, 9083));
      if (p[2] < 1) pin(c, p[0], p[1], 'CA1', { alpha: a0, color: '#ffd27f', dx: -110, dy: -90, size: 30, sub: 'you are here' });
    }
    if (k === 'cell' || k === 'choke' || k === 'output' || k === 'mute') {
      const a = k === 'cell' ? a0 : 1;
      const ac = st.cellSomaW('aac1'), py = st.cellSomaW('ca1');
      if (ac) { const p = proj(ac.toArray()); if (p[2] < 1) pin(c, p[0], p[1], 'Chandelier (axo-axonic) cell', { alpha: a, color: '#ffb36b', dx: -60, dy: 170, size: 24 }); }
      if (py) { const p = proj(py.toArray()); if (p[2] < 1) pin(c, p[0], p[1], 'CA1 pyramidal cell', { alpha: a, color: '#c2f08e', dx: 90, dy: -150, size: 24 }); }
      if (k === 'choke' || k === 'mute') {
        const q = proj(W3(AIS[0], AIS[1], AIS[2]));
        if (q[2] < 1) {
          const pa = k === 'choke' ? smooth(T / 0.8) : 1;
          c.save(); c.globalAlpha = pa;
          c.strokeStyle = 'rgba(255,155,66,0.95)'; c.lineWidth = 3; c.shadowColor = '#ff9b42'; c.shadowBlur = 14;
          c.beginPath(); c.arc(q[0], q[1], 26 + 4 * Math.sin(now * 3), 0, Math.PI * 2); c.stroke();
          c.restore();
          pin(c, q[0], q[1], 'Axon initial segment', { alpha: pa, color: '#ffd9b0', dx: 150, dy: 60, size: 22, sub: 'where the spike starts' });
          if (k === 'mute' && this.blocked > 0.01) {
            c.save(); c.globalAlpha = this.blocked; c.strokeStyle = '#ff5a5a'; c.lineWidth = 7; c.lineCap = 'round'; c.shadowColor = '#ff2a2a'; c.shadowBlur = 18;
            const s = 17;
            c.beginPath(); c.moveTo(q[0] - s, q[1] - s); c.lineTo(q[0] + s, q[1] + s); c.moveTo(q[0] + s, q[1] - s); c.lineTo(q[0] - s, q[1] + s); c.stroke();
            c.restore();
            text(c, 'muted', q[0], q[1] + 46, { size: 22, w: 800, color: '#ff8a8a', align: 'center' });
          }
        }
      }
    }
    if (k === 'flow') {
      const tt = this.dir > 0 ? T - 2.2 : 99;
      const lab = [['CA1', 'CA1', '#c2f08e', -120, -90], ['SUB', 'Subiculum', '#ecc98a', -150, 70], ['ENTl', 'Entorhinal cortex', '#b9b9ff', 120, 90]];
      lab.forEach(([r, name, col, dx, dy], i) => { const w = hpfW(r); if (!w) return; const p = proj(w); if (p[2] < 1) pin(c, p[0], p[1], name, { alpha: smooth((tt - i * 1.1) / 0.5), color: col, dx, dy, size: 24 }); });
      const cx = proj(CORTEX);
      if (cx[2] < 1) pin(c, cx[0], cx[1], 'Neocortex', { alpha: smooth((tt - 3.3) / 0.6), color: '#ffd98a', dx: 100, dy: -80, size: 24 });
    }
  },
};
