/* stage.js -- Seahorse's 3D stage, driven by the talk.

   The stage itself is Seahorse's (seahorse3d.js, a frozen copy): the Allen
   CCFv3 brain and hippocampal formation as clay, the layers of the
   hippocampus at 10 um, real traced neurons as tubes, a crowd of somata, the
   section shader that paints any plane with the atlas's labels and its real
   Nissl. This file loads its data out of the page, builds the crowd as
   Seahorse does, and gives the scenes the director's tools the seizure film
   used (tools/seahorse/film/film.js): camera paths that never cut through the
   model, a coronal cut that sweeps, the section handed over from 3D, neurons
   drawn into their layers, regions outlined from the atlas.

   Units: CCF micrometres (AP, DV, ML); world millimetres (x right, y up,
   z back); the talk's own pixels (1920 x 1080), whatever the screen. */
import { create, W as W3 } from './seahorse3d.js';
import { blob, json, decodeFine } from './data.js';
import { D, W, H, clamp, lerp } from './engine.js';

export const REGION_COLORS = { DG: '#e5838a', CA1: '#9fd062', CA2: '#7cc6a2', CA3: '#45b0a8', SUB: '#d2b06c', ProS: '#c4a364',
  ENTl: '#8f8fe0', ENTm: '#5f8acb', PRE: '#a9a6b9', POST: '#9d9aae', PAR: '#b3b0c3', PERI: '#b3b292', ECT: '#a7a68c', VISpor: '#86aab4' };
export const S3 = { st: null, kb: null, rides: null, blobs: {}, ok: false, ready: false, full: false, nogl: false, err: null };
export { W3 };
window.__cam = { lookCam: (...a) => lookCam(...a), W3: (...a) => W3(...a) };

const hexRgb = (h) => { h = h.replace('#', ''); if (h.length === 3) h = h.split('').map((c) => c + c).join(''); return [parseInt(h.slice(0, 2), 16), parseInt(h.slice(2, 4), 16), parseInt(h.slice(4, 6), 16)]; };
export const hex = hexRgb;
export const rgba = (c, a) => 'rgba(' + c[0] + ',' + c[1] + ',' + c[2] + ',' + (+a).toFixed(3) + ')';
const norm = (v) => { const n = Math.hypot(...v) || 1; return v.map((x) => x / n); };
const addv = (a, b, k) => a.map((x, i) => x + b[i] * (k == null ? 1 : k));
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
export const lerp3 = (a, b, u) => [0, 1, 2].map((i) => lerp(a[i], b[i], u));

/* ------------------------------------------------------------ booting */
export function webgl2() {
  try { const c = document.createElement('canvas'); return !!c.getContext('webgl2'); } catch (e) { return false; }
}
export async function boot3d(host) {
  if (!webgl2()) { S3.nogl = true; return false; }
  S3.kb = json('kb');
  S3.rides = json('rides');
  const st = S3.st = create(host, {
    interactive: false,
    colors: { shell: '#93a4b4', hpf: REGION_COLORS.DG, bg: '#06080b', bg2: '#0b1016', probe: '#dfe6ec', contact: '#f2c14e',
              accent: '#ffc65a', err: '#ff6a6a', ink: '#e6edf3', paper: '#161b22', drawn: '#b8c2cc', dark: true },
  });
  host.appendChild(Object.assign(document.createElement('div'), { className: 'veil' }));
  st.setDarkNow(1);
  st.holdFull(false);
  st.mini = false;
  const [mb, mh] = await Promise.all([blob('mesh_brain'), blob('mesh_hpf')]);
  S3.blobs.mesh_brain = mb; S3.blobs.mesh_hpf = mh;
  st.addBrain(mb);
  st.addHpf(mh, (k) => REGION_COLORS[k]);
  st.setLevel('brain', { keepCam: true });
  S3.ok = true; S3.ready = true;
  return true;
}
const cellOf = (t) => (S3.kb.cells || []).find((c) => c.key === t);
export const CELL_COL = { aac: '#ff9b42' };
export async function loadRest(say) {
  const st = S3.st;
  if (!st) return;
  say && say('the layers');
  const ml = await blob('mesh_lamina');
  st.addLamina(ml, S3.kb.lamina_colors);
  say && say('the neurons');
  const cells = await blob('cells');
  let merged = cells;
  try {
    const aac = await blob('aac1');
    merged = { header: Object.assign({}, cells.header, { cells: cells.header.cells.concat(aac.header.cells) }),
               arrays: Object.assign({}, cells.arrays, aac.arrays) };
  } catch (e) { /* the talk runs without the chandelier */ }
  S3.blobs.cells = merged;
  st.addCells(merged, (t) => CELL_COL[t] || (cellOf(t) || {}).color || '#ccc');
  st.setStory(true);
  say && say('the atlas sections');
  const b50 = await blob('brain50'); S3.blobs.brain50 = b50;
  const h20 = await blob('hip20'); S3.blobs.hip20 = h20;
  const f10 = await blob('fine10'); S3.blobs.fine10 = f10;
  say && say('the 10 µm Nissl');
  f10.nissl = await decodeFine(f10);
  await st.setVolumes(volumesForStage());
  st.setLuts(luts());
  say && say('the cells in their layers');
  await makeCrowd();
  st.showCrowd(true);
  makePaths();
  S3.full = true;
  try { st.prewarm({ kind: 'coronal', pos: 7200 }); } catch (e) { /* compiled on first use */ }
}
function volumesForStage() {
  const B = S3.blobs.brain50, Hh = S3.blobs.hip20, F = S3.blobs.fine10;
  const x8 = (a, s) => { const o = new Uint8Array(a.length); for (let i = 0; i < a.length; i++) o[i] = Math.min(255, a[i] * (s || 8)); return o; };
  const v = {
    brain: { labels: B.arrays.labels, nissl: x8(B.arrays.nissl, B.header.nissl_scale), dims: B.header.arrays[0].shape },
    hip: { labels: Hh.arrays.labels, nissl: x8(Hh.arrays.nissl, Hh.header.nissl_scale), dims: Hh.header.arrays[0].shape, origin: Hh.header.origin_um },
  };
  if (F && F.nissl) v.fine = { labels: F.arrays.labels, nissl: F.nissl, dims: F.header.shape, origin: F.header.origin_um };
  return v;
}
export const lamOf = (k) => S3.kb.lamina.find((l) => l.key === k);
export const lamByCode = (c) => S3.kb.lamina.find((l) => l.code === c);
export const lamColor = (k) => S3.kb.lamina_colors[k] || '#999999';
function luts() {
  const lam = new Uint8Array(256 * 4);
  // the layers' colours, toned down for the dark stage: the section reads as a stained slice,
  // and a highlighted layer (painted at full strength over it) stands out
  for (const l of S3.kb.lamina) { const c = hexRgb(lamColor(l.key)); lam.set([c[0] * 0.5, c[1] * 0.5, c[2] * 0.5, 255], l.code * 4); }
  const structs = S3.blobs.brain50.header.structures;
  const allen = new Uint8Array(1024 * 4);
  structs.forEach((s, i) => {
    if (i >= 1024) return;
    const c = hexRgb(s.color);
    allen.set([c[0], c[1], c[2], (s.path || []).includes(1089) ? 255 : 0], i * 4);
  });
  return { lam, allen };
}

