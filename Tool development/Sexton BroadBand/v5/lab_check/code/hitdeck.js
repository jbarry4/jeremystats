// v5 hit-check decks (2026-12-24): is each recording a hit? The Miss check's layout (two slides per recording, a box
// for feedback on each) with the final v5's graphics. The user: "similar to the power points here [v3/miss_check] but
// with the updated graphics".
//   Slide A: the final DS profile beside the v5, v3 and Sextant layer calls (labfigs.py, figs_v3), the verdict, v3
//            against v5, and chips (sheet or grid, DS check, v3, v5).
//   Slide B: where Sexton v5 thinks the probe sat (front and side views, map5.py) with the recording's own DS sinks,
//            source and cell firing on the line; the map's answer beside the DS check's; what I found.
//   node hitdeck.js PTEN  <out.pptx> [xsec]
//   node hitdeck.js KCNT1 <out.pptx> [xsec]
// With xsec (the second version, asked for the same day): slide B draws the map's probe in cross-section with Sexton
// v4's atlas projection (xsec5.py: the v4 viewer's own atlas and section code, unchanged), instead of map5.py's figure.
// Reads E:/Sexton Data/v5/lab_check/summary_v3.json (labfigs.py), ../data/hit_items_v3.json (hitprep.py),
// ../data/coarse_table_v3.json and span_table_v3.json (tables_v3.py), ../data/fail_stats_v3.json (fail_stats.py) and
// ../../results/psplall.json (the final v5 on public probes). Reading only; nothing trains.
const path = require("path");
const fs = require("fs");
const DECK = "C:/Users/Z390/AppData/Local/Temp/claude/4f94f33fe0a28c30/e92ffdb5-8294-4905-9728-d8a3e516dca6/scratchpad/deck";
const pptxgen = require(path.join(DECK, "node_modules", "pptxgenjs"));
const { applyTheme } = require("C:/Users/Z390/.claude/skills/synced/93b06d91-c5ca-439e-9496-80fa889b9e17_5c8b4df7-9946-4e7a-acf3-a35edd975eb5/pptx/scripts/apply_theme.js");

const WHICH = process.argv[2];
const OUT = process.argv[3];
const XSEC = process.argv[4] === "xsec";
const HERE = path.resolve(__dirname, "..");
const BASE = "E:/Sexton Data/v5/lab_check";
const XDIR = path.join(BASE, "xsec_v5");
const SUMM = JSON.parse(fs.readFileSync(path.join(BASE, "summary_v3.json"), "utf8"));
const HIT = JSON.parse(fs.readFileSync(path.join(HERE, "data", "hit_items_v3.json"), "utf8"));
const COARSE = JSON.parse(fs.readFileSync(path.join(HERE, "data", "coarse_table_v3.json"), "utf8"));
const SPAN = JSON.parse(fs.readFileSync(path.join(HERE, "data", "span_table_v3.json"), "utf8"));
const FAIL = JSON.parse(fs.readFileSync(path.join(HERE, "data", "fail_stats_v3.json"), "utf8"));
const PSPL = JSON.parse(fs.readFileSync(path.join(HERE, "..", "results", "psplall.json"), "utf8"));

const THEME = {
  name: "Hit check v5",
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
const TONE = { green: HEX.accent3, amber: HEX.accent4, red: HEX.accent2, gray: GRAY };
const GRID = { "Locked": "2E7D32", "Panning done": "7CB342", "RY Review": "F9A825", "Curating": "FB8C00", "Listed, not started": "BDBDBD", "Not on sheet": "FFFFFF" };
const DARK_TEXT = new Set(["7CB342", "F9A825", "FB8C00", "BDBDBD", "FFFFFF"]);

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = WHICH + ": is each recording a hit? Sexton v5 hit check";
const C = pres.SchemeColor;

pres.defineSlideMaster({
  title: "TITLE",
  background: { color: C.background1 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 1.9, w: 11.7, h: 1.5, fontSize: 40, bold: true, color: C.text2, valign: "bottom" }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.8, y: 3.6, w: 11.7, h: 2.6, fontSize: 18, color: C.text1, valign: "top" }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "SECTION",
  background: { color: C.background2 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.35, w: 12.1, h: 0.8, fontSize: 30, bold: true, color: C.text2 }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.6, y: 1.15, w: 12.1, h: 1.1, fontSize: 16, color: C.text1, valign: "top" }, text: "" } },
  ],
  slideNumber: { x: 12.5, y: 7.05, w: 0.6, h: 0.3, fontSize: 10, color: GRAY },
});
pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: C.background1 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.5, y: 0.25, w: 12.3, h: 0.7, fontSize: 26, bold: true, color: C.text2 }, text: "" } },
  ],
  slideNumber: { x: 12.5, y: 7.05, w: 0.6, h: 0.3, fontSize: 10, color: GRAY },
});
pres.defineSlideMaster({
  title: "RECORDING",
  background: { color: C.background1 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.35, y: 0.15, w: 12.6, h: 0.6, fontSize: 22, bold: true, color: C.text2 }, text: "" } },
  ],
  slideNumber: { x: 12.5, y: 7.1, w: 0.6, h: 0.3, fontSize: 10, color: GRAY },
});

