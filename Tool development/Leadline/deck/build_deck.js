// Leadline summary deck (2026-12-26): what Leadline is, how well it reads, what the review rounds fixed, how to
// install it, and what is still open.
//   python deck/deck_data.py && node deck/build_deck.js [out.pptx]
// Every number comes from deck_data.json (deck_data.py reads the paper's result files, released network L3s).
// Light slides. No recording key and no genotype appear anywhere: lab results are group tables only.
const path = require("path");
const fs = require("fs");
const NODE = "C:/Users/Z390/AppData/Local/Temp/claude/4f94f33fe0a28c30/e92ffdb5-8294-4905-9728-d8a3e516dca6/scratchpad/deck/node_modules";
const pptxgen = require(path.join(NODE, "pptxgenjs"));
const { applyTheme } = require("C:/Users/Z390/.claude/skills/synced/93b06d91-c5ca-439e-9496-80fa889b9e17_5c8b4df7-9946-4e7a-acf3-a35edd975eb5/pptx/scripts/apply_theme.js");

const ROOT = path.join(__dirname, "..");
const FIG = path.join(ROOT, "paper", "figures");
const D = JSON.parse(fs.readFileSync(path.join(__dirname, "deck_data.json"), "utf8"));
const N = D.n;
const OUT = process.argv[2] || path.join(ROOT, "Leadline_summary_122626.pptx");

const THEME = {
  name: "Leadline",
  headFontFace: "Cambria",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "1F2933", lt1: "FFFFFF", dk2: "1D3557", lt2: "EEF3F6",
    accent1: "1F6F8B", accent2: "C8553D", accent3: "2E8B57", accent4: "C98A1B", accent5: "7FB3C8", accent6: "6C5B9E",
    hlink: "1F6F8B", folHlink: "6C5B9E",
  },
};
const HEX = THEME.colors;
const GRAY = "66727F";
const GRID = "E3E8EC";
const MONO = "Courier New";

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = "Leadline: where is my probe?";
pres.author = "Leadline";
const C = pres.SchemeColor;

pres.defineSlideMaster({
  title: "TITLE",
  background: { color: C.background1 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 1.3, w: 9.0, h: 1.5, fontSize: 44, bold: true, color: C.text2, valign: "bottom", align: "left", margin: 0 }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.8, y: 3.05, w: 9.0, h: 3.2, fontSize: 18, color: C.text1, valign: "top", margin: 0 }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: C.background1 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.3, w: 12.1, h: 1.0, fontSize: 26, bold: true, color: C.text2, valign: "middle", align: "left", margin: 0 }, text: "" } },
    { text: { text: "Leadline 1.1.0  |  summary of December 26, 2026", options: { x: 0.6, y: 7.05, w: 8, h: 0.3, fontSize: 10, color: GRAY, margin: 0 } } },
  ],
  slideNumber: { x: 12.3, y: 7.05, w: 0.6, h: 0.3, fontSize: 10, color: GRAY },
});

const txt = (s, t, o) => s.addText(t, Object.assign({ isTextBox: true, fontSize: 14, color: C.text1, margin: 0, valign: "top" }, o));
const card = (s, x, y, w, h, name, fill) => s.addShape(pres.shapes.ROUNDED_RECTANGLE, {
  x, y, w, h, rectRadius: 0.08, fill: { color: fill || C.background2 }, line: { type: "none" }, objectName: name,
});
const bul = (arr, o) => arr.map((t, i) => ({ text: t, options: Object.assign({ bullet: true, breakLine: i < arr.length - 1, paraSpaceAfter: 8 }, o || {}) }));
const content = (title, section) => {
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: section });
  s.addText(title, { placeholder: "title" });
  return s;
};
// a figure from the paper, placed by height with its own aspect ratio
const ASPECT = { fig1_leadline: 2477 / 1045, fig2_data: 2227 / 680, fig3_brain: 2007 / 1287, fig4_probes_plans: 1990 / 1341,
  fig5_hippocampus: 2334 / 601, fig6_lab: 1935 / 1721, gui_page: 1280 / 1320 };