/* ------------------------------------------------------------ the atlas, read on the CPU */
export function lamAt(ap, dv, ml) {
  if (ml < 5700) ml = 11400 - ml;
  const F = S3.blobs.fine10, Hh = S3.blobs.hip20;
  if (F) {
    const o = F.header.origin_um, s = F.header.shape;
    const i = Math.floor((ap - o[0]) / 10), j = Math.floor((dv - o[1]) / 10), k = Math.floor((ml - o[2]) / 10);
    if (i >= 0 && j >= 0 && k >= 0 && i < s[0] && j < s[1] && k < s[2]) return F.arrays.labels[(i * s[1] + j) * s[2] + k];
  }
  if (Hh) {
    const o = Hh.header.origin_um, s = Hh.header.arrays[0].shape;
    const i = Math.floor((ap - o[0]) / 20), j = Math.floor((dv - o[1]) / 20), k = Math.floor((ml - o[2]) / 20);
    if (i >= 0 && j >= 0 && k >= 0 && i < s[0] && j < s[1] && k < s[2]) return Hh.arrays.labels[(i * s[1] + j) * s[2] + k];
  }
  return 0;
}
export const lamKeyAt = (ap, dv, ml) => { const l = lamByCode(lamAt(ap, dv, ml)); return l ? l.key : null; };
/* the extent of each layer along a vertical line (the probe): {key: [dv0, dv1]} */
const colMemo = new Map();
export function column(ap, ml, dv0, dv1, step) {
  const id = [ap, ml, dv0, dv1, step].join(',');
  if (colMemo.has(id)) return colMemo.get(id);
  const out = {};
  if (S3.blobs.fine10) colMemo.set(id, out);
  for (let dv = dv0; dv <= dv1; dv += step || 5) {
    const k = lamKeyAt(ap, dv, ml);
    if (!k) continue;
    const z = out[k] || (out[k] = [dv, dv]);
    z[0] = Math.min(z[0], dv); z[1] = Math.max(z[1], dv + (step || 5));
  }
  return out;
}
const planeMemo = new Map();
/* the middle of some layers where a coronal plane crosses them (CCF um); near [dv, ml] picks the nearest part */
export function planeCentre(keys, ap, near) {
  const id = keys.join(',') + '@' + ap + (near ? '~' + near.join(',') : '');
  if (planeMemo.has(id)) return planeMemo.get(id);
  const codes = new Set(keys.map((k) => (lamOf(k) || {}).code).filter(Boolean));
  const pts = [];
  for (let dv = 800; dv <= 4400; dv += 20) for (let ml = 5720; ml <= 9800; ml += 20) if (codes.has(lamAt(ap, dv, ml))) pts.push([dv, ml]);
  let out = null;
  if (pts.length) {
    let use = pts;
    if (near) {
      const d2 = (p) => (p[0] - near[0]) ** 2 + (p[1] - near[1]) ** 2;
      let best = pts[0];
      for (const p of pts) if (d2(p) < d2(best)) best = p;
      use = pts.filter((p) => (p[0] - best[0]) ** 2 + (p[1] - best[1]) ** 2 < 400 * 400);
    }
    const dv = use.reduce((a, p) => a + p[0], 0) / use.length, ml = use.reduce((a, p) => a + p[1], 0) / use.length;
    out = [ap, dv, ml];
  }
  if (S3.blobs.fine10) planeMemo.set(id, out);
  return out;
}
/* the middle of a layer along DV at (ap, ml), nearest nearDv */
export function layerMid(key, ap, ml, nearDv) {
  const code = (lamOf(key) || {}).code;
  if (!code) return null;
  const runs = [];
  let cur = null;
  for (let dv = 800; dv <= 4400; dv += 5) {
    if (lamAt(ap, dv, ml) === code) { if (!cur) cur = [dv, dv]; cur[1] = dv; } else if (cur) { runs.push(cur); cur = null; }
  }
  if (cur) runs.push(cur);
  if (!runs.length) return null;
  const mids = runs.map((r) => (r[0] + r[1]) / 2);
  if (nearDv == null) return mids[0];
  return mids.reduce((a, m) => (Math.abs(m - nearDv) < Math.abs(a - nearDv) ? m : a), mids[0]);
}