// ------------------------------------------------------------------ helpers
function pngSize(p) {
  const b = fs.readFileSync(p);
  return { w: b.readUInt32BE(16), h: b.readUInt32BE(20) };
}
function fit(p, maxW, maxH) {
  const s = pngSize(p);
  const r = Math.min(maxW / s.w, maxH / s.h);
  return { w: s.w * r, h: s.h * r };
}
const SHORTP = {
  "both blades": "both blades", "upper blade only": "upper only", "lower blade only": "lower only",
  "hilus, no blades": "hilus only", "CA1, no dentate": "CA1, no DG", "CA3, no dentate": "CA3, no DG", "no hippocampus": "no CA or DG",
};
function pTone(p) {
  if (!p) return "gray";
  if (p === "both blades") return "green";
  if (p === "upper blade only" || p === "lower blade only" || p === "hilus, no blades") return "amber";
  return "red";
}
const dsTone = (v) => (!v ? "gray" : v.startsWith("Hit") ? "green" : "red");
const mapTone = (p) => (p == null ? "gray" : p >= 0.5 ? "green" : p >= 0.2 ? "amber" : "red");
const pct = (a, b) => (b ? Math.round((100 * a) / b) : 0);
function chip(slide, x, y, w, h, label, value, fill, name, size) {
  const dark = DARK_TEXT.has(fill);
  const tc = dark ? HEX.dk1 : C.background1;
  slide.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.07, fill: { color: fill }, line: { color: fill === "FFFFFF" ? "9AA5B1" : fill, width: 1 }, objectName: name + " chip" });
  slide.addText([
    { text: label, options: { fontSize: 9, color: tc, breakLine: true } },
    { text: value, options: { fontSize: size || 13, bold: true, color: tc } },
  ], { x, y, w, h, margin: 0.04, align: "center", valign: "middle", isTextBox: true, objectName: name + " text" });
}
function notesBox(slide, x, y, w, h) {
  slide.addShape(pres.shapes.RECTANGLE, { x, y, w, h, fill: { color: C.background2 }, line: { color: "B8C2CC", width: 1, dashType: "dash" }, objectName: "Feedback box" });
  slide.addText("Your feedback (type here)", { x: x + 0.1, y: y + 0.04, w: w - 0.2, h: 0.3, fontSize: 10, italic: true, color: GRAY, margin: 0, isTextBox: true, objectName: "Feedback label" });
  slide.addText("", { x: x + 0.1, y: y + 0.34, w: w - 0.2, h: Math.max(0.2, h - 0.42), fontSize: 12, color: C.text1, valign: "top", margin: 0.02, isTextBox: true, objectName: "Feedback text" });
}
function statCard(slide, x, y, w, h, big, label, col, name) {
  slide.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.1, fill: { color: C.background2 }, line: { color: col, width: 2 }, objectName: name + " card" });
  slide.addText(big, { x, y: y + 0.05, w, h: h * 0.55, fontSize: 36, bold: true, color: col, align: "center", valign: "middle", margin: 0, isTextBox: true, objectName: name + " value" });
  slide.addText(label, { x: x + 0.12, y: y + h * 0.58, w: w - 0.24, h: h * 0.4, fontSize: 12, color: C.text1, align: "center", valign: "top", margin: 0, isTextBox: true, objectName: name + " label" });
}
function sessionText(it) {
  const s = it.session.slice(it.mouse.length);
  return s === "nan" || s === "" ? "" : " " + s;
}
function shortName(it) {
  if (WHICH === "KCNT1") return `${it.genotype} ${it.mouse}${sessionText(it)}`;
  return `${it.mouse}${sessionText(it)}`;
}
function groupText(it) {
  if (WHICH === "KCNT1") return it.genotype;
  return it.group.replace("PTEN PTEN", "PTEN").replace(/^PTEN /, "");
}
const placementOf = (it, k) => (it[k] ? it[k].placement : null);
const isHit = (it) => !!(it.ds && it.ds.verdict && it.ds.verdict.startsWith("Hit"));
const mapOf = (it) => (HIT[it.key] || {}).map || null;
const mapBoth = (it) => { const m = mapOf(it); return m ? m.p_both : null; };
// The cross-section of a recording (xsec mode): the panel (PNG for its size, the JPEG copy goes in the deck) and its
// summary, which must describe the same map the chips quote.
function xsecOf(it) {
  const m = mapOf(it);
  if (!XSEC || !m) return null;
  const f = (ext) => path.join(XDIR, it.key + ext);
  for (const ext of [".png", ".jpg", ".json"]) if (!fs.existsSync(f(ext))) throw new Error(`${it.key}: no cross-section ${ext}; run xsec5.py --paths, then --render`);
  const x = JSON.parse(fs.readFileSync(f(".json"), "utf8"));
  const same = (a, b) => Math.abs(a - b) < 1e-9;
  if (!same(x.blades.p_both2, m.p_both) || !same(x.map.ap_mm, m.ap) || !same(x.map.ml_mm, m.ml) || !same(x.map.top_depth_mm, m.depth)) {
    throw new Error(`${it.key}: the cross-section was drawn from a different map than the chips quote`);
  }
  return { png: f(".png"), jpg: f(".jpg"), x };
}
const mm2 = (v) => (Math.abs(v) < 0.005 ? 0 : v).toFixed(2);
function lean(ta, tm) {
  // map5 / v2 line geometry: a positive AP tilt puts the deeper contacts behind (CCF AP grows backward), a positive ML
  // tilt puts them farther from the midline
  const parts = [];
  if (Math.abs(ta) > 0.01) parts.push(`${Math.round(Math.abs(ta))} deg ${ta > 0 ? "back" : "forward"}`);
  if (Math.abs(tm) > 0.01) parts.push(`${Math.round(Math.abs(tm))} deg ${tm > 0 ? "outward" : "toward the midline"}`);
  return parts.length ? `the tip leaning ${parts.join(" and ")}` : "the probe vertical";
}
const pv = (it, k) => { const p = placementOf(it, k); return p ? (SHORTP[p] || p) : (k === "v3" ? "not read" : k === "sextant" ? "none" : "not read"); };

// ------------------------------------------------------------------ items
const items = Object.values(SUMM).filter((it) => it.deck === WHICH).sort((a, b) => a.order - b.order);
const PARTS = WHICH === "PTEN"
  ? [{ key: "ica", title: "The 16 mice of the ICA menus", short: "ICA-menu mice" }, { key: "unprocessed", title: "The 15 PTEN mice not yet processed", short: "Not yet processed" }]
  : [{ key: "green_yellow", title: "Green and yellow on the grid: Locked, Panning done, RY Review", short: "Green and yellow" }, { key: "rest", title: "The rest of the grid's recordings", short: "The rest" }];
for (const p of PARTS) p.items = items.filter((it) => it.part === p.key);

function counts(list) {
  const c = (f) => list.filter(f).length;
  return {
    n: list.length,
    ds: c(isHit),
    v5: c((it) => placementOf(it, "v5") === "both blades"),
    map: c((it) => mapBoth(it) != null && mapBoth(it) >= 0.5),
    mapN: c((it) => mapBoth(it) != null),
    mapAgree: c((it) => mapBoth(it) != null && it.ds && it.ds.verdict && (mapBoth(it) >= 0.5) === isHit(it)),
    mapDsN: c((it) => mapBoth(it) != null && it.ds && it.ds.verdict),
    v3: c((it) => placementOf(it, "v3") === "both blades"),
    v3n: c((it) => it.v3),
    same: c((it) => it.v3 && it.v5 && it.v3.placement === it.v5.placement),
    gain: c((it) => it.v3 && placementOf(it, "v5") === "both blades" && placementOf(it, "v3") !== "both blades"),
    lose: c((it) => it.v3 && placementOf(it, "v3") === "both blades" && placementOf(it, "v5") !== "both blades"),
    sx: c((it) => placementOf(it, "sextant") === "both blades"),
    sxn: c((it) => it.sextant),
    hitV5: c((it) => it.together.call === "Hit, v5 agrees"),
    hitV5No: c((it) => it.together.call === "Hit, v5 disagrees"),
    hitDS: c((it) => it.together.call === "Hit by the DS only"),
    miss: c((it) => it.together.call === "Miss"),
    unclear: c((it) => it.together.call === "Unclear"),
    sheetHit: c((it) => it.sheet === "Hit"),
    sheetAgree: c((it) => it.sheet && it.ds && it.ds.verdict && (it.sheet === "Hit") === isHit(it)),
    sheetN: c((it) => it.sheet),
  };
}
for (const p of PARTS) p.c = counts(p.items);
const ALL = counts(items);
const FE = FAIL.eras;
const old = FE["2023 to 2025"], new26 = FE["2026"];
const DE = FAIL.by_deck_era || {};

