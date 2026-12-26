// GX 2 (12-15). Deck: step 3 -> step 4 of the final report, why DSs were marked garbage, reason by reason, against
// what a control (WT) DS gets through the same flag with.
//   NODE_PATH=%LOCALAPPDATA%/Jarvis/deckbuild/node_modules node gx2_deck.js <out.pptx>
// Reads %LOCALAPPDATA%/Jarvis/deckbuild/gx/gx_facts.json + gx/*.png (gx1_garbage_reasons.py) and data/pipe.json.
const pptxgen = require("pptxgenjs");
const path = require("path");
const fs = require("fs");

const GX = path.join(process.env.LOCALAPPDATA, "Jarvis", "deckbuild", "gx");
const FX = JSON.parse(fs.readFileSync(path.join(GX, "gx_facts.json"), "utf8"));
const PIPE = JSON.parse(fs.readFileSync(path.join(__dirname, "..", "data", "pipe.json"), "utf8")).mice;
const OUTFILE = process.argv[2];

const INK = "12241B", SOFT = "4C5C55", FAINT = "7A8A82", GREEN = "154734", TINT = "F2F6F3", LINE = "D7E1DB";
const CTLC = "6B7A72", PTC = "C0392B", PUR = "7B3294";
const W = 13.333, MX = 0.6;
const CTL = ["m26", "m61", "m60", "m59", "m22", "m21", "m2"];
const PTEN = ["m8", "m33", "m1", "m13", "m28", "m7", "m3", "m5", "m34"];
const C = FX.counts, T = FX.tot;
const pct = (a, b) => Math.round(100 * a / b) + "%";
const flagged = g => T[g].DS3 + T[g].where + T[g].shape + T[g].cells;

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE";
pres.title = "Step 3 to step 4: why DSs were marked garbage";
pres.theme = { headFontFace: "Cambria", bodyFontFace: "Calibri" };
pres.defineSlideMaster({
  title: "CONTENT", background: { color: "FFFFFF" },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: MX, y: 0.35, w: W - 2 * MX, h: 0.95, fontFace: "Cambria",
      fontSize: 24, bold: true, color: INK, valign: "top", align: "left", margin: 0 }, text: "" } },
    { text: { text: "Final report, step 3 → step 4 · controls m26 m61 m60 m59 m22 m21 m2; m6 out · 2026-12-15",
      options: { x: MX, y: 7.08, w: 9, h: 0.25, fontSize: 9, color: FAINT, fontFace: "Calibri", margin: 0 } } },
  ],
  slideNumber: { x: W - 1.0, y: 7.08, w: 0.5, h: 0.25, fontSize: 9, color: FAINT, fontFace: "Calibri" },
});

function slide(title) {
  const s = pres.addSlide({ masterName: "CONTENT" });
  s.addText(title, { placeholder: "title" });
  return s;
}
function bullets(s, items, x, y, w, h, size) {
  s.addText(items.map((t, i) => {
    const o = { bullet: true, breakLine: i < items.length - 1, paraSpaceAfter: 6 };
    return typeof t === "string" ? { text: t, options: o } : { text: t[0], options: Object.assign(o, { bullet: false, bold: true, color: t[1] || INK, paraSpaceAfter: 2 }) };
  }), { x, y, w, h, fontSize: size || 14, color: INK, valign: "top", margin: 0, isTextBox: true });
}
function img(s, file, x, y, w, ratio) {
  s.addImage({ path: path.join(GX, file), x, y, w, h: w * ratio });
}
function card(s, x, y, w, h, big, small, color) {
  s.addShape(pres.shapes.RECTANGLE, { x, y, w, h, fill: { color: TINT }, line: { color: LINE, width: 0.75 } });
  s.addText(big, { x: x + 0.15, y: y + 0.1, w: w - 0.3, h: h * 0.5, fontSize: 30, bold: true, color, fontFace: "Cambria",
    margin: 0, isTextBox: true });
  s.addText(small, { x: x + 0.15, y: y + h * 0.55, w: w - 0.3, h: h * 0.42, fontSize: 12, color: SOFT, margin: 0,
    valign: "top", isTextBox: true });
}

// 1. title
let s = pres.addSlide({ masterName: "CONTENT" });
s.background = { color: GREEN };
s.addText("Step 3 → step 4: why DSs were marked garbage", { x: MX, y: 2.2, w: W - 2 * MX, h: 1.0, fontSize: 36,
  bold: true, color: "FFFFFF", fontFace: "Cambria", margin: 0, isTextBox: true });
