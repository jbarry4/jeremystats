// PIPE 4. The deck: how DS1 and DS2 were teased apart in the PTEN controls (ICA, Kilosort, drift, what was thrown away).
//   NODE_PATH=%LOCALAPPDATA%/Jarvis/deckbuild/node_modules node pipe4_deck.js <out.pptx>
// Reads %LOCALAPPDATA%/Jarvis/deckbuild/facts.json and figs/*.png (pipe2_figures.py, pipe3_deck_facts.py).
// Light, projector-safe: white background, dark ink, Cambria headings, Calibri body.
const pptxgen = require("pptxgenjs");
const path = require("path");
const fs = require("fs");

const WORK = path.join(process.env.LOCALAPPDATA, "Jarvis", "deckbuild");
const FIGS = path.join(WORK, "figs");
const F = JSON.parse(fs.readFileSync(path.join(WORK, "facts.json"), "utf8"));
const OUTFILE = process.argv[2];

const INK = "12241B", SOFT = "4C5C55", FAINT = "7A8A82", GREEN = "154734", TINT = "F2F6F3", LINE = "D7E1DB";
const BLUE = "1F6FEB", ORANGE = "E07B00", DS3C = "1A9E77", DSXC = "7B3294", GREYC = "9AA3A0";
const STAGEC = ["6B7A72", "6B7A72", "154734", BLUE, "D1495B"];
const W = 13.333, H = 7.5, MX = 0.6;

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE";
pres.title = "Teasing apart DS1 and DS2";
pres.theme = { headFontFace: "Cambria", bodyFontFace: "Calibri" };

pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: "FFFFFF" },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: MX, y: 0.35, w: W - 2 * MX - 0.75, h: 0.95, fontFace: "Cambria",
      fontSize: 28, bold: true, color: INK, valign: "top", align: "left", margin: 0 }, text: "" } },
  ],
  slideNumber: { x: W - 0.9, y: H - 0.45, w: 0.5, h: 0.3, fontFace: "Calibri", fontSize: 10, color: FAINT, align: "right" },
});
pres.defineSlideMaster({ title: "TITLE", background: { color: "FFFFFF" }, objects: [] });

function px(file) {
  const b = fs.readFileSync(file);
  return { w: b.readUInt32BE(16), h: b.readUInt32BE(20) };
}
function img(s, name, x, y, w, h) {
  // fit inside the box, keep the aspect ratio, center
  const f = path.join(FIGS, name);
  const d = px(f);
  let ww = w, hh = w * d.h / d.w;
  if (hh > h) { hh = h; ww = h * d.w / d.h; }
  s.addImage({ path: f, x: x + (w - ww) / 2, y: y + (h - hh) / 2, w: ww, h: hh, altText: name });
}
function title(s, t) { s.addText(t, { placeholder: "title" }); }
function body(s, items, x, y, w, h, size) {
  s.addText(items.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < items.length - 1 } })),
    { x, y, w, h, fontFace: "Calibri", fontSize: size || 16, color: INK, valign: "top", paraSpaceAfter: 8, margin: 0,
      isTextBox: true });
}
function chip(s, n, x, y, d) {
  s.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: STAGEC[n] }, line: { color: STAGEC[n] } });
  s.addText(String(n), { x, y, w: d, h: d, align: "center", valign: "middle", fontFace: "Cambria", bold: true,
    fontSize: d > 0.6 ? 22 : 14, color: "FFFFFF", margin: 0, isTextBox: true });
}
function stageTag(s, n, label) {
  chip(s, n, W - MX - 0.5, 0.38, 0.5);
}
function optChip(s, x, y, d) {
  s.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: "FFFFFF" }, line: { color: GREYC, width: 1.25, dashType: "dash" } });
  s.addText("+", { x, y, w: d, h: d, align: "center", valign: "middle", fontFace: "Cambria", bold: true,
    fontSize: d > 0.6 ? 22 : 14, color: GREYC, margin: 0, isTextBox: true });
}
function stat(s, x, y, w, big, small, color) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h: 1.35, fill: { color: TINT }, line: { color: TINT }, rectRadius: 0.08 });
  s.addText(big, { x: x + 0.2, y: y + 0.1, w: w - 0.4, h: 0.7, fontFace: "Cambria", bold: true, fontSize: 32,
    color: color || GREEN, margin: 0, isTextBox: true });
  s.addText(small, { x: x + 0.2, y: y + 0.78, w: w - 0.4, h: 0.5, fontFace: "Calibri", fontSize: 12, color: SOFT,
    margin: 0, valign: "top", isTextBox: true });
}
const M = F.mice, LABS = F.labs;
const f2 = (v) => (v === null || v === undefined ? "n/a" : v.toFixed(2));
const clean = LABS.filter((l) => M[l].final[0] >= 1 && M[l].sep[4] !== null && M[l].sep[4] >= 0.8);
const ds2only = LABS.filter((l) => M[l].final[0] === 0);
const tot = (k) => LABS.reduce((a, l) => a + M[l][k], 0);