// ------------------------------------------------------------------ title
let sec = "Summary";
pres.addSection({ title: sec });
let s = pres.addSlide({ masterName: "TITLE", sectionTitle: sec });
s.addText(`${WHICH}: is each recording a hit?`, { placeholder: "title", align: "left" });
const sub = WHICH === "PTEN"
  ? "Sexton v5 (final) against v3, beside the final DS profile. The 16 mice of the ICA menus first, then the 15 PTEN mice not yet processed."
  : "Sexton v5 (final) against v3, beside the DS profile. The 16 recordings that are green or yellow on the H3 grid first (Locked, Panning done, RY Review), then the other 30.";
s.addText([
  { text: sub, options: { breakLine: true } },
  { text: XSEC
      ? "Laid out like the Miss check: two slides per recording, each with a box for your feedback. First the DS profile beside the v5, v3 and Sextant layer calls; then where Sexton v5 thinks the probe sat, drawn in cross-section with Sexton v4's atlas projection (a front and a side cut through the atlas along the probe), with the recording's own DSs drawn on the probe."
      : "Laid out like the Miss check: two slides per recording, each with a box for your feedback. First the DS profile beside the v5, v3 and Sextant layer calls; then where Sexton v5 thinks the probe sat, on a front and a side view of the atlas, with the recording's own DSs drawn on the probe.", options: { fontSize: 14, color: C.text1, breakLine: true } },
  { text: "December 24, 2026. Reading only: frozen models; nothing trains on these recordings, and nothing read here goes back into v5.", options: { fontSize: 13, color: GRAY } },
], { placeholder: "body" });

// ------------------------------------------------------------------ answer up front
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: sec });
const p0 = PARTS[0], p1 = PARTS[1];
const headline = WHICH === "PTEN"
  ? `ICA menus: ${p0.c.ds} of ${p0.c.n} DS hits; both blades in v5 ${p0.c.v5}, in v3 ${p0.c.v3}`
  : `Green and yellow: ${p0.c.ds} of ${p0.c.n} DS hits; both blades in v5 ${p0.c.v5}, in v3 ${p0.c.v3}`;
s.addText(headline, { placeholder: "title", align: "left", fontSize: 24 });
[
  [`${p0.c.ds} / ${p0.c.n}`, `${p0.short}: the DS check says Hit`, HEX.accent3],
  [`${p0.c.v5} / ${p0.c.n}`, "v5's layer call places both blades", HEX.accent1],
  [`${p0.c.map} / ${p0.c.mapN}`, "v5's map: both blades at 50% or more", HEX.accent5],
  [`${p0.c.v3} / ${p0.c.v3n}`, `v3 places both blades${p0.c.v3n < p0.c.n ? " (of those read)" : ""}`, HEX.accent6],
].forEach(([big, lab, col], i) => statCard(s, 0.5 + i * 3.1, 1.1, 2.9, 1.7, big, lab, col, "Stat " + i));
const bl = [];
bl.push(`${p1.short} (${p1.c.n}): the DS check says Hit for ${p1.c.ds}; both blades in v5's call ${p1.c.v5}, in v5's map ${p1.c.map}, in v3 ${p1.c.v3} of ${p1.c.v3n}.`);
bl.push(`v3 against v5: the same placement in ${ALL.same} of ${ALL.v3n === ALL.n ? `the ${ALL.n} recordings` : `the ${ALL.v3n} recordings v3 has read`}. v5 places both blades where v3 did not in ${ALL.gain}; v3 placed both blades where v5 does not in ${ALL.lose}.`);
bl.push(`The v5 map and the DS check give the same answer (a hit with both blades, or not) in ${ALL.mapAgree} of ${ALL.mapDsN}.`);
const kOld = DE["KCNT1 2023 to 2025"], kNew = DE["KCNT1 2026"], pOld = DE["PTEN 2023 to 2025"];
const shortfall = (() => {  // what v5's call says on the DS hits where it does not place both blades
  const sh = items.filter((it) => isHit(it) && it.v5 && it.v5.placement !== "both blades");
  const tally = {};
  for (const it of sh) tally[it.v5.placement] = (tally[it.v5.placement] || 0) + 1;
  const parts = Object.entries(tally).sort((a, b) => b[1] - a[1]).map(([p, n]) => `${p} ${n}`);
  return { n: sh.length, text: parts.join(", ") };
})();
if (WHICH === "KCNT1" && kOld && kNew) bl.push(`By year: of the DS hits, v5's call places both blades in ${kNew.v5_both} of the ${kNew.n} recorded in 2026 and in ${kOld.v5_both} of the ${kOld.n} recorded 2023 to 2025. On the ${shortfall.n} DS hits where it does not, it says: ${shortfall.text}.`);
if (WHICH === "PTEN" && pOld) bl.push(`Of the ${pOld.n} DS hits, v5's call places both blades in ${pOld.v5_both}. On the other ${shortfall.n} it says: ${shortfall.text}.`);
bl.push("To judge a hit, the DS profile is the lab's test (a sink in each blade). v5 is a second opinion; where v3 and v5 disagree, trust the DS sinks.");
s.addText(bl.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < bl.length - 1 } })),
  { x: 0.6, y: 3.05, w: 12.1, h: 3.9, fontSize: 14, color: C.text1, paraSpaceAfter: 7, valign: "top", isTextBox: true, objectName: "Summary bullets" });

