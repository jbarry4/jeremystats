// BP 3 (12-16). Deck: the rationale behind panel c of DS2_Blade_by_Blade_121626 (each DS2's upper-blade share).
//   python bp2_share_deck_figs.py, then
//   NODE_PATH=%LOCALAPPDATA%/Jarvis/deckbuild/node_modules node bp3_share_deck.js
const pptxgen = require("pptxgenjs");
const fs = require("fs");
const path = require("path");

const DIR = "C:/Users/Z390/Desktop/jeremystats/_Jarvis/Lab Figures/PTEN POSTER/Menus, etc/DS2_Blade_by_Blade_121626";
const FIG = path.join(DIR, "deck_figs");
const N = JSON.parse(fs.readFileSync(path.join(FIG, "numbers.json"), "utf8"));
const OUTF = path.join(DIR, "DS2_Share_Explained_121626.pptx");

const INK = "1D2433", SOFT = "5A6273", ACC = "A8326E", OK = "2A8C82", BAD = "C2571A", BG = "FFFFFF", PANEL = "F4F5F7";
const p2 = (x) => (x < 0.001 ? x.toExponential(1) : x < 0.1 ? x.toFixed(3) : x.toFixed(2));

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5
pres.theme = { headFontFace: "Arial", bodyFontFace: "Arial" };
pres.title = "Panel c, explained";

function title(s, kicker, head) {
  s.background = { color: BG };
  s.addText(kicker, { x: 0.5, y: 0.3, w: 12.3, h: 0.35, fontSize: 13, bold: true, color: ACC, isTextBox: true, margin: 0 });
  s.addText(head, { x: 0.5, y: 0.65, w: 12.3, h: 0.95, fontSize: 26, bold: true, color: INK, isTextBox: true, margin: 0,
    valign: "top" });
}

function img(s, name, x, y, w, h) {
  s.addImage({ path: path.join(FIG, name + ".png"), x, y, w, h, sizing: { type: "contain", w, h },
    altText: name.replace(/_/g, " ") });
}

// A "we try / the problem / so" box
function step(s, x, y, w, rows) {
  let yy = y;
  for (const [tag, color, text] of rows) {
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: yy, w: 1.25, h: 0.38, fill: { color }, rectRadius: 0.06,
      line: { color } });
    s.addText(tag, { x, y: yy, w: 1.25, h: 0.38, fontSize: 12, bold: true, color: "FFFFFF", align: "center",
      valign: "middle", isTextBox: true, margin: 0 });
    s.addText(text, { x: x + 1.4, y: yy - 0.04, w: w - 1.4, h: 1.25, fontSize: 16, color: INK, valign: "top",
      isTextBox: true, margin: 0 });
    yy += 1.45;
  }
}

function notes(s, t) { s.addNotes(t); }

// 1. title
{
  const s = pres.addSlide();
  s.background = { color: BG };
  s.addText("Panel c, explained", { x: 0.7, y: 2.2, w: 12, h: 1.0, fontSize: 44, bold: true, color: INK, isTextBox: true, margin: 0 });
  s.addText("Why we end up measuring each DS2's upper-blade share, upper / (upper + lower): every try, the problem it "
    + "hit, and the fix that came next", { x: 0.7, y: 3.3, w: 11.5, h: 1.0, fontSize: 20, color: SOFT, isTextBox: true, margin: 0 });
  s.addText("PTEN vs control dentate spikes · DS2s only · exploratory, P values uncorrected · 2026-12-16",
    { x: 0.7, y: 6.6, w: 12, h: 0.4, fontSize: 12, color: SOFT, isTextBox: true, margin: 0 });
  notes(s, "Companion to DS2_Blade_by_Blade_121626.pdf, panel c. 7 controls, 9 PTEN mice, DS2s only (step 3 types).");
}

// 2. the question
{
  const s = pres.addSlide();
  title(s, "THE QUESTION", "Every DS2 has two sinks, one on each blade of the dentate. Does PTEN change them?");
  img(s, "01_two_sinks", 0.6, 1.8, 4.6, 5.4);
  s.addText([
    { text: "A dentate spike pulls current into two places at once: the upper blade and the lower blade.", options: { bullet: true, breakLine: true } },
    { text: "Each DS2 gives us two numbers: how deep the sink is on each blade.", options: { bullet: true, breakLine: true } },
    { text: "Story 1 said the current tips toward the lower blade in PTEN mice. We want to see it blade by blade.", options: { bullet: true } },
  ], { x: 5.8, y: 2.2, w: 6.9, h: 3.5, fontSize: 20, color: INK, paraSpaceAfter: 14, isTextBox: true, valign: "top" });
}

