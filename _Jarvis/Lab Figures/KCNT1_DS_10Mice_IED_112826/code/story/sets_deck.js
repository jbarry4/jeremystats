// KCNT1 event sets explained (2026-11-29). Numbers from the prelude.pkl files of each run (rc_borders, Halo rule).
const pptxgen = require("pptxgenjs");
const path = require("path");
const OUT = process.argv[2];

const P = new pptxgen();
P.layout = "LAYOUT_WIDE"; // 13.33 x 7.5
P.theme = { headFontFace: "Cambria", bodyFontFace: "Calibri" };
P.title = "KCNT1 DS event sets explained";

const INK = "1D2433", MUT = "5A6273", LINE = "D9DCE1", BG2 = "F3F4F6", DARK = "1D2433";
const WT = "8A8A8A", HET = "E08A1E", HOM = "6A3D9A", RED = "B3261E", OK = "2E7D32";
const T = (s, title) => s.addText(title, { x: 0.6, y: 0.4, w: 12.1, h: 0.9, fontFace: "Cambria", fontSize: 32, bold: true, color: INK, isTextBox: true, margin: 0, valign: "top" });
const body = (s, runs, o) => s.addText(runs, Object.assign({ fontFace: "Calibri", fontSize: 16, color: INK, isTextBox: true, valign: "top", margin: 0, paraSpaceAfter: 6 }, o));
const bl = (arr) => arr.map((t, i) => (typeof t === "string" ? { text: t, options: { bullet: true, breakLine: i < arr.length - 1 } } : Object.assign({}, t, { options: Object.assign({ bullet: true, breakLine: i < arr.length - 1 }, t.options) })));
const card = (s, x, y, w, h, fill) => s.addShape(P.ShapeType.roundRect, { x, y, w, h, fill: { color: fill || BG2 }, line: { color: LINE, width: 0.75 }, rectRadius: 0.08 });
const note = (s, t) => s.addText(t, { x: 0.6, y: 6.85, w: 12.1, h: 0.4, fontFace: "Calibri", fontSize: 11, color: MUT, italic: true, isTextBox: true, margin: 0 });

// 1. title
{
  const s = P.addSlide(); s.background = { color: DARK };
  s.addText("What each event set is", { x: 0.8, y: 2.2, w: 11.7, h: 1.2, fontFace: "Cambria", fontSize: 44, bold: true, color: "FFFFFF", isTextBox: true, margin: 0 });
  s.addText("KCNT1 dentate spikes, 10 mice (3 WT, 4 Het, 3 Hom), 4,708 detected events. Round 1, Round 2, Round 3 (“Halo, main”), Strict, and Variant B, side by side.", { x: 0.8, y: 3.5, w: 11, h: 1.0, fontFace: "Calibri", fontSize: 20, color: "CFD3DA", isTextBox: true, margin: 0 });
  s.addText("Preliminary analysis · 2026-11-29", { x: 0.8, y: 6.3, w: 8, h: 0.4, fontFace: "Calibri", fontSize: 14, color: "9AA1AE", isTextBox: true, margin: 0 });
}

