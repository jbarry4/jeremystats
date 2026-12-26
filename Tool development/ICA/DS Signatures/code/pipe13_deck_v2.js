// PIPE 13. The deck, version 2 (12-14): the user's comments on version 1 answered, with figures for every step.
//   NODE_PATH=%LOCALAPPDATA%/Jarvis/deckbuild/node_modules node pipe13_deck_v2.js <out.pptx>
// Reads %LOCALAPPDATA%/Jarvis/deckbuild/facts.json (pipe3), facts2.json (pipe12) and figs/*.png (pipe2, pipe8, pipe10a-c).
// Light, projector-safe: white background, dark ink, Cambria headings, Calibri body.
const pptxgen = require("pptxgenjs");
const path = require("path");
const fs = require("fs");

const WORK = path.join(process.env.LOCALAPPDATA, "Jarvis", "deckbuild");
const FIGS = path.join(WORK, "figs");
const F = JSON.parse(fs.readFileSync(path.join(WORK, "facts.json"), "utf8"));
const F2 = JSON.parse(fs.readFileSync(path.join(WORK, "facts2.json"), "utf8"));
const OUTFILE = process.argv[2];

const INK = "12241B", SOFT = "4C5C55", FAINT = "7A8A82", GREEN = "154734", TINT = "F2F6F3", LINE = "D7E1DB";
const BLUE = "1F6FEB", ORANGE = "E07B00", DS3C = "1A9E77", DSXC = "7B3294", GREYC = "9AA3A0", RED = "D1495B";
const STAGEC = ["6B7A72", "6B7A72", "154734", BLUE, RED];
const W = 13.333, H = 7.5, MX = 0.6;

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE";
pres.title = "Teasing apart DS1 and DS2, version 2";
pres.theme = { headFontFace: "Cambria", bodyFontFace: "Calibri" };

pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: "FFFFFF" },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: MX, y: 0.35, w: W - 2 * MX - 0.75, h: 0.95, fontFace: "Cambria",
      fontSize: 26, bold: true, color: INK, valign: "top", align: "left", margin: 0 }, text: "" } },
  ],
  slideNumber: { x: W - 0.9, y: H - 0.45, w: 0.5, h: 0.3, fontFace: "Calibri", fontSize: 10, color: FAINT, align: "right" },
});
pres.defineSlideMaster({ title: "TITLE", background: { color: "FFFFFF" }, objects: [] });

function px(file) {
  const b = fs.readFileSync(file);
  return { w: b.readUInt32BE(16), h: b.readUInt32BE(20) };
}
function img(s, name, x, y, w, h) {
  const f = path.join(FIGS, name);
  const d = px(f);
  let ww = w, hh = w * d.h / d.w;
  if (hh > h) { hh = h; ww = h * d.w / d.h; }
  s.addImage({ path: f, x: x + (w - ww) / 2, y: y + (h - hh) / 2, w: ww, h: hh, altText: name });
}
function title(s, t) { s.addText(t, { placeholder: "title" }); }
function body(s, items, x, y, w, h, size) {
  s.addText(items.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < items.length - 1 } })),
    { x, y, w, h, fontFace: "Calibri", fontSize: size || 16, color: INK, valign: "top", paraSpaceAfter: 7, margin: 0,
      isTextBox: true });
}
function note(s, t, x, y, w, h, size) {
  s.addText(t, { x, y, w, h, fontFace: "Calibri", fontSize: size || 12, color: SOFT, margin: 0, valign: "top", isTextBox: true });
}
function chip(s, n, x, y, d) {
  s.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: STAGEC[n] }, line: { color: STAGEC[n] } });
  s.addText(String(n), { x, y, w: d, h: d, align: "center", valign: "middle", fontFace: "Cambria", bold: true,
    fontSize: d > 0.6 ? 22 : 14, color: "FFFFFF", margin: 0, isTextBox: true });
}
function stageTag(s, n) { chip(s, n, W - MX - 0.5, 0.38, 0.5); }
function optChip(s, x, y, d) {
  s.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: "FFFFFF" }, line: { color: GREYC, width: 1.25, dashType: "dash" } });
  s.addText("+", { x, y, w: d, h: d, align: "center", valign: "middle", fontFace: "Cambria", bold: true,
    fontSize: d > 0.6 ? 22 : 14, color: GREYC, margin: 0, isTextBox: true });
}
function stat(s, x, y, w, big, small, color, h) {
  const hh = h || 1.35;
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h: hh, fill: { color: TINT }, line: { color: TINT }, rectRadius: 0.08 });
  s.addText(big, { x: x + 0.2, y: y + 0.1, w: w - 0.4, h: 0.7, fontFace: "Cambria", bold: true, fontSize: 30,
    color: color || GREEN, margin: 0, isTextBox: true });
  s.addText(small, { x: x + 0.2, y: y + 0.78, w: w - 0.4, h: hh - 0.85, fontFace: "Calibri", fontSize: 12, color: SOFT,
    margin: 0, valign: "top", isTextBox: true });
}
const M = F.mice, LABS = F.labs;
const f2 = (v) => (v === null || v === undefined ? "n/a" : v.toFixed(2));
const f0 = (v) => Math.round(v).toString();
const tot = (k) => LABS.reduce((a, l) => a + M[l][k], 0);
const kd = LABS.filter((l) => M[l].src === "Kilosort");
const nosort = LABS.filter((l) => M[l].src !== "Kilosort");
const listAnd = (a) => (a.length < 2 ? a.join("") : a.slice(0, -1).join(", ") + " and " + a[a.length - 1]);
const EX = F2.explain, DRU = EX.drift, VS = EX.m59_vs, SRC = F2.m26_source, SW = F2.sweep;
const dk = (k) => DRU[Object.keys(DRU).find((x) => x.startsWith(k))];

