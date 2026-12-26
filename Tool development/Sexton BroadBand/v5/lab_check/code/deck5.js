// Lab check decks (2026-12-24): is each recording a hit? Sexton v5 placements beside the final DS profiles,
// compared with v3 and Sextant. One deck per project.
//   node deck5.js PTEN  <out.pptx> [tag]
//   node deck5.js KCNT1 <out.pptx> [tag]
// Reads E:/Sexton Data/v5/lab_check/summary<tag>.json (labfigs.py), ../data/coarse_table<tag>.json (coarse5.py) and
// ../data/fail_stats<tag>.json (fail_stats.py). Tag "_v2" (2026-12-24, /loop tick 7): the second reading, with the
// span-trained v5 (pspa) and the first reading (pns) beside it; also reads ../data/span_table_v2.json (h3true5.py).
// Tag "_v3" (2026-12-24, after /loop tick 8): the final v5 (pspl, spans of our probes' length) with the first
// reading beside it, as in "_v2"; also reads summary_v2.json to name the recordings whose verdict changed since
// version 2. Tables from tables_v3.py.
const path = require("path");
const fs = require("fs");
const DECK = "C:/Users/Z390/AppData/Local/Temp/claude/4f94f33fe0a28c30/e92ffdb5-8294-4905-9728-d8a3e516dca6/scratchpad/deck";
const pptxgen = require(path.join(DECK, "node_modules", "pptxgenjs"));
const { applyTheme } = require("C:/Users/Z390/.claude/skills/synced/93b06d91-c5ca-439e-9496-80fa889b9e17_5c8b4df7-9946-4e7a-acf3-a35edd975eb5/pptx/scripts/apply_theme.js");

const WHICH = process.argv[2];
const OUT = process.argv[3];
const TAG = process.argv[4] || "";
const V2 = TAG !== "";
const HERE = path.resolve(__dirname, "..");
const BASE = "E:/Sexton Data/v5/lab_check";
const SUMM = JSON.parse(fs.readFileSync(path.join(BASE, "summary" + TAG + ".json"), "utf8"));
const COARSE = JSON.parse(fs.readFileSync(path.join(HERE, "data", "coarse_table" + TAG + ".json"), "utf8"));
const FAIL = JSON.parse(fs.readFileSync(path.join(HERE, "data", "fail_stats" + TAG + ".json"), "utf8"));
const SPAN = V2 ? JSON.parse(fs.readFileSync(path.join(HERE, "data", "span_table" + TAG + ".json"), "utf8")) : null;
const V3 = TAG === "_v3";
const V5NAME = V3 ? "v5 (final)" : V2 ? "v5 (span-trained)" : "v5";
const SPANARM = V3 ? "pspl" : "pspa";
// Layer-level gain of the deck's v5 over version 1 on public probes cut to our length (640 um), lowest to highest.
function spanGain() {
  const d = ["known", "ibl", "allen"].map((p) => SPAN[`${SPANARM}|640|true|${p}`].layers - SPAN[`pns|640|true|${p}`].layers);
  return `${Math.round(Math.min(...d))} to ${Math.round(Math.max(...d))}`;
}
// Version 3: the recordings whose v5 verdict changed since version 2 (pspa), across both decks.
const PREV = V3 ? JSON.parse(fs.readFileSync(path.join(BASE, "summary_v2.json"), "utf8")) : null;
const CHANGED = V3 ? Object.keys(SUMM).filter((k) => PREV[k] && PREV[k].v5 && SUMM[k].v5 && PREV[k].v5.placement !== SUMM[k].v5.placement)
  .map((k) => ({ title: SUMM[k].title, deck: SUMM[k].deck, before: PREV[k].v5.placement, after: SUMM[k].v5.placement, hit: !!(SUMM[k].ds && SUMM[k].ds.verdict && SUMM[k].ds.verdict.startsWith("Hit")) })) : [];

const THEME = {
  name: "Lab check v5",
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
pres.title = WHICH + ": is each recording a hit? Sexton v5 lab check";
const C = pres.SchemeColor;

pres.defineSlideMaster({
  title: "TITLE",
  background: { color: C.background1 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 2.0, w: 11.7, h: 1.5, fontSize: 40, bold: true, color: C.text2, valign: "bottom" }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.8, y: 3.7, w: 11.7, h: 2.2, fontSize: 18, color: C.text1, valign: "top" }, text: "" } },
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
  "hilus, no blades": "hilus only", "CA1, no dentate": "CA1, no DG", "CA3, no dentate": "CA3, no DG", "no hippocampus": "no HPC",
};
function pTone(p) {
  if (!p) return "gray";
  if (p === "both blades") return "green";
  if (p === "upper blade only" || p === "lower blade only" || p === "hilus, no blades") return "amber";
  return "red";
}
function dsTone(v) {
  if (!v) return "gray";
  return v.startsWith("Hit") ? "green" : "red";
}
function chip(slide, x, y, w, h, label, value, fill, name) {
  const dark = DARK_TEXT.has(fill);
  const tc = dark ? HEX.dk1 : C.background1;
  slide.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.07, fill: { color: fill }, line: { color: fill === "FFFFFF" ? "9AA5B1" : fill, width: 1 }, objectName: name + " chip" });
  slide.addText([
    { text: label, options: { fontSize: 9, color: tc, breakLine: true } },
    { text: value, options: { fontSize: 13, bold: true, color: tc } },
  ], { x, y, w, h, margin: 0.04, align: "center", valign: "middle", isTextBox: true, objectName: name + " text" });
}
function notesBox(slide, x, y, w, h) {
  slide.addShape(pres.shapes.RECTANGLE, { x, y, w, h, fill: { color: C.background2 }, line: { color: "B8C2CC", width: 1, dashType: "dash" }, objectName: "Feedback box" });
  slide.addText("Your feedback (type here)", { x: x + 0.1, y: y + 0.04, w: w - 0.2, h: 0.3, fontSize: 10, italic: true, color: GRAY, margin: 0, isTextBox: true, objectName: "Feedback label" });
  slide.addText("", { x: x + 0.1, y: y + 0.36, w: w - 0.2, h: h - 0.44, fontSize: 12, color: C.text1, valign: "top", margin: 0.02, isTextBox: true, objectName: "Feedback text" });
}
function statCard(slide, x, y, w, h, big, label, col, name) {
  slide.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.1, fill: { color: C.background2 }, line: { color: col, width: 2 }, objectName: name + " card" });
  slide.addText(big, { x, y: y + 0.05, w, h: h * 0.55, fontSize: 38, bold: true, color: col, align: "center", valign: "middle", margin: 0, isTextBox: true, objectName: name + " value" });
  slide.addText(label, { x: x + 0.15, y: y + h * 0.58, w: w - 0.3, h: h * 0.38, fontSize: 13, color: C.text1, align: "center", valign: "top", margin: 0, isTextBox: true, objectName: name + " label" });
}
const fmtPct = (v) => (v == null ? "n/a" : (Math.round(v * 10) / 10).toFixed(1));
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
const agreeText = (it) => (it.v3_vs_v5 ? `${Math.round(it.v3_vs_v5.region * 100)}%` : "n/a");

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
    v5first: c((it) => placementOf(it, "v5first") === "both blades"),
    v3: c((it) => placementOf(it, "v3") === "both blades"),
    v3n: c((it) => it.v3),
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
const year = (it) => parseInt(it.date.slice(0, 4), 10);
const ERAS = [
  { name: "2026", label: "Recorded in 2026", f: (it) => year(it) >= 2026 },
  { name: "2023 to 2025", label: "Recorded 2023 to 2025", f: (it) => year(it) < 2026 },
].map((e) => ({ ...e, hits: counts(items.filter((it) => e.f(it) && isHit(it))) })).filter((e) => e.hits.n > 0);
const FE = FAIL.eras;
const old = FE["2023 to 2025"], new26 = FE["2026"];
const pct = (a, b) => (b ? Math.round((100 * a) / b) : 0);