// 3. try 1: raw size
{
  const s = pres.addSlide();
  title(s, "TRY 1 · COMPARE THE SINK SIZES", "The obvious move: compare how big each blade's sink is. But healthy mice already differ " + (N.ctl_up[1] / N.ctl_up[0]).toFixed(0) + "-fold");
  img(s, "02_controls_spread", 0.5, 1.8, 6.4, 5.2);
  step(s, 7.2, 2.0, 5.6, [
    ["WE TRY", OK, "Average each mouse's DS2 sink on the upper blade, compare PTEN to control."],
    ["PROBLEM", BAD, "Seven healthy controls run from " + N.ctl_up[0].toFixed(2) + " to " + N.ctl_up[1].toFixed(2) + ". Sink size depends on how close the probe passed to the blade, not just on the brain."],
    ["SO", ACC, "A PTEN change has to be bigger than probe placement to show. Most aren't."],
  ]);
  notes(s, "Common scale: 1 = the controls' average deepest DS2 sink. Spread of control upper sinks: SD is " + Math.round(100 * N.up_cv) + "% of their mean.");
}

// 4. try 2: averages cancel
{
  const s = pres.addSlide();
  title(s, "TRY 2 · AVERAGE BY GROUP", "Averaging the group helps a little, but mice that change in opposite directions cancel out");
  img(s, "03_average_cancels", 0.5, 1.8, 6.6, 5.0);
  step(s, 7.3, 2.0, 5.5, [
    ["WE TRY", OK, "Take each group's average and test it against control."],
    ["PROBLEM", BAD, "In IED+ mice, m13's lower sink is the biggest of anyone and m3's is among the smallest. Averaged, they land back near control (P " + p2(N.p.lo_iedpos) + ")."],
    ["SO", ACC, "We need a measure where up and down both count as different."],
  ]);
}

// 5. try 3: distance either way
{
  const s = pres.addSlide();
  title(s, "TRY 3 · DISTANCE FROM CONTROL, EITHER WAY", "Counting up and down both as different stops the cancelling, but now the controls look just as different");
  img(s, "04_distance_raw", 0.5, 1.8, 6.6, 5.0);
  step(s, 7.3, 2.0, 5.5, [
    ["WE TRY", OK, "For each mouse: how far is it from the control average, ignoring the sign?"],
    ["PROBLEM", BAD, "The controls' own placement spread puts them far from their average too (m2, m22). PTEN is no farther (P " + p2(N.p.dup_pten) + ")."],
    ["SO", ACC, "We have to get rid of the placement spread itself, not just the sign."],
  ]);
}

// 6. the key observation
{
  const s = pres.addSlide();
  title(s, "THE KEY OBSERVATION", "Placement moves both blades together: a control that reads big on one blade reads big on the other");
  img(s, "05_both_blades_move_together", 0.5, 1.8, 6.0, 5.5);
  s.addText([
    { text: "Both sinks of one DS2 are recorded by the same probe, at the same moment.", options: { bullet: true, breakLine: true } },
    { text: "So whatever the probe's position does to the size, it does to both blades at once.", options: { bullet: true, breakLine: true } },
    { text: "The controls lie along the diagonal: big on both, or small on both.", options: { bullet: true, breakLine: true } },
    { text: "m13 and m3 fall off the diagonal: one blade changed without the other. That is biology, not placement.", options: { bullet: true } },
  ], { x: 6.9, y: 2.0, w: 5.9, h: 4.8, fontSize: 19, color: INK, paraSpaceAfter: 14, isTextBox: true, valign: "top" });
}

// 7. the fix: the share
{
  const s = pres.addSlide();
  title(s, "THE FIX · PANEL c", "Divide each DS2's upper sink by its own total. Placement cancels, and the controls pull together");
  img(s, "06_share_tightens", 0.4, 1.8, 7.6, 3.8);
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 8.3, y: 1.9, w: 4.6, h: 1.5, fill: { color: PANEL }, rectRadius: 0.08, line: { color: PANEL } });
  s.addText([
    { text: "upper share  =  upper / (upper + lower)", options: { bold: true, breakLine: true } },
    { text: "0.5 = even · below 0.5 = the lower blade carries more" },
  ], { x: 8.45, y: 1.95, w: 4.35, h: 1.4, fontSize: 16, color: INK, isTextBox: true, valign: "middle" });
  s.addText([
    { text: "Computed for every DS2, then averaged per mouse.", options: { bullet: true, breakLine: true } },
    { text: "Controls: " + N.ctl_sh[0].toFixed(2) + " to " + N.ctl_sh[1].toFixed(2) + ", a spread of " + Math.round(100 * N.sh_cv) + "% instead of " + Math.round(100 * N.up_cv) + "%.", options: { bullet: true, breakLine: true } },
    { text: "Now a PTEN mouse only has to beat a narrow band to stand out.", options: { bullet: true } },
  ], { x: 8.3, y: 3.6, w: 4.6, h: 3.0, fontSize: 17, color: INK, paraSpaceAfter: 10, isTextBox: true, valign: "top" });
  s.addText("Same idea as Story 1's balance (lower over upper, log2), put on an easier 0 to 1 scale.",
    { x: 0.5, y: 6.0, w: 7.4, h: 0.6, fontSize: 14, italic: true, color: SOFT, isTextBox: true, margin: 0 });
}