// 1. title
let s = pres.addSlide({ masterName: "TITLE" });
s.addText("Teasing apart DS1 and DS2 in the PTEN controls", { x: MX, y: 2.2, w: W - 2 * MX, h: 1.2, fontFace: "Cambria",
  fontSize: 40, bold: true, color: INK, margin: 0, isTextBox: true });
s.addText("Time order, drift correction, ICA + Kilosort, and the garbage we threw away", { x: MX, y: 3.45, w: W - 2 * MX, h: 0.6,
  fontFace: "Calibri", fontSize: 22, color: SOFT, margin: 0, isTextBox: true });
[1, 2, 3, 4].forEach((n, i) => chip(s, n, MX + i * 0.75, 4.55, 0.55));
optChip(s, MX + 4 * 0.75, 4.55, 0.55);
s.addText(`December 14, 2026 · version 2 · ${LABS.length} PTEN control recordings · H3 probe, 20 µm contacts`, { x: MX, y: 6.5,
  w: W - 2 * MX, h: 0.4, fontFace: "Calibri", fontSize: 14, color: FAINT, margin: 0, isTextBox: true });
s.addNotes("Version 2 answers the comments on version 1: every step now has figures, the drift step is checked against " +
  "Kilosort's own method and literature, the garbage thresholds are explained and swept, and the ICA versus Kilosort " +
  "disagreement in m59 has its own slide.");

// 2. the answer up front
s = pres.addSlide({ masterName: "CONTENT" });
title(s, "Every control but m22 now sorts into DS1 and DS2");
img(s, "final.png", MX, 1.3, W - 2 * MX, 4.35);
const split5 = LABS.filter((l) => M[l].final[0] >= 1 && l !== "m22");
stat(s, MX, 5.85, 3.95, `${split5.length} of ${LABS.length} split`, `into DS1 and DS2: ${listAnd(split5.filter((l) => l !== "m6"))}; m6 noisy, but it splits`);
stat(s, MX + 4.1, 5.85, 3.95, "2 are DS2 only", "m21 and m2: every DS is a DS2 (their one or two DS1-like DSs match no other control's DS1)", ORANGE);
stat(s, MX + 8.2, 5.85, 3.93, "1 does not split", "m22: no DS1 group without throwing away most of the recording", RED);
s.addNotes("The final figure: the mean CSD at the DS peak of the DS1s (blue) and DS2s (orange) that survive every step, " +
  "on one CSD scale for every mouse. The rest of the deck explains how each step works and why.");

// 3. the workflow
s = pres.addSlide({ masterName: "CONTENT" });
title(s, "Four steps, the same on every control, plus one optional view");
const steps = [
  ["Start", "Every DS of the recording in the order it happened, with no types: what the method is handed."],
  ["Drift correction", "Line every DS up on the same depth: the probe's drift, measured from the spikes the way Kilosort does it."],
  ["ICA + Kilosort", "ICA unmixes each DS into a few fixed generators; the cells (DS1s leave them quiet) pick the DS1 generator and vote on every DS."],
  ["Remove DS3 and garbage", "Drop in-between DSs, and garbage: DSs that look like no other control's DS1 or DS2."],
  ["Optional: concentrate", "For the eye only: sharpen each DS's strongest sink. The types do not change."],
];
const SWD = (W - 2 * MX - 4 * 0.22) / 5;
steps.forEach((st, i) => {
  const x = MX + i * (SWD + 0.22), opt = i === 4;
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.75, w: SWD, h: 3.9, fill: { color: opt ? "FFFFFF" : TINT },
    line: opt ? { color: GREYC, width: 1.25, dashType: "dash" } : { color: TINT }, rectRadius: 0.1 });
  if (opt) optChip(s, x + 0.22, 2.0, 0.7); else chip(s, i + 1, x + 0.22, 2.0, 0.7);
  s.addText(st[0], { x: x + 0.22, y: 2.9, w: SWD - 0.4, h: 0.75, fontFace: "Cambria", bold: true, fontSize: 18, color: opt ? FAINT : INK,
    italic: opt, margin: 0, valign: "top", isTextBox: true });
  s.addText(st[1], { x: x + 0.22, y: 3.7, w: SWD - 0.4, h: 1.85, fontFace: "Calibri", fontSize: 13, color: opt ? FAINT : SOFT, italic: opt,
    margin: 0, valign: "top", isTextBox: true });
  if (i < 3) s.addShape(pres.shapes.RIGHT_TRIANGLE, { x: x + SWD + 0.04, y: 3.55, w: 0.14, h: 0.3, fill: { color: LINE }, line: { color: LINE }, rotate: 90 });
});
note(s, "The battery's old types are kept only as a yardstick: separations are compared against them at the end.", MX, 6.0, W - 2 * MX, 0.5, 15);
s.addNotes("Every control goes through the same four steps with the same settings; nothing is tuned per mouse. The " +
  "final report (Final_Report_DS1_DS2.pdf) has one page per mouse in this order.");