s.addText("Each reason the garbage check fired, and what the same check lets through in a control (WT) mouse",
  { x: MX, y: 3.3, w: W - 2 * MX, h: 0.8, fontSize: 18, color: "DDE8E1", margin: 0, isTextBox: true });
s.addText("PTEN DS story · 7 controls, 9 PTEN knockouts · 4,525 DSs", { x: MX, y: 4.3, w: 10, h: 0.4, fontSize: 13,
  color: "B9CCC0", margin: 0, isTextBox: true });

// 2. what step 4 checks
s = slide("Step 4 asks one question of every step-3 DS: does it look like the controls' DSs of its type?");
bullets(s, [
  ["Undecided (DS3)", "1A9E77"], "Step 3 gave it neither type at 80% certainty. Removed outright.",
  ["Sinks", PUR], `Its depth profile, measured in µm outward from each blade's granule layer, is compared with a template from controls m26, m61 and m60. Flagged if it matches worse than 95% of those three mice's own DSs (DS1 floor ${FX.floor["1"].toFixed(2)}, DS2 floor ${FX.floor["2"].toFixed(2)}).`,
  ["Cells", "555555"], `Flagged if the cells fire like the other type: a DS1 busier than 99% of m26/m61's DS1s (z > ${FX.zhi1.toFixed(1)}), or a DS2 quieter than 99% of their DS2s (z < ${FX.zlo2.toFixed(1)}).`,
], MX, 1.5, 7.0, 5.0, 15);
s.addShape(pres.shapes.RECTANGLE, { x: 8.1, y: 1.5, w: 4.6, h: 4.9, fill: { color: TINT }, line: { color: LINE, width: 0.75 } });
s.addText([
  { text: "The catch", options: { bold: true, fontSize: 16, color: INK, breakLine: true } },
  { text: "Steps 1–3 compare each mouse only with itself. Step 4 is the one step that compares a mouse with other mice, and it does so in absolute µm. ", options: { fontSize: 14, color: INK } },
  { text: "A probe that sits a little off in ML/AP, or crosses a blade on a slant, moves every sink in that recording by the same amount, so the whole mouse fails together.", options: { fontSize: 14, color: INK } },
  { text: "\n\nTo separate the two sink failures, this deck splits them:", options: { fontSize: 13, color: SOFT, breakLine: true } },
  { text: "• sit at another distance: a sink outside the span of the 7 control mice's medians, ±1 contact (20 µm)", options: { fontSize: 13, color: PUR, breakLine: true } },
  { text: "• another shape: sinks at control distances, shape still off", options: { fontSize: 13, color: "9A6AB0" } },
], { x: 8.3, y: 1.65, w: 4.2, h: 4.6, valign: "top", margin: 0, isTextBox: true });

// 3. overview
s = slide(`Step 4 removed ${pct(flagged("PTEN"), T.PTEN.n)} of PTEN DSs and ${pct(flagged("CTL"), T.CTL.n)} of control DSs, for different reasons`);
img(s, "gx_overview.png", MX, 1.35, 8.6, 0.43);
card(s, 9.6, 1.4, 3.1, 1.35, `${flagged("CTL")} / ${T.CTL.n}`, "control DSs removed: mostly shape (" + T.CTL.shape + "), in two mice (m59, m26)", CTLC);
card(s, 9.6, 2.9, 3.1, 1.35, `${flagged("PTEN")} / ${T.PTEN.n}`, `PTEN DSs removed: ${T.PTEN.where} because a sink sits at another distance`, PTC);
card(s, 9.6, 4.4, 3.1, 1.35, `${T.CTL.where} vs ${T.PTEN.where}`, "removed for distance: controls vs PTEN", PUR);
s.addText("Numbers above bars: DSs removed. m28 and m34 lose nearly everything; both are whole-mouse distance failures.",
  { x: MX, y: 5.2, w: 8.6, h: 0.5, fontSize: 12, color: SOFT, margin: 0, isTextBox: true });