// ------------------------------------------------------------------ coarse accuracy (the user's question)
const P = ["known_lab", "new_lab_ibl", "new_lab_allen"];
const PN = { known_lab: "Known lab (held-out mice)", new_lab_ibl: "New lab: IBL", new_lab_allen: "New lab: Allen" };
const g = (p, k) => { const v = COARSE[p][k]; return v && typeof v === "object" && "mean" in v ? v.mean : v; };
const r0 = (v) => Math.round(v);
const LAY = (p, k) => PSPL.protocols[p].report.all[k];
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: sec });
s.addText("Coarser questions: CA1 and the blades mostly right, the hilus weakest", { placeholder: "title", align: "left" });
const CATS = [
  ["CA1", "recall|CA1"], ["Upper blade (suprapyramidal)", "recall|upper blade"], ["Hilus", "recall|hilus"],
  ["Lower blade (infrapyramidal)", "recall|lower blade"], ["Dentate gyrus as a whole", "brecall|dentate gyrus"],
  ["All 8 regions", "r_within1"], ["All 16 layers", "l_within1"],
];
s.addChart(pres.charts.BAR, P.map((p) => ({ name: PN[p], labels: CATS.map((c) => c[0]), values: CATS.map((c) => Math.round(g(p, c[1]))) })), {
  x: 0.4, y: 1.0, w: 8.7, h: 6.0, barDir: "col", barGrouping: "clustered", barGapWidthPct: 55,
  chartColors: [HEX.accent1, HEX.accent4, HEX.accent3],
  showLegend: true, legendPos: "b", legendFontSize: 11, legendFontFace: "+mn-lt",
  showValue: true, dataLabelPosition: "outEnd", dataLabelFontSize: 9, dataLabelFontFace: "+mn-lt", dataLabelColor: "1F2933", dataLabelFormatCode: "0",
  catAxisLabelFontSize: 10, catAxisLabelFontFace: "+mn-lt", catAxisLabelColor: "1F2933",
  valAxisLabelFontSize: 10, valAxisLabelFontFace: "+mn-lt", valAxisLabelColor: "7B8794", valAxisMinVal: 0, valAxisMaxVal: 100, valAxisMajorUnit: 20,
  valGridLine: { color: "E4E7EB", size: 0.5 }, catGridLine: { style: "none" },
  showTitle: true, title: "Contacts of each region called right, within one contact (20 um), %", titleFontSize: 13, titleFontFace: "+mn-lt", titleColor: "1F2933",
  objectName: "Coarse chart",
});
const rr = (k) => P.map((p) => r0(g(p, k))).join(" / ");
const CEN = (() => {
  const v = [];
  for (const p of P) for (const k of ["CA1", "upper blade", "hilus", "lower blade"]) v.push(g(p, "centre_um|" + k).median);
  return [Math.min(...v), Math.max(...v)];
})();
s.addText([
  { text: "Known lab / IBL / Allen", options: { bold: true, color: C.text2, breakLine: true } },
  { text: `CA1: ${rr("recall|CA1")}%. Upper blade: ${rr("recall|upper blade")}%. Lower blade: ${rr("recall|lower blade")}%. Hilus: ${rr("recall|hilus")}%.`, options: { bullet: true, breakLine: true } },
  { text: `Each region is found somewhere on the probe when the probe has it: CA1 in ${rr("found|CA1")}% of probes, the upper blade in ${rr("found|upper blade")}%, the lower blade in ${rr("found|lower blade")}%, the hilus in only ${rr("found|hilus")}%.`, options: { bullet: true, breakLine: true } },
  { text: `The middle of each region lands a median ${CEN[0]} to ${CEN[1]} um from where the expert put it (CA1 ${P.map((p) => g(p, "centre_um|CA1").median).join(" / ")} um).`, options: { bullet: true, breakLine: true } },
  { text: `For comparison, the exact one of 16 layers: ${P.map((p) => r0(LAY(p, "exact"))).join(" / ")}%; within one contact ${P.map((p) => r0(LAY(p, "within1"))).join(" / ")}%; within two ${P.map((p) => r0(LAY(p, "within2"))).join(" / ")}%. Histology itself is off by about 75 um, so even a perfect reader would match it only about 72% of the time at the exact layer.`, options: { bullet: true, breakLine: true } },
  { text: "Public test probes with expert labels: the half held back for reporting (the other half was used for choices), 10 seeds. Our lab has no expert labels, so these numbers cannot be measured on our recordings.", options: { bullet: true } },
], { x: 9.3, y: 1.05, w: 3.75, h: 5.95, fontSize: 11.5, color: C.text1, paraSpaceAfter: 5, valign: "top", isTextBox: true, objectName: "Coarse notes" });

// the same in detail
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: sec });
s.addText("The coarse accuracy in detail", { placeholder: "title", align: "left" });
const hd = ["", "Known lab", "IBL", "Allen"].map((t, i) => ({ text: t, options: { bold: true, color: C.background1, fill: { color: HEX.dk2 }, align: i ? "center" : "left" } }));
const secRow = (label) => [{ text: label, options: { bold: true, color: HEX.dk2, fill: { color: "E9EEF4" }, colspan: 4 } }];
const tRow = (label, f, bold) => [{ text: label, options: { bold: !!bold } }].concat(P.map((p) => ({ text: f(p), options: { align: "center", bold: !!bold } })));
const fp = (k) => (p) => `${(Math.round(g(p, k) * 10) / 10).toFixed(1)}%`;
const fc = (k) => (p) => `${g(p, "centre_um|" + k).median} um`;
const SPP = { known_lab: "known", new_lab_ibl: "ibl", new_lab_allen: "allen" };
const fs640 = (k) => (p) => `${SPAN[`pspl|640|true|${SPP[p]}`][k].toFixed(1)}%`;
const DT = [hd,
  secRow("Contacts of the region called right, within one contact (20 um)"),
  tRow("CA1 (oriens to lacunosum-moleculare)", fp("recall|CA1"), true),
  tRow("Upper (suprapyramidal) blade: molecular layer and granule cells", fp("recall|upper blade"), true),
  tRow("Hilus", fp("recall|hilus"), true),
  tRow("Lower (infrapyramidal) blade: granule cells and molecular layer", fp("recall|lower blade"), true),
  secRow("The region found on probes that have it"),
  tRow("CA1 / upper blade", (p) => `${r0(g(p, "found|CA1"))}% / ${r0(g(p, "found|upper blade"))}%`),
  tRow("Hilus / lower blade", (p) => `${r0(g(p, "found|hilus"))}% / ${r0(g(p, "found|lower blade"))}%`),
  tRow("CA1, both blades and the hilus, all on one probe", fp("all_key_found")),
  secRow("Median distance of the region's middle from the expert's"),
  tRow("CA1 / upper blade", (p) => `${g(p, "centre_um|CA1").median} / ${g(p, "centre_um|upper blade").median} um`),
  tRow("Hilus / lower blade", (p) => `${g(p, "centre_um|hilus").median} / ${g(p, "centre_um|lower blade").median} um`),
  secRow("Whole probe: exact / within one contact"),
  tRow("4 areas: CA1, dentate gyrus, CA3/CA2, outside", (p) => `${r0(g(p, "b_exact"))}% / ${r0(g(p, "b_within1"))}%`),
  tRow("8 regions", (p) => `${r0(g(p, "r_exact"))}% / ${r0(g(p, "r_within1"))}%`),
  tRow("16 layers", (p) => `${r0(LAY(p, "exact"))}% / ${r0(LAY(p, "within1"))}%`),
  secRow("Probes cut to our probes' length (64 contacts, 1,260 um), within one contact"),
  tRow("8 regions / 16 layers", (p) => `${r0(SPAN[`pspl|640|true|${SPP[p]}`].regions)}% / ${r0(SPAN[`pspl|640|true|${SPP[p]}`].layers)}%`),
  tRow("Both blades called when the span crosses both", fs640("both")),
];
s.addTable(DT, { x: 0.5, y: 1.0, w: 8.9, colW: [5.0, 1.3, 1.3, 1.3], fontSize: 10.5, color: HEX.dk1, border: { type: "solid", pt: 0.75, color: "D5DBE1" }, rowH: 0.27, valign: "middle", fill: { color: HEX.lt1 }, margin: 0.04, objectName: "Coarse detail table" });
s.addText([
  { text: "Reading the table", options: { bold: true, color: C.text2, breakLine: true } },
  { text: `Known lab: ${PSPL.protocols.known_lab.report.all.probes} probes of held-out mice from labs v5 trained on. IBL (${PSPL.protocols.new_lab_ibl.report.all.probes}) and Allen (${PSPL.protocols.new_lab_allen.report.all.probes}): labs v5 never saw.`, options: { bullet: true, breakLine: true } },
  { text: "\"Called right\": of the contacts the expert put in the region, the share v5 puts there too, allowing one contact of slack at the edges.", options: { bullet: true, breakLine: true } },
  { text: "The hilus is thin, and some probes cross only its edge, so v5 often reads it as granule layer; the blades and CA1 are the solid part.", options: { bullet: true, breakLine: true } },
  { text: "Our probes are shorter than the public ones; the bottom rows test that case: the span's features computed on the span alone, its top 640 um above the upper blade.", options: { bullet: true } },
], { x: 9.65, y: 1.05, w: 3.4, h: 5.9, fontSize: 11.5, color: C.text1, paraSpaceAfter: 6, valign: "top", isTextBox: true, objectName: "Detail notes" });