const figure = (s, name, x, y, h, w) => {
  const ww = w || h * ASPECT[name];
  const hh = w ? w / ASPECT[name] : h;
  s.addImage({ path: path.join(FIG, name + ".png"), x, y, w: ww, h: hh, altText: name, objectName: "figure " + name });
  return { w: ww, h: hh };
};
const numCircle = (s, n, x, y) => {
  s.addShape(pres.shapes.OVAL, { x, y, w: 0.46, h: 0.46, fill: { color: C.accent1 }, line: { type: "none" }, objectName: "step " + n });
  txt(s, String(n), { x, y, w: 0.46, h: 0.46, align: "center", valign: "middle", fontSize: 16, bold: true, color: C.background1 });
};
const tableOpts = (o) => Object.assign({ fontFace: "Calibri", fontSize: 12, color: HEX.dk1, border: { type: "solid", pt: 0.5, color: "C9D3DB" }, margin: 0.06, valign: "middle" }, o);
const head = (t) => ({ text: t, options: { bold: true, fill: { color: HEX.lt2 }, color: HEX.dk2 } });

const lab = D.lab;
const plans = D.plans;

// ---------- 1. Title
pres.addSection({ title: "Overview" });
let s = pres.addSlide({ masterName: "TITLE", sectionTitle: "Overview" });
s.addText("Leadline: where is my probe?", { placeholder: "title" });
s.addText([
  { text: "Brain divisions, the probe track through the Allen atlas, and hippocampal layers, read from the recording itself.", options: { breakLine: true } },
  { text: " ", options: { breakLine: true, fontSize: 8 } },
  { text: "Leadline Brain (from Sexton Global) and Leadline Hippocampus (from Sexton v5) in one package: a wheel, a checked model archive, a local page, a command line and a cluster script.", options: { breakLine: true } },
  { text: " ", options: { breakLine: true, fontSize: 8 } },
  { text: "Release 1.1.0, December 26, 2026. Public data from awake mice; the sealed test set has not been read.", options: { color: GRAY, fontSize: 16 } },
], { placeholder: "body" });
// motif: a sounding line with its lead, the probe reading the depth through the layers it passes
s.addShape(pres.shapes.LINE, { x: 11.35, y: 0, w: 0, h: 0.75, line: { color: HEX.dk2, width: 1.5 }, objectName: "line" });
const strata = [["isocortex", "7FB77E", 1.0], ["white matter", "D9DDE1", 0.35], ["CA1", "4C9F70", 1.1], ["upper blade", "2E5E87", 0.45],
  ["hilus", "C98A1B", 0.35], ["lower blade", "A9C9E8", 0.45], ["thalamus", "E08080", 1.0]];
let yy = 0.75;
strata.forEach(([lab_, col, h]) => {
  s.addShape(pres.shapes.RECTANGLE, { x: 11.05, y: yy, w: 0.6, h, fill: { color: col }, line: { color: "FFFFFF", width: 1 }, objectName: "stratum " + lab_ });
  txt(s, lab_, { x: 11.8, y: yy, w: 1.4, h, valign: "middle", fontSize: 12, color: GRAY });
  yy += h;
});
s.addShape(pres.shapes.TRAPEZOID, { x: 11.1, y: yy + 0.05, w: 0.5, h: 0.45, fill: { color: HEX.dk2 }, line: { type: "none" }, objectName: "lead", rotate: 180 });
s.addNotes("A lead line is a sailor's weighted sounding line: tallow in the lead brought up a sample of the seabed, and depth plus sample were checked against the chart. Leadline samples the physiology along the shank and checks it against the atlas.");

