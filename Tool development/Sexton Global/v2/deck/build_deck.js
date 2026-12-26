// Sexton Global findings deck (2026-12-25): v1 meets the region target with a plan; v2 adds physiological landmarks.
//   python deck_data.py && node build_deck.js [out.pptx]
// Every number comes from deck_data.json (deck_data.py reads ../results). Light slides, house style of the v5 decks.
const path = require("path");
const fs = require("fs");
const DECK = "C:/Users/Z390/AppData/Local/Temp/claude/4f94f33fe0a28c30/e92ffdb5-8294-4905-9728-d8a3e516dca6/scratchpad/deck";
const pptxgen = require(path.join(DECK, "node_modules", "pptxgenjs"));
const { applyTheme } = require("C:/Users/Z390/.claude/skills/synced/93b06d91-c5ca-439e-9496-80fa889b9e17_5c8b4df7-9946-4e7a-acf3-a35edd975eb5/pptx/scripts/apply_theme.js");

const D = JSON.parse(fs.readFileSync(path.join(__dirname, "deck_data.json"), "utf8"));
const OUT = process.argv[2] || path.join(__dirname, "..", "Sexton_Global_findings_122526.pptx");

const THEME = {
  name: "Sexton Global",
  headFontFace: "Cambria",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "1F2933", lt1: "FFFFFF", dk2: "2F5D8A", lt2: "F3F5F8",
    accent1: "2F5D8A", accent2: "B5442F", accent3: "2E7D4F", accent4: "C98A1B", accent5: "6F9CC6", accent6: "8A6BB8",
    hlink: "2F5D8A", folHlink: "6A4C9C",
  },
};
const HEX = THEME.colors;
const GRAY = "7B8794";
const LIGHT = "B8C2CC";
const GRID = "E5E7EB";
// Allen CCF colors of the divisions (structure_graph_1.json): the deck's motif.
const ALLEN = { Isocortex: "70FF71", OLF: "9AD2BD", HPF: "7ED04B", CTXsp: "8ADA87", STR: "98D6F9", PAL: "8599CC",
  TH: "FF7080", HY: "E64438", MB: "FF64FF", P: "FF9B88", MY: "FF9BCD", CB: "F0F080" };
const FULL = { Isocortex: "Isocortex", OLF: "Olfactory areas", HPF: "Hippocampal formation", CTXsp: "Cortical subplate",
  STR: "Striatum", PAL: "Pallidum", TH: "Thalamus", HY: "Hypothalamus", MB: "Midbrain", P: "Pons", MY: "Medulla",
  CB: "Cerebellum" };
const WELL = D.well, SPARSE = D.sparse, DIVS = D.divisions, TGT = D.target;
const pct = (x) => (x === null || x === undefined ? null : Math.round(1000 * x) / 10);
const p0 = (x) => (x === null || x === undefined ? "none" : String(Math.round(100 * x)));
const n0 = (x) => Number(x).toLocaleString("en-US");

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = "Sexton Global: finding a probe anywhere in the mouse brain";
pres.author = "Sexton Global";
const C = pres.SchemeColor;

pres.defineSlideMaster({
  title: "TITLE",
  background: { color: C.background1 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 1.5, w: 11.7, h: 1.6, fontSize: 40, bold: true, color: C.text2, valign: "bottom", align: "left", margin: 0 }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.8, y: 3.35, w: 11.7, h: 2.2, fontSize: 18, color: C.text1, valign: "top", margin: 0 }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "SECTION",
  background: { color: C.background2 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 2.2, w: 11.7, h: 1.2, fontSize: 36, bold: true, color: C.text2, valign: "bottom", align: "left", margin: 0 }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.8, y: 3.6, w: 11.7, h: 2.0, fontSize: 18, color: C.text1, valign: "top", margin: 0 }, text: "" } },
  ],
  slideNumber: { x: 12.3, y: 7.0, w: 0.6, h: 0.3, fontSize: 10, color: GRAY },
});
pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: C.background1 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.3, w: 12.1, h: 0.95, fontSize: 24, bold: true, color: C.text2, valign: "middle", align: "left", margin: 0 }, text: "" } },
    { text: { text: "Sexton Global  |  findings of December 25, 2026", options: { x: 0.6, y: 7.02, w: 8, h: 0.3, fontSize: 10, color: GRAY, margin: 0 } } },
  ],
  slideNumber: { x: 12.3, y: 7.0, w: 0.6, h: 0.3, fontSize: 10, color: GRAY },
});

const txt = (s, t, o) => s.addText(t, Object.assign({ isTextBox: true, fontSize: 14, color: C.text1, margin: 0, valign: "top" }, o));
const card = (s, x, y, w, h, name, fill) => s.addShape(pres.shapes.ROUNDED_RECTANGLE, {
  x, y, w, h, rectRadius: 0.1, fill: { color: fill || C.background2 }, line: { type: "none" }, objectName: name,
});
const chip = (s, d, x, y, w, h, fs) => {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.08, fill: { color: ALLEN[d] }, line: { color: "8A96A3", width: 0.5 }, objectName: "chip " + d });
  txt(s, d, { x, y, w, h, align: "center", valign: "middle", fontSize: fs || 12, bold: true, color: "1F2933" });
};
const stat = (s, x, y, w, big, small, color, name) => {
  card(s, x, y, w, 1.45, name);
  txt(s, big, { x: x + 0.2, y: y + 0.12, w: w - 0.4, h: 0.75, fontSize: 40, bold: true, color: color || C.accent1, fontFace: "Cambria" });
  txt(s, small, { x: x + 0.2, y: y + 0.88, w: w - 0.4, h: 0.5, fontSize: 13, color: C.text1 });
};
const chartText = () => ({
  catAxisLabelColor: HEX.dk1, valAxisLabelColor: GRAY, catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt",
  catAxisLabelFontSize: 12, valAxisLabelFontSize: 11, dataLabelFontFace: "+mn-lt", dataLabelFontSize: 11,
  dataLabelColor: HEX.dk1, legendFontFace: "+mn-lt", legendFontSize: 12, legendColor: HEX.dk1,
  titleFontFace: "+mn-lt", titleFontSize: 14, titleColor: HEX.dk1,
  valGridLine: { color: GRID, size: 0.5 }, catGridLine: { style: "none" },
});
const bul = (arr) => arr.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < arr.length - 1 } }));
const content = (title, section) => {
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: section });
  s.addText(title, { placeholder: "title" });
  return s;
};