// ------------------------------------------------------------------ how to read
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: sec });
s.addText("How to read the two slides of each recording", { placeholder: "title", align: "left" });
const exItem = items.find((it) => it.together.call === "Hit, v5 agrees" && it.v3 && it.sextant && it.part === PARTS[0].key && mapOf(it)) || items.find((it) => mapOf(it)) || items[0];
const exA = fit(exItem.png, 4.4, 2.75);
s.addText("First slide: the DS profile and the layer calls", { x: 0.5, y: 1.0, w: 4.5, h: 0.3, fontSize: 12, bold: true, color: C.text2, margin: 0, isTextBox: true, objectName: "Example A label" });
s.addImage({ path: exItem.png, x: 0.5, y: 1.3, w: exA.w, h: exA.h, altText: "Example DS profile and layer calls: " + exItem.title, objectName: "Example picture" });
s.addText(XSEC ? "Second slide: where v5 thinks the probe sat, in cross-section" : "Second slide: where v5 thinks the probe sat", { x: 0.5, y: 4.15, w: 4.6, h: 0.3, fontSize: 12, bold: true, color: C.text2, margin: 0, isTextBox: true, objectName: "Example B label" });
if (XSEC && xsecOf(exItem)) {
  const xs = xsecOf(exItem);
  const exB = fit(xs.png, 4.4, 2.75);
  s.addImage({ path: xs.jpg, x: 0.5, y: 4.45, w: exB.w, h: exB.h, altText: "Example cross-section of where v5 thinks the probe sat: " + exItem.title, objectName: "Example cross-section" });
} else if (mapOf(exItem)) {
  const exB = fit(mapOf(exItem).png, 4.4, 2.75);
  s.addImage({ path: mapOf(exItem).png, x: 0.5, y: 4.45, w: exB.w, h: exB.h, altText: "Example v5 map: " + exItem.title, objectName: "Example map" });
}
s.addText([
  { text: `Example: ${exItem.title}.`, options: { bold: true, breakLine: true } },
  { text: WHICH === "PTEN" ? "The DS CSD (time across, contacts down; blue = sink), then the DS profile at the peak. ICA-menu mice: the step-3 DS2 mean and the DS1 and DS2 profiles of the ICA menus. The others: every clean DS of the Miss check DS reading." : "The DS CSD (time across, contacts down; blue = sink), then the DS profile at the peak: every clean DS of the Miss check DS reading (DS2 drawn too when the DSs split into types).", options: { bullet: true, breakLine: true } },
  { text: "Then three layer calls down the probe: Sexton v5 (final), Sexton v3 (the Localizer of the December 17 Miss check) and the lab's Sextant placement when it is of the same session (shown for comparison, never a label). Dashed lines carry the DS sinks (navy) and source (dark red) across; x = bad contact.", options: { bullet: true, breakLine: true } },
  { text: "In a hit the upper sink sits in the upper blade's molecular layer and the lower sink in the lower blade's. Sink sizes are given against the source (\"1.54 of the source\": 1.54 times as strong). The box at the top right says whether it is a hit; the chips give the sheet or grid, the DS check, v3 and v5.", options: { bullet: true, breakLine: true } },
  { text: XSEC
      ? "The map fits one straight probe through the atlas to v5's readings at all 64 contacts. The second slide draws it with Sexton v4's atlas projection: a front (coronal) and a side (sagittal) cut through the atlas that contain the probe, colored by layer (key below the cuts). The white line is the most likely probe, contact 1 at the top and 64 at the bottom; the glow is every other probe that fits, brighter where likelier. On the line: triangles = the DS sinks (upper, lower), circle = the DS source, star (just beside the line) = where cells fire most, all from the recording itself."
      : "The map fits one straight probe through the atlas to v5's readings at all 64 contacts: the dark line is the most likely path, the blue haze every other path that fits (50% and 90% outlines). On the line: triangles = the DS sinks, circle = the DS source, star = where cells fire most, all from the recording itself.", options: { bullet: true, breakLine: true } },
  { text: "The map's chip gives the chance the probe crosses both blades (at least 2 contacts in each); the DS chip beside it is the lab's test. The call reads each contact; the map can only draw paths the anatomy allows, so the two can differ.", options: { bullet: true } },
], { x: 5.2, y: 1.0, w: 7.8, h: 6.0, fontSize: 12.5, color: C.text1, paraSpaceAfter: 7, valign: "top", isTextBox: true, objectName: "How-to bullets" });

// ------------------------------------------------------------------ per-part sections
function cellP(it, k) {
  const p = placementOf(it, k);
  if (!it[k]) return { text: k === "sextant" ? "none" : "not read", options: { color: GRAY, italic: true, align: "center" } };
  return { text: SHORTP[p] || p, options: { color: TONE[pTone(p)], bold: p === "both blades", align: "center" } };
}
function cellMap(it) {
  const m = mapBoth(it);
  if (m == null) return { text: "no map", options: { color: GRAY, italic: true, align: "center" } };
  return { text: `${Math.round(100 * m)}%`, options: { color: TONE[mapTone(m)], bold: m >= 0.5, align: "center" } };
}
function tableSlide(part, list, title) {
  const sl = pres.addSlide({ masterName: "CONTENT", sectionTitle: sec });
  sl.addText(title, { placeholder: "title", align: "left" });
  let cols, colW;
  if (WHICH === "PTEN" && part.key === "ica") {
    cols = ["Mouse", "Group", "DS check", "v5 call", "v5 map", "v3", "Sextant", "v3 = v5", "Is it a hit?"];
    colW = [1.15, 1.0, 1.1, 1.4, 0.95, 1.4, 1.4, 0.95, 2.95];
  } else if (WHICH === "PTEN") {
    cols = ["Mouse", "Group", "Lab sheet", "DS check", "v5 call", "v5 map", "v3", "Sextant", "v3 = v5", "Is it a hit?"];
    colW = [1.1, 0.95, 1.0, 1.0, 1.3, 0.85, 1.3, 1.3, 0.85, 2.65];
  } else {
    cols = ["Recording", "Grid", "Age (wk)", "DS check", "v5 call", "v5 map", "v3", "Sextant", "v3 = v5", "Is it a hit?"];
    colW = [1.5, 1.55, 0.7, 0.9, 1.2, 0.8, 1.2, 1.2, 0.8, 2.45];
  }
  const hdr = cols.map((t) => ({ text: t, options: { bold: true, color: C.background1, fill: { color: HEX.dk2 }, align: "center" } }));
  const rows = [hdr];
  for (const it of list) {
    const r = [{ text: shortName(it), options: { bold: true } }];
    if (WHICH === "PTEN") {
      r.push({ text: groupText(it), options: { align: "center" } });
      if (part.key !== "ica") r.push({ text: it.sheet || "none", options: { align: "center", color: TONE[dsTone(it.sheet)] } });
    } else {
      const gs = it.grid_status || "Not on sheet";
      r.push({ text: gs, options: { align: "center", color: DARK_TEXT.has(GRID[gs] || "FFFFFF") ? HEX.dk1 : C.background1, fill: { color: GRID[gs] || "FFFFFF" } } });
      r.push({ text: it.age_wk == null ? "" : String(Math.round(it.age_wk)), options: { align: "center" } });
    }
    const v = it.ds && it.ds.verdict;
    r.push({ text: v || "none", options: { align: "center", bold: true, color: TONE[dsTone(v)] } });
    r.push(cellP(it, "v5"), cellMap(it), cellP(it, "v3"), cellP(it, "sextant"));
    r.push({ text: it.v3_vs_v5 ? `${Math.round(it.v3_vs_v5.region * 100)}%` : "n/a", options: { align: "center", color: it.v3_vs_v5 ? HEX.dk1 : GRAY } });
    r.push({ text: it.together.call, options: { bold: true, color: TONE[it.together.tone] || GRAY } });
    rows.push(r);
  }
  const rowH = Math.min(0.36, 5.75 / (list.length + 1));
  sl.addTable(rows, { x: 0.45, y: 1.0, w: colW.reduce((a, b) => a + b, 0), colW, fontSize: list.length > 15 ? 10 : 11, color: HEX.dk1, border: { type: "solid", pt: 0.5, color: "D5DBE1" }, rowH, valign: "middle", fill: { color: HEX.lt1 }, margin: 0.03, objectName: "Summary table" });
  sl.addText("v5 map: the chance v5's map puts the probe through both blades (at least 2 contacts in each). Sextant \"none\": no Sextant placement of this session. v3 = v5: the share of good contacts where v3 and v5 name the same region (CA1, upper blade, hilus, lower blade, CA3, white matter, cortex, other).",
    { x: 0.45, y: 6.82, w: 11.9, h: 0.45, fontSize: 10, italic: true, color: GRAY, margin: 0, valign: "top", isTextBox: true, objectName: "Table note" });
}