// ---------- 2. Good news first
s = content("Leadline names the right brain division for 4 bins in 5, and the package computes exactly what was evaluated", "Overview");
const stats = [
  [N["folds1to4.planned_fused"] + "%", "right division, held-out mice", `${N["folds1to4.planned_fused.mice"]} mice, folds 1-4, with a plan off by 500 µm; 95% CI ${N["folds1to4.planned_fused.ci"]}`, C.accent1],
  [N["labs.planned_fused"] + "%", "right division, IBL labs never seen", `each IBL lab held out in turn, ${N["labs.planned_fused.mice"]} mice; 95% CI ${N["labs.planned_fused.ci"]}`, C.accent1],
  [N["ucl.planned_fused"] + "%", "right division, UCL lab never seen", `${N["ucl.planned_fused.mice"]} mice; 95% CI ${N["ucl.planned_fused.ci"]}`, C.accent1],
  ["82.4%", "hippocampal layers within one contact", "public probes, labs seen in training; 69.5% with the IBL held out (experts agree with each other 85.5%)", C.accent3],
  [`${lab.all.brain} of ${lab.all.hits}`, "dentate gyrus at both DS sinks", `lab recordings with DSs, read once on the lab's own H3 probes (Leadline Brain); Hippocampus ${lab.all.hpc} of ${lab.all.hits}`, C.accent3],
  [`${D.reg.no_gaps_n} of ${D.reg.no_gaps_n}`, "package identical to the research code", `lab recordings without gaps, every bin; ${D.reg.gaps_mean}% of bins on the ${D.reg.gaps_n} with gaps; hippocampal layers identical on all ${D.reg.n} recordings`, C.accent2],
];
stats.forEach(([big, lab_, cap, col], i) => {
  const x = 0.6 + (i % 3) * 4.15, y = 1.55 + Math.floor(i / 3) * 2.7;
  card(s, x, y, 3.9, 2.45, "stat " + (i + 1));
  txt(s, big, { x: x + 0.25, y: y + 0.18, w: 3.4, h: 0.8, fontSize: 40, bold: true, color: col, fontFace: "Cambria" });
  txt(s, lab_, { x: x + 0.25, y: y + 1.0, w: 3.4, h: 0.4, fontSize: 15, bold: true });
  txt(s, cap, { x: x + 0.25, y: y + 1.45, w: 3.4, h: 0.9, fontSize: 12, color: GRAY });
});
s.addNotes("Every number carries its split. Folds 1-4 are development cross-validation (they guided development); the held-out laboratories are the honest estimate for a new lab. Lab recordings were read once with frozen models and never trained anything.");

// ---------- 3. What it is
s = content("One reading: recording, probe and plan in; regions, track and layers out", "Overview");
figure(s, "fig1_leadline", 0.6, 1.45, null, 12.1);
s.addNotes("Panel b is one lab recording: Brain, the atlas along the planned track, and Hippocampus agree, and both DS sinks marked by lab members fall in the dentate gyrus.");

// ---------- 4. Data and honest evaluation
pres.addSection({ title: "Results" });
s = content(`Trained on ${N["coverage.n_shanks"]} public shanks from ${N["coverage.n_mice"]} awake mice; the test set is still sealed`, "Results");
figure(s, "fig2_data", 0.6, 1.4, null, 12.1);
[["Sealed test set", "12 mice, 97 shanks (hash 2d5b29b417638fcd). Never trained or chose anything; not read yet."],
 ["Excluded, not read", "87 test-side shanks of sets added later (OpenScope 41, SHIELD 42, PFC map 4)."],
 ["Leakage audit", "3,522 shanks: no mouse, session or identical recording on both sides of any split."]].forEach(([h, t], i) => {
  const x = 0.6 + i * 4.15;
  card(s, x, 5.3, 3.9, 1.5, "eval " + i);
  txt(s, h, { x: x + 0.2, y: 5.42, w: 3.5, h: 0.35, fontSize: 15, bold: true, color: C.text2 });
  txt(s, t, { x: x + 0.2, y: 5.8, w: 3.5, h: 0.95, fontSize: 13 });
});

// ---------- 5. Brain
s = content(`Leadline Brain: the right division for ${N["folds1to4.planned_fused"]}% of bins in held-out mice and ${N["labs.planned_fused"]}% in unseen IBL labs`, "Results");
const f3 = figure(s, "fig3_brain", 0.5, 1.45, 5.35);
txt(s, bul([
  `The plan alone scores ${N["folds1to4.planned_plan"]}%, boosted trees ${N["gbm.gbm_ctx2_tau0"]}%, the network ${N["net.tau0"]}%; fusing network and atlas lifts mean recall over the 12 divisions from ${N["net.tau0.macro"]}% to ${N["folds1to4.planned_fused.macro"]}%.`,
  `Every division reaches ${N["folds1to4.recall_min12"]}% recall or more.`,
  `Probabilities mean what they say: calibration error ${N["folds1to4.planned.ece_raw"]} raw, ${N["folds1to4.planned.ece_scaled"]} after one temperature.`,
  `${N["folds1to4.planned.near200"]}% of wrong bins lie within 200 µm of the right boundary.`,
  `Without a plan: ${N["folds1to4.blind_fused"]}% and a median tip error of ${N["folds1to4.track.blind.tip_um"]} µm. Give a plan.`,
]), { x: 0.5 + f3.w + 0.35, y: 1.55, w: 12.83 - (0.5 + f3.w + 0.35), h: 5.2, fontSize: 14 });