// ------------------------------------------------------------------ title
let sec = "Summary";
pres.addSection({ title: sec });
let s = pres.addSlide({ masterName: "TITLE", sectionTitle: sec });
s.addText(`${WHICH}: is each recording a hit?`, { placeholder: "title", align: "left" });
const sub = WHICH === "PTEN"
  ? "Where Sexton v5 places the probe, beside the final DS profile, compared with v3 and the lab's Sextant. The 16 mice of the ICA menus first, then the 15 PTEN mice not yet processed."
  : "Where Sexton v5 places the probe, beside the DS profile, compared with v3 and the lab's Sextant. The 16 recordings that are green or yellow on the H3 grid first (Locked, Panning done, RY Review), then the other 30.";
s.addText([
  { text: sub, options: { breakLine: true } },
  { text: V3
    ? "Lab check, version 3, December 24, 2026: the final Sexton v5, trained on public probes cut to our probes' length as well as full windows. Version 1 of the same day used a v5 that had never seen short spans; version 2 used the first span-trained v5. Reading only: nothing trains on these recordings."
    : V2
    ? "Lab check, version 2, December 24, 2026: Sexton v5 retrained to read short spans like our 64-contact probes (version 1 of the same day used a v5 that had never seen them). Reading only: nothing trains on these recordings."
    : "Lab check, December 24, 2026. Reading only: nothing trains on these recordings.", options: { fontSize: 14, color: GRAY } },
], { placeholder: "body" });

// ------------------------------------------------------------------ answer up front
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: sec });
const p0 = PARTS[0], p1 = PARTS[1];
const headline = WHICH === "PTEN"
  ? `${p0.c.ds} of ${p0.c.n} ICA-menu mice are DS hits: v5 confirms ${p0.c.v5}, v3 confirms ${p0.c.v3}`
  : `${p0.c.ds} of ${p0.c.n} green and yellow recordings are DS hits: v5 confirms ${p0.c.v5}`;
s.addText(headline, { placeholder: "title", align: "left" });
[
  [`${p0.c.ds} / ${p0.c.n}`, `${p0.short}: the DS check says Hit`, HEX.accent3],
  [`${p0.c.v5} / ${p0.c.n}`, V2 ? `v5 places both blades (version 1: ${p0.c.v5first})` : `v5 places both blades`, HEX.accent1],
  [`${p0.c.v3} / ${p0.c.v3n}`, `v3 places both blades${p0.c.v3n < p0.c.n ? " (of those read)" : ""}`, HEX.accent6],
  [`${p0.c.sx} / ${p0.c.sxn}`, `Sextant places both blades (sessions it placed)`, "5F6B7A"],
].forEach(([big, lab, col], i) => statCard(s, 0.5 + i * 3.1, 1.12, 2.9, 1.75, big, lab, col, "Stat " + i));
const bl = [];
bl.push(`${p1.short} (${p1.c.n}): the DS check says Hit for ${p1.c.ds}; v5 places both blades in ${p1.c.v5}, v3 in ${p1.c.v3} of ${p1.c.v3n}, Sextant in ${p1.c.sx} of ${p1.c.sxn}.`);
if (V2) {
  const de = FAIL.by_deck_era || {};
  const kOld = de["KCNT1 2023 to 2025"], pOld = de["PTEN 2023 to 2025"];
  bl.push(V3
    ? `What changed since version 1: v5's first reading placed both blades in only ${old.v5first_both} of the ${old.n} DS hits recorded 2023 to 2025. The cause, found on public data, was that v5 had only seen windows reaching 500 um above and below the hippocampus, never a span as short as our probes'. The final v5, trained on spans of our probes' length too, places both blades in ${old.v5_both} of those ${old.n} (v3: ${old.v3_both} of ${old.v3_n}) and in ${new26.v5_both} of the ${new26.n} from 2026 (first reading ${new26.v5first_both}).`
    : `What changed since version 1: v5's first reading placed both blades in only ${old.v5first_both} of the ${old.n} DS hits recorded 2023 to 2025. The cause, found on public data, was that v5 had only seen windows reaching 500 um above and below the hippocampus, never a span as short as our probes'. Retrained on short spans too, it now places both blades in ${old.v5_both} of those ${old.n} (v3: ${old.v3_both} of ${old.v3_n}) and in ${new26.v5_both} of the ${new26.n} from 2026 (first reading ${new26.v5first_both}).`);
  if (V3) {
    const ch = CHANGED.filter((c) => c.deck === WHICH);
    const chOther = CHANGED.length - ch.length;
    bl.push(ch.length
      ? `Against version 2 (the first span-trained v5) only ${ch.length === 1 ? "one verdict" : ch.length + " verdicts"} changed in this deck: ${ch.map((c) => `${c.title} (${c.hit ? "a DS hit" : "a DS miss"}) went from "${c.before}" to "${c.after}"`).join("; ")}.${chOther ? ` ${chOther} more in the other deck.` : ""}`
      : `Against version 2 (the first span-trained v5) no verdict changed in this deck${CHANGED.length ? ` (${CHANGED.length === 1 ? "one" : CHANGED.length} in the other deck)` : ""}.`);
  }
  if (kOld && pOld) bl.push(`Still weak: KCNT1 recordings from 2023 to 2025 (both blades in ${kOld.v5_both} of ${kOld.n} DS hits, first reading ${kOld.v5first_both}); there v5 often calls CA1 down most of the probe. PTEN 2023 to 2025: ${pOld.v5_both} of ${pOld.n} (first reading ${pOld.v5first_both}).`);
  bl.push("So to judge a hit: the DS profile is the lab's test. v5 is now a useful second opinion on most recordings; where v5 and v3 disagree, trust the DS sinks.");
} else {
  bl.push(`v5 reads the 2026 recordings well: of all 61 DS hits in both decks, it places both blades in ${new26.v5_both} of the ${new26.n} recorded in 2026, but in only ${old.v5_both} of the ${old.n} recorded 2023 to 2025 (v3: ${old.v3_both} of ${old.v3_n}).`);
  bl.push(`On those older recordings v5 calls white matter or cortex where v3 sees CA1 (${Math.round(old.v3_to_v5.CA1.wm + old.v3_to_v5.CA1.cortex)}% of CA1 contacts), and CA3 or "other" where v3 sees the upper blade (${Math.round(old.v3_to_v5.upper.CA3 + old.v3_to_v5.upper.other)}%). It is not brain state, line noise, the recording settings or the probe's depth (see \"Where v5 fails\"). The cause is still open.`);
  bl.push("So to judge a hit: the DS profile is the lab's test. v5 is a good second opinion on 2026 recordings; on older ones use v3 and Sextant until the cause is found.");
}
s.addText(bl.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < bl.length - 1 } })),
  { x: 0.6, y: 3.1, w: 12.1, h: 3.85, fontSize: V3 ? 13 : V2 ? 14 : 15.5, color: C.text1, paraSpaceAfter: V3 ? 5 : V2 ? 6 : 8, valign: "top", isTextBox: true, objectName: "Summary bullets" });