// ---------------------------------------------------------------- step 2: drift
s = pres.addSlide({ masterName: "CONTENT" });
title(s, "Step 2: the probe barely moved");
stageTag(s, 2);
img(s, "drift.png", MX, 1.3, W - 2 * MX, 2.75);
body(s, [
  "Each session is cut into blocks; each block's spike depths make a histogram; each block is slid up or down until it best matches the session. The slide that fits best is the probe's drift at that time.",
  `Kilosort mice (${listAnd(kd)}): the probe moved ${Math.max(...kd.map((l) => M[l].drift)).toFixed(1)} µm at most, a quarter of a contact.`,
  `* No sort (${listAnd(nosort)}): the raw spike crossings cannot see shifts under about 20 µm, and the DS2s' own profiles move ${F.ds2_shift_max} µm or less there, so any drift is under half a contact.`,
  "Black: the drift applied. Grey: the CSD's own shift, which is not drift (next two slides).",
], MX, 4.25, W - 2 * MX, 3.0, 14);
s.addNotes("The shaded band is plus or minus 10 µm, half a contact.");

// is it standard?
s = pres.addSlide({ masterName: "CONTENT" });
title(s, "Is this standard? It follows Kilosort's own drift method");
stageTag(s, 2);
const hdr = (t) => ({ text: t, options: { bold: true, color: INK, fill: { color: "EEF2F7" } } });
const DB = F2.drift_blocks;
const blk = (b) => listAnd(kd.map((l) => `${l} ${DB[l][b].max_abs.toFixed(1)}`));
s.addTable([
  [hdr(""), hdr("Kilosort 4 (the lab's version, 4.0.37)"), hdr("Step 2 here")],
  ["What is binned", "every spike's depth and amplitude, per batch", "every spike's depth, per block"],
  ["Time window", "2 s batches", "60 s blocks; 2, 10 and 20 s give the same answer"],
  ["How it aligns", "each batch slid to match a template fingerprint, 10 rounds", "each block slid to match the session's mean, 5 rounds"],
  ["What is corrected", "the raw voltage, interpolated across contacts", "each DS's CSD, resampled along depth"],
  ["Switched on?", "yes by default (nblocks = 1); the lab's sorts had nblocks = 0", "always"],
], { x: MX, y: 1.4, w: 7.5, colW: [1.7, 2.95, 2.85], fontFace: "Calibri", fontSize: 12, color: SOFT, border: { type: "solid", color: LINE, pt: 0.75 },
  valign: "middle", margin: 0.06 });
note(s, `Largest drift by block length (µm): 2 s: ${blk("2")}. 60 s: ${blk("60")}.`, MX, 4.75, 7.5, 0.8, 12);
s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 8.45, y: 1.4, w: W - MX - 8.45, h: 5.3, fill: { color: TINT }, line: { color: TINT }, rectRadius: 0.08 });
s.addText("Sources", { x: 8.7, y: 1.55, w: 4, h: 0.4, fontFace: "Cambria", bold: true, fontSize: 16, color: INK, margin: 0, isTextBox: true });
s.addText([
  { text: "Steinmetz NA et al. (2021). Neuropixels 2.0: a miniaturized high-density probe for stable, long-term brain recordings. Science 372, eabf4588. ", options: { breakLine: false } },
  { text: "Introduced this registration of spike-depth histograms (Kilosort 2.5).", options: { italic: true, breakLine: true } },
  { text: " ", options: { breakLine: true, fontSize: 6 } },
  { text: "Pachitariu M, Sridhar S, Pennington J, Stringer C (2024). Spike sorting with Kilosort4. Nature Methods 21, 914-921. ", options: { breakLine: false } },
  { text: "The version the lab ran.", options: { italic: true, breakLine: true } },
  { text: " ", options: { breakLine: true, fontSize: 6 } },
  { text: "Kilosort 4.0.37 source: parameters.py, nblocks = \"Number of non-overlapping blocks for drift correction\" (default 1; 0 skips it); datashift.py, bin_spikes and align_block2. ", options: { breakLine: false } },
  { text: "Read directly from the package.", options: { italic: true, breakLine: true } },
  { text: " ", options: { breakLine: true, fontSize: 6 } },
  { text: "Garcia S et al. (2024). A modular implementation to handle and benchmark drift correction for high-density extracellular recordings. eNeuro 11(2). ", options: { breakLine: false } },
  { text: "Benchmarks this family of methods.", options: { italic: true } },
], { x: 8.7, y: 2.05, w: W - MX - 8.95, h: 4.5, fontFace: "Calibri", fontSize: 11.5, color: SOFT, valign: "top", margin: 0, isTextBox: true });
s.addNotes("Two honest differences from Kilosort: depth only (no amplitude axis), and the correction is applied to each " +
  "DS's CSD rather than to the raw voltage. Kilosort's 2 s batches were tried too and give the same answer. The papers " +
  "were cited from memory; the Kilosort parameter text was read from the 4.0.37 package itself.");