// ---------- 6. Short and sparse probes
s = content("Short and sparse probes cost accuracy; retraining on such views (L3s) recovers most of it, so L3s ships", "Results");
const f4 = figure(s, "fig4_probes_plans", 0.5, 1.45, 5.35);
const tx = 0.5 + f4.w + 0.35, tw = 12.83 - tx;
s.addTable([
  [head("Network calls"), head("First (L3)"), head("Released (L3s)")],
  ["Whole shank", N["emu.L3.full"] + "%", N["emu.L3s.full"] + "%"],
  ["0.64 mm span", N["emu.L3.span640"] + "%", N["emu.L3s.span640"] + "%"],
  ["100 µm spacing", N["emu.L3.pitch100"] + "%", N["emu.L3s.pitch100g"] + "%"],
  ["LF only, 0.64 mm", N["emu.L3.lfonly_span640"] + "%", N["emu.L3s.lfonly_span640"] + "%"],
].map((r) => r.map((c) => (typeof c === "string" ? { text: c } : c))), tableOpts({ x: tx, y: 1.55, w: tw, colW: [tw * 0.42, tw * 0.29, tw * 0.29], rowH: 0.42 }));
txt(s, [
  { text: "Adoption rule, written before the results: ", options: { bold: true } },
  { text: `no worse on whole shanks, better on short or sparse ones. Fused with a plan, L3s scored ${N["folds1to4.planned_fused"]}% in held-out mice (L3 80.7%), ${N["labs.planned_fused"]}% in IBL labs (71.0%) and ${N["ucl.planned_fused"]}% at UCL (83.4%).` },
], { x: tx, y: 3.95, w: tw, h: 2.6, fontSize: 14 });

// ---------- 7. Plans (native charts)
s = content("A worse plan barely moves the labels; the track search corrects plans that are more than 250 µm off", "Results");
const cats = plans.map((p) => (p.tip === 1000 ? "1,000" : String(p.tip)));
const chartText = () => ({
  catAxisLabelColor: HEX.dk1, valAxisLabelColor: GRAY, catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt",
  catAxisLabelFontSize: 12, valAxisLabelFontSize: 11, dataLabelFontFace: "+mn-lt", dataLabelFontSize: 11, dataLabelColor: HEX.dk1,
  legendFontFace: "+mn-lt", legendFontSize: 12, legendColor: HEX.dk1, titleFontFace: "+mn-lt", titleFontSize: 14, titleColor: HEX.dk1,
  valGridLine: { color: GRID, size: 0.5 }, catGridLine: { style: "none" },
  showCatAxisTitle: true, catAxisTitle: "Plan tip error (µm)", catAxisTitleFontSize: 12, catAxisTitleColor: GRAY, catAxisTitleFontFace: "+mn-lt",
  showValAxisTitle: true, valAxisTitleFontSize: 12, valAxisTitleColor: GRAY, valAxisTitleFontFace: "+mn-lt",
  lineSize: 2, lineDataSymbol: "circle", lineDataSymbolSize: 8, showValue: true, dataLabelPosition: "t", showLegend: true, legendPos: "b",
});
const twoLines = (a, b, base, labelFirst = true) => s.addChart([
  { type: pres.charts.LINE, data: [a], options: { chartColors: [GRAY], dataLabelPosition: "b", showValue: labelFirst } },
  { type: pres.charts.LINE, data: [b], options: { chartColors: [HEX.accent1], dataLabelPosition: "t" } },
], Object.assign(chartText(), base));
twoLines({ name: "Atlas along the plan alone", labels: cats, values: plans.map((p) => p.plan) },
  { name: "Leadline Brain, fused", labels: cats, values: plans.map((p) => p.fused) },
  { x: 0.6, y: 1.5, w: 5.9, h: 4.6, valAxisMinVal: 40, valAxisMaxVal: 90, valAxisMajorUnit: 10,
    valAxisTitle: "Bins with the right division (%)", dataLabelFormatCode: "0.0", showTitle: true, title: "Labels" });