function titleA(it) {
  let ttl = it.title;
  if (WHICH === "PTEN" && it.part === "ica") ttl += `, ICA menus (${it.ica_group || it.group})`;
  if (WHICH === "PTEN" && it.part !== "ica") ttl += ", not yet processed";
  // the grid's own labels are capitalized; mid-title they read as words
  const gs = it.grid_status || "Not on sheet";
  const gw = gs === "Not on sheet" ? "not on the H3 grid" : gs === "Listed, not started" ? "on the grid, not started" : `grid: ${gs}`;
  if (WHICH === "KCNT1") ttl += `, ${Math.round(it.age_wk)} wk, ${gw}`;
  return ttl + `, recorded ${it.date}`;
}

function slideA(it) {
  const h = HIT[it.key] || {};
  const sl = pres.addSlide({ masterName: "RECORDING", sectionTitle: sec });
  sl.addText(titleA(it), { placeholder: "title", align: "left" });
  const d = fit(it.png, 8.1, 5.3);
  sl.addImage({ path: it.png, x: 0.35, y: 0.85, w: d.w, h: d.h, altText: `DS profile and layer calls, ${it.title}`, objectName: "Picture" });
  const X = 0.35 + d.w + 0.3, W = 12.95 - X;
  const t = it.together;
  const tc = TONE[t.tone] || GRAY;
  sl.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: X, y: 0.9, w: W, h: 0.75, rectRadius: 0.07, fill: { color: C.background1 }, line: { color: tc, width: 2.25 }, objectName: "Verdict box" });
  sl.addText([
    { text: "Is it a hit?  ", options: { fontSize: 11, color: GRAY } },
    { text: t.call, options: { fontSize: 18, bold: true, color: tc } },
  ], { x: X, y: 0.9, w: W, h: 0.75, margin: 0.06, align: "center", valign: "middle", isTextBox: true, objectName: "Verdict text" });
  const runs = [
    { text: h.why || t.why, options: { breakLine: true } },
    { text: "v3 against v5", options: { bold: true, color: C.text2, fontSize: 12, breakLine: true } },
    { text: h.v3v5 || "", options: { breakLine: !!(h.found && h.found.length) } },
  ];
  if (h.found && h.found.length) {
    runs.push({ text: "The DS reading", options: { bold: true, color: C.text2, fontSize: 12, breakLine: true } });
    runs.push({ text: h.found[0], options: {} });
  }
  const nch = runs.reduce((a, r) => a + r.text.length, 0);
  const fsz = nch < 520 ? 12 : nch < 680 ? 11 : nch < 840 ? 10.5 : 10;
  sl.addText(runs, { x: X, y: 1.8, w: W, h: 4.35, fontSize: fsz, color: C.text1, valign: "top", margin: 0, paraSpaceAfter: 5, isTextBox: true, objectName: "Verdict notes" });
  const y0 = 6.3, cw = 1.5, gap = 0.1;
  const gs = it.grid_status || "Not on sheet";
  const v = it.ds && it.ds.verdict;
  const first = WHICH === "PTEN" ? ["Lab DS sheet", it.sheet || "none", TONE[dsTone(it.sheet)]] : ["H3 grid", gs, GRID[gs] || "FFFFFF"];
  const chipsA = [
    first,
    ["DS check", v || "none", TONE[dsTone(v)]],
    [h.v3_model === "public" ? "v3 (public model)" : "v3 (Localizer)", pv(it, "v3"), TONE[pTone(placementOf(it, "v3"))]],
    ["v5 (final) call", pv(it, "v5"), TONE[pTone(placementOf(it, "v5"))]],
  ];
  chipsA.forEach(([lab, val, col], i) => chip(sl, 0.35 + i * (cw + gap), y0, cw, 0.68, lab, val, col, lab, String(val).length > 12 ? 11 : 13));
  const fx = 0.35 + 4 * (cw + gap) + 0.1;
  notesBox(sl, fx, y0 - 0.02, 12.95 - fx, 0.85);
}