// 2. the machinery
{
  const s = P.addSlide();
  T(s, "Every set sorts the same events with two borders");
  // schematic
  s.addShape(P.ShapeType.rect, { x: 0.6, y: 1.5, w: 6.0, h: 5.1, fill: { color: "FFFFFF" }, line: { color: LINE, width: 0.75 } });
  s.addShape(P.ShapeType.ellipse, { x: 0.95, y: 2.25, w: 3.4, h: 3.4, fill: { color: "C9CFD8", transparency: 70 }, line: { color: "1F5FA8", width: 1.5, dashType: "dash" } });
  s.addShape(P.ShapeType.ellipse, { x: 1.2, y: 2.5, w: 2.9, h: 2.9, fill: { color: "1F5FA8", transparency: 80 }, line: { color: "1F5FA8", width: 2 } });
  s.addShape(P.ShapeType.ellipse, { x: 3.55, y: 2.9, w: 2.3, h: 2.1, fill: { color: RED, transparency: 80 }, line: { color: RED, width: 2 } });
  s.addText("DS border", { x: 1.45, y: 3.55, w: 1.8, h: 0.4, fontSize: 15, bold: true, color: "1F5FA8", isTextBox: true, margin: 0 });
  s.addText("IED border", { x: 4.6, y: 3.75, w: 1.3, h: 0.4, fontSize: 15, bold: true, color: RED, isTextBox: true, margin: 0 });
  s.addText("BT", { x: 3.62, y: 3.75, w: 0.5, h: 0.4, fontSize: 15, bold: true, color: INK, isTextBox: true, margin: 0 });
  s.addText("halo (Halo rule only)", { x: 0.95, y: 5.7, w: 3.4, h: 0.35, fontSize: 12, italic: true, color: "1F5FA8", isTextBox: true, margin: 0, align: "center" });
  s.addText("outside both", { x: 4.6, y: 5.6, w: 1.8, h: 0.35, fontSize: 12, italic: true, color: MUT, isTextBox: true, margin: 0 });
  s.addText("each dot = one event on Root Canal’s 3 numbers: amplitude, fast power, half-width", { x: 0.8, y: 1.65, w: 5.6, h: 0.5, fontSize: 12, color: MUT, isTextBox: true, margin: 0 });
  // words
  body(s, [
    { text: "DS border (the same in every set)", options: { bold: true, breakLine: true } },
    { text: "Drawn around the 980 events of the 3 WT mice (Snap hull). Never touched by any of the rounds.", options: { breakLine: true } },
    { text: " ", options: { breakLine: true, fontSize: 8 } },
    { text: "IED border (this is what changes between rounds)", options: { bold: true, breakLine: true } },
    { text: "PTEN’s P-spike border (39 PTEN P-spikes), or a KCNT1 border drawn from your hand-sorted Hom IEDs.", options: { breakLine: true } },
    { text: " ", options: { breakLine: true, fontSize: 8 } },
    { text: "The four classes", options: { bold: true, breakLine: true } },
    { text: "DS: inside the DS border only. These are the events every story uses.", options: { bullet: true, breakLine: true } },
    { text: "IED: inside the IED border only.", options: { bullet: true, breakLine: true } },
    { text: "BT (Twilight Zone): inside both, or near both.", options: { bullet: true, breakLine: true } },
    { text: "Outside: in neither.", options: { bullet: true } },
  ], { x: 7.0, y: 1.5, w: 5.7, h: 5.1 });
}

// 3. Halo vs Strict
{
  const s = P.addSlide();
  T(s, "Halo and Strict are two rules, applied in every round");
  const col = (x, head, sub, items, c) => {
    card(s, x, 1.5, 5.85, 3.7);
    s.addText(head, { x: x + 0.3, y: 1.7, w: 5.3, h: 0.5, fontFace: "Cambria", fontSize: 24, bold: true, color: c, isTextBox: true, margin: 0 });
    s.addText(sub, { x: x + 0.3, y: 2.25, w: 5.3, h: 0.4, fontSize: 14, italic: true, color: MUT, isTextBox: true, margin: 0 });
    body(s, bl(items), { x: x + 0.3, y: 2.8, w: 5.3, h: 3.2 });
  };
  col(0.6, "Halo", "the looser rule; used as “main”", [
    "DS border with 5% grace.",
    "An event just outside both borders is pulled to the border it sits clearly nearer (within 2× that border’s size and 1.5× nearer it than the other).",
    "Near both borders: BT. Far from both: outside.",
    "Keeps about 96% of events as DS (round 3).",
  ], "1F5FA8");
  col(6.85, "Strict", "the harder rule", [
    "DS border with 10% grace, but no halo.",
    "Everything outside both borders is dropped, however close it sits.",
    "Drops about 15% of events as outside (WT 10%, Het 15%, Hom 18% in round 3).",
    "Keeps about 85% as DS.",
  ], INK);
  note(s, "So “Halo (main)” means round 3 under the Halo rule, and “Strict” means round 3 under the Strict rule. Same events, same borders, different handling of events at the edges. (Not PTEN’s older “No P-spikes” set, which was also called strict.)");
}