/* ------------------------------------------------------------ the crowd (Seahorse's) */
const GLYPH = {
  gc: { shape: 'gc', alpha: 0.2, every: 3, dot: 0.9, to: ['iml1', 'iml2', 'mml1', 'mml2', 'oml1', 'oml2'], away: ['hil'] },
  ca1: { shape: 'pyr1', alpha: 0.24, every: 2, dot: 0.9, to: ['ca1sr', 'ca1slm'], away: ['ca1so', 'alv'] },
  ca3: { shape: 'pyr3', alpha: 0.28, every: 2, dot: 0.9, to: ['ca3slu', 'ca3sr', 'ca3slm', 'ca2sr', 'ca2slm'], away: ['ca3so', 'ca2so', 'alv'] },
  mc: { shape: 'multi', alpha: 0.4, dot: 0.75 },
  hipp: { shape: 'hipp', alpha: 0.4, dot: 0.7 },
  pvbc: { shape: 'basket', alpha: 0.16, every: 2, dot: 0.42 },
};
const DIRS = (() => { const out = []; for (let a = -1; a <= 1; a++) for (let b = -1; b <= 1; b++) for (let c = -1; c <= 1; c++) { const n = Math.abs(a) + Math.abs(b) + Math.abs(c); if (n !== 1 && n !== 3) continue; const l = Math.hypot(a, b, c); out.push([a / l, b / l, c / l]); } return out; })();
function orientAt(kd, ccf) {
  if (!kd || !kd.orient) return null;
  let x = 0, y = 0, z = 0;
  for (const d of DIRS) for (const r of [70, 170]) {
    const c = lamAt(ccf[0] + d[0] * r, ccf[1] + d[1] * r, ccf[2] + d[2] * r);
    const w = kd.to.has(c) ? 1 : kd.away.has(c) ? -1 : 0;
    if (w) { x += d[0] * w; y += d[1] * w; z += d[2] * w; }
  }
  return (x || y || z) ? [x, y, z] : null;
}
export const CROWD = { kinds: [] };
async function makeCrowd() {
  let t = performance.now();
  const breathe = async () => { if (performance.now() - t > 25) { await new Promise((r) => setTimeout(r, 0)); t = performance.now(); } };
  const Hh = S3.blobs.hip20, F = S3.blobs.fine10;
  const spec = (S3.kb.crowd || {}).kinds || [];
  if (!Hh || !spec.length) return;
  const codeOf = (k) => (lamOf(k) || {}).code;
  const mask = new Uint16Array(256);
  spec.forEach((sp, i) => sp.layers.forEach((k) => { const c = codeOf(k); if (c) mask[c] |= 1 << i; }));
  const lists = spec.map(() => ({ fine: [], hip: [] }));
  const fo = F.header.origin_um, fs = F.header.shape;
  const L = F.arrays.labels, row = fs[1] * fs[2];
  for (let n0 = 0; n0 < L.length; n0 += row) {
    const n1 = Math.min(L.length, n0 + row);
    for (let n = n0; n < n1; n++) { const m = mask[L[n]]; if (m) for (let k = 0; m >> k; k++) if (m & (1 << k)) lists[k].fine.push(n); }
    await breathe();
  }
  const ho = Hh.header.origin_um, hs = Hh.header.arrays[0].shape, LH = Hh.arrays.labels;
  const inFine = (ap, dv, ml) => ap >= fo[0] && dv >= fo[1] && ml >= fo[2] && ap < fo[0] + fs[0] * 10 && dv < fo[1] + fs[1] * 10 && ml < fo[2] + fs[2] * 10;
  for (let i = 0; i < hs[0]; i++) {
    for (let j = 0; j < hs[1]; j++) for (let k = 0; k < hs[2]; k++) {
      const n = (i * hs[1] + j) * hs[2] + k;
      const m = mask[LH[n]];
      if (!m) continue;
      if (inFine(ho[0] + i * 20 + 10, ho[1] + j * 20 + 10, ho[2] + k * 20 + 10)) continue;
      for (let kk = 0; m >> kk; kk++) if (m & (1 << kk)) lists[kk].hip.push(n);
    }
    await breathe();
  }
  let seed = 12345;
  const rnd = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
  const pos = [], col = [], size = [], kind = [], alpha = [];
  let tick = 0;
  for (let si = 0; si < spec.length; si++) {
    const s = spec[si];
    const vol = lists[si].fine.length * 1000 + lists[si].hip.length * 8000;
    if (!vol) continue;
    const per = s.total ? s.total / vol : s.per_um3;
    const c = hexRgb((cellOf(s.key) || {}).color || '#aaa').map((x) => x / 255);
    const a = (GLYPH[s.key] || GLYPH.mc).dot;
    const put = (ap, dv, ml) => {
      pos.push((ml - 5700) / 1000, (4000 - dv) / 1000, (ap - 6600) / 1000);
      col.push(c[0] * 0.82, c[1] * 0.82, c[2] * 0.82);
      size.push(s.soma_um / 1000); kind.push(si); alpha.push(a);
    };
    for (const n of lists[si].fine) {
      if ((++tick & 4095) === 0) await breathe();
      const m = per * 1000; let cnt = Math.floor(m); if (rnd() < m - cnt) cnt++;
      if (!cnt) continue;
      const i = Math.floor(n / (fs[1] * fs[2])), j = Math.floor(n / fs[2]) % fs[1], k = n % fs[2];
      for (let q = 0; q < cnt; q++) put(fo[0] + (i + rnd()) * 10, fo[1] + (j + rnd()) * 10, fo[2] + (k + rnd()) * 10);
    }
    for (const n of lists[si].hip) {
      if ((++tick & 4095) === 0) await breathe();
      const m = per * 8000; let cnt = Math.floor(m); if (rnd() < m - cnt) cnt++;
      if (!cnt) continue;
      const i = Math.floor(n / (hs[1] * hs[2])), j = Math.floor(n / hs[2]) % hs[1], k = n % hs[2];
      for (let q = 0; q < cnt; q++) put(ho[0] + (i + rnd()) * 20, ho[1] + (j + rnd()) * 20, ho[2] + (k + rnd()) * 20);
    }
  }
  const kinds = spec.map((s) => {
    const g = GLYPH[s.key] || GLYPH.mc;
    const c = hexRgb((cellOf(s.key) || {}).color || '#aaa').map((x) => x / 255);
    return { key: s.key, shape: g.shape, col: c, alpha: g.alpha, every: g.every || 1, orient: !!g.to,
             to: new Set((g.to || []).map(codeOf).filter(Boolean)), away: new Set((g.away || []).map(codeOf).filter(Boolean)) };
  });
  CROWD.kinds = kinds;
  CROWD.n = pos.length / 3;
  S3.st.setCrowd({ pos: new Float32Array(pos), col: new Float32Array(col), size: new Float32Array(size), kind: new Uint8Array(kind), alpha: new Float32Array(alpha),
                   kinds, orient: (ki, ccf) => orientAt(kinds[ki], ccf) });
}
export const crowdKind = (key) => CROWD.kinds.findIndex((k) => k.key === key);