// drift unpacked
s = pres.addSlide({ masterName: "CONTENT" });
title(s, `m26: the DS pattern slides ${f0(dk("DS2 sink, upper"))}-${f0(dk("DS2 sink, lower"))} µm while the cells stay put`);
stageTag(s, 2);
img(s, "drift_unpack.png", MX, 1.3, 8.1, 4.4);
const srcTxt = `Test: line m26's DSs up by their own source instead (${f0(SRC.range_um)} µm over the session) and rerun. ICA + Kilosort gives the same labels for ${Math.round(SRC.same_label * 100)}% of the DSs (all ${SRC.source.ds1} DS1s). The same split just looks sharper: separation ${f2(SRC.spikes.sep)} becomes ${f2(SRC.source.sep)}. The slide blurs the picture; it does not change which DS is which.`;
body(s, [
  `Over 45 minutes the granule-layer source and both DS2 sinks move down together, ${f0(dk("granule"))}-${f0(dk("DS2 sink, lower"))} µm. The DS1-DS2 gap the split relies on is ${f0(dk("DS1 vs DS2 sink, lower"))}-${f0(dk("DS1 vs DS2 sink, upper"))} µm, so the slide is a third of it: not negligible.`,
  `The cells above, inside and below the dentate move ${dk("units").toFixed(1)} µm, and the spikes' registration finds ${dk("probe").toFixed(1)} µm. A moving probe would move them too, so the probe did not move: the DS currents themselves shifted.`,
  srcTxt,
], 8.95, 1.4, W - MX - 8.95, 5.6, 12.5);
s.addNotes("Version 1 said 'about 40 µm' from the CSD's running median over all DSs; measured on the DS2s alone, first " +
  "fifth to last fifth, it is 25-33 µm, with the source 22 µm. The other seven controls keep the spike-based correction.");

// ---------------------------------------------------------------- step 3: ICA in depth
s = pres.addSlide({ masterName: "CONTENT" });
title(s, "Step 3, ICA (1 of 4): a DS is a depth profile");
stageTag(s, 3);
img(s, "ica_a_profile.png", MX, 1.3, W - 2 * MX, 4.3);
body(s, [
  "At the DS peak, the CSD down the probe is one profile: sinks (blue, left) where current flows into the dendrites, sources (red, right) where it flows out.",
  "A DS2's sinks sit in the middle molecular layer; a DS1's sit further out, in the outer molecular layer, on both blades.",
  "Every DS is one such profile, one column in the heat map. ICA works on these profiles, one per DS.",
], MX, 5.75, W - 2 * MX, 1.6, 14);
s.addNotes("m26, the cleanest control. Depth 0 is midway between the two granule layers; dotted lines are the granule layers.");

s = pres.addSlide({ masterName: "CONTENT" });
title(s, `ICA (2 of 4): every DS is mixed from ${EX.ica.k} fixed generators`);
stageTag(s, 3);
img(s, "ica_b_generators.png", MX, 1.3, 7.4, 4.6);
body(s, [
  "The idea: a few current generators sit at fixed depths. Each DS turns each one up or down, and the profile we record is their sum.",
  "ICA (independent component analysis) finds those generators from the DSs alone: it looks for the few depth profiles whose doses vary as independently as possible from DS to DS.",
  `First PCA keeps the shapes that carry 95% of the variation (${EX.ica.k} in m26); FastICA then rotates them into independent generators.`,
  "Nothing about DS1 or DS2 is told to ICA. The labels come after: the DS1 generator is the one whose sinks sit outward on both blades.",
], 8.2, 1.4, W - MX - 8.2, 5.6, 13);
s.addNotes(`The sum of each DS's generator parts reproduces the DS to within ${Math.round(EX.ica.recon_err * 100)}% (median).`);

s = pres.addSlide({ masterName: "CONTENT" });
title(s, "ICA (3 of 4): a DS1 is the average DS plus a big dose of generator 4");
stageTag(s, 3);
img(s, "ica_c_decomp.png", MX, 1.3, W - 2 * MX, 4.5);
body(s, [
  "Left: adding generator 4 to the average DS fades the main sinks and brings in sinks further out (blue): DS1-like. Subtracting it does the opposite (orange): DS2-like.",
  "Middle and right: a DS2 carries a little less of generator 4 than average; a DS1 carries a lot. The bars are each DS's dose of each generator.",
], MX, 5.95, W - 2 * MX, 1.4, 14);
s.addNotes("Doses are relative to the average DS (0 = average).");