// 1. title
let s = pres.addSlide({ masterName: "TITLE" });
s.addText("Teasing apart DS1 and DS2 in the PTEN controls", { x: MX, y: 2.2, w: W - 2 * MX, h: 1.2, fontFace: "Cambria",
  fontSize: 40, bold: true, color: INK, margin: 0, isTextBox: true });
s.addText("Random order, drift correction, ICA + Kilosort, and the garbage we threw away", { x: MX, y: 3.45, w: W - 2 * MX, h: 0.6,
  fontFace: "Calibri", fontSize: 22, color: SOFT, margin: 0, isTextBox: true });
[1, 2, 3, 4].forEach((n, i) => chip(s, n, MX + i * 0.75, 4.55, 0.55));
optChip(s, MX + 4 * 0.75, 4.55, 0.55);
s.addText(`December 14, 2026 · ${LABS.length} PTEN control recordings · H3 probe, 20 um contacts`, { x: MX, y: 6.5, w: W - 2 * MX,
  h: 0.4, fontFace: "Calibri", fontSize: 14, color: FAINT, margin: 0, isTextBox: true });
s.addNotes("This deck walks through the final push on separating DS1 from DS2: what ICA does, how the Kilosort cells " +
  "were used, the drift correction, what was thrown away, and how the final figure was made. The numbered circles " +
  "are the four steps of the final report; the dashed + is the optional visual concentration.");

// 2. the answer up front
s = pres.addSlide({ masterName: "CONTENT" });
title(s, `${clean.length} of ${LABS.length} controls now split cleanly into DS1 and DS2`);
img(s, "final.png", MX, 1.35, W - 2 * MX, 4.3);
stat(s, MX, 5.85, 3.8, `${clean.length} of ${LABS.length}`, `controls with DS1s and separation 0.80 or more (${clean.join(", ")})`);
stat(s, MX + 4.05, 5.85, 3.8, `${f2(M.m59.sep[0])} to ${f2(M.m59.sep[4])}`, "m59's separation, old to final: rescued by the cells", BLUE);
stat(s, MX + 8.1, 5.85, 4.03, `${ds2only.join(" and ")}`, `end with DS2s only; m22 keeps ${M.m22.final[0]} DS1; m6's ${M.m6.final[0]} DS1s overlap its DS2s (${f2(M.m6.sep[4])})`, ORANGE);
s.addNotes("The final figure: the mean CSD at the DS peak for the DS1s (blue) and DS2s (orange) that survive every " +
  "stage, on one CSD scale for every mouse (uA/mm2). The rest of the deck explains how we got here.");

// 3. separation old vs final (native chart)
s = pres.addSlide({ masterName: "CONTENT" });
title(s, "The battery's types overlapped; the final types barely do");
s.addChart(pres.charts.BAR, [
  { name: "Old types", labels: LABS, values: LABS.map((l) => M[l].sep[0] === null ? 0 : M[l].sep[0]) },
  { name: "Final", labels: LABS, values: LABS.map((l) => M[l].sep[4] === null ? 0 : M[l].sep[4]) },
], { x: MX, y: 1.4, w: 8.2, h: 5.4, barDir: "col", barGrouping: "clustered", chartColors: [GREYC, GREEN],
  showValue: false,
  valAxisMinVal: 0, valAxisMaxVal: 1, valAxisLabelFontSize: 12, catAxisLabelFontSize: 14, catAxisLabelColor: INK,
  valAxisLabelColor: SOFT, catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", valGridLine: { color: LINE, size: 0.5 },
  catGridLine: { style: "none" }, showLegend: true, legendPos: "t", legendFontSize: 13, legendFontFace: "+mn-lt",
  showTitle: true, title: "Separation index (1 = DS1 and DS2 do not overlap)", titleFontSize: 14, titleColor: INK,
  titleFontFace: "+mn-lt" });