// ------------------------------------------------------------------ chart: both blades by reader
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: sec });
s.addText("Who says the probe crosses both blades?", { placeholder: "title", align: "left" });
const cats = PARTS.map((p) => ({ label: `${p.short} (${p.c.n})`, c: p.c })).concat(ERAS.map((e) => ({ label: `DS hits, ${e.name} (${e.hits.n})`, c: e.hits })));
const labels = cats.map((x) => x.label);
const series = [
  { name: "DS check: Hit", values: cats.map((x) => x.c.ds) },
  { name: V5NAME, values: cats.map((x) => x.c.v5) },
].concat(V2 ? [{ name: "v5, version 1", values: cats.map((x) => x.c.v5first) }] : []).concat([
  { name: "v3", values: cats.map((x) => x.c.v3) },
  { name: "Sextant", values: cats.map((x) => x.c.sx) },
]).map((x) => ({ ...x, labels }));
s.addChart(pres.charts.BAR, series, {
  x: 0.5, y: 1.05, w: 8.5, h: 5.9, barDir: "col", barGrouping: "clustered", barGapWidthPct: 60,
  chartColors: V2 ? [HEX.accent3, HEX.accent1, "B7CCE2", HEX.accent6, "9AA5B1"] : [HEX.accent3, HEX.accent1, HEX.accent6, "9AA5B1"],
  showLegend: true, legendPos: "b", legendFontSize: 11, legendFontFace: "+mn-lt",
  showValue: true, dataLabelPosition: "outEnd", dataLabelFontSize: 10, dataLabelFontFace: "+mn-lt", dataLabelColor: "1F2933",
  catAxisLabelFontSize: 10, catAxisLabelFontFace: "+mn-lt", catAxisLabelColor: "1F2933",
  valAxisLabelFontSize: 10, valAxisLabelFontFace: "+mn-lt", valAxisLabelColor: "7B8794",
  valGridLine: { color: "E4E7EB", size: 0.5 }, catGridLine: { style: "none" },
  showTitle: true, title: "Recordings where each reader places both blades (count)", titleFontSize: 13, titleFontFace: "+mn-lt", titleColor: "1F2933",
  valAxisMinVal: 0, objectName: "Both blades chart",
});
s.addText([
  { text: "How to read it", options: { bold: true, color: C.text2, breakLine: true } },
  { text: "DS check: the Miss check rule (30 clean DSs, both sinks at least a quarter of the source).", options: { bullet: true, breakLine: true } },
  { text: "A reader \"places both blades\" when its call has at least 2 contacts (40 um) of the upper blade and 2 of the lower blade.", options: { bullet: true, breakLine: true } },
  { text: "v3 counts only recordings with a v3 reading; Sextant only the sessions it placed.", options: { bullet: true, breakLine: true } },
  ...(V2 ? [{ text: "\"v5, version 1\" is the first reading of the same day, before span training.", options: { bullet: true, breakLine: true } }] : []),
  { text: ERAS.length > 1 ? "The two groups on the right split this deck's DS hits by the year they were recorded." : `The group on the right holds this deck's DS hits; all were recorded ${ERAS[0].name}.`, options: { bullet: true } },
], { x: 9.25, y: 1.2, w: 3.7, h: 5.6, fontSize: 13, color: C.text1, paraSpaceAfter: 6, valign: "top", isTextBox: true, objectName: "Chart notes" });