// 4. the rounds
{
  const s = P.addSlide();
  T(s, "The rounds differ in the IED border and in your 87 IEDs");
  const rows = [
    ["Round 1", "11-28", "PTEN’s", "kept, classed by the border", "1.0%", "Contacts 42/43 not yet rebuilt (CSD layers off; classes unaffected)", OK],
    ["Round 2", "11-28 night", "KCNT1, from all 87", "kept; they define the border", "28%", "Border too wide: a quarter of WT events become BT", RED],
    ["Round 3 “Halo, main”", "11-29", "PTEN’s", "removed by hand from the pool", "1.0%", "Hom events removed after looking at them; WT and Het never screened", RED],
    ["Variant B", "11-29", "KCNT1, from 45 of the 87 (picked by the WT mice alone)", "also removed from the pool", "0.9%", "Fair border rule, but the same hand removal as round 3", HET],
  ];
  const hdr = ["Set", "When", "IED border", "Your 87 hand-sorted IEDs", "WT BT", "Problem"];
  const tbl = [hdr.map((h) => ({ text: h, options: { bold: true, color: "FFFFFF", fill: { color: DARK } } }))];
  rows.forEach((r) => tbl.push(r.slice(0, 6).map((v, j) => ({ text: v, options: { color: j === 5 ? r[6] : INK, bold: j === 0 } }))));
  s.addTable(tbl, { x: 0.6, y: 1.5, w: 12.1, colW: [2.0, 1.2, 2.5, 2.4, 0.9, 3.1], fontFace: "Calibri", fontSize: 14, border: { type: "solid", color: LINE, pt: 0.75 }, valign: "middle", rowH: [0.5, 0.95, 0.95, 0.95, 0.95] });
  note(s, "Round 1 and round 3 use the identical DS and IED borders: WT and Het counts match exactly. The only difference is the 88 Hom events taken out (your 87 plus one Lock duplicate). Each round also has a Strict version.");
}

// 5. BT and IED charts
{
  const s = P.addSlide();
  T(s, "Classes by genotype in each set (Halo rule)");
  const labels = ["Round 1", "Round 2", "Round 3", "Variant B"];
  const mk = (data, x, title) => s.addChart(P.ChartType.bar, data, {
    x, y: 1.5, w: 5.95, h: 4.9, barDir: "col", barGrouping: "clustered", chartColors: [WT, HET, HOM],
    showTitle: true, title, titleFontFace: "+mn-lt", titleFontSize: 16, titleColor: INK,
    showValue: true, dataLabelPosition: "outEnd", dataLabelFontSize: 10, dataLabelFontFace: "+mn-lt", dataLabelColor: MUT, dataLabelFormatCode: "0.0",
    catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", catAxisLabelFontSize: 12, valAxisLabelFontSize: 11, catAxisLabelColor: MUT, valAxisLabelColor: MUT,
    valGridLine: { color: "E6E8EC", size: 0.5 }, catGridLine: { style: "none" }, showLegend: true, legendPos: "b", legendFontFace: "+mn-lt", legendFontSize: 12,
    valAxisTitle: "% of the genotype’s events", showValAxisTitle: true, valAxisTitleFontSize: 11, valAxisTitleColor: MUT,
  });
  mk([{ name: "WT", labels, values: [1.0, 28.3, 1.0, 0.9] }, { name: "Het", labels, values: [2.7, 29.2, 2.7, 1.6] }, { name: "Hom", labels, values: [5.3, 32.0, 4.0, 4.4] }], 0.6, "BT (Twilight Zone)");
  mk([{ name: "WT", labels, values: [0.0, 0.8, 0.0, 0.5] }, { name: "Het", labels, values: [0.1, 3.4, 0.1, 2.1] }, { name: "Hom", labels, values: [0.4, 9.5, 0.5, 3.0] }], 6.75, "IED class");
  note(s, "Round 2 is the outlier on BT. PTEN’s border (rounds 1 and 3) calls almost nothing IED in any genotype; the KCNT1 borders (round 2, variant B) do, mostly in Hom.");
}