body(s, [
  "Separation: the quality check's overlap of the DS1s' and DS2s' sink profiles, DS3s left out.",
  "Old: the battery's winning classifier. Several controls sat near 0.5, and m22's old DS1s even made the cells fire more than its DS2s.",
  "Final: after all four steps. No green bar: the mouse ends with one DS1 or none (m21, m22, m2), so there is no DS1 group to separate. m6 keeps 6 DS1s, but they overlap its DS2s.",
], 9.1, 1.6, 3.65, 5.2, 15);
s.addNotes("Read across each mouse: grey is where the battery left it, green is where the pipeline leaves it.");

// 4. pipeline overview
s = pres.addSlide({ masterName: "CONTENT" });
title(s, "Four steps, the same on every control, plus one optional view");
const steps = [
  ["Start", "Every DS of the recording, shuffled into random order, with no types: what the method is handed."],
  ["Drift correction", "Line every DS up on the same depth: the probe's drift, measured from the spikes the way Kilosort does it."],
  ["ICA + Kilosort", "ICA unmixes each DS into fixed generators; the cells (DS1s leave them quiet) pick the DS1 generator and vote on every DS."],
  ["Remove DS3 and garbage", "Drop in-between DSs, and garbage: DSs that look like no other control's DS1 or DS2."],
  ["Optional: concentrate", "For the eye only: sharpen each DS's strongest sink. The types do not change."],
];
const SW = (W - 2 * MX - 4 * 0.22) / 5;
steps.forEach((st, i) => {
  const x = MX + i * (SW + 0.22), opt = i === 4;
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.75, w: SW, h: 3.9, fill: { color: opt ? "FFFFFF" : TINT },
    line: opt ? { color: GREYC, width: 1.25, dashType: "dash" } : { color: TINT }, rectRadius: 0.1 });
  if (opt) optChip(s, x + 0.22, 2.0, 0.7); else chip(s, i + 1, x + 0.22, 2.0, 0.7);
  s.addText(st[0], { x: x + 0.22, y: 2.9, w: SW - 0.4, h: 0.75, fontFace: "Cambria", bold: true, fontSize: 18, color: opt ? FAINT : INK,
    italic: opt, margin: 0, valign: "top", isTextBox: true });
  s.addText(st[1], { x: x + 0.22, y: 3.7, w: SW - 0.4, h: 1.85, fontFace: "Calibri", fontSize: 13, color: opt ? FAINT : SOFT, italic: opt,
    margin: 0, valign: "top", isTextBox: true });
  if (i < 3) s.addShape(pres.shapes.RIGHT_TRIANGLE, { x: x + SW + 0.04, y: 3.55, w: 0.14, h: 0.3, fill: { color: LINE }, line: { color: LINE }, rotate: 90 });
});
s.addText("The battery's old types are kept only as a yardstick: every separation in this deck is compared against them.", { x: MX, y: 6.0, w: W - 2 * MX,
  h: 0.5, fontFace: "Calibri", fontSize: 15, color: SOFT, margin: 0, isTextBox: true });
s.addNotes("Every control goes through the same four steps with the same settings; nothing is tuned per mouse. " +
  "The dashed fifth card is optional and visual: it changes how the final types look, not what they are. The final " +
  "report (Final_Report_DS1_DS2.pdf) has one page per mouse in exactly this order.");