// A recall chart for a group of divisions with its bar as a dashed line; bars at or above the bar are green.
function recallChart(s, divs, rec, bar, x, y, w, h, title) {
  const vals = divs.map((d) => pct(rec[d]) || 0);
  const cols = divs.map((d) => ((rec[d] || 0) >= bar ? HEX.accent3 : LIGHT));
  s.addChart([
    { type: pres.charts.BAR, data: [{ name: "Recall", labels: divs, values: vals }],
      options: { chartColors: cols, barGapWidthPct: 45, showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0" } },
    { type: pres.charts.LINE, data: [{ name: "Bar", labels: divs, values: divs.map(() => 100 * bar) }],
      options: { chartColors: [HEX.dk1], lineSize: 2, lineDash: "dash", lineDataSymbol: "none" } },
  ], Object.assign(chartText(), { x, y, w, h, barDir: "col", valAxisMaxVal: 100, valAxisMinVal: 0, valAxisMajorUnit: 20,
    showLegend: false, showTitle: true, title, showValAxisTitle: true, valAxisTitle: "Recall, % of bins",
    valAxisTitleFontSize: 11, valAxisTitleColor: GRAY, valAxisTitleFontFace: "+mn-lt" }));
}

const NICE = { lm_rip_rate: "ripple rate", lm_rip_kurt: "ripple burstiness", lm_sw_trig: "sharp-wave LFP", lm_sw_csd: "sharp-wave CSD",
    lm_pos_rate: "positive transients", lm_neg_rate: "negative transients", lm_ds_trig: "DS-like LFP", lm_ds_csd: "DS-like CSD",
    lm_spin_rate: "spindle rate", lm_pac_theta: "theta-gamma coupling", lm_pac_resp: "breathing-gamma coupling",
    lm_gam_kurt: "gamma burstiness", lm_beta_kurt: "beta burstiness", lm_skew_raw: "LFP skew", lm_skew_loc: "local LFP skew",
    lm_lowpk_f: "slow peak frequency", lm_lowpk_q: "slow peak prominence", lm_u_n: "unit count", lm_u_rate: "unit rate",
    lm_u_fast: "fast units", lm_u_slow: "slow units", lm_u_width: "spike width", lm_u_narrow: "narrow units", lm_u_amp: "unit amplitude",
    lm_u_cv2: "irregularity (CV2)", lm_u_burst: "bursts under 6 ms", lm_u_lts: "low-threshold bursts", lm_u_theta: "theta rhythmicity",
    lm_u_regfast: "fast regular units", lm_u_resp: "breathing rhythmicity" };

const V1 = D.v1;
const PF = V1.planned.fused;

// ---------- 1. Title
pres.addSection({ title: "Overview" });
let s = pres.addSlide({ masterName: "TITLE", sectionTitle: "Overview" });
s.addText("Sexton Global: finding a probe anywhere in the mouse brain", { placeholder: "title" });
s.addText([
  { text: "Findings of December 24 and 25, 2026", options: { bold: true, breakLine: true } },
  { text: "With a plan, the localizer meets the region target (v1 79.8%, v2 80.7% of bins). v2 adds physiological landmarks from the literature; they help a little.", options: { breakLine: true } },
  { text: "Public recordings only, streamed and processed on the VACC. No lab recording was read.", options: { color: GRAY } },
], { placeholder: "body" });
DIVS.forEach((d, i) => chip(s, d, 0.8 + i * 0.98, 6.05, 0.88, 0.42, 11));
s.addNotes("The 12 colored chips are the 12 gray-matter divisions of the Allen atlas, in the atlas's own colors. They recur through the deck.");

// ---------- 2. Good news: the target is met with a plan
s = content(`With a plan, the target is met: ${PF.well_at_80} of 5 well-recorded regions reach 80% and ${PF.sparse_at_70} of 7 sparse regions reach 70%`, "Overview");
recallChart(s, WELL, PF.recall, 0.8, 0.5, 1.45, 4.1, 4.6, "Well recorded (bar 80%)");
recallChart(s, SPARSE, PF.recall, 0.7, 4.7, 1.45, 5.3, 4.6, "Sparsely recorded (bar 70%)");
stat(s, 10.3, 1.55, 2.5, `${PF.well_at_80} of 5`, "well-recorded at 80% or more (needed 3)", HEX.accent3, "stat well");
stat(s, 10.3, 3.15, 2.5, `${PF.sparse_at_70} of 7`, "sparse at 70% or more (needed 4)", HEX.accent3, "stat sparse");
stat(s, 10.3, 4.75, 2.5, `${pct(PF.accuracy).toFixed(1)}%`, "of all labeled bins called right", HEX.accent1, "stat acc");
txt(s, `Development folds 1 to 4 pooled (mice never trained on): ${n0(PF.total_bins)} labeled 40 µm bins. The plan is the true track moved 500 µm and tilted 5 degrees. Settings were chosen on fold 0 only. Green: at or above the bar. This is v1; v2 meets the target too (slide 15).`,
  { x: 0.6, y: 6.2, w: 12.1, h: 0.6, fontSize: 12, color: GRAY });
s.addNotes(`Target declared 12-25 02:10 (v1/STATUS.md) before the experiments that met it. Recall = share of a division's bins (published histology labels) called that division. Readout: network log-probabilities, minus 1.0 x log of the training share of each class, plus 0.25 x log(atlas share + 0.001) over the tracks the search found plausible. Pons sits at ${pct(PF.recall.P)}%, just over its bar; pallidum (${pct(PF.recall.PAL)}%), cortical subplate (${pct(PF.recall.CTXsp)}%) and hypothalamus (${pct(PF.recall.HY)}%) stay under it. Never near 100%: these are recalls of 40 µm bins, and boundaries are where most misses are.`);

// ---------- 3. Confidence
const CF = V1.confidence_planned;
if (CF) {
  s = content("When it is confident, it is mostly right: 78% of bins are called at 0.8 or higher, and 88% of those are right", "Overview");
  const th = Object.keys(CF.thresholds);
  s.addChart(pres.charts.LINE, [
    { name: "Bins called at this confidence or higher", labels: th, values: th.map((t) => pct(CF.thresholds[t].coverage)) },
    { name: "Share of those bins called right", labels: th, values: th.map((t) => pct(CF.thresholds[t].accuracy)) },
  ], Object.assign(chartText(), { x: 0.5, y: 1.45, w: 6.4, h: 4.7, chartColors: [HEX.accent5, HEX.accent3], lineSize: 3,
    lineDataSymbol: "circle", lineDataSymbolSize: 8, valAxisMinVal: 50, valAxisMaxVal: 100, valAxisMajorUnit: 10,
    showLegend: true, legendPos: "b", showValue: true, dataLabelPosition: "t", dataLabelFormatCode: "0",
    showCatAxisTitle: true, catAxisTitle: "Confidence of the call (fused probability)", catAxisTitleFontSize: 12, catAxisTitleColor: GRAY,
    showValAxisTitle: true, valAxisTitle: "%", valAxisTitleFontSize: 11, valAxisTitleColor: GRAY }));
  const T8 = CF.thresholds["0.8"].per_division;
  const rows = [[
    { text: "Division", options: { bold: true } }, { text: "Bins at 0.8 or more", options: { bold: true, align: "right" } },
    { text: "Right among them", options: { bold: true, align: "right" } }]];
  DIVS.forEach((d) => {
    const r = T8[d];
    const ok = r.recall_confident >= TGT[d];
    rows.push([{ text: d, options: { fill: { color: ALLEN[d] }, bold: true } },
      { text: p0(r.coverage) + "%", options: { align: "right" } },
      { text: p0(r.recall_confident) + "%", options: { align: "right", bold: ok, color: ok ? HEX.accent3 : HEX.accent2 } }]);
  });
  s.addTable(rows, { x: 7.3, y: 1.45, w: 5.4, colW: [1.6, 1.9, 1.9], fontSize: 12, rowH: 0.33, color: HEX.dk1,
    border: { type: "solid", color: GRID, pt: 0.5 }, fontFace: "Calibri" });
  txt(s, "Green: at or above the region's bar among its confident bins. The probabilities run high (bins called at 0.85 are right about 70% of the time), so read the confidence as a ranking, not as a calibrated chance.",
    { x: 0.6, y: 6.25, w: 12.1, h: 0.6, fontSize: 12, color: GRAY });
  s.addNotes("Same bins as slide 2 (folds 1 to 4 pooled, with a plan). Confidence = the largest fused probability of a bin. 'Right among them' is the recall of a division restricted to its bins called at 0.8 or higher. Reliability bands: " +
    CF.reliability.map((r) => `${r.lo}-${r.hi}: ${n0(r.bins)} bins, mean ${r.mean_conf.toFixed(2)}, ${pct(r.accuracy)}% right`).join("; ") + ".");
}

// ---------- 4. How it was measured
s = content("How the target was set and measured: written down before the experiments that met it", "Overview");
card(s, 0.6, 1.45, 5.6, 5.2, "regions card");
txt(s, "The 12 regions (gray-matter divisions)", { x: 0.85, y: 1.6, w: 5.1, h: 0.4, fontSize: 16, bold: true, color: C.text2 });
txt(s, "Well recorded: in 150 mice or more of the census. Bar 80%.", { x: 0.85, y: 2.05, w: 5.1, h: 0.35, fontSize: 13 });
const MICE = { Isocortex: 440, HPF: 406, TH: 365, MB: 339, STR: 180, OLF: 139, HY: 125, PAL: 79, CTXsp: 69, P: 62, MY: 54, CB: 54 };
WELL.forEach((d, i) => { chip(s, d, 0.85 + i * 1.02, 2.5, 0.95, 0.42, 11); txt(s, `${MICE[d]} mice`, { x: 0.85 + i * 1.02, y: 2.95, w: 0.95, h: 0.3, fontSize: 11, align: "center", color: GRAY }); });
txt(s, "Sparsely recorded: fewer mice. Bar 70%.", { x: 0.85, y: 3.5, w: 5.1, h: 0.35, fontSize: 13 });
SPARSE.forEach((d, i) => {
  const xx = 0.85 + (i % 4) * 1.27, yy = 3.95 + Math.floor(i / 4) * 0.85;
  chip(s, d, xx, yy, 1.15, 0.42, 11); txt(s, `${MICE[d]} mice`, { x: xx, y: yy + 0.45, w: 1.15, h: 0.3, fontSize: 11, align: "center", color: GRAY });
});
txt(s, "Fiber tracts, ventricles and 'outside the brain' are scored but are not part of the target.", { x: 0.85, y: 5.75, w: 5.1, h: 0.6, fontSize: 12, color: GRAY });
const rules = [
  ["Accuracy of a region", "Recall: the share of its 40 µm bins (published histology labels) that the localizer calls that region."],
  ["Met when", "At least 3 of the 5 well-recorded regions reach 80% and at least 4 of the 7 sparse regions reach 70%."],
  ["Which mice", "Development mice split into 5 folds by mouse. Fold 0 only to choose settings; folds 1 to 4 pooled for the score."],
  ["Which mode", "With a plan off by 500 µm and 5 degrees, as a lab uses it. Without a plan, and on labs never seen, are shown too."],
  ["Not touched", "12 sealed test mice (hash 2d5b29b417638fcd). They wait for your go-ahead."],
];
rules.forEach(([h, b], i) => {
  const yy = 1.5 + i * 1.03;
  s.addShape(pres.shapes.OVAL, { x: 6.6, y: yy + 0.05, w: 0.45, h: 0.45, fill: { color: HEX.accent1 }, line: { type: "none" }, objectName: "step " + (i + 1) });
  txt(s, String(i + 1), { x: 6.6, y: yy + 0.05, w: 0.45, h: 0.45, align: "center", valign: "middle", fontSize: 14, bold: true, color: C.background1 });
  txt(s, h, { x: 7.25, y: yy, w: 5.4, h: 0.32, fontSize: 15, bold: true, color: C.text2 });
  txt(s, b, { x: 7.25, y: yy + 0.33, w: 5.4, h: 0.65, fontSize: 13 });
});
s.addNotes("Declared 12-25 02:10 in v1/STATUS.md, under 'Loop target'. The census counts mice with at least one bin of the division across every public source. The starting point (recipe F, network alone, fold 0, IBL bins) was Isocortex 81, MB 76, HPF 76, TH 72, STR 65; CB 69, MY 68, P 56, OLF 55, HY 45, PAL 41, CTXsp 30.");

// ---------- 5. Data
pres.addSection({ title: "v1: how it works" });
s = content("It learned from 3,523 public shanks in 457 mice, streamed, never downloaded; the sparse regions have 10 to 45 times fewer bins", "v1: how it works");
const SRC = [["IBL Brain Wide Map", "1,038", "162", "LF + AP"], ["Allen Visual Coding", "277", "51", "LF + AP"],
  ["Allen Visual Behavior", "869", "81", "LF"], ["OpenScope (6 dandisets)", "716", "87", "LF"], ["SHIELD (001051)", "458", "23", "LF"],
  ["Steinmetz et al. 2019", "91", "10", "LF"], ["PFC map (001260)", "74", "43", "LF"]];
const srows = [[{ text: "Source", options: { bold: true } }, { text: "Shanks", options: { bold: true, align: "right" } },
  { text: "Mice", options: { bold: true, align: "right" } }, { text: "Bands", options: { bold: true } }]];
SRC.forEach((r) => srows.push([r[0], { text: r[1], options: { align: "right" } }, { text: r[2], options: { align: "right" } }, r[3]]));
srows.push([{ text: "All", options: { bold: true } }, { text: "3,523", options: { bold: true, align: "right" } }, { text: "457", options: { bold: true, align: "right" } }, ""]);
s.addTable(srows, { x: 0.6, y: 1.5, w: 5.9, colW: [2.9, 1.0, 0.9, 1.1], fontSize: 13, rowH: 0.4, color: HEX.dk1, border: { type: "solid", color: GRID, pt: 0.5 } });
txt(s, "Labels: each source's published histology (Allen atlas per channel). Mutant, manipulated and anesthetized recordings are left out. Every recording was read over the network on the VACC; nothing came to the lab PC.",
  { x: 0.6, y: 5.35, w: 5.9, h: 1.2, fontSize: 12, color: GRAY });
const order = DIVS.slice().sort((a, b) => PF.bins[b] - PF.bins[a]);
s.addChart(pres.charts.BAR, [{ name: "Labeled bins", labels: order, values: order.map((d) => PF.bins[d]) }],
  Object.assign(chartText(), { x: 6.9, y: 1.45, w: 5.9, h: 5.2, barDir: "bar", chartColors: order.map((d) => ALLEN[d]),
    catAxisOrientation: "maxMin", valAxisLogScaleBase: 10, valAxisMinVal: 1000, valAxisMaxVal: 100000, showValue: true,
    dataLabelPosition: "outEnd", dataLabelFormatCode: "#,##0", showLegend: false, barGapWidthPct: 35,
    showTitle: true, title: "Labeled 40 µm bins per region, scored folds (log scale)" }));
s.addNotes("Bins per region are those of development folds 1 to 4 with a histology track (the scored set of slide 2). 290 of the 308 Beryl regions appear; 150 of them only in IBL recordings, which is why holding all of IBL out is not a fair test (each IBL lab is held out in turn instead).");

// ---------- 6. Pipeline
s = content("How a probe is placed: per-bin calls from the signals, then the straight track through the atlas that best explains them", "v1: how it works");
const steps = [
  ["Stream", "Read the recording over the network: LF band, and the spike band where there is one."],
  ["63 features per 40 µm bin", "Band powers of the raw, local and CSD signals (1 to 495 Hz), slope, theta peak, correlations with bins 40 to 400 µm away, 4 spike-band numbers."],
  ["Network", "A dilated 1-D convolutional network along the shank calls division, Cosmos, Beryl and cortical layer for every bin."],
  ["Track search", "Every straight line through the Allen atlas is scored by how well its regions match the calls; blind, or near the plan."],
  ["Fused call", "Network calls corrected for rarity, combined with the atlas along the plausible tracks."],
];
steps.forEach(([h, b], i) => {
  const xx = 0.6 + i * 2.5;
  card(s, xx, 1.55, 2.25, 2.9, "step card " + (i + 1), i === 4 ? "E3ECF5" : undefined);
  txt(s, String(i + 1), { x: xx + 0.15, y: 1.65, w: 0.5, h: 0.45, fontSize: 22, bold: true, color: C.accent1, fontFace: "Cambria" });
  txt(s, h, { x: xx + 0.15, y: 2.1, w: 1.95, h: 0.6, fontSize: 15, bold: true, color: C.text2 });
  txt(s, b, { x: xx + 0.15, y: 2.75, w: 1.95, h: 1.65, fontSize: 12 });
  if (i < 4) s.addShape(pres.shapes.CHEVRON, { x: xx + 2.29, y: 2.85, w: 0.17, h: 0.32, fill: { color: HEX.accent5 }, line: { type: "none" }, objectName: "arrow " + (i + 1) });
});
txt(s, "Where the track lands (development folds 1 to 4, 2,518 shanks; median distance of the bins from the histology track)", { x: 0.6, y: 4.75, w: 12.1, h: 0.35, fontSize: 14, bold: true, color: C.text2 });
stat(s, 0.6, 5.2, 2.9, "641 µm", "without a plan (69% within 1 mm)", HEX.accent1, "stat blind");
stat(s, 3.7, 5.2, 2.9, "309 µm", "with a plan off by 500 µm and 5 degrees", HEX.accent3, "stat planned");
stat(s, 6.8, 5.2, 2.9, "559 µm", "the plan alone, for comparison", GRAY, "stat plan");
stat(s, 9.9, 5.2, 2.8, "84%", "of shanks placed better than their plan", HEX.accent3, "stat better");
s.addNotes("Recipe F: v3's physiological label frame plus MixStyle (probability 0.5), 4,000 steps, width 192, chosen by a rule written before the sweep. The plan prior is a Gaussian of 500 µm and 5 degrees, with the summed log posteriors divided by 64 (chosen on fold 0). Left and right hemispheres cannot be told apart from the signals; every error is against the nearer of the track and its mirror.");

// ---------- 7. Three steps
const T0 = V1.net_t0_tracked, T1 = V1.planned.net;
if (T0) {
  s = content("Correcting for rarity lifted the sparse regions; the atlas along the plausible tracks brought the well-recorded regions back", "v1: how it works");
  s.addChart(pres.charts.BAR, [
    { name: "Network alone", labels: DIVS, values: DIVS.map((d) => pct(T0.recall[d])) },
    { name: "Corrected for rarity", labels: DIVS, values: DIVS.map((d) => pct(T1.recall[d])) },
    { name: "Plus the atlas along plausible tracks (final)", labels: DIVS, values: DIVS.map((d) => pct(PF.recall[d])) },
  ], Object.assign(chartText(), { x: 0.5, y: 1.45, w: 8.6, h: 5.0, barDir: "col", chartColors: [LIGHT, HEX.accent5, HEX.accent1],
    valAxisMinVal: 0, valAxisMaxVal: 100, valAxisMajorUnit: 20, showLegend: true, legendPos: "b", barGapWidthPct: 40,
    showValAxisTitle: true, valAxisTitle: "Recall, % of bins", valAxisTitleFontSize: 11, valAxisTitleColor: GRAY }));
  const gain = (d) => `${p0(T0.recall[d])} to ${p0(PF.recall[d])}`;
  card(s, 9.4, 1.55, 3.3, 4.8, "steps card");
  txt(s, [
    { text: "1. Network alone", options: { bold: true, breakLine: true, color: C.text2 } },
    { text: `Calls the common regions well but rarely calls rare ones: well ${T0.well_at_80} of 5, sparse ${T0.sparse_at_70} of 7.`, options: { breakLine: true } },
    { text: " ", options: { breakLine: true, fontSize: 6 } },
    { text: "2. Correct for rarity", options: { bold: true, breakLine: true, color: C.text2 } },
    { text: `Subtract the log of each region's share in training (logit adjustment). Sparse ${T1.sparse_at_70} of 7, well ${T1.well_at_80} of 5.`, options: { breakLine: true } },
    { text: " ", options: { breakLine: true, fontSize: 6 } },
    { text: "3. Add the atlas", options: { bold: true, breakLine: true, color: C.text2 } },
    { text: `Weigh in what the atlas says along the tracks the search found plausible: well ${PF.well_at_80} of 5, sparse ${PF.sparse_at_70} of 7.`, options: { breakLine: true } },
    { text: " ", options: { breakLine: true, fontSize: 6 } },
    { text: `Pallidum ${gain("PAL")}, cortical subplate ${gain("CTXsp")}, hypothalamus ${gain("HY")}.`, options: { italic: true } },
  ], { x: 9.6, y: 1.7, w: 2.95, h: 4.6, fontSize: 13 });
  s.addNotes(`Same ${n0(PF.total_bins)} bins for all three bars (folds 1 to 4, with a plan). Logit adjustment (Menon et al. 2021, 'Long-tail learning via logit adjustment', ICLR) with tau 1; the atlas weight beta 0.25 and floor 0.001 were the best of a 6 x 5 x 3 grid on fold 0 by the mean of min(1, recall / bar). Training choices tried before (class weight 0.3 and 0.5, rare-class oversampling) moved sparse regions less: progress 0.808 for recipe F alone, 0.864 with class weight 0.3, 0.935 with class weight 0.3 plus the adjustment.`);
}

// ---------- 8. Short of target
const LB = V1.labs, UC = V1.ucl;
s = content("Without a plan, or in a lab it never saw, it falls short of the target", "v1: how it works");
const settingsRows = [
  ["Development mice, with a plan (the target)", PF],
  ["Development mice, without a plan", V1.blind.fused],
  ["12 IBL labs, each held out, with a plan", LB.planned.fused],
  ["12 IBL labs, each held out, without a plan", LB.blind.fused],
  ["Steinmetz (UCL) held out, with a plan", UC.planned.fused],
  ["Steinmetz (UCL) held out, without a plan", UC.blind.fused],
];
const hdr = [{ text: "", options: { fill: { color: "FFFFFF" } } }].concat(DIVS.map((d) => ({ text: d, options: { bold: true, align: "center", fill: { color: ALLEN[d] }, fontSize: 9, margin: 0.02 } })))
  .concat([{ text: "Well", options: { bold: true, align: "center" } }, { text: "Sparse", options: { bold: true, align: "center" } }]);
const hrows = [hdr];
settingsRows.forEach(([name, r]) => {
  const row = [{ text: name, options: { fontSize: 11 } }];
  DIVS.forEach((d) => {
    const b = r.bins[d], v = r.recall[d];
    if (!b || v === null) { row.push({ text: "no bins", options: { align: "center", color: GRAY, fontSize: 9 } }); return; }
    const gap = v - TGT[d];
    const fill = gap >= 0 ? "D7EEDC" : gap >= -0.1 ? "F7E8C4" : "F4D5CD";
    row.push({ text: p0(v), options: { align: "center", fill: { color: fill } } });
  });
  row.push({ text: `${r.well_at_80} of 5`, options: { align: "center", bold: true } });
  row.push({ text: `${r.sparse_at_70} of 7`, options: { align: "center", bold: true } });
  hrows.push(row);
});
s.addTable(hrows, { x: 0.5, y: 1.5, w: 12.3, colW: [2.5].concat(DIVS.map(() => 0.68)).concat([0.75, 0.75]), fontSize: 12, rowH: 0.55,
  color: HEX.dk1, border: { type: "solid", color: GRID, pt: 0.5 }, valign: "middle" });
[["D7EEDC", "at or above the bar"], ["F7E8C4", "within 10 points"], ["F4D5CD", "more than 10 points below"]].forEach(([c, t], i) => {
  s.addShape(pres.shapes.RECTANGLE, { x: 0.6 + i * 3.2, y: 5.55, w: 0.3, h: 0.25, fill: { color: c }, line: { color: GRID, width: 0.5 }, objectName: "key " + i });
  txt(s, t, { x: 1.0 + i * 3.2, y: 5.53, w: 2.7, h: 0.3, fontSize: 12 });
});
txt(s, `Recall in % of bins. Without a plan, the best readout is the network corrected for rarity (the atlas weight chosen on fold 0 is zero). In new IBL labs the plan carries much of the weight: the atlas along the best track alone gets ${LB.planned.line.well_at_80} of 5 well-recorded regions to 80%. Steinmetz recorded no pons, medulla or cerebellum.`,
  { x: 0.6, y: 5.95, w: 12.1, h: 0.85, fontSize: 12, color: GRAY });
s.addNotes(`Development mice: folds 1 to 4 pooled, ${n0(PF.total_bins)} bins. IBL labs: each of the 12 labs held out of training in turn, then pooled (${n0(LB.planned.fused.total_bins)} bins). Steinmetz: the whole UCL family held out (${n0(UC.planned.fused.total_bins)} bins). Settings as chosen on fold 0 of the development mice, never retuned on held-out labs. Accuracy over all bins: ${pct(PF.accuracy)}%, ${pct(V1.blind.fused.accuracy)}%, ${pct(LB.planned.fused.accuracy)}%, ${pct(LB.blind.fused.accuracy)}%, ${pct(UC.planned.fused.accuracy)}%, ${pct(UC.blind.fused.accuracy)}%.`);

// ---------- 9. v2 section
pres.addSection({ title: "v2: physiological landmarks" });
s = pres.addSlide({ masterName: "SECTION", sectionTitle: "v2: physiological landmarks" });
s.addText("v2: give the network the landmarks an experimenter uses", { placeholder: "title" });
s.addText([
  { text: "A ripple says CA1, a dentate spike says hilus, a burst after silence says thalamus, a fast regular cell says pallidum or reticulata.", options: { breakLine: true } },
  { text: "The idea: with thousands of probes rather than millions, the network may not rediscover these signatures alone, so the literature hands them over.", options: { color: GRAY } },
], { placeholder: "body" });

// ---------- 10. Literature table
const LIT = [
  ["Isocortex", "Slow oscillation; layer 5 band of large units; fast-spiking interneurons; breathing-coupled delta and gamma", "Sakata & Harris 2009; Senzai 2019; Barthó 2004; Tort 2018"],
  ["OLF", "Respiration-locked slow rhythm; gamma and beta bursts; breathing-gamma coupling; dense piriform layer II", "Rojas-Líbano 2014; Kay 2009; Zhong 2017; Bolding & Franks 2017"],
  ["HPF", "Sharp-wave ripples; sharp wave in radiatum; dentate spikes (DS1, DS2); theta reversal and theta-gamma coupling; complex-spike bursts", "Buzsáki 2015; Bragin 1995; Dvorak 2021; Tort 2010; Ranck 1973"],
  ["CTXsp", "Quiet projection neurons; 4 Hz and theta coupling; basolateral gamma bursts; claustrum slow waves", "Likhtik 2006; Karalis 2016; Popescu 2009; Narikiyo 2020"],
  ["STR", "Sparse spiny projection neurons; tonically active neurons; fast-spiking interneurons; weak local generators", "Berke 2004; Aosaki 1994; Mallet 2005; Lalla 2017"],
  ["PAL", "High-frequency pausers; prototypic and arkypallidal cells; theta-rhythmic septal cells; bursting basal forebrain cells", "DeLong 1971; Mallet 2012; King 1998; Hangya 2015"],
  ["TH", "Low-threshold bursts; spindles; dense units in a closed field; narrowband gamma (visual thalamus)", "Lu 1992; Steriade 1993; Halassa 2011; Saleem 2017"],
  ["HY", "Theta-rhythmic supramammillary cells; slow tonic lateral hypothalamic firing; posterior hypothalamic theta", "Kocsis & Vertes 1994; Lee 2005; Bland & Oddie 2001"],
  ["MB", "Dopamine pacemakers; fast regular reticulata units; dense superficial colliculus", "Grace & Bunney 1984; Deniau 2007; Ito 2017"],
  ["P", "Locus coeruleus; breathing-locked parabrachial units; orofacial motor rhythms", "Aston-Jones & Bloom 1981; Dutschmann & Dick 2012; Moore 2013"],
  ["MY", "preBötzinger respiratory rhythm; regular fast vestibular firing; orofacial premotor rhythms", "Smith 1991; Beraneck & Cullen 2007; Dempsey 2021"],
  ["CB", "Purkinje simple and complex spikes; Purkinje-layer fast oscillation; granular-layer oscillations; fast cerebellar nuclei; cell-type identity", "Thach 1968; de Solages 2008; Hartmann & Bower 1998; Beau 2025"],
];
s = content("The literature gives 3 to 5 landmarks for every region: 46 in all, each tied to papers checked in PubMed", "v2: physiological landmarks");
const lrows = [[{ text: "Region", options: { bold: true } }, { text: "Landmarks", options: { bold: true } }, { text: "Key sources", options: { bold: true } }]];
LIT.forEach(([d, l, r]) => lrows.push([{ text: d, options: { bold: true, fill: { color: ALLEN[d] } } }, { text: l }, { text: r, options: { color: GRAY } }]));
s.addTable(lrows, { x: 0.5, y: 1.35, w: 12.3, colW: [1.1, 7.0, 4.2], fontSize: 10.5, rowH: 0.36, color: HEX.dk1, border: { type: "solid", color: GRID, pt: 0.5 }, valign: "middle" });
s.addNotes("Full table with signatures, detectors, PMIDs and PubMed counts: Sexton Global/v2/literature/LANDMARKS.md. Every PMID was returned by PubMed for that paper (E-utilities, 12-25); several remembered PMIDs were wrong and were corrected. Tolossa et al. (spike-train signatures of brain location) is a preprint and is not cited. Many classic landmark papers are in rats, cats or monkeys; the detectors measure the signature and the network learns how strongly it holds in head-fixed mice.");

// ---------- 11. Detectors
const LM = D.lm;
s = content("30 detectors turn the landmarks into numbers for every 40 µm bin, from the LF band and from published spike sorts", "v2: physiological landmarks");
card(s, 0.6, 1.45, 6.0, 4.75, "lf card");
txt(s, "17 from the LF band", { x: 0.85, y: 1.6, w: 5.5, h: 0.4, fontSize: 17, bold: true, color: C.text2 });
txt(s, [
  { text: "Ripples: rate and burstiness of the 130-230 Hz envelope", options: { bullet: true, breakLine: true } },
  { text: "Sharp-wave profile: LFP and CSD at the ripples", options: { bullet: true, breakLine: true } },
  { text: "Large brief positive and negative transients (dentate-spike-like) and their profile", options: { bullet: true, breakLine: true } },
  { text: "Spindles: 9-16 Hz bursts of 0.4 to 3 s", options: { bullet: true, breakLine: true } },
  { text: "Theta-gamma and breathing-gamma coupling (Tort modulation index)", options: { bullet: true, breakLine: true } },
  { text: "Gamma and beta burstiness; skewness of the LFP", options: { bullet: true, breakLine: true } },
  { text: "Frequency and prominence of the largest 1.5-12 Hz peak (breathing or theta)", options: { bullet: true } },
], { x: 0.85, y: 2.1, w: 5.55, h: 3.2, fontSize: 13, paraSpaceAfter: 5 });
txt(s, "6 windows of 30 s per probe. Events seen on most of the shank at once (licks, chewing, movement) are dropped.", { x: 0.85, y: 5.35, w: 5.5, h: 0.75, fontSize: 12, color: GRAY });
card(s, 6.85, 1.45, 5.85, 4.75, "unit card");
txt(s, "13 from published spike sorts", { x: 7.1, y: 1.6, w: 5.4, h: 0.4, fontSize: 17, bold: true, color: C.text2 });
txt(s, [
  { text: "Unit count, median rate, share of fast (over 20 Hz) and slow (under 1 Hz) units", options: { bullet: true, breakLine: true } },
  { text: "Spike width, share of narrow units, amplitude", options: { bullet: true, breakLine: true } },
  { text: "Regularity (CV2), share of fast regular units", options: { bullet: true, breakLine: true } },
  { text: "Bursts under 6 ms; low-threshold bursts after 100 ms of silence", options: { bullet: true, breakLine: true } },
  { text: "Theta and breathing rhythmicity of the autocorrelogram", options: { bullet: true } },
], { x: 7.1, y: 2.1, w: 5.4, h: 3.2, fontSize: 13, paraSpaceAfter: 5 });
txt(s, "Good units within 60 µm of the bin; spike times from 300 to 1,200 s, read by byte range. IBL, Allen Visual Coding, Visual Behavior and OpenScope sorts. Region labels in the sorts are never read.", { x: 7.1, y: 5.35, w: 5.4, h: 0.8, fontSize: 12, color: GRAY });
const covTxt = LM ? `Coverage of the development shanks: LF landmarks on ${n0(LM.coverage.with_lf_landmarks)} of ${n0(LM.coverage.shanks)}, unit landmarks on ${n0(LM.coverage.with_unit_landmarks)}.` : "";
txt(s, `Landmarks are features beside v1's 63, not rules: no landmark is wired to a region. Training hides the unit landmarks on a quarter of the probes so the model also works for a lab without a sort. ${covTxt}`,
  { x: 0.6, y: 6.3, w: 12.1, h: 0.6, fontSize: 12, color: GRAY });
s.addNotes("Code: Sexton Global/v2/code/sg/landmarks.py (detectors), lmunits.py (streamed sorts), run_lm.py (the VACC array). Ripple threshold: 6 robust SD at the peak, 2.5 at the edges, 20 to 250 ms (Sullivan 2011 style); tightened after smoke tests found 2 to 9 false events per minute outside the hippocampus at looser settings. Transients: 1-100 Hz above 5 robust SD with a half width of 3 to 30 ms (Bragin 1995 dentate spikes last 5 to 30 ms). Spindles: 9-16 Hz above 4 robust SD at the peak, 2 at the edges, 0.4 to 3 s. Low-threshold bursts: 4 ms or less after 100 ms of silence (Lu 1992). Steinmetz, SHIELD and the PFC map have no sorts wired, so their unit landmarks are missing.");

// ---------- 12. Predictions check
const CK = D.lm_checks;
if (CK) {
  const nh = CK.filter((c) => c.verdict === "holds").length, nw = CK.filter((c) => c.verdict === "weak").length;
  s = content(`${nh} of ${CK.length} landmark predictions from the literature hold in the public mice, ${nw} more weakly`, "v2: physiological landmarks");

  const VC = { holds: HEX.accent3, weak: HEX.accent4, fails: LIGHT, "no data": "E5E7EB" };
  DIVS.forEach((d, i) => {
    const col = i < 6 ? 0 : 1, row = i % 6;
    const x0 = 0.5 + col * 6.25, y0 = 1.45 + row * 0.82;
    chip(s, d, x0, y0 + 0.08, 0.95, 0.5, 11);
    CK.filter((c) => c.division === d).forEach((c, j) => {
      const xx = x0 + 1.05 + (j % 3) * 1.72, yy = y0 + Math.floor(j / 3) * 0.37;
      const fill = VC[c.verdict];
      s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: xx, y: yy, w: 1.66, h: 0.33, rectRadius: 0.06, fill: { color: fill }, line: { type: "none" }, objectName: `check ${d} ${c.detector}` });
      const a = c.auc === null ? "no data" : c.auc.toFixed(2);
      txt(s, `${NICE[c.detector] || c.detector} ${c.direction === "up" ? "high" : "low"}: ${a}`, { x: xx + 0.04, y: yy, w: 1.58, h: 0.33, fontSize: 9,
        align: "center", valign: "middle", color: c.verdict === "holds" ? "FFFFFF" : HEX.dk1, bold: c.verdict === "holds" });
    });
  });
  [[HEX.accent3, "holds (AUC 0.60 or more in the predicted direction)"], [HEX.accent4, "weak (0.55 to 0.60)"], [LIGHT, "does not hold"]].forEach(([c, t], i) => {
    s.addShape(pres.shapes.RECTANGLE, { x: 0.6 + i * 4.1, y: 6.45, w: 0.3, h: 0.25, fill: { color: c }, line: { type: "none" }, objectName: "verdict key " + i });
    txt(s, t, { x: 1.0 + i * 4.1, y: 6.43, w: 3.7, h: 0.3, fontSize: 12 });
  });
  s.addNotes(`Predictions and the rule were written before the landmark table was seen (${D.lm_predictions_written}; literature/landmark_predictions.json). AUC: how well the landmark alone separates the region's bins from all other labeled bins of the development mice (0.5 is chance; for a 'low' prediction the chip shows the AUC itself, so a value under 0.40 holds). AUC 0.60 is about a standardized difference of 0.36. Within one family (IBL alone, Allen alone) the same checks: ` +
    CK.map((c) => `${c.division} ${c.detector} IBL ${c.auc_ibl === null || c.auc_ibl === undefined ? "none" : c.auc_ibl.toFixed(2)} Allen ${c.auc_allen === null || c.auc_allen === undefined ? "none" : c.auc_allen.toFixed(2)}`).join("; ") + ".");
}