s = pres.addSlide({ masterName: "CONTENT" });
title(s, "ICA (4 of 4): the generators' sinks seed the split");
stageTag(s, 3);
img(s, "ica_d_scatter.png", MX, 1.3, 5.6, 4.6);
img(s, "ica_e_plane.png", MX + 5.9, 1.3, 6.3, 4.6);
body(s, [
  "Left: in m26 the DS1s are exactly the DSs that switch generator 4 on.",
  "Right: each DS as one dot, where its sink sits on each blade. The two generators' own sinks (X) seed a two-group fit; 80% certainty or more makes a DS1 or DS2, anything in between a DS3.",
], MX, 6.0, W - 2 * MX, 1.3, 13.5);

s = pres.addSlide({ masterName: "CONTENT" });
title(s, "ICA alone rescued m60, chose the nearer generator in m59, and found nothing in m22");
stageTag(s, 3);
img(s, "ica_outcomes.png", MX, 1.4, 8.0, 5.3);
body(s, [
  `m60: the old types sat at ${f2(M.m60.sep[0])}. ICA's DS1 generator (blue X) sits far out on both blades and pulls a clean group: ${f2(M.m60.sep[2])}.`,
  `m59: two generators sit outward. ICA takes the nearer one, and its "DS1s" are a tail of the DS2 cloud: ${f2(M.m59.sep[0])} to ${f2(M.m59.sep[2])}.`,
  `m22: the far generator has no cloud of DSs around it, so ICA's "DS1s" are just DS2s with sinks a little further out: ${f2(M.m22.sep[0])} to ${f2(M.m22.sep[2])}.`,
  "Sinks alone cannot break the tie in m59. The cells can (next slides).",
], 8.85, 1.5, W - MX - 8.85, 5.5, 13);
s.addNotes("Bottom row: the mean CSD of ICA's DS1 and DS2 groups. In m60 the two profiles differ; in m59 and m22 the blue " +
  "line is a weaker copy of the orange one.");

// ---------------------------------------------------------------- step 3: Kilosort
s = pres.addSlide({ masterName: "CONTENT" });
title(s, "Step 3, Kilosort: DS1s leave the dentate cells quiet");
stageTag(s, 3);
img(s, "cells.png", MX, 1.4, 7.6, 3.6);
body(s, [
  "DS2s make the dentate cells fire about 10 to 12 times baseline; DS1s barely move them.",
  "Measure: firing in -10 to +15 ms beyond what the DS's size predicts, so it is not just that DS1s are smaller.",
  `Kilosort's units where the lab has a sort (${listAnd(kd)}); elsewhere the raw threshold crossings from the 30 kHz recording, which match Kilosort per DS at r 0.86 to 0.91.`,
], 8.5, 1.4, 4.25, 5.6, 14);
s.addNotes("m26 with Kilosort: P 2e-07. m61: P 2e-06. Raw P values, exploratory, no correction.");

s = pres.addSlide({ masterName: "CONTENT" });
title(s, "\"Outward\": away from the granule layer, on both blades at once");
stageTag(s, 3);
img(s, "outward.png", MX, 1.3, W - 2 * MX, 4.6);
body(s, [
  "Each blade's sinks are measured from that blade's own granule layer, outward into the molecular layer (up for the upper blade, down for the lower).",
  "A generator is a DS1 candidate when its sinks sit at least 1.25 times as far out as the typical DS's on BOTH blades (the shaded corner). In m59 that is generators 1 and 4.",
], MX, 6.0, W - 2 * MX, 1.35, 13.5);

const CA = EX.cands;
const cBest = CA.reduce((a, c) => (c.llr > a.llr ? c : a), CA[0]);
const cIca = CA.find((c) => c.ica);
s = pres.addSlide({ masterName: "CONTENT" });
title(s, "The cells pick the DS1 generator: m59 step by step");
stageTag(s, 3);
img(s, "cellspick.png", MX, 1.3, 8.0, 5.85);
body(s, [
  `1. Each candidate seeds a split on the sinks alone (top row). Generator ${cIca.k}, ICA's pick, makes ${cIca.n1} DS1s; generator ${cBest.k} makes ${cBest.n1}.`,
  "2. The cells score each split's DS1 group: for every DS, how much more its firing looks like a DS1's than a DS2's (learned on m26 and m61), summed (bottom row).",
  `3. The higher score wins: generator ${cBest.k} (${cBest.llr.toFixed(1)} against ${cIca.llr.toFixed(1)}). Its DS1s are quiet; ICA's pick's are not.`,
  "4. From the winner, sinks and cells are weighed together for every DS, and the DS1 group is held near the generator so the DS2 cloud cannot swallow it.",
], 8.8, 1.4, W - MX - 8.8, 5.8, 12.5);
s.addNotes("The cells' measure in m59 comes from the raw spike crossings: m59 has no Kilosort sort.");