// 6. what the removal did
{
  const s = P.addSlide();
  T(s, "PTEN’s border would have called most of your IEDs DS");
  const stat = (x, n, lab, c) => {
    card(s, x, 1.6, 2.8, 2.3, "FFFFFF");
    s.addText(String(n), { x, y: 1.75, w: 2.8, h: 1.2, fontFace: "Cambria", fontSize: 60, bold: true, color: c, align: "center", isTextBox: true, margin: 0 });
    s.addText(lab, { x: x + 0.15, y: 2.95, w: 2.5, h: 0.8, fontSize: 14, color: INK, align: "center", isTextBox: true, margin: 0 });
  };
  stat(0.6, 61, "DS (31 inside the DS border, 30 pulled in by the halo)", "1F5FA8");
  stat(3.7, 24, "BT", INK);
  stat(6.8, 3, "outside", MUT);
  stat(9.9, 0, "IED", RED);
  body(s, bl([
    "Where the 88 removed Hom events land when round 1 sorts them with PTEN’s borders, nothing removed: m1604 48, m306 34, m1603 6.",
    { text: "PTEN’s IED border catches none of them. It was drawn on 39 PTEN P-spikes, and KCNT1 IEDs sit outside it.", options: { bold: true } },
    "So round 3 did not just drop events the method would have dropped anyway. It took 61 events out of the Hom DS pool by hand, and only from Hom.",
  ]), { x: 0.6, y: 4.3, w: 12.1, h: 2.4, fontSize: 17 });
}

// 7. variant B
{
  const s = P.addSlide();
  T(s, "Variant B: a KCNT1 border picked by the WT mice alone");
  const steps = [
    ["1", "Score your 87 IEDs", "How far each sits from WT DS on the 3 Root Canal numbers."],
    ["2", "Draw a border from the k most un-WT-like", "For every k from 87 down."],
    ["3", "Pick k by WT only", "The largest k that keeps WT at 2% BT or less and 0.5% IED or less: k = 45."],
    ["4", "Count Het and Hom after", "Hom > Het ≥ WT in BT and IED at every k."],
  ];
  steps.forEach((st, i) => {
    const y = 1.55 + i * 1.05;
    s.addShape(P.ShapeType.ellipse, { x: 0.6, y, w: 0.7, h: 0.7, fill: { color: HET }, line: { color: HET } });
    s.addText(st[0], { x: 0.6, y, w: 0.7, h: 0.7, fontSize: 20, bold: true, color: "FFFFFF", align: "center", valign: "middle", isTextBox: true, margin: 0 });
    s.addText([{ text: st[1], options: { bold: true, breakLine: true } }, { text: st[2], options: { color: MUT } }], { x: 1.5, y: y - 0.05, w: 5.4, h: 0.9, fontSize: 15, color: INK, isTextBox: true, margin: 0, valign: "top" });
  });
  card(s, 7.3, 1.5, 5.4, 4.3, "FFFFFF");
  s.addText("Good", { x: 7.6, y: 1.7, w: 4.8, h: 0.4, fontSize: 18, bold: true, color: OK, isTextBox: true, margin: 0 });
  body(s, bl(["The border is chosen by a rule that never looks at Het or Hom, or at any story.", "WT BT stays near PTEN’s level (0.9%)."]), { x: 7.6, y: 2.15, w: 4.8, h: 1.5, fontSize: 15 });
  s.addText("Not good", { x: 7.6, y: 3.6, w: 4.8, h: 0.4, fontSize: 18, bold: true, color: RED, isTextBox: true, margin: 0 });
  body(s, bl(["All 87 hand-sorted events were still taken out of the pool before sorting, as in round 3.", "Fix: put them back and let the variant B border class them."]), { x: 7.6, y: 4.05, w: 4.8, h: 1.6, fontSize: 15 });
  note(s, "Variant B Halo rule: BT WT 0.9%, Het 1.6%, Hom 4.4%; IED WT 0.5%, Het 2.1%, Hom 3.0%.");
}