// ---------- 13. Strongest landmarks per region
if (LM) {
  s = content("Every region has landmarks that set it apart on their own; theta-gamma coupling marks the hippocampus, narrow units the midbrain and hindbrain", "v2: physiological landmarks");
  const NICE2 = (n) => NICE[n] || n;
  const trows = [[{ text: "Region", options: { bold: true } }, { text: "Strongest", options: { bold: true } }, { text: "Second", options: { bold: true } }, { text: "Third", options: { bold: true } }, { text: "Fourth", options: { bold: true } }]];
  DIVS.forEach((d) => {
    const a = LM.auc[d] || {};
    const top = Object.keys(a).filter((n) => a[n] !== null).sort((x, y) => Math.abs(a[y] - 0.5) - Math.abs(a[x] - 0.5)).slice(0, 4);
    trows.push([{ text: d, options: { bold: true, fill: { color: ALLEN[d] } } }].concat(top.map((n) => ({
      text: `${NICE2(n)} ${a[n] >= 0.5 ? "high" : "low"} (${a[n].toFixed(2)})`,
      options: { fill: { color: Math.abs(a[n] - 0.5) >= 0.25 ? "D7EEDC" : Math.abs(a[n] - 0.5) >= 0.15 ? "EEF5EF" : "FFFFFF" } } }))));
  });
  s.addTable(trows, { x: 0.5, y: 1.4, w: 12.3, colW: [1.1, 2.8, 2.8, 2.8, 2.8], fontSize: 11, rowH: 0.355, color: HEX.dk1, border: { type: "solid", color: GRID, pt: 0.5 }, valign: "middle" });
  txt(s, "One-versus-rest AUC over the development mice, with published labels: how well the landmark alone separates the region's bins from all others (0.5 is chance, below 0.5 means the region sits low). Dark green: 0.25 or more from 0.5; light green: 0.15 or more. Part of a pooled value can come from which dataset records a region (spike widths differ between sorters): within IBL alone, narrow units still mark the pons (0.74) and medulla (0.74).",
    { x: 0.6, y: 6.3, w: 12.1, h: 0.65, fontSize: 11, color: GRAY });
  s.addNotes("From sg.lmtable (runs/lm_table.json). Bins per region: " + DIVS.map((d) => `${d} ${n0(LM.bins[d] || 0)}`).join(", ") + ". A single landmark rarely decides a region; the network combines them with v1's 63 features.");
}