// 8. reading c, left
{
  const s = pres.addSlide();
  title(s, "READING PANEL c · LEFT", "The average share: IED+ mice have moved their DS2 current toward the lower blade");
  img(s, "07_c_left", 0.5, 1.8, 6.6, 4.9);
  s.addText([
    { text: "Each dot is one mouse; the black line is the group's average; the dashed line is 0.5 (even).", options: { bullet: true, breakLine: true } },
    { text: "m13 (" + N.sh.m13.toFixed(2) + ") and m3 (" + N.sh.m3.toFixed(2) + "): about four fifths of their sink sits in the lower blade.", options: { bullet: true, breakLine: true } },
    { text: "IED+ vs control P " + p2(N.p.sh_iedpos) + "; high knockout P " + p2(N.p.sh_high) + "; all PTEN P " + p2(N.p.sh_pten) + ".", options: { bullet: true, breakLine: true } },
    { text: "Against % knockout across all mice: P " + p2(N.p.sh_dose) + ".", options: { bullet: true } },
  ], { x: 7.4, y: 2.0, w: 5.5, h: 4.8, fontSize: 18, color: INK, paraSpaceAfter: 12, isTextBox: true, valign: "top" });
}

// 9. reading c, right
{
  const s = pres.addSlide();
  title(s, "READING PANEL c · RIGHT", "The distance either way now works too, and catches m33, who goes the other direction");
  img(s, "08_c_right", 0.5, 1.8, 6.6, 4.9);
  s.addText([
    { text: "Same share, but each mouse's distance from the control average, sign dropped (Try 3, now without placement in the way).", options: { bullet: true, breakLine: true } },
    { text: "m33 (" + N.sh.m33.toFixed(2) + ") tips toward the upper blade. On the left it softens its group's average; here it counts as far.", options: { bullet: true, breakLine: true } },
    { text: "PTEN vs control P " + p2(N.p.dsh_pten) + "; IED+ P " + p2(N.p.dsh_iedpos) + "; high knockout P " + p2(N.p.dsh_high) + ".", options: { bullet: true } },
  ], { x: 7.4, y: 2.0, w: 5.5, h: 4.8, fontSize: 18, color: INK, paraSpaceAfter: 12, isTextBox: true, valign: "top" });
}

// 10. the chain + limits
{
  const s = pres.addSlide();
  title(s, "IN ONE LINE", "Raw size drowns in placement; a share cancels placement; what is left is the PTEN shift between blades");
  const chain = [
    ["Raw sink size", "placement spreads healthy mice " + (N.ctl_up[1] / N.ctl_up[0]).toFixed(0) + "-fold", BAD],
    ["Group average", "up and down mice cancel", BAD],
    ["Distance either way", "controls look far too", BAD],
    ["Upper share", "placement cancels inside each DS2", OK],
  ];
  chain.forEach(([h, t, c], i) => {
    const x = 0.5 + i * 3.15;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 2.0, w: 2.9, h: 1.9, fill: { color: PANEL }, rectRadius: 0.08, line: { color: c, width: 2 } });
    s.addText([{ text: h, options: { bold: true, breakLine: true, color: c } }, { text: t, options: { color: INK } }],
      { x: x + 0.15, y: 2.1, w: 2.6, h: 1.7, fontSize: 17, isTextBox: true, valign: "middle", align: "center" });
    if (i < 3) s.addText("→", { x: x + 2.88, y: 2.6, w: 0.3, h: 0.6, fontSize: 24, color: SOFT, isTextBox: true, margin: 0, align: "center" });
  });
  s.addText("What the share cannot tell you", { x: 0.5, y: 4.4, w: 12, h: 0.4, fontSize: 18, bold: true, color: INK, isTextBox: true, margin: 0 });
  s.addText([
    { text: "Whether the upper blade shrank or the lower grew: a share falls either way. Panel b answers that (mostly the upper blade shrinking; m13's lower blade growing).", options: { bullet: true, breakLine: true } },
    { text: "A probe that crosses one blade at a slant could still tilt one mouse's share. A whole group tilting the same way is harder to explain by placement.", options: { bullet: true } },
  ], { x: 0.5, y: 4.85, w: 12.3, h: 2.0, fontSize: 16, color: INK, paraSpaceAfter: 10, isTextBox: true, valign: "top" });
}

pres.writeFile({ fileName: OUTF }).then((f) => console.log("written", f));