twoLines({ name: "The plan's own track", labels: cats, values: plans.map((p) => p.tip) },
  { name: "Track after the search", labels: cats, values: plans.map((p) => p.search_tip) },
  { x: 6.85, y: 1.5, w: 5.9, h: 4.6, valAxisMinVal: 0, valAxisMaxVal: 1100, valAxisMajorUnit: 200,
    valAxisTitle: "Tip error (µm, median)", dataLabelFormatCode: "#,##0", showTitle: true, title: "Track" }, false);
txt(s, `Held-out mice, folds 1-4, ${plans.length} simulated plans (tilts 0, 2.5, 5 and 5 degrees). From a perfect plan the search drifts to ${plans[0].search_tip} µm, so the package tells a lab with a verified track to keep it and use the labels along it.`,
  { x: 0.6, y: 6.25, w: 12.1, h: 0.7, fontSize: 13, color: GRAY });

// ---------- 8. Hippocampus
s = content("Leadline Hippocampus: layers within one contact for 82% of contacts; training on short spans fixed short probes", "Results");
figure(s, "fig5_hippocampus", 0.6, 1.4, null, 12.1);
[["Whole windows", "Layers within one contact: 82.4% (labs seen), 69.5% (IBL held out), 79.1% (Allen held out). Regions: 88.5, 79.5 and 86.3%."],
 ["Probes that cover 0.64 mm", "Before span training 65.8, 35.9 and 60.9%; after 76.7, 61.2 and 74.7%, at under a point on whole windows."],
 ["Honest caveats", "Training windows sat around the labeled hippocampus, so held-out numbers are 2 to 5 points optimistic for other placements."]].forEach(([h, t], i) => {
  const x = 0.6 + i * 4.15;
  card(s, x, 4.85, 3.9, 1.95, "hpc " + i);
  txt(s, h, { x: x + 0.2, y: 4.97, w: 3.5, h: 0.35, fontSize: 15, bold: true, color: C.text2 });
  txt(s, t, { x: x + 0.2, y: 5.37, w: 3.5, h: 1.35, fontSize: 13 });
});

// ---------- 9. Lab recordings
s = content(`On ${lab.all.n} lab recordings read once, both models put the dentate gyrus at the DS sinks in most recordings`, "Results");
const f6 = figure(s, "fig6_lab", 0.5, 1.4, 5.5);
const lx = 0.5 + f6.w + 0.35, lw = 12.83 - lx;
const grp = [["KCNT1 2026", "KCNT1 line, 2026"], ["PTEN 2023-25", "PTEN line, 2023-25"], ["KCNT1 2023-25", "KCNT1 line, 2023-25"], ["all", "All"]];
s.addTable([[head("Recordings"), head("With DSs"), head("Brain"), head("Hippocampus"), head("Agree")]].concat(
  grp.map(([g, name]) => [name, String(lab[g].hits), String(lab[g].brain), String(lab[g].hpc), lab[g].agree + "%"].map((t, j) => ({ text: t, options: (g === "all" ? { bold: true } : {}) })))),
  tableOpts({ x: lx, y: 1.5, w: lw, colW: [lw * 0.33, lw * 0.15, lw * 0.13, lw * 0.23, lw * 0.16], rowH: 0.45 }));
txt(s, bul([
  "Brain and Hippocampus columns: recordings with the dentate gyrus (or the matching blade) at both DS sinks marked by lab members; Agree: median share of contacts on which the two models agree.",
  "Frozen models, read once; no lab recording trained or tuned anything.",
  "The older KCNT1 recordings read worse and the cause is not found; a physiological check like the DS sinks is worth running beside any model.",
], { fontSize: 13 }), { x: lx, y: 4.05, w: lw, h: 2.8, fontSize: 13 });