// ------------------------------------------------------------------ coarse accuracy
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: sec });
const P = ["known_lab", "new_lab_ibl", "new_lab_allen"];
const g = (p, k) => { const v = COARSE[p][k]; return v && typeof v === "object" && "mean" in v ? v.mean : v; };
const rng = (k) => { const v = P.map((p) => g(p, k)); return [Math.round(Math.min(...v)), Math.round(Math.max(...v))]; };
const [rLo, rHi] = rng("r_within1");
s.addText(V2 ? `Coarser questions score higher: regions are right ${rLo}% to ${rHi}% of the time` : "Coarser questions score higher: regions are right 81% to 90% of the time", { placeholder: "title", align: "left" });
const head = ["", "Known lab (held-out mice)", "New lab: IBL", "New lab: Allen"].map((t) => ({ text: t, options: { bold: true, color: C.background1, fill: { color: HEX.dk2 }, align: t ? "center" : "left" } }));
const row = (label, k, opts = {}) => [{ text: label, options: { bold: !!opts.bold } }].concat(P.map((p) => ({ text: fmtPct(g(p, k)) + "%", options: { align: "center", bold: !!opts.bold, color: HEX.dk1 } })));
const sectionRow = (label) => [{ text: label, options: { bold: true, color: HEX.dk2, fill: { color: "E9EEF4" }, colspan: 4 } }];
const T = [head,
  sectionRow("Contacts called right, within one contact (20 um)"),
  row("16 layers (the usual score)", "l_within1"),
  row("8 regions", "r_within1", { bold: true }),
  row("4 areas: CA1, dentate gyrus, CA3/CA2, outside", "b_within1"),
  sectionRow("By region: contacts of that region called right, within one contact"),
  row("CA1 (oriens to lacunosum)", "recall|CA1"),
  row("Upper (suprapyramidal) blade: molecular layer and granule cells", "recall|upper blade"),
  row("Hilus", "recall|hilus"),
  row("Lower (infrapyramidal) blade: granule cells and molecular layer", "recall|lower blade"),
  sectionRow("By probe"),
  row("All four found (CA1, both blades, hilus)", "all_key_found"),
];
s.addTable(T, { x: 0.5, y: 1.05, w: 8.6, colW: [4.4, 1.6, 1.3, 1.3], fontSize: V2 ? 11 : 12, color: HEX.dk1, border: { type: "solid", pt: 0.75, color: "D5DBE1" }, rowH: V2 ? 0.32 : 0.36, valign: "middle", fill: { color: HEX.lt1 }, objectName: "Coarse table" });
const fh = (p) => Math.round(g(p, "found|hilus"));
if (V2) {
  const sp = (arm, pr, k) => SPAN[`${arm}|640|true|${pr}`][k];
  const SP = ["known", "ibl", "allen"];
  const shead = ["Probes cut to our probes' length (64 contacts, 1,260 um)", "Known lab", "IBL", "Allen"].map((t, i) => ({ text: t, options: { bold: true, color: C.background1, fill: { color: HEX.dk2 }, align: i ? "center" : "left" } }));
  const srow = (label, arm, k, bold) => [{ text: label, options: { bold: !!bold } }].concat(SP.map((pr) => ({ text: fmtPct(sp(arm, pr, k)) + "%", options: { align: "center", bold: !!bold } })));
  s.addTable([shead,
    srow("8 regions, v5 version 1 (never saw short spans)", "pns", "regions"),
    srow(V3 ? "8 regions, final v5 (this deck)" : "8 regions, v5 span-trained (this deck)", SPANARM, "regions", true),
    srow(V3 ? "16 layers, final v5" : "16 layers, v5 span-trained", SPANARM, "layers"),
  ], { x: 0.5, y: 5.0, w: 8.6, colW: [4.4, 1.6, 1.3, 1.3], fontSize: 11, color: HEX.dk1, border: { type: "solid", pt: 0.75, color: "D5DBE1" }, rowH: 0.32, valign: "middle", fill: { color: HEX.lt1 }, objectName: "Span table" });
}
const [uLo, uHi] = [Math.min(...P.map((p) => g(p, "recall|upper blade")), ...P.map((p) => g(p, "recall|lower blade"))), Math.max(...P.map((p) => g(p, "recall|upper blade")), ...P.map((p) => g(p, "recall|lower blade")))].map(Math.round);
const above = P.filter((p) => g(p, "r_within1") >= 80);
const regionLine = above.length === P.length
  ? "At the region level all three tests are above 80% within one contact."
  : `At the region level ${above.map((p) => ({ known_lab: "known lab", new_lab_ibl: "IBL", new_lab_allen: "Allen" })[p]).join(" and ")} ${above.length === 1 ? "is" : "are"} above 80% within one contact; ${P.filter((p) => !above.includes(p)).map((p) => ({ known_lab: "known lab", new_lab_ibl: "IBL", new_lab_allen: "Allen" })[p] + " " + Math.round(g(p, "r_within1")) + "%").join(", ")}.`;
s.addText([
  { text: "What this says", options: { bold: true, color: C.text2, breakLine: true } },
  { text: "Public test probes with expert labels (report half, 10 seeds). Our lab has no expert layer labels, so these numbers cannot be measured on our recordings.", options: { bullet: true, breakLine: true } },
  { text: regionLine, options: { bullet: true, breakLine: true } },
  { text: `CA1 is almost always right. The blades are right ${uLo}% to ${uHi}% of the time. The hilus is the weak spot: it is thin and often missed (found in ${fh("known_lab")}%, ${fh("new_lab_ibl")}% and ${fh("new_lab_allen")}% of the probes that have it).`, options: { bullet: true, breakLine: true } },
  ...(V2 ? [{ text: "Bottom table: the same public probes cut to a 64-contact span with the span's own features, as our probes record. This is the test version 1 failed.", options: { bullet: true, breakLine: true } }] : []),
  { text: "Histology itself is off by about 75 um, so no reader can be near 100% at the exact layer.", options: { bullet: true } },
], { x: 9.35, y: 1.1, w: 3.6, h: 5.8, fontSize: V2 ? 12 : 13, color: C.text1, paraSpaceAfter: 6, valign: "top", isTextBox: true, objectName: "Coarse notes" });