// ---------- 14. Ablation
const VAR = D.v2_variants || {};
const VN = { L0: "No landmarks", L1: "All landmarks", L2: "LF landmarks only", L3: "Unit landmarks only", L4: "All, class weight 0.5", L5: "All, no class weight" };
const have = Object.keys(VN).filter((v) => VAR[v] && VAR[v].fold0_t1 && VAR[v].t1);
if (have.length >= 2) {
  const chosen = D.v2_chosen;
  s = content(D.v2_ablation_title || "Did the landmarks help the network?", "v2: physiological landmarks");
  const arows = [[{ text: "Variant", options: { bold: true } }, { text: "Fold 0: progress (choice)", options: { bold: true, align: "center" } },
    { text: "Folds 1-4: accuracy", options: { bold: true, align: "center" } }, { text: "Folds 1-4: well at 80", options: { bold: true, align: "center" } },
    { text: "Folds 1-4: sparse at 70", options: { bold: true, align: "center" } }, { text: "Folds 1-4: progress", options: { bold: true, align: "center" } }]];
  have.forEach((v) => {
    const f0 = VAR[v].fold0_t1, f = VAR[v].t1, isC = v === chosen;
    const o = isC ? { bold: true, fill: { color: "E3ECF5" } } : {};
    arows.push([{ text: `${v}: ${VN[v]}${isC ? " (chosen)" : ""}`, options: o },
      { text: f0.progress.toFixed(3), options: Object.assign({ align: "center" }, o) },
      { text: pct(f.accuracy).toFixed(1) + "%", options: Object.assign({ align: "center" }, o) },
      { text: `${f.well_at_80} of 5`, options: Object.assign({ align: "center" }, o) },
      { text: `${f.sparse_at_70} of 7`, options: Object.assign({ align: "center" }, o) },
      { text: f.progress.toFixed(3), options: Object.assign({ align: "center" }, o) }]);
  });
  s.addTable(arows, { x: 0.5, y: 1.4, w: 7.4, colW: [2.6, 1.0, 0.95, 0.95, 0.95, 0.95], fontSize: 11, rowH: 0.45, color: HEX.dk1, border: { type: "solid", color: GRID, pt: 0.5 }, valign: "middle" });
  if (chosen && chosen !== "L0" && VAR[chosen]) {
    const base = VAR.L0.t1, best = VAR[chosen].t1;
    const delta = DIVS.map((d) => Math.round(1000 * (best.recall[d] - base.recall[d])) / 10);
    s.addChart(pres.charts.BAR, [{ name: "Change", labels: DIVS, values: delta }], Object.assign(chartText(), {
      x: 8.1, y: 1.4, w: 4.7, h: 5.0, barDir: "bar", catAxisOrientation: "maxMin", chartColors: [HEX.accent3], invertedColors: [HEX.accent2],
      showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.0", showLegend: false, showTitle: true,
      title: `Recall change, ${chosen} minus L0 (points)`, barGapWidthPct: 35, catAxisLabelPos: "low" }));
  }
  txt(s, D.v2_ablation_note || "", { x: 0.6, y: 5.5, w: 7.3, h: 1.3, fontSize: 12, color: GRAY });
  s.addNotes("All variants: recipe F, seed 0, trained on each of folds 0 to 4; network calls corrected for rarity (tau 1), every development shank of the fold. The rule to choose, written before any variant was trained (v2/STATUS.md, V2-3): the highest fold-0 progress; ties within 0.005 go to the simpler variant (L0, L2, L3, L1, L4). Progress = mean over the 12 regions of min(1, recall / bar).");
}