// 4. distance
const ex = FX.examples.where;
s = slide(`Reason 1, distance: ${T.PTEN.where} PTEN DSs vs ${T.CTL.where} control DSs. Most are whole mice whose sinks sit further out`);
img(s, "gx_where.png", MX, 1.35, 8.8, 0.455);
bullets(s, [
  ["What failed", PTC], `m28's DS2 upper-blade sink sits ${FX.su_med.m28} µm out, against ${Math.min(...CTL.map(l => FX.su_med[l]))}–${Math.max(...CTL.map(l => FX.su_med[l]))} µm in the 7 controls. m34's lower-blade sink sits ${FX.sl_med.m34} µm out (controls ${Math.min(...CTL.map(l => FX.sl_med[l]))}–${Math.max(...CTL.map(l => FX.sl_med[l]))}). m8, m13 and m3 sit at 200–220 µm on the upper blade.`,
  ["What a WT gets through with", CTLC], `A control DS2 at 100–160 µm. The template's three mice sit at ${FX.su_med.m26}–${FX.su_med.m61} µm, so any mouse near them passes.`,
  ["Why it matters", INK], "Every DS in the mouse shares the offset, so it fails as a block. That is placement or a real shift of the mouse, not bad DSs; the cells fire like DS2s on all of m28's.",
], 9.6, 1.4, 3.2, 5.4, 12);

// 5. shape
const es = FX.examples.shape;
s = slide(`Reason 2, shape: the one reason controls hit as often as PTEN (${T.CTL.shape} vs ${T.PTEN.shape} DSs)`);
img(s, "gx_shape.png", MX, 1.35, 8.8, 0.455);
bullets(s, [
  ["Who fails", INK], `Controls: m59 ${C.m59.shape}, m26 ${C.m26.shape}, m22 and m2 ${C.m22.shape} and ${C.m2.shape}. PTEN: m28 ${C.m28.shape}, m5 ${C.m5.shape}, m33 ${C.m33.shape}.`,
  ["What it looks like", PTC], `Sinks at a normal distance but a profile that matches its own template at ${es.pten[2].toFixed(2)} (example ${es.pten[0]}), against a passing WT DS at ${es.wt[2].toFixed(2)}.`,
  ["Right panel", CTLC], `All DS2s against the floor: control DS2s pile up near 0.9 (median ${FX.match_med.m60.toFixed(2)} in m60); PTEN DS2s sit lower and spread, with a second hump near 0.35 (m28 median ${FX.match_med.m28.toFixed(2)}, m34 ${FX.match_med.m34.toFixed(2)}).`,
], 9.6, 1.4, 3.2, 5.4, 12);

// 6. cells
s = slide(`Reason 3, cells: rare in both (${T.CTL.cells} control vs ${T.PTEN.cells} PTEN DSs); nearly all are DS2s whose cells stayed quiet`);
img(s, "gx_cells.png", MX, 1.35, 8.8, 0.405);
bullets(s, [
  ["DS1s", "1F6FEB"], `One flagged DS1 in a control (m26) and one in PTEN (m7). The PTEN DS1s that fire too much (m33, m7, m3) stay just under the line, so this check almost never fires on them.`,
  ["DS2s", "E07B00"], `Quiet DS2s are flagged in every mouse at about the same rate (controls ${CTL.reduce((a, l) => a + FX.cells_ds2[l].flagged, 0)} of ${CTL.reduce((a, l) => a + FX.cells_ds2[l].n, 0)}; PTEN ${PTEN.reduce((a, l) => a + FX.cells_ds2[l].flagged, 0)} of ${PTEN.reduce((a, l) => a + FX.cells_ds2[l].n, 0)}). A WT DS2 with cells this quiet is removed just the same.`,
  ["Count here", SOFT], "DSs that failed the sinks too are counted there, so this bar is the cells-only removals.",
], 9.6, 1.4, 3.2, 5.4, 12);

// 7. DS3
s = slide(`Reason 4, undecided: ${T.PTEN.DS3} PTEN DSs, no control DS. Step 3 could not call them either type`);
img(s, "gx_ds3.png", MX, 1.4, 8.6, 0.38);
bullets(s, [
  ["Who", "1A9E77"], `m8 ${C.m8.DS3}; m1, m13, m3 and m5 one each.`,
  ["WT comparison", CTLC], "Every control DS sits at a certainty near 0 or 1. No control DS falls in the band.",
  ["Reading", INK], "Few in number, but only knockouts make DSs that are halfway between DS1 and DS2.",
], 9.6, 1.4, 3.2, 5.4, 13);