s = pres.addSlide({ masterName: "CONTENT" });
title(s, "m59: ICA and the cells disagree, and the cells win");
stageTag(s, 3);
img(s, "m59_vs.png", MX, 1.3, 8.3, 5.5);
const a1 = VS["ICA alone"], b1 = VS["ICA + the cells (final)"];
body(s, [
  `Cells: ICA's ${a1.n1} DS1s fire like DS2s (median z ${a1.z1.toFixed(2)}, P ${a1.p.toFixed(2)}); the final ${b1.n1} are silent (z ${b1.z1.toFixed(2)}, P ${b1.p.toExponential(1)}).`,
  `Shape: the final DS1s match the other controls' DS1 template (cosine ${b1.cos1.toFixed(2)}); ICA's do not (${a1.cos1.toFixed(2)}).`,
  `Depth: the final DS1 sinks sit ${b1.sink[0]} µm out on the upper blade, where m26, m61 and m60 put theirs (210-243); ICA's sit at ${a1.sink[0]}, inside the DS2 range.`,
  "Why the cells get the casting vote: they are a second, independent measurement. The sinks alone offered two answers; only one of them is quiet, shaped and placed like every other control's DS1.",
], 9.1, 1.4, W - MX - 9.1, 5.6, 12.5);
s.addNotes("Raw P values, exploratory. The final DS1s keep their type in all 200 bootstrap refits.");

// ---------------------------------------------------------------- step 4: garbage
s = pres.addSlide({ masterName: "CONTENT" });
title(s, `Step 4: ${tot("ds3") + tot("dsx")} of ${tot("n")} DSs thrown away, ${tot("dsx")} of them garbage`);
stageTag(s, 4);
s.addChart(pres.charts.BAR, [
  { name: "DS1 kept", labels: LABS, values: LABS.map((l) => M[l].final[0]) },
  { name: "DS2 kept", labels: LABS, values: LABS.map((l) => M[l].final[1]) },
  { name: "DS3 removed", labels: LABS, values: LABS.map((l) => M[l].ds3) },
  { name: "Garbage removed", labels: LABS, values: LABS.map((l) => M[l].dsx) },
], { x: MX, y: 1.4, w: 7.4, h: 5.5, barDir: "bar", barGrouping: "percentStacked", chartColors: [BLUE, ORANGE, DS3C, DSXC],
  catAxisLabelFontSize: 14, catAxisLabelColor: INK, valAxisLabelFontSize: 11, valAxisLabelColor: SOFT, catAxisOrientation: "maxMin",
  catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", valGridLine: { color: LINE, size: 0.5 }, catGridLine: { style: "none" },
  showLegend: true, legendPos: "t", legendFontSize: 12, legendFontFace: "+mn-lt", valAxisLabelFormatCode: "0%" });
body(s, [
  `DS3: in-between DSs. After ICA + Kilosort there were ${tot("ds3")}, all in ${listAnd(LABS.filter((l) => M[l].ds3 > 0))}.`,
  "Garbage: a DS1 or DS2 that looks like no other control's DS of its type, by its sinks or by its cells (next three slides).",
  `Most garbage: m59 (${M.m59.dsx}) and m26 (${M.m26.dsx}), DSs shaped unlike the other controls'.`,
], 8.3, 1.5, 4.45, 5.6, 14);
s.addNotes("Bars are shares of each mouse's DSs, so mice with 70 and 560 DSs read on one scale.");

s = pres.addSlide({ masterName: "CONTENT" });
title(s, "Garbage by the sinks: shaped unlike the clean controls' DSs");
stageTag(s, 4);
img(s, "garbage_sinks.png", MX, 1.3, W - 2 * MX, 4.4);
body(s, [
  "Templates: the average shape of the DS1s and of the DS2s in m26, m61 and m60, each blade measured outward from its own granule layer (each mouse is left out of its own template).",
  `Every DS gets a match score against its own type's template (cosine: 1 = the same shape). Garbage = a score below what 95% of the template controls' own DSs reach: ${F.floor["1"]} for DS1, ${F.floor["2"]} for DS2.`,
], MX, 5.85, W - 2 * MX, 1.5, 13);

s = pres.addSlide({ masterName: "CONTENT" });
title(s, "Garbage by the cells: firing that points to the other type");
stageTag(s, 4);
img(s, "garbage_cells.png", MX, 1.3, W - 2 * MX, 4.3);
body(s, [
  `A DS1 busier than 99% of the template controls' DS1s (z above ${F.cells.ds1_above}), or a DS2 quieter than 99% of their DS2s (z below ${F.cells.ds2_below}).`,
  "One-sided on purpose: a quiet DS1 or a busy DS2 is just a clear example of its type, never garbage. Most garbage is decided by the sinks (right).",
], MX, 5.85, W - 2 * MX, 1.5, 13.5);