// ------------------------------------------------------------------ where v5 fails
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: sec });
const fhead = ["All 61 DS hits, both projects", "2026", "2023 to 2025"].map((t, i) => ({ text: t, options: { bold: true, color: C.background1, fill: { color: HEX.dk2 }, align: i ? "center" : "left" } }));
const frow = (label, a, b, bold) => [{ text: label, options: { bold: !!bold } }, { text: a, options: { align: "center", bold: !!bold } }, { text: b, options: { align: "center", bold: !!bold } }];
if (V2) {
  s.addText(V3 ? "What changed: version 1 against the final v5" : "What changed: version 1 against the span-trained v5", { placeholder: "title", align: "left" });
  const r = (e, k) => Math.round(e[k]);
  const FT2 = [fhead,
    frow("v5 version 1 places both blades", `${new26.v5first_both} of ${new26.n}`, `${old.v5first_both} of ${old.n}`),
    frow(V3 ? "Final v5 places both blades" : "v5 span-trained places both blades", `${new26.v5_both} of ${new26.n}`, `${old.v5_both} of ${old.n}`, true),
    frow("v3 places both blades", `${new26.v3_both} of ${new26.v3_n}`, `${old.v3_both} of ${old.v3_n}`),
    frow("Sextant places both blades", `${new26.sx_both} of ${new26.sx_n}`, `${old.sx_both} of ${old.sx_n}`),
    frow("Where v3 says CA1, v5 says white matter or cortex: version 1, now", `${r(new26.v3_to_v5first.CA1, "wm") + r(new26.v3_to_v5first.CA1, "cortex")}%, ${r(new26.v3_to_v5.CA1, "wm") + r(new26.v3_to_v5.CA1, "cortex")}%`, `${r(old.v3_to_v5first.CA1, "wm") + r(old.v3_to_v5first.CA1, "cortex")}%, ${r(old.v3_to_v5.CA1, "wm") + r(old.v3_to_v5.CA1, "cortex")}%`),
    frow("Where v3 says upper blade, v5 says upper blade: version 1, now", `${r(new26.v3_to_v5first.upper, "upper")}%, ${r(new26.v3_to_v5.upper, "upper")}%`, `${r(old.v3_to_v5first.upper, "upper")}%, ${r(old.v3_to_v5.upper, "upper")}%`),
    frow("Where v3 says lower blade, v5 says lower blade: version 1, now", `${r(new26.v3_to_v5first.lower, "lower")}%, ${r(new26.v3_to_v5.lower, "lower")}%`, `${r(old.v3_to_v5first.lower, "lower")}%, ${r(old.v3_to_v5.lower, "lower")}%`),
  ];
  s.addTable(FT2, { x: 0.5, y: 1.1, w: 6.9, colW: [4.3, 1.3, 1.3], fontSize: 12, color: HEX.dk1, border: { type: "solid", pt: 0.75, color: "D5DBE1" }, rowH: 0.5, valign: "middle", fill: { color: HEX.lt1 }, objectName: "Era table" });
  const de = FAIL.by_deck_era || {};
  const deTxt = ["KCNT1 2026", "KCNT1 2023 to 2025", "PTEN 2023 to 2025"].filter((k) => de[k]).map((k) => `${k}: ${de[k].v5_both} of ${de[k].n} (version 1: ${de[k].v5first_both}; v3 ${de[k].v3_both} of ${de[k].v3_n})`).join(". ");
  s.addText(`DS hits by project and year, ${V3 ? "the final v5" : "v5 span-trained"} places both blades: ${deTxt}. All 2026 recordings are KCNT1. v3 contact comparisons use the recordings v3 has read.`,
    { x: 0.5, y: 5.25, w: 6.9, h: 1.6, fontSize: 11, italic: true, color: GRAY, margin: 0, valign: "top", isTextBox: true, objectName: "Era note" });
  s.addText([
    { text: "Why version 1 failed, and the fix", options: { bold: true, color: C.text2, breakLine: true } },
    { text: "v5 describes each contact relative to the rest of the probe: its average signal, its median contact, its typical size. Every public training window reached 500 um above and below the hippocampus, so v5 had never seen these descriptions on a span as short as ours (64 contacts, 1,260 um), mostly inside the hippocampus.", options: { bullet: true, breakLine: true } },
    { text: "The failure was reproduced on public probes alone: cut to our length with the features recomputed, version 1 called CA1 white matter or cortex and the upper blade CA3, exactly as here.", options: { bullet: true, breakLine: true } },
    ...(V3 ? [
      { text: "The fix: train on short spans as well. The final v5 sees 8 random spans of 900 to 1,600 um per public probe (ours span 1,260 um), each with its own features, plus copies with random gain and noise. Each model was chosen on public data by a rule written down before these recordings were read again, and nothing trains on them.", options: { bullet: true, breakLine: true } },
      { text: `On public test probes: about 2 points lower at the layer level on full windows in known labs and IBL (Allen the same), ${spanGain()} points higher on spans as short as ours.`, options: { bullet: true, breakLine: true } },
    ] : [
      { text: "The fix: train on short spans as well (4 random spans of 700 to 2,200 um per public probe, with random gain and noise). The model was chosen on public data by a rule written down before these recordings were read again, and nothing trains on them.", options: { bullet: true, breakLine: true } },
      { text: "On public test probes: 0 to 2 points lost at the layer level on full windows, 10 to 25 points gained on spans as short as ours.", options: { bullet: true, breakLine: true } },
    ]),
    { text: "Still open: KCNT1 recordings from 2023 to 2025, where v5 often calls CA1 down most of the probe while the DS profile shows both sinks.", options: { bullet: true } },
  ], { x: 7.7, y: 1.1, w: 5.2, h: 5.9, fontSize: 12, color: C.text1, paraSpaceAfter: 6, valign: "top", isTextBox: true, objectName: "Fix bullets" });
} else {
s.addText("Where v5 fails: recordings from before 2026", { placeholder: "title", align: "left" });
const FT = [fhead,
  frow("v5 places both blades", `${new26.v5_both} of ${new26.n}`, `${old.v5_both} of ${old.n}`, true),
  frow("v3 places both blades", `${new26.v3_both} of ${new26.v3_n}`, `${old.v3_both} of ${old.v3_n}`),
  frow("Sextant places both blades", `${new26.sx_both} of ${new26.sx_n}`, `${old.sx_both} of ${old.sx_n}`),
  frow("Where v3 says CA1, v5 says CA1", `${Math.round(new26.v3_to_v5.CA1.CA1)}%`, `${Math.round(old.v3_to_v5.CA1.CA1)}%`),
  frow("Where v3 says CA1, v5 says white matter or cortex", `${Math.round(new26.v3_to_v5.CA1.wm + new26.v3_to_v5.CA1.cortex)}%`, `${Math.round(old.v3_to_v5.CA1.wm + old.v3_to_v5.CA1.cortex)}%`),
  frow("Where v3 says upper blade, v5 says upper blade", `${Math.round(new26.v3_to_v5.upper.upper)}%`, `${Math.round(old.v3_to_v5.upper.upper)}%`),
  frow("Where v3 says upper blade, v5 says CA3 or other", `${Math.round(new26.v3_to_v5.upper.CA3 + new26.v3_to_v5.upper.other)}%`, `${Math.round(old.v3_to_v5.upper.CA3 + old.v3_to_v5.upper.other)}%`),
];
s.addTable(FT, { x: 0.5, y: 1.1, w: 6.9, colW: [4.3, 1.3, 1.3], fontSize: 13, color: HEX.dk1, border: { type: "solid", pt: 0.75, color: "D5DBE1" }, rowH: 0.5, valign: "middle", fill: { color: HEX.lt1 }, objectName: "Era table" });
s.addText("All 2026 recordings are KCNT1; the PTEN recordings are all 2023 to 2025. v3 contact comparisons use the recordings v3 has read.",
  { x: 0.5, y: 5.2, w: 6.9, h: 0.7, fontSize: 11, italic: true, color: GRAY, margin: 0, valign: "top", isTextBox: true, objectName: "Era note" });
s.addText([
  { text: "What it is not", options: { bold: true, color: C.text2, breakLine: true } },
  { text: `Brain state: the theta ratio (6-10 Hz over 1-4 Hz) is ${FAIL.theta_ok.toFixed(2)} where v5 succeeds and ${FAIL.theta_fail.toFixed(2)} where it fails. Reading only the 98 s of strongest theta fixes ${FAIL.rescued.length} (${FAIL.rescued.join(", ")}) and breaks ${FAIL.lost.length}.`, options: { bullet: true, breakLine: true } },
  { text: "Line noise: in six recordings checked, the mains harmonics were no stronger in the failures.", options: { bullet: true, breakLine: true } },
  { text: "Recording settings: the same Cheetah version, 30 kHz, 0.1 to 7500 Hz filters, 3000 uV input range and channel map in a 2024 and a 2026 recording.", options: { bullet: true, breakLine: true } },
  { text: `The probe's depth: the upper DS sink sits at contact ${Math.round(FAIL.sink_up_ok)} (median) where v5 succeeds and ${Math.round(FAIL.sink_up_fail)} where it fails.`, options: { bullet: true, breakLine: true } },
  { text: "Still open. v3 was trained on the lab's own curated WT recordings, so it has seen recordings like these; v5 has seen only public data.", options: { bullet: true } },
], { x: 7.7, y: 1.1, w: 5.2, h: 5.9, fontSize: 13, color: C.text1, paraSpaceAfter: 7, valign: "top", isTextBox: true, objectName: "Not-it bullets" });
}