// 8. what the step does to the split
s = slide("What step 4 does to each PTEN mouse's split: the DS1s that carry the story are the ones it deletes");
const hdr = ["mouse", "step 3: DS1 / DS2", "step 4: DS1 / DS2", "removed", "main reason"];
const why = l => { const r = ["DS3", "where", "shape", "cells"]; const n = { DS3: "undecided", where: "distance", shape: "shape", cells: "cells" };
  return n[r.reduce((a, b) => (C[l][b] > C[l][a] ? b : a))]; };
const rows = [hdr.map(h => ({ text: h, options: { bold: true, color: "FFFFFF", fill: { color: GREEN } } }))];
for (const l of CTL.concat(PTEN)) {
  const p = PIPE[l], rem = p.both[0] + p.both[1] + p.both[2] - p.final[0] - p.final[1];
  const lose1 = p.final[0] < p.both[0] - 1;
  rows.push([
    { text: l, options: { bold: true, color: CTL.includes(l) ? CTLC : PTC } },
    { text: `${p.both[0]} / ${p.both[1]}` },
    { text: `${p.final[0]} / ${p.final[1]}`, options: { color: lose1 || p.final[1] < 0.5 * p.both[1] ? PTC : INK, bold: lose1 || p.final[1] < 0.5 * p.both[1] } },
    { text: `${rem} (${pct(rem, p.both[0] + p.both[1] + p.both[2])})` },
    { text: why(l) },
  ]);
}
s.addTable(rows, { x: MX, y: 1.35, w: 7.6, colW: [1.0, 1.75, 1.75, 1.5, 1.6], fontSize: 11, fontFace: "Calibri", color: INK,
  border: { type: "solid", color: LINE, pt: 0.5 }, rowH: 0.3 });
bullets(s, [
  ["DS1s", PTC], `m3 keeps ${PIPE.m3.final[0]} of ${PIPE.m3.both[0]} DS1s, m13 ${PIPE.m13.final[0]} of ${PIPE.m13.both[0]}, m33 ${PIPE.m33.final[0]} of ${PIPE.m33.both[0]}. These are exactly the odd DS1s (merged, flipped, busy) the separation menu is about.`,
  ["DS2s", PTC], `m28 keeps 0 of 323 DS2s and m34 ${PIPE.m34.final[1]} of 180, both for distance.`,
  ["Controls", CTLC], `Lose 1–19%. Their DS1s mostly survive (m26 loses 3, m60 1); m2's 2 and m21's 1 DS1 go, which leaves those two DS2-only.`,
], 8.6, 1.4, 4.2, 5.4, 12);

// 9. why WTs pass
s = slide("Why the controls pass: the check was drawn around them");
bullets(s, [
  "The templates and both floors come from three controls (m26, m61, m60). Each is checked against the other two, so they pass almost by construction (m26 still loses 51).",
  `The other four controls pass because their sinks happen to sit near the template mice's: upper-blade DS2 sinks at ${FX.su_med.m59}–${FX.su_med.m22} µm, inside the 100–160 µm span.`,
  `Six of nine PTEN mice have a blade whose median sink lies outside the controls' span, so they are judged on placement before shape.`,
  "Where a control does fail, it is shape (m59, m26): a WT can have ragged DSs too. PTEN mice fail for distance at 30 times the control count.",
  ["So: the flags that a WT would not set off are mostly the distance flags, the undecided DSs, and nothing else large.", INK],
], MX, 1.5, 12, 4.5, 16);

// 10. takeaway
s = slide("Takeaway: stop at step 3, and report distance and shape as results, not as garbage");
bullets(s, [
  `${T.PTEN.where} of the ${flagged("PTEN")} PTEN DSs that step 4 removed went for where their sinks sit in absolute µm, a reason that hit only ${T.CTL.where} control DSs. That is the knockout's geometry (or placement), and the menus now measure it in each mouse's own frame instead.`,
  "Shape and cell failures happen at similar rates in WT and PTEN; they are the check doing its job.",
  "Undecided DS3s are a PTEN-only class: report them, don't hide them.",
  "Both menus (battery and separation) use step 3's types for every DS, so none of these deletions reach them.",
], MX, 1.5, 12, 4.5, 17);

pres.writeFile({ fileName: OUTFILE }).then(f => console.log("wrote", f));