// why there: the sweep
s = pres.addSlide({ masterName: "CONTENT" });
title(s, "Why 5%? The clean controls barely notice; four mice depend on it");
stageTag(s, 4);
const pcs = ["1", "2.5", "5", "10", "20"];
const cell = (o) => `${o.removed} / ${o.ds1}`;
const rowsT = [[hdr("Sinks' floor"), ...LABS.map((l) => hdr(l))]];
pcs.forEach((p) => {
  const o = SW.sinks[p].mice;
  rowsT.push([{ text: `${p}%${p === "5" ? " (used)" : ""}`, options: { bold: p === "5", color: INK, fill: { color: p === "5" ? "EAF4EA" : "FFFFFF" } } },
    ...LABS.map((l) => ({ text: cell(o[l]), options: { fill: { color: p === "5" ? "EAF4EA" : "FFFFFF" } } }))]);
});
s.addTable(rowsT, { x: MX, y: 1.4, w: W - 2 * MX, colW: [1.6, ...LABS.map(() => (W - 2 * MX - 1.6) / LABS.length)], fontFace: "Calibri",
  fontSize: 12.5, color: SOFT, align: "center", valign: "middle", border: { type: "solid", color: LINE, pt: 0.75 }, margin: 0.05 });
note(s, "Each cell: DSs thrown away / DS1s left. The cells' cut swept from 0.5% to 5% changes at most a few DS1s (m60 16 to 15).",
  MX, 3.95, W - 2 * MX, 0.5, 12);
const sep5 = (l, p) => f2(SW.sinks[p].mice[l].sep);
body(s, [
  "5% is the conventional 95% reference range, taken on the clean controls' own DSs: by design it would throw away 1 in 20 of them. The same floor is used for every mouse.",
  `m26, m61 and m60 hold from 1% to 20% (m26 ${sep5("m26", "1")} to ${sep5("m26", "20")}, m61 ${sep5("m61", "1")} to ${sep5("m61", "20")}, m60 ${sep5("m60", "1")} to ${sep5("m60", "20")}).`,
  "m59 and m6 lose every DS1 at 10%: their DS1s match the template only moderately (around 0.5). m21 keeps its one DS1 at 1-2.5%, m2 one at 1%.",
  "The cells' cut is stricter (1%) because a single DS's firing is noisy; it decides little on its own.",
], MX, 4.5, W - 2 * MX, 2.8, 13);
s.addNotes("Separation at each floor is in data/garbage_sweep.json. A floor of 5% is the conventional choice; 10% would cost m59 and m6 their DS1s.");

// m22
s = pres.addSlide({ masterName: "CONTENT" });
title(s, "m22: a clean split has to be carved, not found");
stageTag(s, 4);
img(s, "m22_trim_profiles.png", MX, 1.3, W - 2 * MX, 3.95);
const m22s = SW.sinks;
body(s, [
  `The trim has no threshold to turn. It drops the one DS whose removal raises the separation most, again and again, until 0.80 (m26's level). It needed ${F2.m22_trim.dropped} of 226.`,
  "The profiles show how: within 50 drops ICA's DS1 group is down to 3; after that it whittles the DS2s down to the 23 that differ most from those 3. The split is manufactured.",
  `The method's real knob is the garbage floor. Raising it from 5% to 20% throws away ${m22s["5"].mice.m22.removed} then ${m22s["20"].mice.m22.removed} of m22's DSs and leaves ${m22s["5"].mice.m22.ds1} then ${m22s["20"].mice.m22.ds1} DS1s: it never creates a DS1 group.`,
], MX, 5.35, W - 2 * MX, 2.0, 12.5);
s.addNotes("Start of the trim: ICA's 21 DS1s. Any start (garbage, old DS1s, quiet cells) needs 200 to 215 drops.");

// one mouse through every step
s = pres.addSlide({ masterName: "CONTENT" });
title(s, "One control through every step: m59");
img(s, "report_m59.png", 0.3, 1.2, W - 0.6, 5.35);
note(s, "Left to right: in time order, drift-corrected, ICA + Kilosort, DS3s and garbage removed, and (dashed, faint) the optional " +
  "concentrated view. Blue = sink. The same page for every control is in Final_Report_DS1_DS2.pdf.", MX, 6.6, W - 2 * MX, 0.6, 12);
s.addNotes("The first two panels are unsorted: they show the DSs as they came. Types appear at step 3.");

// separation: the good news, now that the cells are known
s = pres.addSlide({ masterName: "CONTENT" });
title(s, `The payoff: m60 and m59 go from about 0.55 to ${f2(M.m60.sep[4])} and ${f2(M.m59.sep[4])}`);
s.addChart(pres.charts.BAR, [
  { name: "Old types", labels: LABS, values: LABS.map((l) => M[l].sep[0] === null ? 0 : M[l].sep[0]) },
  { name: "Final", labels: LABS, values: LABS.map((l) => M[l].sep[4] === null ? 0 : M[l].sep[4]) },
], { x: MX, y: 1.4, w: 8.2, h: 5.4, barDir: "col", barGrouping: "clustered", chartColors: [GREYC, GREEN],
  showValue: false, valAxisMinVal: 0, valAxisMaxVal: 1, valAxisLabelFontSize: 12, catAxisLabelFontSize: 14, catAxisLabelColor: INK,
  valAxisLabelColor: SOFT, catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", valGridLine: { color: LINE, size: 0.5 },
  catGridLine: { style: "none" }, showLegend: true, legendPos: "t", legendFontSize: 13, legendFontFace: "+mn-lt",
  showTitle: true, title: "Separation index (1 = DS1 and DS2 do not overlap)", titleFontSize: 14, titleColor: INK, titleFontFace: "+mn-lt" });