// ---------- 15. v2 fused against v1
if (D.v2_compare) {
  const VC2 = D.v2_compare;
  const NAMES = { v1: "v1 (no landmarks, no class weights)", L0: "v2 without landmarks (class weights)", [VC2.variant]: "v2 with unit landmarks" };
  const COLS = { v1: LIGHT, L0: HEX.accent5, [VC2.variant]: HEX.accent1 };
  const ms = VC2.models.filter((m) => VC2.planned[m]);
  s = content(D.v2_compare_title || "v2 against v1, with a plan", "v2: physiological landmarks");
  s.addChart(pres.charts.BAR, ms.map((m) => ({ name: NAMES[m], labels: DIVS, values: DIVS.map((d) => pct(VC2.planned[m].recall[d])) })),
    Object.assign(chartText(), { x: 0.5, y: 1.45, w: 7.6, h: 4.85, barDir: "col", chartColors: ms.map((m) => COLS[m]), valAxisMinVal: 0, valAxisMaxVal: 100,
      valAxisMajorUnit: 20, showLegend: true, legendPos: "b", legendFontSize: 11, barGapWidthPct: 35, catAxisLabelRotate: 0, catAxisLabelFontSize: 10, showValAxisTitle: true,
      valAxisTitle: "Recall with a plan, % of bins", valAxisTitleFontSize: 11, valAxisTitleColor: GRAY }));
  const head = [{ text: "", options: {} }].concat(VC2.models.map((m) => ({ text: m === "v1" ? "v1" : m === "L0" ? "v2, no landmarks" : "v2, landmarks", options: { bold: true, align: "center", fontSize: 10 } })));
  const cr = [head];
  VC2.rows.forEach((r) => cr.push([{ text: r[0], options: { fontSize: 10 } }].concat(r.slice(1).map((v, i) => ({ text: v, options: { align: "center", bold: i === r.length - 2, color: v === "not run" ? GRAY : HEX.dk1 } })))));
  s.addTable(cr, { x: 8.3, y: 1.5, w: 4.5, colW: [1.8, 0.9, 0.9, 0.9], fontSize: 11, rowH: 0.48, color: HEX.dk1, border: { type: "solid", color: GRID, pt: 0.5 }, valign: "middle" });
  txt(s, D.v2_compare_note || "", { x: 0.6, y: 6.35, w: 12.1, h: 0.6, fontSize: 12, color: GRAY });
  s.addNotes(D.v2_compare_notes || "");
}