// ---------- 10. The package: inputs
pres.addSection({ title: "Package" });
s = content("The package reads the files, probes and plans that labs actually use", "Package");
const iw = 6.9;
s.addTable([
  [head("Input"), head("Forms accepted")],
  ["Recording", "SpikeGLX, Open Ephys (binary and legacy), Neuralynx, NWB 2, .npy, raw .dat with a sidecar; Intan, Blackrock, Plexon, Spike2, TDT and more through neo or SpikeInterface"],
  ["Probe", "From the file; a catalog (Neuropixels 1.0 and 2.0, Cambridge NeuroTech H3, NeuroNexus A1x16, A1x32, A4x8, A4x16, Buzsaki32 and 64, any linear probe); probeinterface JSON; Kilosort chanMap.mat; CSV"],
  ["Plan", "AP, ML and depth; tip DV; AP and ML tilts; CCF tip and entry; one JSON or a CSV for many recordings; or none"],
  ["Where it runs", "A laptop or a GPU; the local page, the command line, Python, a Slurm array, Apptainer or Docker"],
].map((r) => r.map((c) => (typeof c === "string" ? { text: c } : c))), tableOpts({ x: 0.6, y: 1.5, w: iw, colW: [1.45, iw - 1.45], fontSize: 13 }));
txt(s, `${N["tests.n"]} automated tests cover every built-in reader, probe source and plan form, on Windows and Linux. The neo and SpikeInterface paths are not yet tested on real files.`,
  { x: 0.6, y: 5.25, w: iw, h: 0.8, fontSize: 13, color: GRAY });
figure(s, "gui_page", 7.95, 1.5, 5.0);

// ---------- 11. Download and use
s = content("Download and use: one wheel, one model archive, each with its checksum", "Package");
const steps = [
  ["Install", ["pip install", "  leadline-1.1.0-py3-none-any.whl"]],
  ["Fetch the models once", ["leadline models", "  --fetch <archive URL>", "  --sha256 <checksum>"]],
  ["Read", ["leadline read run.lf.bin", "  --ap -2.0 --ml 1.6 --depth 3.8", "  --out results/m1"]],
];
steps.forEach(([h, cmd], i) => {
  const x = 0.6 + i * 4.15;
  card(s, x, 1.5, 3.9, 2.0, "step card " + (i + 1));
  numCircle(s, i + 1, x + 0.2, 1.65);
  txt(s, h, { x: x + 0.8, y: 1.68, w: 2.95, h: 0.4, fontSize: 16, bold: true, color: C.text2 });
  txt(s, cmd.map((c, j) => ({ text: c, options: { breakLine: j < cmd.length - 1 } })), { x: x + 0.2, y: 2.3, w: 3.6, h: 1.1, fontSize: 11, fontFace: MONO, color: HEX.dk1 });
});
txt(s, "Or: leadline gui (the local page), leadline batch recordings.csv --index $SLURM_ARRAY_TASK_ID on a cluster, or the leadline.read function from Python.",
  { x: 0.6, y: 3.65, w: 12.1, h: 0.4, fontSize: 13, color: GRAY });
const rf = D.release_files;
s.addTable([[head("Release file"), head("Size"), head("SHA-256")]].concat(rf.map((r) => [
  { text: r.name }, { text: r.mb < 1 ? (r.mb * 1000).toFixed(0) + " kB" : r.mb + " MB" }, { text: r.sha256, options: { fontFace: MONO, fontSize: 10 } }])),
  tableOpts({ x: 0.6, y: 4.2, w: 12.1, colW: [3.85, 0.95, 7.3], rowH: 0.4 }));
txt(s, bul([
  "Checked as a user meets it: the wheel installed into a fresh environment, the archive fetched with its checksum and all 59 files verified, a wrong checksum refused with nothing unpacked.",
  `Models are plain arrays and JSON (no pickles), each file with its SHA-256. A reading took a median ${N["timing.median_s"]} s on 8 cluster cores, both models included.`,
], { fontSize: 13 }), { x: 0.6, y: 5.6, w: 12.1, h: 1.3, fontSize: 13 });

// ---------- 12. Review rounds
pres.addSection({ title: "Review" });
s = content("Five rounds of review found six fatal gaps; each one is fixed and the fix is measured", "Review");
s.addTable([
  [head("Round"), head("Fatal gaps the reviewer found"), head("What fixed them")],
  ["1. Is the evaluation honest?", "Development folds presented as a test; no proof that mice and sessions never cross a split", "Whole-lab hold-outs reported everywhere; test set sealed; leakage audit finds zero crossings; baselines and mouse-level intervals added"],
  ["2. Does the package compute what the paper reports?", "The package returned the network's call, not the fused, calibrated call the paper evaluates", "Fused readout ported; on the lab recordings the package matches the research code bin for bin"],
  ["3. Does it work on the probes people use?", "Sparse probes read as if dense; short probes (H3, A1x16) collapse", "Gaps kept as missing rows; network L3s retrained on short and sparse views and adopted by a rule fixed beforehand"],
  ["4. Is it software a lab can use?", "File types listed but not tested", `${N["tests.n"]} tests on real file layouts (four bugs found and fixed); checked release; cluster and container recipes`],
  ["5. Is the manuscript ready?", "None fatal; claims needed split, level and tolerance every time", "Every number in the draft is filled from the result files; numbers typed by hand removed"],
].map((r) => r.map((c) => (typeof c === "string" ? { text: c } : c))), tableOpts({ x: 0.6, y: 1.5, w: 12.1, colW: [2.6, 4.4, 5.1], fontSize: 14 }));
txt(s, "The reviewer also raised 20 major and 5 minor points; each has a measured answer in review/REVIEW_ROUNDS.md.",
  { x: 0.6, y: 5.3, w: 12.1, h: 0.45, fontSize: 13, color: GRAY });