// 8. stories by set
{
  const s = P.addSlide();
  T(s, "Which stories hold on which set");
  const g = (t) => ({ text: t, options: { color: OK, bold: true } }), r = (t) => ({ text: t, options: { color: RED } }), a = (t) => ({ text: t, options: { color: HET } });
  const tbl = [
    ["Set", "1 · Sink spills to outer layer", "2 · Fast power after the DS", "3 · Briefer DS (half-width)"].map((h) => ({ text: h, options: { bold: true, color: "FFFFFF", fill: { color: DARK } } })),
    [{ text: "Round 3, Halo", options: { bold: true } }, g("holds (ρ +0.75)"), g("holds (ρ −0.77 to −0.88)"), g("holds (ρ −0.78)")],
    [{ text: "Round 3, Strict", options: { bold: true } }, g("holds"), g("holds (ρ −0.70)"), r("no (ρ −0.47)")],
    [{ text: "Variant B", options: { bold: true } }, g("holds"), g("holds (ρ −0.77)"), r("no (ρ −0.60)")],
    [{ text: "Round 2", options: { bold: true } }, a("almost (P 0.052)"), r("no (ρ −0.40)"), r("no (ρ −0.58)")],
    [{ text: "Nothing removed", options: { bold: true } }, a("not run yet"), a("not run yet"), a("not run yet")],
  ];
  s.addTable(tbl, { x: 0.6, y: 1.5, w: 12.1, colW: [2.6, 3.15, 3.2, 3.15], fontFace: "Calibri", fontSize: 15, color: INK, border: { type: "solid", color: LINE, pt: 0.75 }, valign: "middle", rowH: 0.7 });
  note(s, "Every set tested so far has the 87 removed or uses them to draw the border. The set the rest should be judged against, nothing removed, has not been run with the rebuilt contacts.");
}

// 9. proposal
{
  const s = P.addSlide(); s.background = { color: DARK };
  s.addText("What I’d run next", { x: 0.6, y: 0.4, w: 12.1, h: 0.9, fontFace: "Cambria", fontSize: 32, bold: true, color: "FFFFFF", isTextBox: true, margin: 0 });
  const opt = (x, head, items, c) => {
    s.addShape(P.ShapeType.roundRect, { x, y: 1.6, w: 5.85, h: 3.4, fill: { color: "2A3347" }, line: { color: c, width: 1.5 }, rectRadius: 0.08 });
    s.addText(head, { x: x + 0.3, y: 1.8, w: 5.3, h: 0.9, fontFace: "Cambria", fontSize: 22, bold: true, color: "FFFFFF", isTextBox: true, margin: 0, valign: "top" });
    s.addText(bl(items), { x: x + 0.3, y: 2.8, w: 5.3, h: 3.1, fontFace: "Calibri", fontSize: 16, color: "E3E6EB", isTextBox: true, margin: 0, valign: "top", paraSpaceAfter: 6 });
  };
  opt(0.6, "Main: PTEN’s borders, nothing removed", ["Round 1’s classes with the rebuilt contacts (42/43).", "Exactly PTEN’s method; nothing chosen by hand.", "Your 87 stay in; most count as DS."], "8FB3E8");
  opt(6.85, "Check: variant B border, nothing removed", ["The WT-picked KCNT1 border, with your 87 put back in the pool.", "Asks whether the stories survive when KCNT1 IEDs are classed out by a rule.", "Your 87 also give a hit rate: how many each border catches."], HET);
  s.addText("Both run on the VACC: classes, battery, power analysis, story menu. Strict versions of each come with them.", { x: 0.6, y: 5.4, w: 12.1, h: 0.5, fontFace: "Calibri", fontSize: 15, color: "B8BEC9", isTextBox: true, margin: 0 });
}

P.writeFile({ fileName: OUT }).then(() => console.log("wrote", OUT));