/* ------------------------------------------------------------ drawn bundles (from Seahorse's rides) */
export const PATHS = {};
function ridePath(ride, pred) {
  const r = (S3.rides.rides || []).find((x) => x.key === ride);
  const s = r && r.steps.find(pred);
  return s && s.path && s.path.length ? s.path : null;
}
function makePaths() {
  // the lateral perforant path (the DS1 volley, along MouseLight AA1047's real axon), the medial one (drawn
  // by Seahorse along its route: no registered MEC II tracing has an axon), and a Schaffer collateral (AA0307)
  PATHS.lpp = ridePath('ds1', (s) => s.kind === 'axon');
  PATHS.mpp = ridePath('ds2', (s) => s.kind === 'axon');
  PATHS.sc = ridePath('trisynaptic', (s) => s.kind === 'axon' && s.cell === 'ca3');
  PATHS.ca1out = ridePath('trisynaptic', (s) => s.kind === 'axon' && s.cell === 'ca1');
  PATHS.ta = ridePath('caside', (s) => s.kind === 'axon' && !s.cell);
}

/* ------------------------------------------------------------ camera and sections */
export const TV = Math.tan(17.5 * Math.PI / 180);
export const yaw = (dir, deg) => { const a = deg * Math.PI / 180, c = Math.cos(a), s = Math.sin(a); return [dir[0] * c + dir[2] * s, dir[1], -dir[0] * s + dir[2] * c]; };
export function lookCam(target, dir, dist, shiftRight, shiftUp) {
  const d = norm(dir), fwd = d.map((x) => -x), right = norm(cross(fwd, [0, 1, 0])), up = cross(right, fwd);
  const t = addv(addv(target, right, -(shiftRight || 0)), up, -(shiftUp || 0));
  return { pos: addv(t, d, dist), target: t };
}
/* a camera between two: the target moves straight, the eye swings round it and scales its distance */
export const lerpCam = (a, b, u) => {
  const tg = lerp3(a.target, b.target, u), da = addv(a.pos, a.target, -1), db = addv(b.pos, b.target, -1);
  const la = Math.hypot(...da) || 1e-6, lb = Math.hypot(...db) || 1e-6;
  return { pos: addv(tg, norm(lerp3(norm(da), norm(db), u)), Math.exp(lerp(Math.log(la), Math.log(lb), u))), target: tg };
};
let camLast = '';
export function camAt(c) {
  if (window.__camOverride) c = window.__camOverride;     // the build's camera tuning (shoot.py)
  if (!S3.st || !c) return;
  const key = c.pos.map((v) => v.toFixed(5)).join(',') + '|' + c.target.map((v) => v.toFixed(5)).join(',');
  if (key === camLast) return;
  camLast = key;
  S3.st.setCam({ pos: c.pos, target: c.target }, 0);
}
/* the section, seen from the front as the 3D cut face is: ML runs right to left */
export const AX = { N: [1, 0, 0], U: [0, 0, -1], V: [0, 1, 0] };
/* fr: {C: CCF um at the centre of the talk's frame, k: um per talk pixel} */
export function camOnSection(fr) { const t = W3(fr.C[0], fr.C[1], fr.C[2]), d = H * fr.k / 1000 / (2 * TV); return { pos: [t[0], t[1], t[2] - d], target: t }; }
export const mixFr = (a, b, u) => ({ C: lerp3(a.C, b.C, u), k: Math.exp(lerp(Math.log(a.k), Math.log(b.k), u)) });
let sliceLast = '';
export function setSlice(fr) {
  if (!S3.st) return;
  const k = fr.k / (D.scale || 1);
  const key = fr.C.map((v) => v.toFixed(2)).join(',') + '|' + k.toFixed(5);
  if (key === sliceLast) return;
  sliceLast = key;
  S3.st.setSlice({ N: AX.N, U: AX.U, V: AX.V, C: fr.C.slice(), k });
}
/* a frame on the section: the point (ap, dv, ml) at the talk's (x, y), k um per pixel */
export function frameAt(ap, dv, ml, x, y, k) {
  return { C: [ap, dv + (H / 2 - y) * k, ml + AX.U[2] * (W / 2 - x) * k], k };
}
let cutNow = '';
export function cutAt(pos) {
  if (!S3.st) return;
  const key = pos == null ? 'none' : String(Math.round(pos));
  if (key === cutNow) return;
  cutNow = key;
  S3.st.setCut(pos == null ? { kind: 'none' } : { kind: 'coronal', pos: Math.round(pos) });
}
export const FRONT = -200;          // a cut here cuts nothing: sweeps start and end here, nothing pops
let viewNow = '3d';
export function view(v) { if (!S3.st || v === viewNow) return; viewNow = v; S3.st.setView(v); if (v === '3d') { cutNow = '__'; sliceLast = ''; } }
let levelNow = 'brain';
export function level(lv) { if (!S3.st || lv === levelNow) return; levelNow = lv; S3.st.setLevel(lv, { keepCam: true }); }
export function resetMemo() { camLast = ''; sliceLast = ''; cutNow = '__'; }
/* the camera's up (a roll): a close-up can turn so the layers lie flat, the way a slice is drawn */
let upNow = '0,1,0';
export function camUp(v) {
  if (!S3.st) return;
  const u = v || [0, 1, 0], key = u.map((x) => x.toFixed(4)).join(',');
  if (key === upNow) return;
  upNow = key; camLast = '';
  S3.st.camera.up.set(u[0], u[1], u[2]);
}
/* the talk's pixels of a world point (and its depth: > 1 is behind the camera) */
export function proj(w) { const p = S3.st.project(w); const s = D.scale || 1; return [p[0] / s, p[1] / s, p[2]]; }
export function toPx(ap, dv, ml) { const p = S3.st.ccfToSlicePx([ap, dv, ml]); const s = D.scale || 1; return [p[0] / s, p[1] / s, p[2]]; }
const hpfMemo = {};
export function hpfW(key, side) {
  const id = key + (side || '');
  if (hpfMemo[id]) return hpfMemo[id];
  const c = S3.st.centroid('hpf', key, side !== 'l');
  if (!c) return null;
  return (hpfMemo[id] = side === 'l' ? [-Math.abs(c[0]), c[1], c[2]] : c);
}