// 5. drift
s = pres.addSlide({ masterName: "CONTENT" });
title(s, "Step 2: the probe barely moved");
stageTag(s, 2);
img(s, "drift.png", MX, 1.35, W - 2 * MX, 2.7);
const kd = LABS.filter((l) => M[l].src === "Kilosort");
const nosort = LABS.filter((l) => M[l].src !== "Kilosort");
body(s, [
  "The four Kilosort sorts were run with Kilosort's own drift correction switched off (its log: nblocks = 0), so we redid it the way Kilosort does: cut the session into 60 s blocks, make each block's spike-depth histogram, and slide each block to best match the session.",
  `Kilosort mice (${kd.join(", ")}): the probe moved ${Math.max(...kd.map((l) => M[l].drift)).toFixed(1)} um at most, a quarter of a contact. The sorted units' own depths agree (they moved 5 um or less from the first to the last fifth of the session).`,
  "Black: the drift we applied. Grey: the CSD's own shift. In m26 the CSD slides about 40 um while the cells stay put, so that is the DSs changing shape, not the probe. Correcting from the CSD would erase the DS1 / DS2 difference, so we never do.",
  `* No sort (${nosort.join(", ")}): the raw threshold crossings cannot see shifts under about 20 um, and the DS2s' own profiles move ${F.ds2_shift_max} um or less there, so any drift is under half a contact.`,
], MX, 4.2, W - 2 * MX, 3.0, 14);
s.addNotes("The shaded band is plus or minus 10 um, half a contact. Every trace stays inside it.");

// 6. ICA, how
s = pres.addSlide({ masterName: "CONTENT" });
title(s, "Step 3, ICA: each DS unmixed into fixed generators");
stageTag(s, 3);
img(s, "ica.png", MX, 1.4, 7.6, 4.2);
body(s, [
  "Each DS's CSD at the peak is treated as a mix of a few generators that sit at fixed depths, each turned up or down from one DS to the next.",
  "ICA (FastICA on the dentate contacts, after PCA keeps 95% of the variance) finds those generators in each recording on its own.",
  "The DS1 generator is the one whose sinks sit outward of the main DS sink on both blades at once; the DS2 generator sits at the main sink.",
  "Their sink positions seed a two-group split of every DS's sink position on the two blades. Posterior 0.8 or more is DS1 or DS2; in between is DS3.",
], 8.5, 1.5, 4.25, 5.6, 14);
s.addNotes("Why ICA instead of just measuring where each sink sits: a DS that mixes both inputs has its summed sink " +
  "land in between, so sink position alone slides smoothly from DS2 to DS1. How much of each generator a DS carries " +
  "can still split when the position does not.");

// 7. ICA, what it could and could not do
s = pres.addSlide({ masterName: "CONTENT" });
title(s, "ICA alone rescued m60 but chose wrong in m59");
stageTag(s, 3);
stat(s, MX, 1.6, 3.85, `${f2(M.m60.sep[0])} to ${f2(M.m60.sep[2])}`, "m60: old to ICA. The cells later confirm ICA's DS1s are quiet", GREEN);
stat(s, MX + 4.1, 1.6, 3.85, `${f2(M.m59.sep[0])} to ${f2(M.m59.sep[2])}`, "m59: ICA took the nearer of two outward generators, and its DS1s are not quiet", ORANGE);
stat(s, MX + 8.2, 1.6, 3.93, `${f2(M.m22.sep[0])} to ${f2(M.m22.sep[2])}`, "m22: ICA's DS1s sit between DS2 and DS1", ORANGE);
body(s, [
  "Where both generators show up across the DSs, ICA finds them and the split is clean (m26, m61, m60, m21).",
  "Where a recording offers two outward generators, the sinks alone cannot say which one is DS1 (m59).",
  "Where one input barely shows, or every DS carries both at once, there is nothing to unmix, and ICA returns in-between groups (m22; m6, whose sinks fill the whole molecular layer on almost every DS).",
  "So a second signature, one that does not depend on where the sinks sit, has to break the tie: the cells.",
], MX, 3.4, W - 2 * MX, 3.5, 16);
s.addNotes("The ICA separations here are on the drift-corrected CSD.");

// 8. Kilosort, cells
s = pres.addSlide({ masterName: "CONTENT" });
title(s, "Step 3, Kilosort: DS1s leave the dentate cells quiet");
stageTag(s, 3);
img(s, "cells.png", MX, 1.4, 7.6, 3.6);
body(s, [
  "DS2s make the dentate cells fire about 10 to 12 times baseline; DS1s barely move them.",
  "Measure: firing in -10 to +15 ms beyond what the DS's size predicts (a Theil-Sen line on log size), so it is not just that DS1s are smaller.",
  "Kilosort's units where there is a sort (m26, m21, m22, m2); elsewhere the raw threshold crossings from the 30 kHz recording, which match Kilosort per DS at r 0.86 to 0.91.",
  "Kilosort spike times are mapped onto the Neuralynx clock first (timestamps.mat); raw sample counts drift about 12 ms.",
], 8.5, 1.5, 4.25, 5.6, 14);
s.addNotes("m26 with Kilosort: P 2e-07. m61: P 2e-06. m60: ICA's DS1s quiet, P 0.001, while the battery's old DS1s " +
  "were not (AUC 0.48). m21: its one DS1 is the quietest of its 70 DSs. Raw P values, exploratory, no correction.");