// ------------------------------------------------------------------ how to read
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: sec });
s.addText("How to read a recording slide", { placeholder: "title", align: "left" });
const exItem = items.find((it) => it.together.call === "Hit, v5 agrees" && it.v3 && it.sextant && it.part === PARTS[0].key) || items[0];
const exs = fit(exItem.png, 7.6, 5.95);
s.addImage({ path: exItem.png, x: 0.45, y: 1.0, w: exs.w, h: exs.h, altText: "Example recording picture: " + exItem.title, objectName: "Example picture" });
s.addText([
  { text: `Example: ${exItem.title}.`, options: { bold: true, breakLine: true } },
  { text: "Left: the DS CSD (time across, contacts down; blue = sink, red = source), then the DS profile at the peak.", options: { bullet: true, breakLine: true } },
  { text: WHICH === "PTEN" ? "ICA-menu mice: the step-3 DS2 mean and the DS1 and DS2 profiles of the ICA menus (uA/mm2). Others: every clean DS of the Miss check DS reading, scaled so the source is 1." : "Every clean DS of the Miss check DS reading, scaled so the source is 1; DS2 drawn too when the DSs split into types.", options: { bullet: true, breakLine: true } },
  { text: V2 ? `Right: three layer calls down the probe: ${V5NAME}, v3 (the Localizer) and the lab's Sextant placement (only when it is of the same session). Version 1's v5 verdict is in the chips.` : "Right: three layer calls down the probe: v5, v3 (the Localizer) and the lab's Sextant placement (only when it is of the same session).", options: { bullet: true, breakLine: true } },
  { text: "Dashed lines carry the DS sinks (navy) and source (dark red) across. In a hit, the upper sink sits in the upper blade's molecular layer and the lower sink in the lower blade's.", options: { bullet: true, breakLine: true } },
  { text: "x = bad contact. The chips give each reader's verdict and how much v3 and v5 agree; the box under them says whether it is a hit.", options: { bullet: true } },
], { x: 8.3, y: 1.1, w: 4.6, h: 5.8, fontSize: 14, color: C.text1, paraSpaceAfter: 8, valign: "top", isTextBox: true, objectName: "How-to bullets" });

// ------------------------------------------------------------------ sections
function cellP(it, k) {
  const p = placementOf(it, k);
  if (!it[k]) {
    const miss = k === "v3" ? "pending" : k === "sextant" ? "none" : "not read";
    return { text: miss, options: { color: GRAY, italic: true, align: "center" } };
  }
  return { text: SHORTP[p] || p, options: { color: TONE[pTone(p)], bold: p === "both blades", align: "center" } };
}
function tableSlide(part, list, title) {
  const sl = pres.addSlide({ masterName: "CONTENT", sectionTitle: sec });
  sl.addText(title, { placeholder: "title", align: "left" });
  let cols, colW;
  if (V2 && WHICH === "PTEN" && part.key === "ica") {
    cols = ["Mouse", "Group", "DS check", "v5", "v5, version 1", "v3", "Sextant", "v3 = v5", "Is it a hit?"];
    colW = [1.2, 1.0, 1.1, 1.35, 1.35, 1.35, 1.35, 0.95, 2.75];
  } else if (V2 && WHICH === "PTEN") {
    cols = ["Mouse", "Group", "Lab sheet", "DS check", "v5", "v5, version 1", "v3", "Sextant", "v3 = v5", "Is it a hit?"];
    colW = [1.15, 0.95, 1.0, 1.0, 1.25, 1.25, 1.25, 1.25, 0.85, 2.45];
  } else if (V2) {
    cols = ["Recording", "Grid", "Age (wk)", "DS check", "v5", "v5, version 1", "v3", "Sextant", "v3 = v5", "Is it a hit?"];
    colW = [1.5, 1.55, 0.7, 0.9, 1.15, 1.15, 1.15, 1.15, 0.75, 2.4];
  } else if (WHICH === "PTEN" && part.key === "ica") {
    cols = ["Mouse", "Group", "DS check", "v5", "v3", "Sextant", "v3 = v5", "Is it a hit?"];
    colW = [1.3, 1.05, 1.2, 1.45, 1.45, 1.45, 1.05, 3.45];
  } else if (WHICH === "PTEN") {
    cols = ["Mouse", "Group", "Lab sheet", "DS check", "v5", "v3", "Sextant", "v3 = v5", "Is it a hit?"];
    colW = [1.25, 1.0, 1.1, 1.1, 1.35, 1.35, 1.35, 0.95, 2.95];
  } else {
    cols = ["Recording", "Grid", "Age (wk)", "DS check", "v5", "v3", "Sextant", "v3 = v5", "Is it a hit?"];
    colW = [1.6, 1.75, 0.85, 1.0, 1.25, 1.25, 1.25, 0.85, 2.6];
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
    if (V2) r.push(cellP(it, "v5"), cellP(it, "v5first"), cellP(it, "v3"), cellP(it, "sextant"));
    else r.push(cellP(it, "v5"), cellP(it, "v3"), cellP(it, "sextant"));
    r.push({ text: agreeText(it), options: { align: "center", color: it.v3_vs_v5 ? HEX.dk1 : GRAY } });
    r.push({ text: it.together.call, options: { bold: true, color: TONE[it.together.tone] || GRAY } });
    rows.push(r);
  }
  const rowH = Math.min(0.36, 5.9 / (list.length + 1));
  sl.addTable(rows, { x: 0.45, y: 1.0, w: colW.reduce((a, b) => a + b, 0), colW, fontSize: list.length > 16 ? 10 : 11, color: HEX.dk1, border: { type: "solid", pt: 0.5, color: "D5DBE1" }, rowH, valign: "middle", fill: { color: HEX.lt1 }, margin: 0.03, objectName: "Summary table" });
  sl.addText("v3 = v5: the share of good contacts where v3 and v5 name the same region (CA1, upper blade, hilus, lower blade, CA3, white matter, cortex, other).",
    { x: 0.45, y: 7.0, w: 11.8, h: 0.3, fontSize: 10, italic: true, color: GRAY, margin: 0, isTextBox: true, objectName: "Table note" });
}

