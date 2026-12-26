// The v5 cross-sections in Sexton v4's atlas projection (xsec5.py --render, 2026-12-24).
// Runs after v4's atlas.js (inlined unchanged by xsec5_render.py) and uses its own pieces: decompress, voxel, pointAt,
// sliceThroughTrack, mapInk and the 25 um volume. drawV5 follows atlas.js's drawMaps line for line (section image,
// caption, haze of competing paths in "screen" blend, the white line with a tick every 2 contacts, the 500 um bar),
// with four changes a static slide needs:
//   - the line and the haze are the v5 map's (most likely probe and its competing paths), not the viewer's own search;
//   - both views are zoomed on the probe so the blades read on a slide (the viewer always shows the whole section);
//   - the recording's DS sinks, DS source and cell firing are drawn on the line in place of the picked contact;
//   - contact numbers at the line's ends and a key of what is drawn (the numbers and the scale bar's label wear a dark
//     halo so they read on the pale layers and under a bright glow).
"use strict";
const SINK = "#2f6bff", SOURCE = "#ff4b3e", CELLS = "#ffd23f", RING = "#ffffff", DARK = "#0b1d2a";
let VIEW = null;

async function ready() {
  if (!volume) { loading ??= decompress(); volume = await loading; }
}

async function drawRecording(rec) {
  await ready();
  const st = rec.best.step, L = Math.hypot(st[0], st[1], st[2]);
  const v = { a: st[0] / L, z: st[1] / L, x: st[2] / L };
  const best = { a: rec.best.top[0], z: rec.best.top[1], x: rec.best.top[2] };
  const depth = Array.from({ length: 64 }, (_, j) => j * L), span = depth[63];
  const height = Math.min(7000, Math.max(4275, best.z + span * v.z + 620));
  VIEW = { rec, best, v, depth, span, cor: sliceThroughTrack(true, best, v, height, span), side: sliceThroughTrack(false, best, v, height, span) };
  $("anatomy").querySelector("summary span").textContent = rec.title + " · where Sexton v5's map puts the probe · Jarvis Seahorse atlas";
  const seen = drawV5();
  key(seen);
  await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
  return { zoom: VIEW.zoom, seen: [...seen] };
}

function drawV5() {
  const { rec, best, v, depth, span, cor, side } = VIEW;
  const seen = new Set();
  const mid = pointAt(best, v, depth[31] + (depth[32] - depth[31]) / 2);
  for (const kind of ["coronal", "sagittal"]) {
    const front = kind === "coronal", data = front ? cor : side, cv = $(kind), c = cv.getContext("2d"), w = cv.clientWidth, h = cv.clientHeight;
    const ratio = window.devicePixelRatio || 1; cv.width = w * ratio; cv.height = h * ratio; c.scale(ratio, ratio);
    // the viewer's fit, then a zoom that keeps the probe and 600 um above and below it in view
    const px0 = Math.min((w - 8) / data.w, (h - 23) / data.h);
    const zoom = Math.max(1, Math.min(2.2, (data.h * atlas.um) / (span * v.z + 1200)));
    VIEW.zoom = zoom;
    const px = px0 * zoom, unit = px / atlas.um;
    const box = [4, 15, w - 8, h - 20], cx = box[0] + box[2] / 2, cy = box[1] + box[3] / 2;
    const left = cx - .5 * px - unit * ((front ? mid.x : mid.a) - data.base), top = cy - .5 * px - unit * mid.z;
    const x = (p) => left + .5 * px + unit * ((front ? p.x : p.a) - data.base), y = (p) => top + .5 * px + unit * p.z;
    c.save(); c.beginPath(); c.rect(...box); c.clip();
    c.drawImage(data.view, left, top, data.w * px, data.h * px);
    c.restore();
    // which layers show, for the key: every third pixel of the box, through the same oblique cut
    for (let sy = box[1]; sy < box[1] + box[3]; sy += 3) for (let sx = box[0]; sx < box[0] + box[2]; sx += 3) {
      const z = (sy - top - .5 * px) / unit, across = data.base + (sx - left - .5 * px) / unit;
      if (z < 0 || z >= data.h * atlas.um || across < data.base || across >= data.base + data.w * atlas.um) continue;
      const axis = pointAt(best, v, (z - best.z) / v.z);
      const k = front ? voxel(axis.a, z, across) : voxel(across, z, axis.x);
      if (k < 16) seen.add(k);
    }
    const ap = ((atlas.bregma[0] - best.a) / 1000).toFixed(2), ml = ((best.x - atlas.bregma[2]) / 1000).toFixed(2);
    c.fillStyle = "#b5d7da"; c.font = "12px Segoe UI,sans-serif";
    c.fillText((front ? "AP " + ap : "ML " + ml) + " mm" + (Math.abs(front ? v.a : v.x) > .001 ? " · oblique" : ""), box[0] + 3, 12);
    c.save(); c.beginPath(); c.rect(...box); c.clip();
    c.globalCompositeOperation = "screen"; c.lineCap = "round";
    // the haze: one stroke per position across the view and top depth, as the viewer keys its own
    const P = front ? rec.cor.paths : rec.sag.paths;
    let max = 0; for (const p of P) max = Math.max(max, p[4]);
    for (const p of P) {
      const Ld = 63 * 20 * p[3];                       // depth covered by the 64 contacts (v2's line geometry)
      const s0 = front ? { x: p[0], z: p[1], a: 0 } : { a: p[0], z: p[1], x: 0 };
      const e0 = front ? { x: p[0] + p[2] * Ld, z: p[1] + Ld, a: 0 } : { a: p[0] + p[2] * Ld, z: p[1] + Ld, x: 0 };
      c.strokeStyle = "rgba(91,208,255," + (.044 * p[4] / max) + ")"; c.lineWidth = px * 5;
      c.beginPath(); c.moveTo(x(s0), y(s0)); c.lineTo(x(e0), y(e0)); c.stroke();
    }
    c.restore();
    const line = (p) => { const end = pointAt(p, v, span); c.beginPath(); c.moveTo(x(p), y(p)); c.lineTo(x(end), y(end)); c.stroke(); };
    c.shadowColor = "#001728"; c.shadowBlur = 4; c.lineWidth = 2.5; c.strokeStyle = "#eefbff"; line(best);
    c.shadowBlur = 0; c.fillStyle = "#f7fffe";
    for (let j = 0; j < n; j += Math.max(1, Math.floor(n / 28))) { const p = pointAt(best, v, depth[j]); c.fillRect(x(p) - 3, y(p) - .5, 6, 1); }
    // contact numbers at the ends (1 = top), on the side away from the markers, with a dark halo so they read on the
    // pale layers (CA1 pyramidale) and under a bright glow
    const halo = (t, tx, ty) => { c.lineJoin = "round"; c.lineWidth = 3; c.strokeStyle = DARK; c.strokeText(t, tx, ty); c.fillText(t, tx, ty); };
    c.fillStyle = "#e6f4f6"; c.font = "600 11px Segoe UI,sans-serif"; c.textBaseline = "middle";
    const p1 = pointAt(best, v, depth[0]), p64 = pointAt(best, v, depth[63]);
    c.textAlign = "right"; halo("1", x(p1) - 7, y(p1)); halo("64", x(p64) - 7, y(p64));
    c.textAlign = "left"; c.textBaseline = "alphabetic";
    // the recording's own DS sinks and source on the line; cell firing just beside it
    for (const m of rec.marks || []) {
      if (!(m.contact >= 1 && m.contact <= 64)) continue;
      const p = pointAt(best, v, depth[m.contact - 1]);
      marker(c, m.marker, x(p) + (m.marker === "*" ? 10 : 0), y(p));
    }
    c.fillStyle = "#f8faf9"; c.fillRect(box[0] + 5, h - 14, 500 * unit, 2); c.font = "11px Segoe UI,sans-serif"; halo("500 µm", box[0] + 5, h - 19);
  }
  return seen;
}