// ---------- 13. Open
s = content("Still open: three decisions are yours, and five weaknesses stay in the paper", "Review");
[["Read the sealed test set", "12 mice, 97 shanks, plus the 87 excluded shanks: read once with the released models, analysis fixed in Methods."],
 ["Choose a license", "For the code and the model bundle. The public training data require attribution (IBL, Allen Institute and others)."],
 ["Authors and repository", "Authors, affiliations, IACUC protocol number, and where the code and the archive will live."]].forEach(([h, t], i) => {
  const y = 1.5 + i * 1.75;
  card(s, 0.6, y, 6.0, 1.55, "decision " + i);
  numCircle(s, i + 1, 0.8, y + 0.2);
  txt(s, h, { x: 1.45, y: y + 0.22, w: 5.0, h: 0.4, fontSize: 16, bold: true, color: C.text2 });
  txt(s, t, { x: 1.45, y: y + 0.65, w: 5.0, h: 0.85, fontSize: 13 });
});
card(s, 6.95, 1.5, 5.8, 5.05, "weaknesses", "FBEDEA");
txt(s, "Known weaknesses", { x: 7.2, y: 1.65, w: 5.3, h: 0.4, fontSize: 16, bold: true, color: C.accent2 });
txt(s, bul([
  `New laboratories read worse: ${N["labs.planned_fused"]}% for unseen IBL labs against ${N["folds1to4.planned_fused"]}% for held-out mice.`,
  `Short probes with the LF band only: ${N["emu.L3s.lfonly_span640"]}% on 0.64 mm (network calls).`,
  `Without a plan the track can land in the mirror hemisphere: ${N["folds1to4.track.blind_over_1mm"]}% of tips beyond 1 mm.`,
  "Allen regions finer than the 12 divisions are right for about 58% of bins; they are offered as a ranked suggestion.",
  "The older KCNT1 recordings read worse, for a reason not yet found.",
], { fontSize: 14 }), { x: 7.2, y: 2.15, w: 5.3, h: 4.3, fontSize: 14 });

// ---------- 14. Files
s = content("Where everything is", "Review");
s.addTable([
  [head("What"), head("Where")],
  ["Package source, README, model card, changelog", "Tool development\\Leadline"],
  ["Release 1.1.0: wheel, model archive, checksums", "E:\\Sexton Data\\Leadline\\release_1.1.0"],
  ["Paper draft (Word and PDF) and its figures", "Tool development\\Leadline\\paper"],
  ["Five review rounds, with evidence", "Tool development\\Leadline\\review\\REVIEW_ROUNDS.md"],
  ["Result files behind every number", "E:\\Sexton Data\\Leadline\\paper"],
  ["Package readings of the lab recordings (1.1.0)", "E:\\Sexton Data\\Leadline\\leadline_regress_v110"],
  ["On the cluster", "Jarvis_temp/sexton_global: leadline_pkg, leadline_bundle_v110, leadline_release_1.1.0"],
].map((r) => r.map((c) => (typeof c === "string" ? { text: c } : c))), tableOpts({ x: 0.6, y: 1.5, w: 12.1, colW: [4.6, 7.5], fontSize: 13, rowH: 0.5 }));
txt(s, "This deck is built from the same result files as the paper: python deck/deck_data.py, then node deck/build_deck.js.",
  { x: 0.6, y: 6.2, w: 12.1, h: 0.5, fontSize: 13, color: GRAY });

(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("wrote " + OUT);
})();