function recordingSlide(it) {
  const sl = pres.addSlide({ masterName: "RECORDING", sectionTitle: sec });
  let ttl = it.title;
  if (WHICH === "PTEN" && it.part === "ica") ttl += `, ICA menus (${it.ica_group || it.group})`;
  if (WHICH === "PTEN" && it.part !== "ica") ttl += ", not yet processed";
  if (WHICH === "KCNT1") ttl += `, ${Math.round(it.age_wk)} wk, ${it.grid_status || "not on the sheet"}`;
  ttl += `, recorded ${it.date}`;
  sl.addText(ttl, { placeholder: "title", align: "left" });
  const d = fit(it.png, 9.05, 6.55);
  sl.addImage({ path: it.png, x: 0.25, y: 0.8, w: d.w, h: d.h, altText: `DS profile and layer calls, ${it.title}`, objectName: "Picture" });
  const X = 9.5, W = 3.55, cw = (W - 0.1) / 2, ch = V2 ? 0.5 : 0.56;
  const gs = it.grid_status || "Not on sheet";
  const first = WHICH === "PTEN" ? ["Lab DS sheet", it.sheet || "none", TONE[dsTone(it.sheet)]] : ["H3 grid", gs, GRID[gs] || "FFFFFF"];
  const v = it.ds && it.ds.verdict;
  const pv = (k) => { const p = placementOf(it, k); return p ? (SHORTP[p] || p) : (k === "v3" ? "pending" : k === "sextant" ? "none" : "not read"); };
  const cells = V2 ? [
    first,
    ["DS check", v || "none", TONE[dsTone(v)]],
    [V5NAME, pv("v5"), TONE[pTone(placementOf(it, "v5"))]],
    ["v5, version 1", pv("v5first"), TONE[pTone(placementOf(it, "v5first"))]],
    ["v3 (Localizer)", pv("v3"), TONE[pTone(placementOf(it, "v3"))]],
    ["Sextant (lab)", pv("sextant"), TONE[pTone(placementOf(it, "sextant"))]],
    ["v3 = v5 (regions)", agreeText(it), it.v3_vs_v5 ? HEX.dk2 : GRAY],
    ["v5 = version 1 (regions)", it.v5_vs_v5first ? `${Math.round(it.v5_vs_v5first.region * 100)}%` : "n/a", it.v5_vs_v5first ? HEX.dk2 : GRAY],
  ] : [
    first,
    ["DS check", v || "none", TONE[dsTone(v)]],
    ["v5", pv("v5"), TONE[pTone(placementOf(it, "v5"))]],
    ["v3 (Localizer)", pv("v3"), TONE[pTone(placementOf(it, "v3"))]],
    ["Sextant (lab)", pv("sextant"), TONE[pTone(placementOf(it, "sextant"))]],
    ["v3 = v5 (regions)", agreeText(it), it.v3_vs_v5 ? HEX.dk2 : GRAY],
  ];
  cells.forEach(([lab, val, col], i) => chip(sl, X + (i % 2) * (cw + 0.1), 0.85 + Math.floor(i / 2) * (ch + 0.08), cw, ch, lab, val, col, lab));
  const t = it.together;
  const tc = TONE[t.tone] || GRAY;
  const ty = 0.85 + (cells.length / 2) * (ch + 0.08) + 0.05;
  sl.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: X, y: ty, w: W, h: 0.62, rectRadius: 0.07, fill: { color: C.background1 }, line: { color: tc, width: 2.25 }, objectName: "Verdict box" });
  sl.addText([
    { text: "Is it a hit?  ", options: { fontSize: 11, color: GRAY } },
    { text: t.call, options: { fontSize: 16, bold: true, color: tc } },
  ], { x: X, y: ty, w: W, h: 0.62, margin: 0.06, align: "center", valign: "middle", isTextBox: true, objectName: "Verdict text" });
  const lines = [{ text: t.why, options: { breakLine: true } }];
  const ds = it.ds || {};
  if (ds.kind === "ica" && ds.ica) {
    const ic = ds.ica;
    lines.push({ text: `ICA step 3: ${ic.n_ds2} DS2s, ${ic.ds1_rule ? "DS1s set aside (4 or fewer)" : ic.n_ds1 + " DS1s"}${ic.n_ds3 ? ", " + ic.n_ds3 + " DS3s apart" : ""}. DS check: ${ds.why || ds.verdict || "none"}.`, options: { breakLine: true } });
  } else if (ds.verdict) {
    lines.push({ text: `DS check: ${ds.why || ds.verdict}${ds.n_clean != null ? ", " + ds.n_clean + " clean DSs" : ""}.`, options: { breakLine: true } });
  }
  if (it.v3_vs_v5) lines.push({ text: `v3 and v5 name the same layer on ${Math.round(it.v3_vs_v5.layer * 100)}% of good contacts.`, options: { breakLine: true } });
  if (!it.v3) lines.push({ text: "v3 reading still running for this recording.", options: { breakLine: true } });
  if (!it.sextant) lines.push({ text: "No Sextant placement of this session.", options: { breakLine: true } });
  lines[lines.length - 1].options.breakLine = false;
  const nh = V2 ? 1.9 : 2.05;
  sl.addText(lines, { x: X, y: ty + 0.72, w: W, h: nh, fontSize: V2 ? 10 : 10.5, color: C.text1, valign: "top", margin: 0, paraSpaceAfter: 3, isTextBox: true, objectName: "Notes" });
  notesBox(sl, X, ty + 0.8 + nh, W, 6.98 - (ty + 0.8 + nh));
}