/* ------------------------------------------------------------ highlights painted into the section */
/* glows: [[layerKey, '#hex', alpha]] -> pulsing paint; lit: same, steady; dim: the rest steps back */
let hiLast = '';
export function paint(o) {
  if (!S3.st || !S3.full) return;
  o = o || {};
  const key = JSON.stringify(o, (k, v) => (typeof v === 'number' ? +v.toFixed(3) : v));
  if (key === hiLast) return;
  hiLast = key;
  const pulse = new Map(), lam = new Map();
  for (const [k, col, a] of (o.pulse || [])) { const l = lamOf(k); if (l && a > 0.004) pulse.set(l.code, hexRgb(col).concat(a)); }
  for (const [k, col, a] of (o.lit || [])) { const l = lamOf(k); if (l && a > 0.004) lam.set(l.code, hexRgb(col).concat(a)); }
  S3.st.setHighlights({ lam, allen: new Map(), pulse, dimRest: !!o.dim });
  if (o.beat != null) S3.st.setPulse(o.beat); else S3.st.setPulse(null);
}
export function resetPaint() { hiLast = ''; if (S3.st && S3.full) { S3.st.setHighlights(null); S3.st.setPulse(null); } }

/* ------------------------------------------------------------ the probe */
let probeKey = '';
export function probe(pr) {
  if (!S3.st) return;
  const key = pr ? JSON.stringify(pr, (k, v) => (typeof v === 'number' ? +v.toFixed(1) : v)) : 'none';
  if (key === probeKey) return;
  probeKey = key;
  S3.st.setProbe(pr || null);
}

/* ------------------------------------------------------------ real neurons, drawn on the section */
const shapeMemo = {};
export function cellShape(key) {
  if (shapeMemo[key]) return shapeMemo[key];
  const Bc = S3.blobs.cells;
  if (!Bc) return null;
  const info = Bc.header.cells.find((c) => c.key === key);
  if (!info) return null;
  const p = Bc.arrays['p:' + key], ty = Bc.arrays['t:' + key], par = Bc.arrays['a:' + key], rad = Bc.arrays['r:' + key], n = ty.length;
  const kids = Array.from({ length: n }, () => []), d = new Float32Array(n).fill(-1), q = [];
  for (let i = 0; i < n; i++) { const j = par[i]; if (j >= 0 && j < n) kids[j].push(i); else { d[i] = 0; q.push(i); } }
  for (let hh = 0; hh < q.length; hh++) {
    const i = q[hh];
    for (const k of kids[i]) { d[k] = d[i] + Math.hypot(p[k * 3] - p[i * 3], p[k * 3 + 1] - p[i * 3 + 1], p[k * 3 + 2] - p[i * 3 + 2]); q.push(k); }
  }
  let s0 = q[0];
  for (let i = 0; i < n; i++) if (ty[i] === 1) { s0 = i; break; }
  const soma = [p[s0 * 3], p[s0 * 3 + 1], p[s0 * 3 + 2]];
  const hasApical = Array.prototype.some.call(ty, (x) => x === 4);
  let vd = [0, 0], va = [0, 0], dMax = 1, aMax = 1;
  for (let i = 0; i < n; i++) {
    const dv = p[i * 3 + 1] - soma[1], ml = p[i * 3 + 2] - soma[2];
    if (ty[i] === 4 || (!hasApical && ty[i] === 3)) { vd[0] += dv; vd[1] += ml; }
    if (ty[i] === 3 || ty[i] === 4) dMax = Math.max(dMax, d[i]);
    else if (ty[i] === 2) { va[0] += dv; va[1] += ml; aMax = Math.max(aMax, d[i]); }
  }
  return (shapeMemo[key] = { key, info, p, ty, par, rad, n, d, soma, dendDir: Math.atan2(vd[1], vd[0]), axonDir: Math.atan2(va[1], va[0]), dMax, aMax });
}
export const turnTo = (from, want) => Math.atan2(want[1], want[0]) - from;
/* one neuron, its soma moved to (dvT, mlT) on the section at ap, turned by rot in that plane, grown out
   along its own paths (reveal: um of dendrite, revealA: um of axon); o.pulse: um along the axon where a spike is */