// 9. cells pick the generator
s = pres.addSlide({ masterName: "CONTENT" });
title(s, "The cells pick ICA's DS1 generator: m59 rescued");
stageTag(s, 3);
img(s, "m59.png", MX, 1.35, 6.4, 5.3);
body(s, [
  "Every ICA generator outward of the typical DS on both blades is a candidate (X marks).",
  "Each candidate seeds a sink-only split; the cells score its DS1 group (sum of each event's log likelihood: quiet like a DS1, or busy like a DS2). The quietest wins.",
  "The DS1 group is then held at that generator's sinks, with the spread the clean controls show (the weight of 30 events), so it cannot drift into the DS2 cloud.",
  `Sinks and cells are weighed together in every step. In m59 the 5 DS1s stay DS1 in every one of 200 refits.`,
], 7.3, 1.5, 5.45, 5.4, 14);
s.addNotes("Purple dots are DSs whose cells stay quiet; green ones fire. The circled DSs are m59's final DS1s, out at " +
  "the farthest generator, not at the one ICA picked first.");

// 10. what we threw away (stacked chart)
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
  `DS3: in-between DSs. After ICA + Kilosort there were ${tot("ds3")}, all in ${LABS.filter((l) => M[l].ds3 > 0).join(", ")}; every other removal is garbage.`,
  `Garbage, by the sinks: a DS whose CSD at the peak matches the other controls' template of its own type worse than 95% of their DSs of that type do (cosine below ${F.floor["1"]} for DS1, ${F.floor["2"]} for DS2; each blade measured outward from its own granule layer).`,
  `Garbage, by the cells: a DS1 busier than 99% of their DS1s, or a DS2 quieter than 99% of their DS2s.`,
  "Templates: m26, m61 and m60, each left out of its own check.",
  `Most removals: m59 (${M.m59.dsx}) and m26 (${M.m26.dsx}), DSs shaped unlike the other controls'. m21's and m2's DS1s go too: they look like no other control's DS1.`,
], 8.3, 1.5, 4.45, 5.6, 13);
s.addNotes("Bars are shares of each mouse's DSs, so mice with 70 and 560 DSs read on one scale.");

// 11. m22
s = pres.addSlide({ masterName: "CONTENT" });
title(s, "m22 cannot be split without throwing away its data");
stageTag(s, 4);
img(s, "m22_trim.png", MX, 1.4, 6.6, 4.4);
const tr = F.trim["ICA DS1"];
body(s, [
  `To reach a separation of 0.80 (m26 is 0.81), we had to throw away ${tr.dropped} of 226 events, whatever the starting split, and only 3 DS1s were left.`,
  "No m22 event matches the other recordings' DS1. Its sink sits in the same place on quiet and busy DSs, and the lower blade's sink runs to the last contact, so the outer layer may be off the probe.",
  `The pipeline leaves m22 with ${M.m22.final[0]} DS1 and ${M.m22.final[1]} DS2s. Keep it out of any comparison that leans on DS1s.`,
], 7.5, 1.5, 5.25, 5.4, 15);
s.addNotes("Greedy trimming: repeatedly drop the one event whose removal raises the separation most. The curves show " +
  "how fast the cost grows. A clean split here would be manufactured, not found.");

// 12. one mouse through the stages
s = pres.addSlide({ masterName: "CONTENT" });
title(s, "One control through every step: m59");
img(s, "report_m59.png", 0.3, 1.2, W - 0.6, 5.35);
s.addText("Left to right: random order, drift-corrected, ICA + Kilosort, DS3s and garbage removed, and (dashed, faint) the optional " +
  "concentrated view. Blue = sink. The same page for every control is in Final_Report_DS1_DS2.pdf.", { x: MX, y: 6.6,
  w: W - 2 * MX, h: 0.6, fontFace: "Calibri", fontSize: 12, color: SOFT, margin: 0, isTextBox: true });
