/* ga_brain.js -- the 3D brain for the graphical abstract (render_brain.py drives it).

   Seahorse's stage, as the DS2 talk forked it (../../_DS2 TALK/code/src): the
   Allen CCFv3 brain as a ghost, the hippocampal formation as clay in the KCNT1
   poster's colours, a laminar probe in the dorsal hippocampus (the lab's own
   site, AP 7200 / ML 7100 um CCF) and one in M2 (secondary motor area, MOs),
   M2 outlined from the atlas's 50 um labels. The labels themselves are left to
   PowerPoint: this page reports where each anchor lands on the picture. */
import { boot3d, S3, W3, lookCam, yaw, camAt, proj, hpfW, drawRegion, REGIONS, regionCentre, probe } from '../../_DS2 TALK/code/src/stage.js';
import { blob } from '../../_DS2 TALK/code/src/data.js';

REGIONS.mos = { ids: [993], side: 'r' };          // MOs, secondary motor area (M2)
REGIONS.ent = { ids: [918, 926], side: 'r' };     // entorhinal cortex, lateral + medial

/* the atlas label (acronym) at a CCF point, from the 50 um volume */
function labelAt(ap, dv, ml) {
  const B = S3.blobs.brain50, L = B.arrays.labels, st = B.header.structures;
  const i = Math.floor(ap / 50), j = Math.floor(dv / 50), k = Math.floor(ml / 50);
  if (i < 0 || j < 0 || k < 0 || i >= 264 || j >= 160 || k >= 228) return null;
  const s = st[L[(i * 160 + j) * 228 + k]];
  return s ? (s.acronym || s.name || String(s.id)) : null;
}
/* down a column: [dv, acronym] wherever the label changes */
function column(ap, ml) {
  const out = [];
  let last = '__';
  for (let dv = 0; dv < 8000; dv += 25) {
    const a = labelAt(ap, dv, ml);
    if (a !== last) { out.push([dv, a]); last = a; }
  }
  return out;
}
/* is a CCF point inside MOs (or any structure whose path holds an id)? */
function inId(ap, dv, ml, id) {
  const B = S3.blobs.brain50, L = B.arrays.labels, st = B.header.structures;
  const i = Math.floor(ap / 50), j = Math.floor(dv / 50), k = Math.floor(ml / 50);
  if (i < 0 || j < 0 || k < 0 || i >= 264 || j >= 160 || k >= 228) return false;
  const s = st[L[(i * 160 + j) * 228 + k]];
  return !!s && (s.id === id || (s.path || []).includes(id));
}

const ov = document.getElementById('ov');
const cx = ov.getContext('2d');
let extra = null;   // a second probe, kept as a copy of the stage's own probe meshes

function shot(cfg) {
  const st = S3.st;
  st.setCut && st.setCut({ kind: 'none' });
  camAt(lookCam(cfg.target, cfg.dir, cfg.dist, cfg.sr || 0, cfg.su || 0));
  // the M2 probe first: built by the stage, then copied out so the hippocampal one can be built too
  const G = st.groups;
  if (extra) { G.probe.parent.remove(extra); extra = null; }
  if (cfg.m2probe) {
    probe(cfg.m2probe);
    extra = new st.THREE.Group();
    G.probe.children.forEach((o) => extra.add(o.clone()));
    G.probe.parent.add(extra);
  }
  probe(null);
  if (cfg.hprobe) probe(cfg.hprobe);
  if (cfg.heat) st.setHeat(cfg.heat, cfg.heatCol || '#ff6a2a'); else st.setHeat(null);
  // the overlay: outlines from the atlas
  const dpr = window.devicePixelRatio || 1;
  ov.width = 1920 * dpr; ov.height = 1080 * dpr;
  cx.setTransform(dpr, 0, 0, dpr, 0, 0);
  cx.clearRect(0, 0, 1920, 1080);
  for (const r of cfg.regions || []) drawRegion(cx, r.key, r.col, r.a == null ? 1 : r.a, { fill: r.fill, lw: r.lw });
  // where things land on the picture (the talk's 1920 x 1080 pixels)
  const at = {};
  for (const [k, w] of Object.entries(cfg.anchors || {})) { const p = proj(w); at[k] = [p[0], p[1]]; }
  return at;
}

async function main() {
  const host = document.getElementById('host');
  const ok = await boot3d(host);
  if (!ok) { window.GA_ERR = 'no webgl2'; return; }
  // a see-through background, so the picture sits on any card in PowerPoint (the stage clears opaque in its dark theme)
  const r = S3.st.renderer, clear = r.setClearColor.bind(r);
  r.setClearColor = (c) => clear(c, 0);
  S3.blobs.brain50 = await blob('brain50');
  window.GA = { S3, W3, lookCam, yaw, camAt, proj, hpfW, regionCentre, labelAt, column, inId, shot };
  window.GA_READY = true;
}
main().catch((e) => { window.GA_ERR = String(e && e.stack || e); });