export function drawNeuron(c, sh, ap, dvT, mlT, rot, col, o) {
  o = o || {};
  const a = o.alpha == null ? 1 : o.alpha;
  if (a <= 0.001 || !sh) return null;
  const P = o.px || toPx;
  const o0 = P(ap, dvT, mlT), odv = P(ap, dvT + 1000, mlT), oml = P(ap, dvT, mlT + 1000);
  const ax = [(odv[0] - o0[0]) / 1000, (odv[1] - o0[1]) / 1000], am = [(oml[0] - o0[0]) / 1000, (oml[1] - o0[1]) / 1000];
  const { p, ty, par, rad, n, d, soma } = sh, cr = Math.cos(rot || 0), sr = Math.sin(rot || 0), mir = o.mirror ? -1 : 1;
  const X = new Float32Array(n), Y = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    const v0 = p[i * 3 + 1] - soma[1], m0 = mir * (p[i * 3 + 2] - soma[2]), ddv = v0 * cr - m0 * sr, dml = v0 * sr + m0 * cr;
    X[i] = o0[0] + ax[0] * ddv + am[0] * dml; Y[i] = o0[1] + ax[1] * ddv + am[1] * dml;
  }
  const rev = o.reveal == null ? 1e9 : o.reveal, revA = o.revealA == null ? 0 : o.revealA;
  const buckets = [[], [], [], []];
  for (let i = 0; i < n; i++) {
    const j = par[i];
    if (j < 0 || j >= n) continue;
    const t = ty[i];
    if (t === 2) { if (d[i] <= revA && (!o.keepA || (o.keepA[i] && o.keepA[j]))) buckets[3].push(i); continue; }
    if (t !== 3 && t !== 4 && t !== 1) continue;
    if (d[i] > rev) continue;
    const r = rad[i] || 0.5;
    buckets[r > 1.4 ? 0 : r > 0.7 ? 1 : 2].push(i);
  }
  const Wd = o.widths || [3.0, 2.0, 1.4, 1.0], cc = hexRgb(col);
  c.save(); c.globalAlpha = a; c.lineCap = 'round'; c.lineJoin = 'round';
  for (let pass = 0; pass < 2; pass++) {
    buckets.forEach((bk, bi) => {
      if (!bk.length) return;
      c.beginPath();
      for (const i of bk) { const j = par[i]; c.moveTo(X[j], Y[j]); c.lineTo(X[i], Y[i]); }
      if (pass === 0) { c.strokeStyle = bi === 3 ? 'rgba(4,6,9,0.3)' : 'rgba(4,6,9,0.6)'; c.lineWidth = Wd[bi] + 2.2; }
      else { c.strokeStyle = bi === 3 ? rgba(o.axonCol ? hexRgb(o.axonCol) : cc, 0.7 * (o.axonA == null ? 1 : o.axonA)) : col; c.lineWidth = Wd[bi]; }
      c.stroke();
    });
  }
  // a spike running out along the axon: the stretch of axon around pulse um glows
  if (o.pulse != null && o.pulse >= 0) {
    c.save();
    c.globalCompositeOperation = 'lighter';
    const pw = o.pulseW || 90;
    for (let pass = 0; pass < 2; pass++) {
      c.beginPath();
      for (const i of buckets[3]) {
        const dd = Math.abs(d[i] - o.pulse);
        if (dd > pw) continue;
        const j = par[i]; c.moveTo(X[j], Y[j]); c.lineTo(X[i], Y[i]);
      }
      c.strokeStyle = pass ? 'rgba(255,250,225,0.95)' : rgba(hexRgb(o.pulseCol || '#fff4c2'), 0.5);
      c.lineWidth = pass ? 2.2 : 7;
      c.stroke();
    }
    c.restore();
  }
  const r0 = o.soma == null ? 4.6 : o.soma;
  c.fillStyle = col; c.strokeStyle = 'rgba(4,6,9,0.85)'; c.lineWidth = 2.2;
  c.beginPath(); c.arc(o0[0], o0[1], r0, 0, Math.PI * 2); c.stroke(); c.fill();
  c.strokeStyle = 'rgba(255,255,255,0.75)'; c.lineWidth = 1; c.stroke();
  if (o.flash) {
    c.globalCompositeOperation = 'lighter';
    const g = c.createRadialGradient(o0[0], o0[1], 0, o0[0], o0[1], 36);
    g.addColorStop(0, rgba([255, 250, 220], 0.9 * o.flash)); g.addColorStop(1, 'rgba(255,240,200,0)');
    c.fillStyle = g; c.beginPath(); c.arc(o0[0], o0[1], 36, 0, Math.PI * 2); c.fill();
  }
  c.restore();
  return { X, Y, o0 };
}