// ---------- 16. Limits and next steps
pres.addSection({ title: "Next" });
s = content("What to trust, what is missing, and what comes next", "Next");
card(s, 0.6, 1.45, 5.9, 5.3, "trust card");
txt(s, "Trust", { x: 0.85, y: 1.6, w: 5.4, h: 0.4, fontSize: 17, bold: true, color: HEX.accent3 });
txt(s, D.trust ? bul(D.trust) : [
  { text: "Division calls with a plan: the target is met on mice never trained on.", options: { bullet: true, breakLine: true } },
  { text: "Confident calls (0.8 or higher) are right 88% of the time.", options: { bullet: true, breakLine: true } },
  { text: "The track with a plan: 309 µm median error, better than the plan for 84% of shanks.", options: { bullet: true } },
], { x: 0.85, y: 2.1, w: 5.4, h: 4.5, fontSize: 13, paraSpaceAfter: 6 });
card(s, 6.8, 1.45, 5.9, 5.3, "next card");
txt(s, "Missing, and next", { x: 7.05, y: 1.6, w: 5.4, h: 0.4, fontSize: 17, bold: true, color: HEX.accent2 });
txt(s, D.next ? bul(D.next) : [
  { text: "Without a plan, and in new labs, the target is not met (slide 8).", options: { bullet: true, breakLine: true } },
  { text: "Pallidum, cortical subplate and hypothalamus stay under 70%.", options: { bullet: true, breakLine: true } },
  { text: "The 12 sealed test mice have not been scored: your call.", options: { bullet: true, breakLine: true } },
  { text: "IBL says its shared public account will be retired soon; streaming IBL later may need a lab account (your call).", options: { bullet: true, breakLine: true } },
  { text: "Lab recordings (KCNT1, PTEN) were not read; running Global on them needs your go-ahead.", options: { bullet: true } },
], { x: 7.05, y: 2.1, w: 5.4, h: 4.5, fontSize: 13, paraSpaceAfter: 6 });
s.addNotes("Code and status: Sexton Global/v1 (README.md, STATUS.md) and Sexton Global/v2 (STATUS.md, literature/LANDMARKS.md). Work done in the main session; nothing committed.");

pres.writeFile({ fileName: OUT }).then(async () => {
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT);
});