body(s, [
  `m26 and m61 were already clean and stay clean (${f2(M.m26.sep[4])}, ${f2(M.m61.sep[4])}).`,
  "m60 and m59 sat near 0.55, as good as a coin flip; now they are among the cleanest.",
  "The old types also got the cells backwards in places: m22's old DS1s made the cells fire more than its DS2s. The final DS1s are quiet everywhere.",
  `No green bar for m21, m22 and m2: they end with one DS1 or none. m6 splits but stays noisy (${f2(M.m6.sep[4])}).`,
], 9.1, 1.6, 3.65, 5.4, 14);
s.addNotes("Separation: the overlap of the DS1s' and DS2s' sink profiles, DS3s left out.");

// optional concentration
s = pres.addSlide({ masterName: "CONTENT" });
title(s, "Optional: concentrating the sinks, for the eye only");
optChip(s, W - MX - 0.5, 0.38, 0.5);
img(s, "conc.png", MX, 1.35, W - 2 * MX, 3.6);
body(s, [
  "Each DS's sinks and sources are divided by their own peak and cubed: 90% of the peak keeps 73%, 50% keeps 12%, 30% keeps 3%. Broad sinks show where their strongest part sits.",
  "The types are the final types from step 4; only the picture changes.",
  "Sorting on the concentrated sinks inside the method was tried too: no split improved (m59 0.93 to 0.94, m60 0.87 to 0.83, m6 stays 0.07), so it stays a visual aid.",
], MX, 5.15, W - 2 * MX, 2.1, 14);

// final figure
s = pres.addSlide({ masterName: "CONTENT" });
title(s, "The final figure: what survives every step");
img(s, "final.png", MX, 1.3, W - 2 * MX, 4.5);
body(s, [
  "Each line is the mean CSD at the DS peak (plus or minus s.e.m.) of the DSs that survive: drift-corrected, typed by ICA + Kilosort, DS3s and garbage removed.",
  "Sinks to the left; dotted lines are the granule layers; one CSD scale (µA/mm²) for every mouse, so sizes compare across mice.",
  "Wherever there are DS1s, their sinks sit further from the granule layer than DS2's on both blades: 60 to 140 µm in m26, m61, m60 and m59; 75 µm (upper) and 36 µm (lower) in m6.",
], MX, 5.9, W - 2 * MX, 1.4, 14);
s.addNotes("The per-mouse DS1 and DS2 labels behind it are in data/pipe.npz (key final|<mouse>: 1 DS1, 2 DS2, 0 removed).");

// decisions + the Kilosort question
s = pres.addSlide({ masterName: "CONTENT" });
title(s, "Where things stand, and the Kilosort question");
const cards = [
  ["Settled", `m26, m61, m60, m59 split cleanly; m6 splits but is noisy; m21 and m2 are DS2 only; m22 does not split and stays out of DS1 comparisons.`],
  ["Why \"no Kilosort sort\"?", `The lab ran Kilosort on four of these sessions (${listAnd(kd)}). ${listAnd(nosort)} have sorts of other sessions or none, so their cells are the raw spike crossings, which match Kilosort at r 0.86-0.91 where both exist.`],
  ["Does it need a human?", "No. Kilosort 4 runs on its own (curating the units by hand is optional). It needs a GPU: this PC's GTX 1070 or the VACC. Running it on the other four, with its drift correction on, is the next step if wanted."],
  ["m26's sliding DSs", `Lining m26 up by its own source keeps every label and sharpens its picture (${f2(SRC.spikes.sep)} to ${f2(SRC.source.sep)}). Adopt it? m26 is a template, so its tighter DSs would raise the garbage floor for every mouse (${f2(SRC.floor_spikes["1"])} to ${f2(SRC.floor_source["1"])}).`],
  ["Exploratory numbers", `Every P value here is raw, with no correction, from ${LABS.length} control recordings.`],
  ["Next", "Carry the final labels into the DS story menu and run the PTEN mice through the same four steps."],
];
const CW = (W - 2 * MX - 2 * 0.25) / 3;
cards.forEach((c, i) => {
  const x = MX + (i % 3) * (CW + 0.25), y = 1.4 + Math.floor(i / 3) * 2.95;
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w: CW, h: 2.75, fill: { color: TINT }, line: { color: TINT }, rectRadius: 0.1 });
  s.addText(c[0], { x: x + 0.25, y: y + 0.2, w: CW - 0.5, h: 0.45, fontFace: "Cambria", bold: true, fontSize: 18, color: INK, margin: 0, isTextBox: true });
  s.addText(c[1], { x: x + 0.25, y: y + 0.72, w: CW - 0.5, h: 1.95, fontFace: "Calibri", fontSize: 13, color: SOFT, margin: 0, valign: "top", isTextBox: true });
});
s.addNotes("Kilosort 4 is a pip install plus a CUDA build of PyTorch; the sort itself is automatic.");

pres.writeFile({ fileName: OUTFILE }).then(() => console.log("wrote " + OUTFILE));