s.addNotes("The first two panels are deliberately unsorted: they show what the method starts from. Types appear " +
  "at step 3.");

// 12b. optional concentration
s = pres.addSlide({ masterName: "CONTENT" });
title(s, "Optional: concentrating the sinks, for the eye only");
optChip(s, W - MX - 0.5, 0.38, 0.5);
img(s, "conc.png", MX, 1.35, W - 2 * MX, 3.6);
body(s, [
  "Each DS's sinks and sources are divided by their own peak and cubed: 90% of the peak keeps 73%, 50% keeps 12%, 30% keeps 3%. Broad sinks show where their strongest part sits.",
  "The types are the final types from step 4; only the picture changes.",
  "Sorting on the concentrated sinks inside the method was tried too: no split improved (m59 0.93 to 0.94, m60 0.87 to 0.83, m6 stays 0.07), so it stays a visual aid.",
], MX, 5.15, W - 2 * MX, 2.1, 14);
s.addNotes("Pipeline_Stages_Concentration.pdf has every mouse three ways: no concentrating, concentrating only " +
  "visually, and concentrating through the method.");

// 13. final figure, how
s = pres.addSlide({ masterName: "CONTENT" });
title(s, "The final figure: what survives every step");
img(s, "final.png", MX, 1.3, W - 2 * MX, 4.5);
body(s, [
  "Each line is the mean CSD at the DS peak (plus or minus s.e.m.) of the DSs that survive: drift-corrected, typed by ICA + Kilosort, DS3s and garbage removed.",
  "Sinks to the left; dotted lines are the granule layers; one CSD scale (uA/mm2) for every mouse, so sizes compare across mice.",
  "Wherever there are DS1s, their sinks sit further from the granule layer than DS2's on both blades: 60 to 140 um in m26, m61, m60 and m59; in m6 only 75 um (upper) and 36 um (lower).",
], MX, 5.9, W - 2 * MX, 1.4, 14);
s.addNotes("This is the figure to carry forward. The per-mouse DS1 and DS2 labels behind it are in data/pipe.npz " +
  "(key final|<mouse>: 1 DS1, 2 DS2, 0 removed).");

// 14. what is left to decide
s = pres.addSlide({ masterName: "CONTENT" });
title(s, "What still needs a decision");
const cards = [
  ["m21, m22 and m2", `m21 and m2 end with DS2s only, m22 with ${M.m22.final[0]} DS1. m21's single DS1 had the quietest cells of its session, but its sinks match no other control's DS1. Keep all three out of DS1 comparisons.`],
  ["m6, newly added", `${M.m6.final[0]} DS1s survive every check, but they overlap the DS2s (separation ${f2(M.m6.sep[4])}), only 2 of 8 held their type in the 200 refits, and before the cells were used their DS1s were no quieter (P 0.50). Your call whether m6 counts.`],
  ["Unsorted controls", `${nosort.slice(0, -1).join(", ")} and ${nosort[nosort.length - 1]} have no Kilosort sort, so their drift is bounded by the CSD (under half a contact), not measured from units.`],
  ["Exploratory numbers", `Every P value here is raw, with no correction, from ${LABS.length} control recordings.`],
  ["Next", "Carry the final labels into the DS story menu and run the PTEN mice through the same four steps."],
];
const CW = (W - 2 * MX - 2 * 0.25) / 3;
cards.forEach((c, i) => {
  const x = MX + (i % 3) * (CW + 0.25), y = 1.45 + Math.floor(i / 3) * 2.95;
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w: CW, h: 2.75, fill: { color: TINT }, line: { color: TINT }, rectRadius: 0.1 });
  s.addText(c[0], { x: x + 0.25, y: y + 0.2, w: CW - 0.5, h: 0.45, fontFace: "Cambria", bold: true, fontSize: 19, color: INK, margin: 0, isTextBox: true });
  s.addText(c[1], { x: x + 0.25, y: y + 0.75, w: CW - 0.5, h: 1.9, fontFace: "Calibri", fontSize: 14, color: SOFT, margin: 0, valign: "top", isTextBox: true });
});
s.addNotes("Open points to settle before these labels go into figures.");

pres.writeFile({ fileName: OUTFILE }).then(() => console.log("wrote " + OUTFILE));