/* ------------------------------------------------------------ regions, outlined over the 3D (film.js) */
export const REGIONS = {
  hipR: { ids: [375, 726], side: 'r' }, ec: { ids: [918, 926], side: 'r' }, lec: { ids: [918], side: 'r' }, mec: { ids: [926], side: 'r' },
  sub: { ids: [502, 484682470], side: 'r' }, dg: { ids: [726], side: 'r' }, ca3: { ids: [463], side: 'r' }, ca1: { ids: [382], side: 'r' },
  neo: { ids: [315], side: 'both', stride: 2 }, th: { ids: [549], side: 'both' }, mb: { ids: [313], side: 'both' }, str: { ids: [477], side: 'both' },
  ms: { ids: [564], side: 'both' }, hy: { ids: [1097], side: 'both' }, hipL: { ids: [375, 726], side: 'l' },
};
const regMemo = {};
function regionPts(key) {
  if (regMemo[key]) return regMemo[key];
  const RG = REGIONS[key], Bb = S3.blobs.brain50, L = Bb.arrays.labels, st = Bb.header.structures;
  const mem = new Uint8Array(st.length);
  st.forEach((s, i) => { if (RG.ids.some((id) => s.id === id || (s.path || []).includes(id))) mem[i] = 1; });
  const s = RG.stride || 1, NI = 264, NJ = 160, NK = 228;
  const sideOk = (k) => RG.side === 'both' || ((k * 50 + 25 >= 5700) === (RG.side === 'r'));
  const inR = (i, j, k) => i >= 0 && j >= 0 && k >= 0 && i < NI && j < NJ && k < NK && sideOk(k) && mem[L[(i * NJ + j) * NK + k]] === 1;
  const xs = [], aps = [];
  for (let i = 0; i < NI; i += s) for (let j = 0; j < NJ; j += s) for (let k = 0; k < NK; k += s) {
    if (!inR(i, j, k)) continue;
    if (inR(i - s, j, k) && inR(i + s, j, k) && inR(i, j - s, k) && inR(i, j + s, k) && inR(i, j, k - s) && inR(i, j, k + s)) continue;
    const w = W3(i * 50 + 25, j * 50 + 25, k * 50 + 25);
    xs.push(w[0], w[1], w[2]); aps.push(i * 50 + 25);
  }
  return (regMemo[key] = { p: new Float32Array(xs), ap: new Float32Array(aps), n: aps.length, size: s * 0.05 });
}
export function regionCentre(key) {
  const R = regionPts(key);
  let x = 0, y = 0, z = 0;
  for (let i = 0; i < R.n; i++) { x += R.p[3 * i]; y += R.p[3 * i + 1]; z += R.p[3 * i + 2]; }
  return [x / R.n, y / R.n, z / R.n];
}
const OG = 4, OGW = Math.ceil(W / OG) + 3, OGH = Math.ceil(H / OG) + 3;
const oMask = new Uint8Array(OGW * OGH), oT = new Float32Array(OGW * OGH), oF = new Float32Array(OGW * OGH);
let oCan = null, oCtx = null, oImg = null;
function camBasis() {
  const cm = S3.st.getCam(), f = norm(addv(cm.target, cm.pos, -1)), r = norm(cross(f, [0, 1, 0])), u = cross(r, f);
  return { o: cm.pos, f, r, u, s: (H / 2) / TV };
}
function regionMask(key, cut) {
  const RG = regionPts(key), B0 = camBasis(), { p, ap, n } = RG;
  const [ox, oy, oz] = B0.o, [fx, fy, fz] = B0.f, [rx, ry, rz] = B0.r, [ux, uy, uz] = B0.u, sc = B0.s;
  oMask.fill(0);
  let any = false;
  for (let i = 0; i < n; i++) {
    if (cut != null && ap[i] < cut) continue;
    const dx = p[3 * i] - ox, dy = p[3 * i + 1] - oy, dz = p[3 * i + 2] - oz, z = dx * fx + dy * fy + dz * fz;
    if (z < 0.05) continue;
    const X = W / 2 + (dx * rx + dy * ry + dz * rz) / z * sc, Y = H / 2 - (dx * ux + dy * uy + dz * uz) / z * sc;
    const cx = Math.floor(X / OG) + 1, cy = Math.floor(Y / OG) + 1, rr = Math.ceil(0.55 * RG.size * sc / z / OG);
    if (cx + rr < 0 || cy + rr < 0 || cx - rr >= OGW || cy - rr >= OGH) continue;
    for (let yy = Math.max(0, cy - rr); yy <= Math.min(OGH - 1, cy + rr); yy++) {
      const row = yy * OGW;
      for (let xx = Math.max(0, cx - rr); xx <= Math.min(OGW - 1, cx + rr); xx++) oMask[row + xx] = 1;
    }
    any = true;
  }
  if (!any) return false;
  for (let pass = 0; pass < 2; pass++) {
    for (let y = 0; y < OGH; y++) {
      const r = y * OGW;
      for (let x = 0; x < OGW; x++) {
        const m = pass ? oF[r + x] : oMask[r + x], l = x ? (pass ? oF[r + x - 1] : oMask[r + x - 1]) : m, rt = x < OGW - 1 ? (pass ? oF[r + x + 1] : oMask[r + x + 1]) : m;
        oT[r + x] = (l + 2 * m + rt) / 4;
      }
    }
    for (let y = 0; y < OGH; y++) {
      const r = y * OGW, up = y ? r - OGW : r, dn = y < OGH - 1 ? r + OGW : r;
      for (let x = 0; x < OGW; x++) oF[r + x] = (oT[up + x] + 2 * oT[r + x] + oT[dn + x]) / 4;
    }
  }
  return true;
}
function regionPath() {
  const path = new Path2D(), lv = 0.5, P0 = (i) => (i - 0.5) * OG;
  const seg = (a, b) => { path.moveTo(a[0], a[1]); path.lineTo(b[0], b[1]); };
  for (let y = 0; y < OGH - 1; y++) for (let x = 0; x < OGW - 1; x++) {
    const i = y * OGW + x, a = oF[i], b = oF[i + 1], d = oF[i + OGW], e = oF[i + OGW + 1];
    const code = (a > lv ? 8 : 0) | (b > lv ? 4 : 0) | (e > lv ? 2 : 0) | (d > lv ? 1 : 0);
    if (code === 0 || code === 15) continue;
    const X0 = P0(x), Y0 = P0(y);
    const T = () => [X0 + OG * (lv - a) / (b - a), Y0], Rr = () => [X0 + OG, Y0 + OG * (lv - b) / (e - b)];
    const Bm = () => [X0 + OG * (lv - d) / (e - d), Y0 + OG], Lf = () => [X0, Y0 + OG * (lv - a) / (d - a)];
    switch (code) {
      case 1: case 14: seg(Lf(), Bm()); break;
      case 2: case 13: seg(Bm(), Rr()); break;
      case 3: case 12: seg(Lf(), Rr()); break;
      case 4: case 11: seg(T(), Rr()); break;
      case 6: case 9: seg(T(), Bm()); break;
      case 7: case 8: seg(T(), Lf()); break;
      case 5: seg(T(), Lf()); seg(Bm(), Rr()); break;
      case 10: seg(T(), Rr()); seg(Lf(), Bm()); break;
    }
  }
  return path;
}
/* a region drawn over the 3D: a soft fill and a line round its silhouette; o.cut: the coronal cut (um) */
export function drawRegion(c, key, col, a, o) {
  o = o || {};
  if (a <= 0.01 || !S3.blobs.brain50 || !regionMask(key, o.cut)) return;
  if (!oCan) { oCan = document.createElement('canvas'); oCan.width = OGW; oCan.height = OGH; oCtx = oCan.getContext('2d'); oImg = oCtx.createImageData(OGW, OGH); }
  const rgb = hexRgb(col), d = oImg.data, fa = (o.fill == null ? 0.13 : o.fill) * 255;
  for (let i = 0, j = 0; i < oF.length; i++, j += 4) { d[j] = rgb[0]; d[j + 1] = rgb[1]; d[j + 2] = rgb[2]; d[j + 3] = Math.round(Math.min(1, oF[i] * 1.25) * fa); }
  oCtx.putImageData(oImg, 0, 0);
  c.save();
  c.globalAlpha = a; c.imageSmoothingEnabled = true; c.imageSmoothingQuality = 'high';
  c.drawImage(oCan, -OG, -OG, OGW * OG, OGH * OG);
  const path = regionPath();
  c.lineJoin = 'round'; c.lineCap = 'round';
  c.strokeStyle = 'rgba(3,5,8,0.7)'; c.lineWidth = 4.4; c.stroke(path);
  c.strokeStyle = col; c.lineWidth = o.lw || 2.0; c.stroke(path);
  c.restore();
}