function marker(c, kind, cx, cy, scale) {
  const s = scale || 1;
  c.save(); c.lineJoin = "round"; c.lineWidth = 1.3;
  c.beginPath();
  if (kind === "v" || kind === "^") {
    const r = 5.6 * s, d = kind === "v" ? 1 : -1;
    c.moveTo(cx - r, cy - d * r * .62); c.lineTo(cx + r, cy - d * r * .62); c.lineTo(cx, cy + d * r * .9); c.closePath();
    c.fillStyle = SINK; c.strokeStyle = RING;
  } else if (kind === "o") {
    c.arc(cx, cy, 4.6 * s, 0, Math.PI * 2); c.fillStyle = SOURCE; c.strokeStyle = RING;
  } else {
    const R = 6.4 * s, r = 2.7 * s;
    for (let i = 0; i < 10; i++) { const a = -Math.PI / 2 + i * Math.PI / 5, q = i % 2 ? r : R; c.lineTo(cx + q * Math.cos(a), cy + q * Math.sin(a)); }
    c.closePath(); c.fillStyle = CELLS; c.strokeStyle = DARK;
  }
  c.fill(); c.stroke(); c.restore();
}

function icon(draw, w, h) {
  const cv = document.createElement("canvas"), r = window.devicePixelRatio || 1;
  cv.width = w * r; cv.height = h * r; cv.style.width = w + "px"; cv.style.height = h + "px";
  const c = cv.getContext("2d"); c.scale(r, r); draw(c, w, h); return cv;
}

function key(seen) {
  let k = $("v5key");
  if (!k) { k = document.createElement("div"); k.id = "v5key"; $("anatomy").append(k); }
  k.replaceChildren();
  const row = (label) => { const d = document.createElement("div"); d.className = "row"; if (label) { const b = document.createElement("b"); b.textContent = label; d.append(b); } k.append(d); return d; };
  const item = (d, node, text) => { const s = document.createElement("span"); s.append(node, text); d.append(s); };
  const r1 = row("Drawn on the section");
  item(r1, icon((c, w, h) => { c.shadowColor = "#001728"; c.shadowBlur = 3; c.strokeStyle = "#eefbff"; c.lineWidth = 2.5; c.beginPath(); c.moveTo(3, h / 2); c.lineTo(w - 3, h / 2); c.stroke(); }, 22, 12), "v5's most likely probe (a tick every 2 contacts)");
  item(r1, icon((c, w, h) => { c.fillStyle = "#0f2b3c"; c.fillRect(0, 0, w, h); c.globalCompositeOperation = "screen"; for (let i = 0; i < 6; i++) { c.fillStyle = "rgba(91,208,255,.13)"; c.fillRect(2 + i, 1, w - 4 - 2 * i, h - 2); } }, 22, 12), "glow: other probes that fit, brighter = likelier");
  item(r1, icon((c) => { marker(c, "v", 8, 7, .85); marker(c, "^", 21, 7, .85); }, 30, 14), "DS sinks (upper, lower)");
  item(r1, icon((c) => marker(c, "o", 8, 7, .85), 16, 14), "DS source");
  item(r1, icon((c) => marker(c, "*", 8, 7, .85), 16, 14), "cells fire most (beside the line)");
  const r2 = row("Atlas layers");
  for (let i = 0; i < 16; i++) {
    if (!seen.has(i) || i === 15) continue;
    const sw = document.createElement("i"); sw.style.background = "#" + mapInk[i].toString(16).padStart(6, "0");
    item(r2, sw, names[i]);
  }
}