for (const part of PARTS) {
  sec = part.short;
  pres.addSection({ title: sec });
  const sd = pres.addSlide({ masterName: "SECTION", sectionTitle: sec });
  sd.addText(part.title, { placeholder: "title", align: "left" });
  const c = part.c;
  let intro = V2
    ? `${c.n} recordings. The DS check says Hit for ${c.ds}. Both blades: v5 ${c.v5} (version 1: ${c.v5first}), v3 ${c.v3} of ${c.v3n}, Sextant ${c.sx} of ${c.sxn}.`
    : `${c.n} recordings. The DS check says Hit for ${c.ds}. Both blades: v5 ${c.v5}, v3 ${c.v3} of ${c.v3n}, Sextant ${c.sx} of ${c.sxn}.`;
  if (WHICH === "PTEN" && part.key === "unprocessed") intro += ` The lab sheet says Hit for ${c.sheetHit}; the DS check agrees with the sheet on ${c.sheetAgree} of ${c.sheetN}.`;
  sd.addText(intro, { placeholder: "body" });
  [["Hit, v5 agrees", c.hitV5, HEX.accent3], ["Hit, v5 disagrees", c.hitV5No, HEX.accent4], ["Hit by the DS only", c.hitDS, HEX.accent4], ["Miss", c.miss, HEX.accent2], ["Unclear", c.unclear, HEX.accent4]]
    .forEach(([lab, n, col], i) => {
      const x = 0.6 + i * 2.45;
      sd.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 2.5, w: 2.25, h: 1.6, rectRadius: 0.1, fill: { color: C.background1 }, line: { color: col, width: 2 }, objectName: "Divider stat " + i });
      sd.addText(String(n), { x, y: 2.55, w: 2.25, h: 0.9, fontSize: 40, bold: true, color: col, align: "center", margin: 0, isTextBox: true, objectName: "Divider value " + i });
      sd.addText(lab, { x: x + 0.1, y: 3.45, w: 2.05, h: 0.55, fontSize: 13, color: C.text1, align: "center", margin: 0, isTextBox: true, objectName: "Divider label " + i });
    });
  sd.addText("\"Is it a hit?\" comes from the DS check (the lab's definition: both blades' sinks); the placements say whether the probe's path agrees. \"v5 disagrees\": v3 or Sextant places both blades but v5 does not. \"Hit by the DS only\": no reader places both blades. \"Unclear\": the DS check says Miss but a reader places both blades.",
    { x: 0.6, y: 4.45, w: 12.1, h: 1.3, fontSize: 14, color: GRAY, margin: 0, valign: "top", isTextBox: true, objectName: "Divider note" });
  const per = 16;
  const pages = Math.ceil(part.items.length / per);
  for (let i = 0; i < part.items.length; i += per) {
    tableSlide(part, part.items.slice(i, i + per), `${part.short}: every recording at a glance${pages > 1 ? ` (${Math.floor(i / per) + 1} of ${pages})` : ""}`);
  }
  for (const it of part.items) recordingSlide(it);
}

// ------------------------------------------------------------------ methods
sec = "How this was read";
pres.addSection({ title: sec });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: sec });
s.addText("How this was read", { placeholder: "title", align: "left" });
const meth = (V3 ? [
  "Sexton v5, final (this deck): the 50 fold models of pspl (the reference recipe plus 8 random spans of 900 to 1,600 um per public probe, with features computed on the span alone, and copies with random gain and noise), probabilities averaged, then the v5 decoder, on 144 windows of 2 s spread over the recording.",
  "Each model was chosen on public test probes only, by rules written down before these recordings were read again. Version 2's span-trained recipe (pspa) won on public probes cut to our probes' length; the final recipe replaced it because it scored at least 1 point higher there on each of three seeds and lost less than half a point on full windows. The lab readings did not feed back into either choice.",
  "v5, version 1: the first reading of the same day, with the reference recipe (pns: MixStyle, physiological frame, Steinmetz left out), which had never seen short spans. Version 2 is not drawn; the summary slide names the verdicts it gave differently.",
] : V2 ? [
  "Sexton v5, span-trained (this deck): the 50 fold models of pspa (the reference recipe plus 4 random short spans per public probe, 700 to 2,200 um, with features computed on the span alone, and copies with random gain and noise), probabilities averaged, then the v5 decoder, on 144 windows of 2 s spread over the recording.",
  "The model was chosen on public test probes only, by a rule written down before these recordings were read again (the higher score on public probes cut to our probes' length; within 1 point, the smaller loss on full windows). The lab readings did not feed back into the choice.",
  "v5, version 1: the first reading of the same day, with the reference recipe (pns: MixStyle, physiological frame, Steinmetz left out), which had never seen short spans.",
] : [
  "Sexton v5: the 50 fold models of the reference recipe (pns: MixStyle, physiological frame, Steinmetz left out), probabilities averaged, then the v5 decoder, on 144 windows of 2 s spread over the recording. A second reading on the 48 windows (98 s) of strongest theta tested brain state; it is not used on the recording slides.",
]).concat([
  "Your go-ahead of December 24 is recorded in every output. Frozen models only: nothing trains or tunes on these recordings, and nothing read here goes back into v5 development.",
  "The desktop app refuses lab cohorts by design. It was not changed; these readings come from a separate, read-only lab reader (lab5.py) that reads the Miss check extracts (1250 Hz, 60 Hz notched) and the Miss check bad contacts.",
  "Sexton v3: the Sexton Localizer, bundle Lab-S-4fold, as in the December 17 Miss check (for PTEN WT the member that never saw the mouse; KCNT1 mice were never in its training, so every member reads them). Recordings with no earlier v3 reading were read on December 24.",
  "DS: the Miss check v2 DS reading (the December 18 DS review; the same steps for 16 KCNT1 recordings on December 24). ICA-menu mice: the step-3 profiles (ICA plus Kilosort; DS1s set aside when there are 4 or fewer).",
  "Sextant placements are shown only when the session and date match ours. They are the lab's own estimate, not labels.",
]);
s.addText(meth.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < meth.length - 1 } })),
  { x: 0.6, y: 1.1, w: 12.1, h: 5.8, fontSize: V2 ? 13 : 15, color: C.text1, paraSpaceAfter: V2 ? 6 : 9, valign: "top", isTextBox: true, objectName: "Method bullets" });

(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT, "slides:", pres.slides.length);
})();