/* ------------------------------------------------------------ 2D drawing helpers (labels, pins) */
export const FONT = "'InterDeck', 'Segoe UI', system-ui, sans-serif";
export function text(c, s, x, y, o) {
  o = o || {};
  c.save();
  c.font = (o.italic ? 'italic ' : '') + (o.w || 600) + ' ' + (o.size || 20) + 'px ' + FONT;
  c.textAlign = o.align || 'left'; c.textBaseline = o.base || 'middle';
  if (o.halo !== false) { c.lineJoin = 'round'; c.strokeStyle = o.haloCol || 'rgba(3,5,8,0.82)'; c.lineWidth = o.haloW || 5; c.strokeText(s, x, y); }
  c.fillStyle = o.color || '#eef2f6';
  c.fillText(s, x, y);
  const w = c.measureText(s).width;
  c.restore();
  return w;
}
/* a label tied to a point by a thin bent line */
export function pin(c, x, y, s, o) {
  o = o || {};
  const a = o.alpha == null ? 1 : o.alpha;
  if (a <= 0.01) return;
  const dx = o.dx == null ? 40 : o.dx, dy = o.dy == null ? -30 : o.dy;
  c.save(); c.globalAlpha = a;
  c.strokeStyle = 'rgba(230,236,242,0.6)'; c.lineWidth = 1.4;
  c.beginPath(); c.moveTo(x, y); c.lineTo(x + dx * 0.7, y + dy); c.lineTo(x + dx, y + dy); c.stroke();
  c.fillStyle = o.color || '#fff'; c.beginPath(); c.arc(x, y, o.r || 4, 0, Math.PI * 2); c.fill();
  c.strokeStyle = 'rgba(3,5,8,0.8)'; c.lineWidth = 1.5; c.stroke();
  const al = dx < 0 ? 'right' : 'left';
  text(c, s, x + dx + (dx < 0 ? -8 : 8), y + dy, { size: o.size || 22, w: o.w || 650, color: o.color || '#fff', align: al });
  if (o.sub) text(c, o.sub, x + dx + (dx < 0 ? -8 : 8), y + dy + (o.size || 22) * 0.95, { size: (o.size || 22) * 0.7, w: 500, color: 'rgba(220,228,236,0.8)', align: al });
  c.restore();
}