function slideB(it) {
  const h = HIT[it.key] || {};
  const m = h.map;
  const sl = pres.addSlide({ masterName: "RECORDING", sectionTitle: sec });
  sl.addText(`${it.title}: where v5 thinks it sat, and what I found`, { placeholder: "title", align: "left" });
  let xR = 0.45;
  const xs = xsecOf(it);
  if (xs) {
    // the cross-section, then the map's numbers that its old figure printed, then where the picture comes from
    const d = fit(xs.png, 6.75, 4.6);
    sl.addImage({ path: xs.jpg, x: 0.3, y: 0.82, w: d.w, h: d.h, altText: "Where Sexton v5 thinks the probe sat, in a front and a side cut through the atlas, " + it.title, objectName: "Cross-section" });
    const b = xs.x.map, r = xs.x.range90;
    const rng = (a) => `${mm2(a[0])} to ${mm2(a[1])}`;
    const cap = [
      { text: `Most likely: contact 1 at AP ${mm2(b.ap_mm)}, ML ${mm2(b.ml_mm)} mm, ${mm2(b.top_depth_mm)} mm below bregma, ${lean(b.tilt_ap_deg, b.tilt_ml_deg)}. 90% range: contact 1 ${rng(r.top_depth_mm)} mm deep, AP ${rng(r.ap_mm)}, ML ${rng(r.ml_mm)} mm. Crosses the CA1 pyramidal layer ${Math.round(100 * m.ca1)}%, the granule layer ${Math.round(100 * m.gcl)}%.`, options: { color: C.text1, breakLine: true } },
      { text: "From v5's layer readings alone, not the DSs, so the two can be checked against each other. Depth comes from the signals; AP and ML lean on the craniotomy, so the glow is wide sideways. Its width was set for Sexton v2 and is not yet recalibrated for v5. Drawn with Sexton v4's atlas projection and its atlas (Jarvis Seahorse, 25 um), zoomed on the probe.", options: { color: GRAY, italic: true } },
    ];
    sl.addText(cap, { x: 0.3, y: 0.82 + d.h + 0.08, w: d.w, h: 7.05 - (0.82 + d.h + 0.08), fontSize: 10, margin: 0, valign: "top", paraSpaceAfter: 3, isTextBox: true, objectName: "Cross-section caption" });
    xR = 0.3 + d.w + 0.25;
  } else if (m) {
    const d = fit(m.png, 6.75, 6.25);
    sl.addImage({ path: m.png, x: 0.3, y: 0.82, w: d.w, h: d.h, altText: "Where Sexton v5 thinks the probe sat, " + it.title, objectName: "Map" });
    sl.addText("From v5's layer readings alone, not the DSs, so the two can be checked against each other. Depth comes from the signals; AP and ML lean on the craniotomy. The haze width was set for Sexton v2 and is not yet recalibrated for v5.",
      { x: 0.3, y: 0.82 + d.h + 0.05, w: d.w, h: 0.62, fontSize: 10, italic: true, color: GRAY, margin: 0, valign: "top", isTextBox: true, objectName: "Map caption" });
    xR = 0.3 + d.w + 0.25;
  }
  const wR = 12.95 - xR;
  let yT = 0.85;
  const cw = (wR - 0.15) / 2;
  const v = it.ds && it.ds.verdict;
  chip(sl, xR, yT, cw, 0.6, "Placement (Sexton v5 map)", m ? `both blades ${Math.round(100 * m.p_both)}%` : "no map", m ? HEX.dk2 : GRAY, "Placement", 13);
  chip(sl, xR + cw + 0.15, yT, cw, 0.6, "DS signal (the check)", v || "none", TONE[dsTone(v)], "DS signal", 13);
  yT += 0.7;
  // with the cross-section, the map's position sits in the caption under the picture, not twice
  const found = (h.found || []).slice(1).filter((t) => !(xs && t.startsWith("v5 map:")));
  const runs = [];
  const head = (t) => runs.push({ text: t, options: { bold: true, fontSize: 12, color: C.text2, breakLine: true } });
  const nch = (h.reconcile || "").length + (h.v3v5 || "").length + found.reduce((a, t) => a + t.length, 0) + (m ? 120 : 0);
  const fsz = nch < 900 ? 11 : nch < 1100 ? 10.5 : nch < 1300 ? 10 : nch < 1550 ? 9.5 : nch < 1800 ? 9 : 8.5;
  if (h.reconcile) runs.push({ text: h.reconcile, options: { fontSize: fsz, color: C.text2, bold: true, breakLine: true } });
  if (m) runs.push({ text: `The map: upper blade crossed ${Math.round(100 * m.p_upper)}%, lower blade ${Math.round(100 * m.p_lower)}%, hilus ${Math.round(100 * m.p_hilus)}%.`, options: { fontSize: fsz, color: C.text1, breakLine: true } });
  head("v3 against v5");
  runs.push({ text: h.v3v5 || "", options: { fontSize: fsz, color: C.text1, breakLine: true } });
  head("What I found");
  found.forEach((t, k) => runs.push({ text: t, options: { fontSize: fsz, color: C.text1, bullet: { indent: 13 }, breakLine: k < found.length - 1 } }));
  sl.addText(runs, { x: xR, y: yT, w: wR, h: 6.0 - yT, valign: "top", margin: 0, paraSpaceAfter: 3, isTextBox: true, objectName: "Discussion" });
  notesBox(sl, xR, 6.05, wR, 1.0);
}

for (const part of PARTS) {
  sec = part.short;
  pres.addSection({ title: sec });
  const sd = pres.addSlide({ masterName: "SECTION", sectionTitle: sec });
  sd.addText(part.title, { placeholder: "title", align: "left" });
  const c = part.c;
  let intro = `${c.n} recordings. The DS check says Hit for ${c.ds}. Both blades: v5's call ${c.v5}, v5's map ${c.map} (50% or more), v3 ${c.v3} of ${c.v3n}, Sextant ${c.sx} of ${c.sxn}. v3 and v5 give the same placement in ${c.same} of ${c.v3n}.`;
  if (WHICH === "PTEN" && part.key === "unprocessed") intro += ` The lab sheet says Hit for ${c.sheetHit}; the DS check agrees with the sheet on ${c.sheetAgree} of ${c.sheetN}.`;
  sd.addText(intro, { placeholder: "body" });
  [["Hit, v5 agrees", c.hitV5, HEX.accent3], ["Hit, v5 disagrees", c.hitV5No, HEX.accent4], ["Hit by the DS only", c.hitDS, HEX.accent4], ["Miss", c.miss, HEX.accent2], ["Unclear", c.unclear, HEX.accent4]]
    .forEach(([lab, n, col], i) => {
      const x = 0.6 + i * 2.45;
      sd.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 2.5, w: 2.25, h: 1.6, rectRadius: 0.1, fill: { color: C.background1 }, line: { color: col, width: 2 }, objectName: "Divider stat " + i });
      sd.addText(String(n), { x, y: 2.55, w: 2.25, h: 0.9, fontSize: 40, bold: true, color: col, align: "center", margin: 0, isTextBox: true, objectName: "Divider value " + i });
      sd.addText(lab, { x: x + 0.1, y: 3.45, w: 2.05, h: 0.55, fontSize: 13, color: C.text1, align: "center", margin: 0, isTextBox: true, objectName: "Divider label " + i });
    });
  sd.addText("\"Is it a hit?\" comes from the DS check (the lab's definition: a sink in each blade); the placements say whether the probe's path agrees. \"v5 disagrees\": v3 or Sextant places both blades but v5's call does not. \"Hit by the DS only\": no reader places both blades. \"Unclear\": the DS check says Miss but a reader places both blades.",
    { x: 0.6, y: 4.45, w: 12.1, h: 1.3, fontSize: 14, color: GRAY, margin: 0, valign: "top", isTextBox: true, objectName: "Divider note" });
  const per = 16;
  const pages = Math.ceil(part.items.length / per);
  for (let i = 0; i < part.items.length; i += per) {
    tableSlide(part, part.items.slice(i, i + per), `${part.short}: every recording at a glance${pages > 1 ? ` (${Math.floor(i / per) + 1} of ${pages})` : ""}`);
  }
  for (const it of part.items) { slideA(it); slideB(it); }
}

// ------------------------------------------------------------------ to look at
sec = "Next";
pres.addSection({ title: sec });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: sec });
s.addText("Recordings worth your eye", { placeholder: "title", align: "left" });
const GROUPS = [
  ["Hit, v5 disagrees", "The DS has both sinks; v3 or Sextant places both blades, v5's call does not.", HEX.accent4],
  ["Hit by the DS only", "The DS has both sinks; no reader places both blades.", HEX.accent4],
  ["Unclear", "The DS check says Miss, but a reader places both blades: the probe may cross the dentate even though its DSs fail the check.", HEX.accent4],
  ["Miss", "The DS check says Miss and no reader places both blades.", HEX.accent2],
].map(([call, what, col]) => ({ call, what, col, list: items.filter((it) => it.together.call === call) })).filter((x) => x.list.length);
let yy = 1.0;
const entry = (it) => `${shortName(it)} (DS ${it.ds && it.ds.verdict ? it.ds.verdict : "none"}; v5 ${pv(it, "v5")}; map ${mapBoth(it) == null ? "none" : Math.round(100 * mapBoth(it)) + "%"}; v3 ${pv(it, "v3")}${it.sextant ? "; Sextant " + pv(it, "sextant") : ""})`;
const boxH = (list) => 0.5 + 0.21 * Math.ceil(list.map(entry).join(";   ").length / 140) + 0.1;
for (const gr of GROUPS) {
  const hgt = boxH(gr.list);
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 0.5, y: yy, w: 12.3, h: hgt, rectRadius: 0.06, fill: { color: C.background2 }, line: { color: gr.col, width: 1.5 }, objectName: gr.call + " box" });
  s.addText([
    { text: `${gr.call} (${gr.list.length})  `, options: { bold: true, color: gr.col, fontSize: 14 } },
    { text: gr.what, options: { color: GRAY, fontSize: 11, breakLine: true } },
    { text: gr.list.map(entry).join(";   "), options: { fontSize: 11, color: C.text1 } },
  ], { x: 0.65, y: yy + 0.05, w: 12.0, h: hgt - 0.1, valign: "top", margin: 0, isTextBox: true, objectName: gr.call + " list" });
  yy += hgt + 0.15;
}
s.addText(`The other ${items.length - GROUPS.reduce((a, gr) => a + gr.list.length, 0)} are "Hit, v5 agrees": both DS sinks, and v5 places both blades.`, { x: 0.5, y: Math.min(yy, 6.6), w: 12.3, h: 0.4, fontSize: 13, color: HEX.accent3, bold: true, margin: 0, isTextBox: true, objectName: "Rest line" });

function xsecMethods() {
  // how faithfully the picture shows the map: the viewer's atlas against the map's own atlas along the best line
  const xs = items.map(xsecOf).filter(Boolean);
  const ag = xs.map((v) => v.x.check.agree).sort((a, b) => a - b);
  const med = ag.length % 2 ? ag[(ag.length - 1) / 2] : (ag[ag.length / 2 - 1] + ag[ag.length / 2]) / 2;
  const sameBoth = xs.filter((v) => v.x.check.both_blades_map_atlas === v.x.check.both_blades_v4_atlas).length;
  const kept = xs.map((v) => v.x.posterior_mass_kept).sort((a, b) => a - b);
  return `The cross-sections: Sexton v4's atlas projection, its code and its 25 um Jarvis Seahorse atlas used unchanged, zoomed on the probe. The line is the v5 map's most likely probe; the glow, drawn as the viewer draws its own, is every probe with at least 0.2% of the best one's weight (${Math.round(100 * kept[0])}% or more of the map's weight in every recording). Along the line, v4's atlas and the map's atlas name the same layer at ${Math.round(100 * med)}% of contacts (median; ${Math.round(100 * ag[0])}% to ${Math.round(100 * ag[ag.length - 1])}%), and agree on whether the line crosses both blades in ${sameBoth} of ${xs.length}.`;
}

s = pres.addSlide({ masterName: "CONTENT", sectionTitle: sec });
s.addText("How this was read", { placeholder: "title", align: "left" });
const PUB = items.filter((it) => (HIT[it.key] || {}).v3_model === "public");
const meth = [
  "Sexton v5, final: the 50 fold models of pspl (the reference recipe plus 8 random spans of 900 to 1,600 um per public probe, with features computed on the span alone, and copies with random gain and noise), probabilities averaged, then the v5 decoder, on 144 windows of 2 s spread over the recording. Chosen on public test probes only, by rules written down before these recordings were read; the lab readings did not feed back.",
  `The v5 map: about a million straight probes through the atlas around the best one, each scored against v5's layer probabilities at all 64 contacts, with the craniotomy (AP -2.2, ML 1.4 mm) as a loose prior. The haze width uses the temperature calibrated for Sexton v2's readings on 195 public probes (the true probe fell inside the 90% outline in 87% of them); it is not yet recalibrated for v5.${WHICH === "KCNT1" ? " The prior is PTEN's craniotomy; KCNT1's may differ, so AP and ML are the least certain numbers on these maps." : ""}`,
  ...(XSEC ? [xsecMethods()] : []),
  `Sexton v3: the Sexton Localizer, bundle Lab-S-4fold, trained on the lab's 24 curated WT mice (PTEN and KCNT1, 4 leave-mice-out folds), as in the December 17 Miss check. A mouse among those 24 is read by the member that never saw it; any other mouse by every member. Recordings with no earlier v3 reading were read on December 24.${PUB.length ? ` ${["", "One recording", "Two recordings", "Three recordings", "Four recordings"][PUB.length] || PUB.length + " recordings"} (${PUB.map(shortName).join(", ")}) ${PUB.length === 1 ? "has" : "have"} only a reading by v3's public model (L-plain-5fold, December 15); ${PUB.length === 1 ? "its" : "their"} v3 chip says so.` : ""}`,
  WHICH === "KCNT1"
    ? "DS: the Miss check v2 DS reading (the December 18 DS review; for the 16 KCNT1 recordings the review did not include, the same steps on December 24). Sextant placements only when the session and date match; the lab's own estimate, not labels."
    : "DS: the Miss check v2 DS reading (the December 18 DS review). ICA-menu mice: the step-3 profiles (ICA plus Kilosort; DS1s set aside when there are 4 or fewer). Sextant placements only when the session and date match; the lab's own estimate, not labels.",
  "Your go-ahead of December 24 is recorded in every output. The desktop app refuses lab cohorts by design and was not changed: these readings come from a separate, read-only lab reader (lab5.py) on the Miss check extracts (1250 Hz, 60 Hz notched) and the Miss check bad contacts.",
];
s.addText(meth.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < meth.length - 1 } })),
  { x: 0.6, y: 1.05, w: 12.1, h: 5.9, fontSize: 13, color: C.text1, paraSpaceAfter: 8, valign: "top", isTextBox: true, objectName: "Method bullets" });

(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT, "slides:", pres.slides.length);
})();
