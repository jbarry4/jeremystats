"""KCNT1 poster, Finalizing v2 (2026-11-29). The user, on Finalizing v1:
  "I like the MAJOR HEADINGS. But I also like the PTEN's use of capital letters and a classic Figure description ... You may
  need a different method of labeling since it would be weird to have the A B C for each section then A B C for sub figures."
  -> every figure is numbered (Figure 1 to 9): a results figure keeps its major heading (the finding, in green) with its
     number in the gold badge; every panel inside a figure is a capital letter (drawn in the figure); and each figure has one
     classic legend under it: "Figure N." then each panel's letter in bold.
  "Polish up things. Work on the spacing ... add a 4 section to the spike section on the BTs."  -> Figure 7, borderline events.
  "The mouse on the wheel with probe in (methods) and anatomy/probe figure (intro) feel like they can be consolidated."
  -> Figure 2A-C is one chain, mouse > the probe in the hippocampus > what its contacts record (fig_record.py); the
     introduction keeps the circuit, on the real dentate gyrus, to place SST and PV (Figure 1B, fig_gate.py).
  "Minimize white space, but also minimize text crowdedness around figures ... CRISP and POP ... how thick the section header
  line is, how much space the poster top banner is taking up ... make sure everything is visible on print."
  -> a 2.8 in banner (was 3.32), 0.78 in section bands (were 1.1), legends under the figures instead of text beside them, and
     no type under 11.5 pt anywhere (the figures' own smallest).
Built on v4's deck as before; every figure trimmed to its ink and placed at print size (300 px per inch); every text box as
tall as PowerPoint measures its text (tools/measure_text.ps1; tools/build_converged.ps1 loops until the heights settle).
usage: python build_fv2.py V4.pptx ASSETS_DIR OUT.pptx [MEASURE.json]"""
import copy, json, os, re, shutil, sys, zipfile
import numpy as np
from lxml import etree
from PIL import Image

SRC, PNG, OUT = sys.argv[1:4]
MEAS = {}
if len(sys.argv) > 4 and os.path.exists(sys.argv[4]):
    for r_ in json.load(open(sys.argv[4], encoding="utf-8-sig")):
        MEAS[int(r_["id"])] = r_
W = OUT + ".unpacked"
shutil.rmtree(W, ignore_errors=True)
with zipfile.ZipFile(SRC) as z:
    z.extractall(W)
EMU = 914400
NS = {"p": "http://schemas.openxmlformats.org/presentationml/2006/main", "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
      "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships", "pr": "http://schemas.openxmlformats.org/package/2006/relationships"}
A, Pn, R = NS["a"], NS["p"], NS["r"]
sp, rp = os.path.join(W, "ppt/slides/slide1.xml"), os.path.join(W, "ppt/slides/_rels/slide1.xml.rels")
t, rels = etree.parse(sp), etree.parse(rp)
TREE = t.find(".//p:cSld/p:spTree", NS)
el = lambda i: t.xpath("//p:cNvPr[@id='%d']/ancestor::*[self::p:sp or self::p:pic][1]" % i, namespaces=NS)[0]   # noqa: E731
E = lambda v: str(int(round(v * EMU)))   # noqa: E731
NEXT_ID = [max(int(c.get("id")) for c in t.iter("{%s}cNvPr" % Pn)) + 1]
GREEN, GOLD, DARK, INK = "154734", "FFD416", "0B2A1F", "1E1E1E"
BODY, HEAD = "Aptos", "Aptos Display"
DPI = 300.0

# ------------------------------------------------------------------ the spacing grid (inches)
HB = 2.8                          # the banner (v11/fv1: 3.32)
G_TOP = 0.34                      # banner to the first cards
TOP = HB + G_TOP
BOTTOM = 35.5
BAND, BAND_S = 0.78, 0.62         # section bands: main cards, the small ones (fv1: 1.1, 0.7)
PAD_TOP, PAD_BOTTOM = 0.22, 0.24
G_HEAD = 0.12                     # a major heading to its figure
G_CAP = 0.1                       # a figure to its legend
G_SECTION = 0.24                  # a legend to the next major heading, inside a card (fv5: 0.34; the room went to Figure 7)
G_CARD = 0.34                     # card to card
G_TEXT = 0.2                      # a block of text to the figure under it
L1, R1 = 0.9, 14.7
L2, R2 = 15.9, 30.9
L3, R3 = 32.1, 47.1
LEG_PT = 15                       # every figure legend

# ================================================================== TEXT: every prose box on the poster, in one place
# a paragraph is a list of runs (text, flags): b bold, i italic, _ subscript, ^ superscript. NB is a no-break space.
NB = " "


# fv5 (the user, on v4: "Use color icons in text; similar to the PTEN poster", "Color code in text again that is usually very
# nice"): a group named in a legend carries its color and a dot, as PTEN's Figure 5 legend ("WT or control ●"). A run's flags
# may hold a color, "#RRGGBB" (rich() writes it).
GENO_HEX = {"WT": "8C8C8C", "Het": "E08A2C", "Hom": "7B2D8E"}
CLASS_HEX = {"DS": "2F6DB5", "BT": "C39BD3", "IED": "D62728"}       # the PTEN poster's event classes (Figure 7, Figure 2D)
WORD_HEX = {"BT": "9C6CC0"}                                          # the light lilac's word a shade darker, to read on white
DOT = "●"


def key(name, hexv=None):
    """a group's name in its color with its dot: a list of runs (two when the word is a darker shade than the dot)."""
    hexv = hexv or GENO_HEX.get(name) or CLASS_HEX[name]
    w = WORD_HEX.get(name, hexv)
    # fv6 (the user: "the dots are a bit too large. Reduce them a bit ... and also bold the related ones"): the name bold, the
    # dot its own run, shrunk and raised at the end of the build (shrink_dots)
    return [(name + NB, "b#" + w), (DOT, "#" + hexv)]


def runs_of(body):
    """a legend part's body: a string, or a list of runs and keys (key() gives a list)."""
    if isinstance(body, str):
        return [(body, "")]
    out = []
    for r in body:
        out += r if isinstance(r, list) else [r]
    return out


def fig_leg(n, *parts):
    """a classic legend: 'Figure n.' in bold, then the parts; a part is plain text (or runs), or ('A', text or runs) for a
    panel letter."""
    runs = [("Figure %d. " % n, "b")]
    for p in parts:
        if isinstance(p, tuple):
            runs.append((p[0] + " ", "b"))
            body = runs_of(p[1])
        else:
            body = runs_of(p)
        body[-1] = (body[-1][0] + " ", body[-1][1])
        runs += body
    runs[-1] = (runs[-1][0].rstrip(), runs[-1][1])
    return [runs]


# fv5 (the user, on Figure 6C-D: "Why at the filter? Did we check the others? If not, check em ... need a rationale"): the
# amplitude and fast power measured again at every other filter and band (VACC, ampband.py; tested in ampband_stats.py), and
# what that check found, in one sentence (the legend) and in full (the presenter's notes). Numbers: data/ampband_stats.json.
AMPBAND_WORDS = (" Measured again at 16 other filters and 16 other bands (50–2,000" + NB + "Hz), neither changes with genotype at "
                 "any (every P" + NB + ">" + NB + "0.05).")
AMPBAND_NOTE = (" For this poster both were measured again on the same Root Canal reads with Root Canal's own code (VACC, "
                "ampband.py; the 10–150 Hz and 240–420 Hz settings gave the pool's numbers exactly): 16 other amplitude filters "
                "(none, and every pair of corners 1, 5, 10 or 20 Hz with 50, 100, 150 or 300 Hz) and 16 other fast-power bands, "
                "from 50–100 Hz to 1,500–2,000 Hz. With Figure 6's own mixed model, amplitude never changes with genotype (gene "
                "dose P 0.47 to 1.0; no pair below P 0.35), and neither does fast power (gene dose P 0.16 to 0.99; no pair below "
                "P 0.08). So the settings stay. The half-width result (A) holds at 12 of the 17 filters, no filter at all "
                "included (gene dose P 0.002); it is lost at 1–50 and 5–50 Hz, which smooth the DS's shape, and at 20–150 and "
                "20–300 Hz (P 0.09 and 0.19), and is borderline at 1–100 Hz (P 0.050). Code: code/finalizing_v2/ampband_stats.py.")


TEXT = {
    # ------------------------------------------------------------------ introduction
    12: [[("KCNT1", "i"), (" gain-of-function variants in the sodium-activated K", ""), ("Na", "_"),
          ("1.1 (Slack) channel cause severe developmental and epileptic encephalopathies that rarely respond to drugs [1, 2].", "")],
         [("Mice homozygous for a patient variant (", ""), ("Kcnt1", "i"), (" Y777H) have frequent seizures and interictal discharges "
          "(IEDs) [3]. The extra K", ""), ("+", "^"), (" current quiets interneurons: SST-type cells fire less and PV-type more in "
          "Het, less in Hom (Figure 1A) [3, 4].", "")],
         [("How this plays out in the hippocampus is unknown. We recorded the dentate gyrus, where hilar SST interneurons gate "
           "entorhinal input (Figure 1B) [6].", "")]],
    14: fig_leg(1, ("A", [("SST- and PV-type interneurons under KCNT1 gain of function, each against its own ", ""), key("WT"),
                          (" (mean ± SEM, as published). ", ""), key("Het"), (": SST and PV interneurons (Shore et al., eLife 2024, "
                          "Fig. 4C, CC BY 4.0). ", ""), key("Hom"), (": non-fast-spiking and fast-spiking cells (Shore et al., Cell "
                          "Rep 2020, Fig. 4). Redrawn; traces at each row's scale.", "")]),
                ("B", "The hippocampus (Allen CCF, AP −1.9" + NB + "mm), its cells drawn in their layers: granule cells in both "
                      "dentate blades, a PV basket cell at each granule layer, a hilar SST (HIPP) cell whose axon inhibits the outer "
                      "molecular layer, and pyramidal cells. Entorhinal layer II reaches the dentate gyrus (LEC II the outer, MEC II "
                      "the middle molecular layer) and layer III (EC III) CA1; mossy fibers reach CA3, and Schaffer collaterals CA1 "
                      "[6].")),
    18: [[("Hypothesis. ", "b"), ("KCNT1 gain of function weakens hilar SST interneurons, the gate on entorhinal input. If so, "
          "with gene dose, dentate spikes will reach further into the outer molecular layer, seizures will start in the hilus, "
          "and spatial learning will" + NB + "decline.", "")]],
    # ------------------------------------------------------------------ methods: the prose, then Figure 2's legend
    24: [[("Recording. ", "b"), ("Awake, head-fixed ", ""), ("Kcnt1", "i"), (" Y777H WT, Het and Hom mice on a treadmill, a "
          "64-contact silicon probe through CA1 and both dentate blades (Figure 2A–C). Current source density (CSD) shows where "
          "current enters cells (sinks, blue) and leaves them (sources, red).", "")],
         runs_of([("Dentate spikes and IEDs. ", "b"), ("Candidate events were detected automatically [7–9] and sorted by amplitude, "
                  "fast power (240–420" + NB + "Hz) and half-width: dentate spikes (", ""), key("DS"), (") fall within a border "
                  "around every WT event and interictal discharges (", ""), key("IED"), (") within a border around 30 hand-sorted "
                  "Hom IEDs (Figure 2D). Events between the two are borderline transients (", ""), key("BT"), ("): outside the range "
                  "of WT dentate spikes yet short of an IED, a candidate intermediate between physiological and epileptiform "
                  "activity.", "")]),
         [("Optogenetics. ", "b"), ("SST-Cre × ", ""), ("Kcnt1", "i"), (" Y777H mice received Cre-dependent ChR2 (AAV-PHP.eB "
           "CAG-DIO-ChR2); an optical fiber beside the probe delivered light at 5, 7, 10 and 12" + NB + "Hz (Figure 2E).", "")],
         [("Active place avoidance. ", "b"), ("Mice learn to avoid a shock zone fixed in the room while the floor turns (Figure "
           "2F): eight 10-min sessions a day for 2 days; 56 mice, young (7–16 weeks) and old (19–46 weeks).", "")]],
    26: fig_leg(2, ("A", "A head-fixed mouse on the treadmill; the micromanipulator holds the probe and, for optogenetics, an "
                         "optical fiber."),
                ("B", "The probe's track in the dorsal hippocampus (Allen CCF, AP −1.9" + NB + "mm): its 64 contacts, "
                      "20" + NB + "µm apart, span CA1 and both dentate blades."),
                ("C", "A control recording on those contacts, each trace in its layer's color, with drawings of the cells in each "
                      "layer."),
                ("D", "A DS and an IED from a representative recording on one depth axis: the CSD with the voltage over it, and "
                      "spectrograms of six contacts. The DS puts brief sinks in both blades with a source between them [5]; the "
                      "IED is sharp (12" + NB + "ms at half height), more than twice as large, fills both blades and the hilus at "
                      "once, and carries a burst of power from 100 to 600" + NB + "Hz."),
                ("E", "SST (green) and NeuN (red) in the dentate, 20×; arrows, two SST cells."),
                ("F", "The rotating arena: the shock zone stays fixed in the room while the floor turns; below, the tracking "
                      "camera's view.")),
    # ------------------------------------------------------------------ behavior
    62: [[("Old Hom mice fail to improve overnight in active place avoidance", "b")]],
    64: fig_leg(3, [("All 56 mice: ", ""), key("WT"), ("  ", ""), key("Het"), ("  ", ""), key("Hom"), (".", "")],
                ("A", "A representative mouse per group, its best session of each day (×, a shock; red wedge, the shock zone), "
                      "with its shocks per turn on day 1 and day 2."),
                ("B", "Shocks per turn, each group against its own day 1 (mean ± SEM; day 2 shaded)."),
                ("C", "Change from day 1 to day 2, each mouse (bars, mean ± SEM): old Hom improved less than old WT (P" + NB + "=" +
                      NB + "0.036), and age mattered in Hom (Hom × age, P" + NB + "=" + NB + "0.013), both from the GEE in D."),
                ("D", "Day-2/day-1 shock ratio against WT (Poisson GEE): old Hom 2.10 (95% CI 1.05–4.19, P" + NB + "=" + NB +
                      "0.036); no other group differs. Shocks counted per floor turn.")),
    # ------------------------------------------------------------------ the dentate spike stories (Figures 4-7)
    33: [[("DENTATE SPIKES BY GENE DOSE", "b")]],
    34: [[("More dentate spike sinks reach the outer molecular layer with gene dose", "b")]],
    36: fig_leg(4, [("Every DS of one baseline recording from each of 9 mice (2 ", ""), key("WT"), (", 4 ", ""), key("Het"),
                    (", 3 ", ""), key("Hom"), ("; over 4,500 DS).", "")],
                ("A", "Average DS current by depth (0, each blade's granule layer; 1, the DS's main sink, about 130" + NB + "µm); "
                      "dots, where each genotype's sink ends."),
                ("B", "Each mouse's share of DS whose sink reaches the outer molecular layer (still a sink at 1.4 times the main "
                      "sink's depth, about 180" + NB + "µm from the granule layer)."),
                ("C", "Where each DS's sink ends, by mouse."),
                ("D", "Every DS."),
                "Dots, mice; circles and bars, genotype means and comparison intervals from a mixed model of every DS (mouse as "
                "a random effect): bars apart differ at P" + NB + "<" + NB + "0.05."),
    37: [[("The fast activity that follows each dentate spike is lost in Hom mice", "b")]],
    39: fig_leg(5, "Power of the CSD 50–150" + NB + "ms after each DS against 150–50" + NB + "ms before it.",
                ("A", "Power around the DS against the power before it, the median of each genotype's mice."),
                ("B", "Every DS, averaged over all contacts, band by band: every band from 15 to 250" + NB + "Hz falls with gene "
                      "dose; 1–12" + NB + "Hz do not."),
                ("C", "30–60" + NB + "Hz, each mouse.")),
    40: [[("Dentate spikes get briefer with gene dose, with no change in size or fast power", "b")]],
    42: fig_leg(6, ("A", "Half-width, averaged on a log scale (half-widths are skewed)."),
                ("B", "Half-width of every DS, each mouse."),
                ("C", "Amplitude and"),
                ("D", "fast power (against the same contact 150" + NB + "ms earlier), measured as on the PTEN poster: the "
                      "amplitude filter (10–150" + NB + "Hz) and fast-power band (240–420" + NB + "Hz) are the settings that best "
                      "separated dentate spikes from IEDs there." + AMPBAND_WORDS)),
    # (Figure 7's heading and legend are new boxes: ST4_HEAD, ST4_LEG below)
    # ------------------------------------------------------------------ seizure, optogenetics
    46: [[("The seizure starts in the hilus and spreads as a hilar interneuron falls silent", "b")]],     # fv6: one line
    48: fig_leg(8, "A spontaneous seizure in an awake Hom mouse (one of the six old Hom in Figure 3); time from seizure onset, the "
                   "3" + NB + "s before it compressed.",
                ("A", "Each stage on the atlas section the probe went down (Allen CCF, AP −1.9" + NB + "mm), and the CSD (sinks "
                      "blue, sources red) with the LFP over it; the cells mark CA1, both blades (a PV basket cell at each granule "
                      "layer) and the hilus (an SST cell, its axon in both outer molecular layers)."),
                ("B", "One sorted hilar interneuron fired at 58 spikes/s in the 3" + NB + "s before onset (4.7× its 12.4" + NB +
                      "Hz baseline) and in bursts to 2.3" + NB + "s, then stopped: no spikes from 2.6 to 3.7" + NB + "s, and "
                      "0.4/s after the seizure."),
                ("C", "Each zone's |CSD| relative to its own quiet baseline, which defines each stage; the bold stretches show "
                      "where each zone takes over. In stage 1 the upper blade carries the largest currents (at rest its |CSD| is "
                      "2.5× the hilus's), but the hilus rises first and most: past 15× at 0.2" + NB + "s against 0.5" + NB + "s, "
                      "and 59× against 28× at 0.7" + NB + "s. One opportunistic seizure.")),
    54: [[("Light drives an SST unit, and its bursts lock to the light, most at 5" + NB + "Hz", "b")]],
    57: fig_leg(9, "One light-driven SST interneuron in a ",
                ),
    # ------------------------------------------------------------------ conclusions
    68: [[("1. Learning suffers with age. ", "b"), ("Old Hom mice fail to improve overnight; young Hom and Het learn like WT.", "")],
         [("2. Dentate spikes change with gene dose. ", "b"), ("Their sinks reach further into the outer molecular layer, the fast "
           "activity after them is lost in Hom mice, they get briefer, and more events become borderline transients.", "")],
         [("3. Hilar inhibition gives way first. ", "b"), ("A hilar interneuron fired at nearly 5× its baseline in the 3" + NB + "s "
           "before onset, then fell silent as the seizure spread.", "")],
         [("4. SST interneurons follow light, best at 5" + NB + "Hz. ", "b"), ("Driven at 5–12" + NB + "Hz, their bursts entrain "
           "most at 5" + NB + "Hz.", "")],
         [("Next: ", "b"), ("confirm the dentate spike changes in more mice, and test SST and PV optogenetic rescue.", "")]],
}
# Figure 9's legend has an italic gene name in its first sentence, so it is spelt out run by run
TEXT[57] = [[("Figure 9. ", "b"), ("One light-driven SST interneuron in a ", ""), ("Kcnt1", "i"),
             (" Y777H mouse with ChR2 in SST cells. ", ""),
             ("A ", "b"), ("One column per condition: the light (one blue tick per pulse), 9" + NB + "s of raw LFP, its spectrogram and "
                          "the unit's spikes, then the unit's spike autocorrelation, scaled to its peak (blue marks, one light "
                          "period apart). ", ""),
             ("B ", "b"), ("Firing rate and ", ""), ("C ", "b"), ("rhythm strength (the autocorrelation's power at the light "
                                                               "frequency) of every run (two runs at 5 and 10" + NB + "Hz). Light "
                                                               "order: rest, 10, rest, 10, 5, 7, 12, 5" + NB + "Hz.", "")]]
# fv5: the acknowledgments (the template's words), and the lab members who helped without being authors (the user, 11-30: Daphne
# Lyons ran active place avoidance and curated events, Hunter Holoubek ran active place avoidance, Eshal Anwer helped with
# surgery and curation; the Lab Operations sheet and Jarvis)
# fv9: the user's title (option 4 of the brain-dump variants), two balanced lines
TEXT[6] = [[("When the Gate Fails: Inhibitory Dysregulation Disrupts Corticohippocampal Throughput in KCNT1 Gain-of-Function Epilepsy", "b")]]
TEXT[72] = [[("Acknowledgments. ", "b"), ("We thank Dr. William Tobin for advice on head fixation and viral injections and for ", ""),
             ("Kcnt1", "i"),
             (" Y777H mice, Allyson Turner for help with head-fixation surgery, and Dr. Amy Shore and Dr. Wayne Frankel, in whose "
              "laboratory the line was developed. We also thank Daphne Lyons, Hunter Holoubek and Eshal Anwer for help with "
              "behavior, surgery and event curation.", "")]]
# fv5: the references across the whole of column 2's foot, three to a line
# fv7: the three detector citations the PTEN poster added in its v12 (the DS waveform classifier, Toothy, the line-length
# IED detector's paper), cited in the methods
TEXT[78] = [[("[1] Barcia et al., Nat. Genet. (2012)	[2] Heron et al., Nat. Genet. (2012)	[3] Shore et al., Cell Rep. (2020)", "")],
            [("[4] Shore et al., eLife (2024)	[5] Bragin et al., J. Neurophysiol. (1995)	[6] Yuan et al., eLife (2017)", "")],
            [("[7] Santiago et al., Sci. Rep. (2024)	[8] Schott et al., eLife (2025)	[9] Baud et al., Neurosurgery (2018)", "")]]
REF_TABS = (4.95, 9.9)      # fv8 (the user: "so much wasted space ... use all that space"): three columns across the card
ST4_HEAD = [[("Borderline transients carry more fast power and rise with gene dose", "b")]]
ST4_LEG = fig_leg(7, [key("DS"), ("   ", ""), key("BT"), ("   ", ""), key("IED"), (". Borderline transients (BT) fall between the "
                                                                                   "WT dentate spike border and the IED border.", "")],
                  ("A", "Every event of the nine mice."),
                  ("B", "Each mouse's BT against its own DS (fast power, mouse medians; IED where a mouse has 3 or more); 2 Het "
                        "mice had no BT."),
                  ("C, D", "Share of all events classified as BT and IED, every event pooled by genotype (bars, 95% Wilson "
                           "interval; brackets, Fisher's exact test; gene dose, logistic regression; numbers, events; circles, "
                           "each mouse). Pooled tests treat events as independent; with the mouse as a random effect, gene dose "
                           "P" + NB + "=" + NB + "0.044 (BT) and 0.004 (IED)."))
# ------------------------------------------------------------------ the presenter's notes (the slide's notes page)
# fv5 (the user, on Figure 5: "Personal curiosity, you can add in the presenter note: how did we do all contacts?"): how the
# figures were made, where a legend has no room for it. Each paragraph: a bold lead, then the text.
NOTES = [
    ("Figure 5B: how \"all contacts\" works. ",
     "For every DS we read 500 ms either side of it on all 64 contacts, took the CSD (reference-free), band-passed it in six "
     "bands (1–4, 4–12, 15–30, 30–60, 60–100 and 100–250 Hz; zero-phase Butterworth, order 3) and took each band's envelope "
     "(the magnitude of its Hilbert transform) in 10 ms bins. For each DS and band the envelope was averaged over every good "
     "contact on the shank, CA1 to the lower blade, and the mean 50–150 ms after the DS divided by the mean 150–50 ms before it "
     "(log2). So each DS gives one number per band. Each band was then tested over every DS with a linear mixed model, the mouse "
     "as a random intercept: the slope on gene dose (WT 0, Het 1, Hom 2), t with mice minus 2 degrees of freedom. The points in "
     "B are that model's genotype estimates with comparison intervals; the stars are its gene-dose tests. Panel A is the same "
     "after-over-before change as a time-frequency map, each mouse against its own 150–50 ms before the DS, then the median of "
     "each genotype's mice."),
    ("Figure 6C-D: why 10–150 Hz and 240–420 Hz. ",
     "Jarvis's Root Canal Meta Workflow searched, on the PTEN pool, every amplitude filter (none, or any corners up to 400 Hz), "
     "peak window, half-width search and fast-power band (any edges up to 2,000 Hz) for the setting that leaves the fewest "
     "events ambiguous between the DS border and the IED border. The best was 10–150 Hz, peak ±33 ms, half-width search ±75 ms "
     "and fast power at 240–420 Hz: it cut the ambiguous events from 1,334 to 42 (5% grace, 2026-11-12). The KCNT1 events were "
     "measured with the same settings, so the two posters compare." + "{AMPBAND_NOTE}"),
    ("Figure 3C-D: the statistics. ",
     "One Poisson GEE of the shocks in every session (offset: the log of the floor turns; genotype × age × day; the mouse as "
     "the cluster, exchangeable). D's ratios and C's brackets are contrasts of that one model: old Hom against old WT, a "
     "day-2/day-1 ratio 2.10 times WT's (95% CI 1.05–4.19, P = 0.036), and Hom × age P = 0.013. The bars in C are plain means "
     "± SEM, for display. (v4 used Yuen's test, a t-test on 20% trimmed means, for the bracket; it is gone.)"),
    ("Figure 8: the film. ",
     "The QR code in the gap between stages 3 and 4 opens the 5-minute film of this seizure and its circuit "
     "(https://www.youtube.com/watch?v=USgqN9j2TKs). It was checked to scan from the poster's own render at 100 dpi."),
    ("Figure 8B: one cell. ",
     "The hilar interneuron is a single sorted unit (unit 4 on contact 41: 791 spikes, 0.85 ms wide, 12.4 spikes/s at "
     "baseline). It is not identified as SST or PV; the drawing of an SST cell in A marks where SST cells sit."),
]
BADGE = {62: "3", 34: "4", 37: "5", 40: "6", 46: "8", 54: "9"}      # (Figure 7's heading is added below)
NAMES = {13: "Figure 1A", 15: "Figure 1B", 14: "Figure 1 legend", 16: "(unused)", 22: "Figure 2A-C", 24: "Methods text",
         25: "Figure 2D", 26: "Figure 2 legend", 27: "Figure 2E", 29: "Figure 2F", 31: "Stories card", 32: "Stories heading band",
         33: "Stories heading", 34: "Figure 4 heading", 35: "Figure 4", 36: "Figure 4 legend", 37: "Figure 5 heading",
         38: "Figure 5", 39: "Figure 5 legend", 40: "Figure 6 heading", 41: "Figure 6", 42: "Figure 6 legend",
         46: "Figure 8 heading", 47: "Figure 8", 48: "Figure 8 legend", 54: "Figure 9 heading", 55: "Figure 9",
         57: "Figure 9 legend", 62: "Figure 3 heading", 63: "Figure 3", 64: "Figure 3 legend",
         72: "Acknowledgments (foot of the conclusions card)", 75: "References card", 76: "References band",
         77: "References heading", 78: "References text"}


# ================================================================== helpers
def new_id():
    NEXT_ID[0] += 1
    return NEXT_ID[0]


def place(i, x=None, y=None, w=None, h=None):
    x_ = el(i).find(".//a:xfrm", NS)
    o, s = x_.find("a:off", NS), x_.find("a:ext", NS)
    for node, k, v in ((o, "x", x), (o, "y", y), (s, "cx", w), (s, "cy", h)):
        if v is not None:
            node.set(k, E(v))


def th(i, est):
    """a text box's real text height: PowerPoint's own measure of the last build, else an estimate."""
    r_ = MEAS.get(i)
    return float(r_["text_height"]) if r_ else est


def _drop_media(rid):
    rel = rels.xpath("//pr:Relationship[@Id='%s']" % rid, namespaces=NS)[0]
    users = [r for r in rels.xpath("//pr:Relationship", namespaces=NS) if r.get("Target") == rel.get("Target")]
    path = os.path.normpath(os.path.join(W, "ppt", "slides", rel.get("Target")))
    return rel, users, path


TRIM = os.path.join(W, "_trim")
os.makedirs(TRIM, exist_ok=True)


def trimmed(png, pad=5):
    """the figure cropped to its ink (anything not white), a few pixels of margin kept."""
    im = Image.open(png)
    rgba = im.convert("RGBA")
    flat = Image.alpha_composite(Image.new("RGBA", im.size, (255, 255, 255, 255)), rgba).convert("RGB")
    a = np.asarray(flat)
    ys, xs = np.nonzero((a < 247).any(2))
    box = (max(int(xs.min()) - pad, 0), max(int(ys.min()) - pad, 0), min(int(xs.max()) + pad + 1, im.width), min(int(ys.max()) + pad + 1, im.height))
    out = os.path.join(TRIM, os.path.basename(png))
    im.crop(box).save(out, dpi=(DPI, DPI))
    return out


def _new_rel(target):
    ids = [int(r.get("Id")[3:]) for r in rels.getroot() if r.get("Id", "").startswith("rId")]
    rid = "rId%d" % (max(ids) + 1)
    etree.SubElement(rels.getroot(), "{%s}Relationship" % NS["pr"], Id=rid,
                     Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image", Target=target)
    return rid


def picture(i, png, x, y, trim=True):
    """place a figure at its own print size (300 px per inch); returns its (width, height) in inches."""
    src = trimmed(png) if trim else png
    pic = el(i)
    blip = pic.find(".//a:blip", NS)
    rel, users, old = _drop_media(blip.get("{%s}embed" % R))
    name = "image_fv2_" + os.path.basename(png)
    shutil.copy2(src, os.path.join(W, "ppt", "media", name))
    rel.set("Target", "../media/" + name)          # (every picture has its own relationship: clone() makes one)
    if len(users) == 1 and os.path.exists(old):    # the old image goes only if no other picture shows it
        os.remove(old)
    for s_ in pic.findall(".//a:srcRect", NS):
        s_.getparent().remove(s_)
    with Image.open(src) as im:
        w, h = im.width / DPI, im.height / DPI
    place(i, x, y, w, h)
    return w, h


def describe(i, text, name=None):
    c = el(i).find(".//p:cNvPr", NS)
    c.set("descr", text)
    if name:
        c.set("name", name)


def delete(i):
    e = el(i)
    blip = e.find(".//a:blip", NS)
    if blip is not None:
        rel, users, path = _drop_media(blip.get("{%s}embed" % R))
        rel.getparent().remove(rel)
        if len(users) == 1 and os.path.exists(path):
            os.remove(path)
    e.getparent().remove(e)


def clone(i, name):
    """a copy of shape i (its formatting and text) with a new id, right after it in the stacking order; a picture's copy
    shares its media until picture() gives it its own."""
    e = copy.deepcopy(el(i))
    nid = new_id()
    c = e.find(".//p:cNvPr", NS)
    c.set("id", str(nid))
    c.set("name", name)
    for ext in list(c):
        c.remove(ext)
    blip = e.find(".//a:blip", NS)
    if blip is not None:                           # its own relationship to the same image, so it can be swapped alone
        old = rels.xpath("//pr:Relationship[@Id='%s']" % blip.get("{%s}embed" % R), namespaces=NS)[0]
        blip.set("{%s}embed" % R, _new_rel(old.get("Target")))
    el(i).addnext(e)
    return nid


def rich(i, paras):
    """shape i's text replaced by `paras` (see TEXT): each run takes the shape's first run's formatting (size, colour,
    typeface) with its own flags on top, each paragraph the first paragraph's spacing."""
    body = el(i).find(".//p:txBody", NS)
    ps = body.findall("a:p", NS)
    ppr = ps[0].find("a:pPr", NS)
    rpr = ps[0].find("a:r/a:rPr", NS)
    end = ps[0].find("a:endParaRPr", NS)
    for p in ps:
        body.remove(p)
    for para in paras:
        p = etree.SubElement(body, "{%s}p" % A)
        if ppr is not None:
            p.append(copy.deepcopy(ppr))
        for text, flc in para:
            fl = flc.split("#", 1)[0]                  # the style flags; a color, if any, after "#"
            r = etree.SubElement(p, "{%s}r" % A)
            rp_ = copy.deepcopy(rpr)
            for k in ("b", "i", "baseline"):
                rp_.attrib.pop(k, None)
            if "b" in fl:
                rp_.set("b", "1")
            if "i" in fl:
                rp_.set("i", "1")
            if "_" in fl:
                rp_.set("baseline", "-25000")
            if "^" in fl:
                rp_.set("baseline", "30000")
            if "#" in flc:                             # fv5: a color of its own (a group's key in a legend)
                hexv = flc.split("#", 1)[1][:6]
                old_f = rp_.find("a:solidFill", NS)
                sf = etree.Element("{%s}solidFill" % A)
                etree.SubElement(sf, "{%s}srgbClr" % A, val=hexv)
                if old_f is not None:
                    old_f.addprevious(sf)
                    rp_.remove(old_f)
                else:
                    ln = rp_.find("a:ln", NS)
                    (ln.addnext(sf) if ln is not None else rp_.insert(0, sf))
            r.append(rp_)
            etree.SubElement(r, "{%s}t" % A).text = text
        if end is not None:
            p.append(copy.deepcopy(end))


def size(i, pt):
    for rp_ in el(i).iter("{%s}rPr" % A, "{%s}endParaRPr" % A):
        rp_.set("sz", str(int(round(pt * 100))))


def space_after(i, pt):
    for p in el(i).iter("{%s}pPr" % A):
        s_ = p.find("a:spcAft", NS)
        if s_ is None:
            s_ = etree.Element("{%s}spcAft" % A)
            p.insert(0, s_)
        for c in list(s_):
            s_.remove(c)
        etree.SubElement(s_, "{%s}spcPts" % A, val=str(int(pt * 100)))


def color(i, hexv):
    for rp_ in el(i).iter("{%s}rPr" % A):
        f = rp_.find("a:solidFill", NS)
        if f is not None:
            f.getparent().remove(f)
        sf = etree.Element("{%s}solidFill" % A)
        etree.SubElement(sf, "{%s}srgbClr" % A, val=hexv)
        rp_.insert(0, sf)


def _rpr(sz, hexv, bold=False, face=BODY, italic=False):
    return ('<a:rPr lang="en-US" sz="%d"%s%s dirty="0"><a:solidFill><a:srgbClr val="%s"/></a:solidFill>'
            '<a:latin typeface="%s"/><a:ea typeface="%s"/><a:cs typeface="%s"/></a:rPr>' %
            (int(sz * 100), ' b="1"' if bold else "", ' i="1"' if italic else "", hexv, face, BODY, BODY))


def add_shape(name, x, y, w, h, fill=None, geom="rect", radius=None, paras=None, anchor="ctr", algn="ctr", z_after=None, ins=0.0):
    """a new shape (a filled box, a text box, or both); paras = [[(text, size, colour, bold, italic[, face]), ...], ...]."""
    i = new_id()
    av = '<a:avLst><a:gd name="adj" fmla="val %d"/></a:avLst>' % radius if radius is not None else "<a:avLst/>"
    fill_x = '<a:solidFill><a:srgbClr val="%s"/></a:solidFill>' % fill if fill else "<a:noFill/>"
    body = ""
    for para in (paras or [[]]):
        runs = "".join("<a:r>%s<a:t>%s</a:t></a:r>" % (_rpr(q[1], q[2], q[3], q[5] if len(q) > 5 else BODY, q[4]),
                                                     (q[0].replace("&", "&amp;").replace("<", "&lt;"))) for q in para)
        body += '<a:p><a:pPr marL="0" indent="0" algn="%s"><a:buNone/></a:pPr>%s</a:p>' % (algn, runs)
    xml = ('<p:sp xmlns:p="%s" xmlns:a="%s" xmlns:r="%s"><p:nvSpPr><p:cNvPr id="%d" name="%s"/><p:cNvSpPr%s/><p:nvPr/></p:nvSpPr>'
           '<p:spPr><a:xfrm><a:off x="%s" y="%s"/><a:ext cx="%s" cy="%s"/></a:xfrm><a:prstGeom prst="%s">%s</a:prstGeom>%s<a:ln><a:noFill/></a:ln></p:spPr>'
           '<p:txBody><a:bodyPr wrap="square" lIns="%s" tIns="0" rIns="%s" bIns="0" rtlCol="0" anchor="%s"/><a:lstStyle/>%s</p:txBody></p:sp>'
           % (Pn, A, R, i, name, ' txBox="1"' if not fill else "", E(x), E(y), E(w), E(h), geom, av, fill_x, E(ins), E(ins), anchor, body))
    node = etree.fromstring(xml)
    if z_after is not None:
        el(z_after).addnext(node)
    else:
        TREE.append(node)
    return i


def add_picture(name, png, x, y, w, z_after=None):
    i = new_id()
    media = "image_fv2_" + os.path.basename(png)
    shutil.copy2(png, os.path.join(W, "ppt", "media", media))
    rid = _new_rel("../media/" + media)
    with Image.open(png) as im:
        h = w * im.height / im.width
    xml = ('<p:pic xmlns:p="%s" xmlns:a="%s" xmlns:r="%s"><p:nvPicPr><p:cNvPr id="%d" name="%s" descr="%s"/><p:cNvPicPr><a:picLocks noChangeAspect="1"/>'
           '</p:cNvPicPr><p:nvPr/></p:nvPicPr><p:blipFill><a:blip r:embed="%s"/><a:stretch><a:fillRect/></a:stretch></p:blipFill>'
           '<p:spPr><a:xfrm><a:off x="%s" y="%s"/><a:ext cx="%s" cy="%s"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:pic>'
           % (Pn, A, R, i, name, name, rid, E(x), E(y), E(w), E(h)))
    node = etree.fromstring(xml)
    (el(z_after).addnext(node) if z_after is not None else TREE.append(node))
    return i, h


def heading(i, x, y, w, sz, badge):
    """a major heading: the finding in the poster's green, and before it the figure's number in a UVM-gold badge centred
    on the heading's capitals. Returns the heading's height (measured)."""
    color(i, GREEN)
    size(i, sz)
    bw = 0.13                                   # fv4: an unnumbered gold bar beside the heading (the number is in the legend)
    h = th(i, 0.43 * sz / 26.0)
    add_shape("Figure %s accent" % badge, x, y + 0.04, bw, h - 0.04, fill=GOLD, geom="roundRect", radius=50000, z_after=i)
    place(i, x + bw + 0.2, y, w - bw - 0.2, h + 0.02)
    return h


def break_after(i, marker):
    """a line break right after `marker` in shape i's text, so a two-line heading breaks where its sense does."""
    for r in el(i).xpath(".//a:r", namespaces=NS):
        t_ = r.find("a:t", NS)
        if t_.text and marker in t_.text:
            a, b = t_.text.split(marker, 1)
            t_.text = a + marker.rstrip()
            r2 = copy.deepcopy(r)
            r2.find("a:t", NS).text = b.lstrip()
            br = etree.Element("{%s}br" % A)
            rp2 = r.find("a:rPr", NS)
            if rp2 is not None:
                br.append(copy.deepcopy(rp2))
            r.addnext(br)
            br.addnext(r2)
            return
    raise KeyError(marker)


def card(ids, y, h, band=BAND):
    """a card (its box, heading band and heading) from y, h tall, its band `band` tall."""
    box, bnd, head = ids
    place(box, y=y, h=h)
    place(bnd, y=y, h=band)
    place(head, y=y, h=band)


DIV = "D5DBE2"


def divider(x0, y0, x1, y1, over, name="Divider", wpt=1.25):
    t_ = wpt / 72.0
    if abs(y1 - y0) < 1e-9:
        return add_shape(name, x0, y0 - t_ / 2, x1 - x0, t_, fill=DIV, z_after=over)
    return add_shape(name, x0 - t_ / 2, y0, t_, y1 - y0, fill=DIV, z_after=over)


P = lambda n: os.path.join(PNG, n)   # noqa: E731
log = []

# ================================================================== the text, the new boxes, the names
for i_, paras_ in TEXT.items():
    rich(i_, paras_)
ST4_H = clone(40, "Figure 7 heading")
rich(ST4_H, ST4_HEAD)
ST4_P = clone(41, "Figure 7")
ST4_L = clone(42, "Figure 7 legend")
rich(ST4_L, ST4_LEG)
BADGE[ST4_H] = "7"
for i_, n_ in NAMES.items():
    el(i_).find(".//p:cNvPr", NS).set("name", n_)
delete(16)                                   # one legend per figure: the circuit's own caption is now in Figure 1's
delete(23)                                   # the laminar recording is part of Figure 2A-C
delete(28); delete(30)                       # their words are in the methods text and Figure 2's legend

# ================================================================== type: Aptos everywhere, Aptos Display for the big lines
HEADS = {6, 11, 21, 33, 45, 51, 61, 67, 71, 77}
for e_ in t.iter("{%s}latin" % A, "{%s}ea" % A, "{%s}cs" % A):
    if e_.get("typeface") == "Calibri":
        e_.set("typeface", BODY)
        for k in ("pitchFamily", "charset"):
            e_.attrib.pop(k, None)
for i in HEADS:
    for e_ in el(i).iter("{%s}latin" % A):
        e_.set("typeface", HEAD)
th_dir = os.path.join(W, "ppt", "theme")
for f in os.listdir(th_dir):
    p_ = os.path.join(th_dir, f)
    s_ = open(p_, encoding="utf8").read()
    s_ = re.sub(r'(<a:(?:major|minor)Font>\s*<a:latin typeface=")[^"]*(")', lambda m: m.group(1) + (HEAD if "major" in m.group(0) else BODY) + m.group(2), s_)
    open(p_, "w", encoding="utf8").write(s_)
for i in (11, 21, 33, 45, 51, 61, 67):
    size(i, 38)
for i in (71, 77):
    size(i, 28)

# ================================================================== banner: shorter, the text block centred in it
place(2, 0, 0, 48.0, HB)
LH = 1.56
w3, w4 = LH * 3.5 / (3.5 * 2.33 / 5.0), LH * 3.35 / (3.35 * 2.55 / 5.2)
place(3, 0.6, (HB - LH) / 2, w3, LH)
place(4, 0.6 + w3 + 0.32, (HB - LH) / 2, w4, LH)
UW = 6.0
place(5, 48.0 - 0.6 - UW, (HB - UW * 1.54 / 7.9) / 2, UW, UW * 1.54 / 7.9)
size(6, float(os.environ.get("TITLE_PT", "43"))); size(7, 24); size(8, 17)   # fv9: the title on one line
# fv5: the authors, in the user's order (fv4: Rain Younger second; on v4 the user moved Dylan H. Marchand third), with the
# lab members who curated events, ran active place avoidance and did surgery (Jarvis curation counts and the Lab Operations
# sheet, 2026-11-30), full names from the lab's mail. Each name is a run in the first run's style, its affiliation a
# superscript run in the second's. One line at 22 pt (24 pt runs past the banner's text block).
AUTHORS = [("Shahriar Tafti", "1,2"), ("Rain Younger", "1,2"), ("Dylan H. Marchand", "1,2"), ("Angelina Woychosky", "1"),
           ("Eli Rachimi", "1"), ("Isabella Piatek", "1"), ("Maddie Massad", "1"), ("Aggie Krempasky", "1"),
           ("Avery Sullenberger", "1"), ("Samara Sahagian", "1"), ("Sylvia Clouse", "1"), ("Matthew C. Weston", "3"),
           ("Jeremy M. Barry", "1")]
_ap = el(7).findall(".//a:p", NS)[0]
_ar = _ap.findall("a:r", NS)
_rn, _rs = copy.deepcopy(_ar[0]), copy.deepcopy(_ar[1])
for r_ in _ar:
    _ap.remove(r_)
_end = _ap.find("a:endParaRPr", NS)
for k_, (nm_, aff_) in enumerate(AUTHORS):
    for tmpl, txt in ((_rn, (", " if k_ else "") + nm_), (_rs, aff_)):
        r_ = copy.deepcopy(tmpl)
        r_.find("a:t", NS).text = txt
        (_end.addprevious(r_) if _end is not None else _ap.append(r_))
size(7, 22)
aff = el(8)
ps = aff.findall(".//a:p", NS)
spacer = copy.deepcopy(ps[0].findall("a:r", NS)[1]); spacer.find("a:t", NS).text = "      "
ps[0].append(spacer)
for r_ in ps[1].findall("a:r", NS):
    ps[0].append(r_)
e1 = ps[0].find("a:endParaRPr", NS)
if e1 is not None:
    ps[0].remove(e1); ps[0].append(e1)
ps[1].getparent().remove(ps[1])
if len(ps) > 2:
    sp2 = copy.deepcopy(spacer)
    ps[0].insert(len(ps[0]) - (1 if ps[0].find("a:endParaRPr", NS) is not None else 0), sp2)
    for r_ in ps[2].findall("a:r", NS):
        ps[0].insert(len(ps[0]) - (1 if ps[0].find("a:endParaRPr", NS) is not None else 0), r_)
    ps[2].getparent().remove(ps[2])
XL_T = 0.6 + w3 + 0.32 + w4 + 0.35
XR_T = 48.0 - 0.6 - UW - 0.35
h6, h7, h8 = th(6, 2.0), th(7, 0.4), th(8, 0.26)
G_T1, G_T2 = 0.3, 0.2                                 # fv9: the names and institutions given room
block = h6 + G_T1 + h7 + G_T2 + h8
yh = (HB - block) / 2
place(6, XL_T, yh, XR_T - XL_T, h6)
place(7, XL_T, yh + h6 + G_T1, XR_T - XL_T, h7)
place(8, XL_T, yh + h6 + G_T1 + h7 + G_T2, XR_T - XL_T, h8)
log.append(("banner / text block", (HB, block)))

# ================================================================== column 1: introduction (Figure 1)
y = TOP + BAND + PAD_TOP
size(12, 20)
space_after(12, 5)
h12 = th(12, 2.0)
place(12, L1, y, R1 - L1, h12 + 0.02)
y += h12 + G_TEXT
YF = y
wf, hf = picture(13, P("I_fI.png"), L1, YF)
describe(13, "SST- and PV-type interneurons' firing against current, Het and Hom against their own WT")
wc, hc = picture(15, P("I_gate.png"), R1 - 6.05, YF)
XC = R1 - wc
place(15, x=XC)
describe(15, "The dentate gyrus at AP -1.9 mm with granule cells in both blades, PV basket cells at the granule layers, a hilar "
             "SST cell with its axon in the outer molecular layer, and the lateral and medial entorhinal inputs")
size(18, 22)                                           # fv6: 24 -> 22 pt, room for Figure 1B's CA1
h18 = th(18, 2.4)
HYP_PAD = 0.24
row_end = max(YF + hf, YF + hc + 0.3 + h18 + 2 * HYP_PAD)
hyp_top = YF + hc + 0.3                                # the hypothesis fills the rest of the column, its text centred in it
hyp_h = row_end - hyp_top
place(17, XC, hyp_top, wc, hyp_h)
place(18, XC + 0.26, hyp_top + (hyp_h - h18) / 2, wc - 0.52, h18 + 0.02)
size(14, LEG_PT)
h14 = th(14, 1.2)
place(14, L1, row_end + G_CAP + 0.06, R1 - L1, h14 + 0.02)
INTRO_END = row_end + G_CAP + 0.06 + h14 + PAD_BOTTOM
card((9, 10, 11), TOP, INTRO_END - TOP)
divider((L1 + wf + XC) / 2, YF, (L1 + wf + XC) / 2, row_end, 9, "Divider: 1A | 1B")
log += [("I_fI", (wf, hf)), ("I_gate", (wc, hc)), ("intro row ends (f-I, gate+hyp)", (YF + hf, YF + hc + 0.3 + hyp_h)),
        ("intro card ends", INTRO_END)]

# ================================================================== column 1: methods (Figure 2)
TOPM = INTRO_END + G_CARD
y = TOPM + BAND + PAD_TOP
size(24, 16.5)
space_after(24, 5)
h24 = th(24, 2.2)
we, he = picture(25, P("M_events.png"), L1, 0)
wh, hh = picture(27, P("M_histology.png"), L1, 0)
wa, ha = picture(29, P("M_arena.png"), L1, 0)
# fv4: 2D gets the room; 2E and 2F shrink to a narrow column beside it
WR = 2.3
s_r = WR / max(wh, wa)
wh, hh, wa, ha = wh * s_r, hh * s_r, wa * s_r, ha * s_r
place(27, w=wh, h=hh); place(29, w=wa, h=ha)
# fv6 (the user, on 2F: "Move this picture up, and then add the old IRL picture below it"): the tracking camera's view of the
# arena (the NBH'25 poster's Fig. 6A, draft1's arena.png) under the drawing, all three in the column beside 2D
PHOTO = clone(29, "Figure 2F photo")
wp, hp = picture(PHOTO, P("M_arena_photo.png"), L1, 0, trim=False)
wp, hp = WR, hp * WR / wp
place(PHOTO, w=wp, h=hp)
describe(PHOTO, "The rotating arena seen by the tracking camera: the floor's rotation, the shock zone and a mouse's path")
s_e = (R1 - L1 - 0.5 - WR) / we
we, he = we * s_e, he * s_e
place(25, w=we, h=he)
w1, h1 = picture(22, P("M_record.png"), L1, 0)
size(26, LEG_PT)
h26 = th(26, 1.8)
row2_h = max(he, hh + 0.22 + ha + 0.18 + hp)
# the card runs to the poster's bottom margin: what the column leaves over is shared out between the text and the first
# row of figures, the two rows, and the second row and the legend (each at least the grid's own)
G_T, G_R, G_L = G_TEXT + 0.04, 0.36, G_CAP + 0.06
need = h24 + G_T + h1 + G_R + row2_h + G_L + h26
free = max(0.0, (BOTTOM - PAD_BOTTOM) - y - need)
G_T, G_R2, G_L = G_T + free * 0.3, G_R + free * 0.45, G_L + free * 0.25
place(24, L1, y, R1 - L1, h24 + 0.02)
y += h24 + G_T
place(22, L1, y)
describe(22, "The head-fixed mouse with the probe, the probe's track in the hippocampus, and the 64 traces by layer")
y_r1 = y + h1
y2 = y_r1 + G_R2
place(25, L1, y2)
XR2 = R1 - max(wh, wa)
place(27, XR2, y2)
place(29, XR2, y2 + hh + 0.22)
place(PHOTO, XR2 + (max(wh, wa) - wp) / 2, y2 + row2_h - hp)        # (2E above, then 2F's drawing, its photo at 2D's foot)
leg_y = y2 + row2_h + G_L
place(26, L1, leg_y, R1 - L1, h26 + 0.02)
METH_END = leg_y + h26 + PAD_BOTTOM
card((19, 20, 21), TOPM, METH_END - TOPM)
divider(L1, y_r1 + G_R2 / 2, R1, y_r1 + G_R2 / 2, 19, "Divider: 2A-C | 2D-F")
divider((L1 + we + XR2) / 2, y2, (L1 + we + XR2) / 2, y2 + row2_h, 19, "Divider: 2D | 2E-F")
log += [("M_record", (w1, h1)), ("M_events", (we, he)), ("2E + 2F + photo stacked", (hh + 0.22 + ha + 0.18 + hp, row2_h)), ("methods gap", G_R2),
        ("methods card ends (<= 35.5)", METH_END)]

# ================================================================== column 2: behavior (Figure 3)
y = TOP + BAND + PAD_TOP
hA = heading(62, L2, y, R2 - L2, 26, BADGE[62])
y += hA + G_HEAD
wA, hA_ = picture(63, P("A_behavior.png"), L2, y)
y += hA_ + G_CAP
size(64, LEG_PT)
h64 = th(64, 1.0)
place(64, L2, y, R2 - L2, h64 + 0.02)
BEH_END = y + h64 + PAD_BOTTOM
card((59, 60, 61), TOP, BEH_END - TOP)

# ================================================================== column 2: the dentate spike stories (Figures 4-7)
TOPD = BEH_END + G_CARD
y = TOPD + BAND + PAD_TOP
STORY = [(34, 35, 36, "B_story1.png", "Figure 4: where the dentate spike's sink lands, by genotype"),
         (37, 38, 39, "C_story2.png", "Figure 5: power around the dentate spike, by genotype"),
         (40, 41, 42, "D_story3.png", "Figure 6: dentate spike half-width, amplitude and fast power, by genotype"),
         (ST4_H, ST4_P, ST4_L, "E_story4.png", "Figure 7: borderline events against dentate spikes and IEDs, by genotype")]
ys_div = []
for k_, (hid, pid, cid, png, alt) in enumerate(STORY):
    if k_:
        ys_div.append(y - G_SECTION / 2)
    hS = heading(hid, L2, y, R2 - L2, 26, BADGE[hid])
    y += hS + G_HEAD
    wS, hS_ = picture(pid, P(png), L2, y)
    describe(pid, alt)
    y += hS_ + G_CAP
    size(cid, LEG_PT)
    hc_ = th(cid, 0.75)
    place(cid, L2, y, R2 - L2, hc_ + 0.02)
    y += hc_ + G_SECTION
    log.append(("Figure %d: figure, legend" % (k_ + 4), (hS_, hc_)))
DIS_END = y - G_SECTION + PAD_BOTTOM
card((31, 32, 33), TOPD, DIS_END - TOPD)
for k_, yd in enumerate(ys_div):
    divider(L2, yd, R2, yd, 31, "Divider: Figure %d | Figure %d" % (k_ + 4, k_ + 5))

# ================================================================== column 2: the references, across the column
# fv5: the acknowledgments grew (the lab members who helped) and column 2 had no room for them and for the stories' figures
# to breathe; they moved to column 3, beside the funding they belong with, and the references take the column's foot alone
TOPA = DIS_END + G_CARD
size(78, float(os.environ.get("REF_PT", "15.5")))     # fv8: three columns across the column, larger
for p_ in el(78).findall(".//a:p", NS):
    pp_ = p_.find("a:pPr", NS)
    if pp_ is None:
        pp_ = etree.Element("{%s}pPr" % A)
        p_.insert(0, pp_)
    for old in pp_.findall("a:tabLst", NS):
        pp_.remove(old)
    tl = etree.Element("{%s}tabLst" % A)
    for x_ in REF_TABS:
        etree.SubElement(tl, "{%s}tab" % A, pos=E(x_), algn="l")
    kids = [c.tag.split("}")[1] for c in pp_]
    k_ = next((n for n, t_ in enumerate(kids) if t_ in ("defRPr", "extLst")), len(kids))   # tabLst before defRPr
    pp_.insert(k_, tl)
h78 = th(78, 0.6)
REF_H = BOTTOM - TOPA
place(75, 15.5, TOPA, 15.8, REF_H)
RB = 0.5                                             # fv8: a slimmer band here, the room to the three lines of references
place(76, 15.5, TOPA, 15.8, RB)
place(77, 15.9, TOPA, 15.0, RB)
place(78, L2, TOPA + RB + (REF_H - RB - h78) / 2, R2 - L2, h78 + 0.02)
delete(74); delete(73)
delete(69); delete(70); delete(71)                   # the acknowledgments' own card in column 2
log += [("stories card ends", DIS_END), ("references card: tall / needs", (REF_H, h78 + RB + 0.2))]

# ================================================================== column 3: seizure (Figure 8)
y = TOP + BAND + PAD_TOP
# (fv6: the heading is one line, the user: "this can just be 1 line and save space for the diagram")
hE = heading(46, L3, y, R3 - L3, 26, BADGE[46])
y += hE + G_HEAD
wE, hE_ = picture(47, P("E_seizure.png"), L3, y)
y += hE_ + G_CAP
size(48, LEG_PT)
h48 = th(48, 1.5)
place(48, L3, y, R3 - L3, h48 + 0.02)
SEZ_END = y + h48 + PAD_BOTTOM
card((43, 44, 45), TOP, SEZ_END - TOP)
# ================================================================== column 3: optogenetics (Figure 9)
TOPO = SEZ_END + G_CARD
delete(52); delete(53)                                      # the "2024 example" tag: the user deleted it on the JeremyDraft
y = TOPO + BAND + PAD_TOP
hF = heading(54, L3, y, R3 - L3, 26, BADGE[54])
y += hF + G_HEAD
wF, hF_ = picture(55, P("F_opto.png"), L3, y)
delete(83)
delete(56)
delete(58)
y += hF_ + G_CAP
size(57, LEG_PT)
h57 = th(57, 1.0)
place(57, L3, y, R3 - L3, h57 + 0.02)
OPTO_END = y + h57 + PAD_BOTTOM
card((49, 50, 51), TOPO, OPTO_END - TOPO)
# ================================================================== column 3: conclusions, then funding at the foot
# fv6 (the user, on v5's funding strip: "Too much wasted space here. Figure it out."; "Take out the PTEN RESEARCH Grant since
# this is not PTEN. Replace it with Jarvis HOPE Endowment for Epilepsy Research and the logo"): no strip; the card runs to the
# poster's foot and ends with the acknowledgments and one funding line (the NIH and HOPE logos beside their names)
TOPC = OPTO_END + G_CARD
CON_END = BOTTOM
card((65, 66, 67), TOPC, CON_END - TOPC, band=BAND)
CSZ = float(os.environ.get("CONCL_PT", "22"))               # fv6: back to 22 (the strip's room)
size(68, CSZ)
space_after(68, 5)
h68 = th(68, 2.8)
size(72, LEG_PT)
h72 = th(72, 0.8)
FROW = 0.8                                                 # the funding line's height (its logos)
avail = CON_END - (TOPC + BAND)
spare_c = avail - h68 - h72 - 0.24 - 0.14 - FROW
s3 = max(0.0, spare_c) / 3.0
y68 = TOPC + BAND + s3
place(68, L3, y68, R3 - L3, h68 + 0.02)
ydv = y68 + h68 + s3 / 2.0 + 0.12
divider(L3, ydv, R3, ydv, 65, "Divider: conclusions | acknowledgments")
y72 = ydv + 0.12 + s3 / 2.0
place(72, L3, y72, R3 - L3, h72 + 0.02)
yf = y72 + h72 + 0.14                                       # the funding line
# fv11 (the user: "make the funding here a bit nicer looking"): a soft rounded panel, the word FUNDING, and two matched
# groups, each a logo beside a bold name over its detail
SOFT_T = "5F6B7A"
x0 = L3 + 0.3
add_shape("Funding label", x0, yf, 1.6, FROW, paras=[[("FUNDING", 15, GREEN, True, False, HEAD)]], algn="l", anchor="ctr", z_after=72)
with Image.open(P("logo_nih_color.png")) as im_:
    nih_w = 0.46 * im_.width / im_.height
xg = L3 + 2.0
add_picture("NIH logo", P("logo_nih_color.png"), xg, yf + (FROW - 0.46) / 2, nih_w, z_after=72)
add_shape("NIH grants", xg + nih_w + 0.18, yf, 5.0, FROW, paras=[[("National Institutes of Health", LEG_PT, INK, True, False)],
          [("R21-NS133670-02  ·  R01-MH134787-02", LEG_PT - 1, SOFT_T, False, False)]], algn="l", anchor="ctr", z_after=72)
with Image.open(P("logo_hope_green.png")) as im_:
    hope_w = 0.56 * im_.width / im_.height
xh = L3 + 8.6
add_picture("Jarvis HOPE Endowment logo", P("logo_hope_green.png"), xh, yf + (FROW - 0.56) / 2, hope_w, z_after=72)
add_shape("Jarvis HOPE Endowment", xh + hope_w + 0.18, yf, R3 - (xh + hope_w + 0.18), FROW,
          paras=[[("Jarvis HOPE Endowment", LEG_PT, INK, True, False)], [("for Epilepsy Research", LEG_PT - 1, SOFT_T, False, False)]],
          algn="l", anchor="ctr", z_after=72)
add_shape("Funding panel", L3, yf, R3 - L3, FROW, fill="EEF3F0", geom="roundRect", radius=12000, z_after=72)   # last: behind
log.append(("conclusions + acknowledgments + funding: room / spare", (avail, spare_c)))
log += [("seizure card ends", SEZ_END), ("opto card ends", OPTO_END), ("conclusions: room / text", (avail, h68))]

# ================================================================== the colored dots in the text: smaller, centred (fv6)
for r_ in t.iter("{%s}r" % A):
    t_ = r_.find("a:t", NS)
    rp_ = r_.find("a:rPr", NS)
    if t_ is not None and t_.text == DOT and rp_ is not None and rp_.get("sz"):
        rp_.set("sz", str(int(round(int(rp_.get("sz")) * 0.8))))     # (no baseline shift: PowerPoint shrinks a raised run again)

# ================================================================== the presenter's notes (fv5)
_np = os.path.join(W, "ppt", "notesSlides", "notesSlide1.xml")
if os.path.exists(_np):
    _nt = etree.parse(_np)
    _body = [s_ for s_ in _nt.iter("{%s}sp" % Pn) if s_.find(".//p:ph[@type='body']", NS) is not None][0].find("p:txBody", NS)
    for p_ in _body.findall("a:p", NS):
        _body.remove(p_)
    for lead, txt in NOTES:
        txt = txt.replace("{AMPBAND_NOTE}", AMPBAND_NOTE)
        p_ = etree.SubElement(_body, "{%s}p" % A)
        for words, bold in ((lead, True), (txt, False)):
            r_ = etree.SubElement(p_, "{%s}r" % A)
            rp_ = etree.SubElement(r_, "{%s}rPr" % A, lang="en-US", dirty="0")
            if bold:
                rp_.set("b", "1")
            etree.SubElement(r_, "{%s}t" % A).text = words
    _nt.write(_np, xml_declaration=True, encoding="UTF-8", standalone=True)

t.write(sp, xml_declaration=True, encoding="UTF-8", standalone=True)
rels.write(rp, xml_declaration=True, encoding="UTF-8", standalone=True)
shutil.rmtree(TRIM)
if os.path.exists(OUT):
    os.remove(OUT)
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    z.write(os.path.join(W, "[Content_Types].xml"), "[Content_Types].xml")
    for root, _d, fs in os.walk(W):
        for f in fs:
            a_ = os.path.relpath(os.path.join(root, f), W).replace(os.sep, "/")
            if a_ != "[Content_Types].xml":
                z.write(os.path.join(root, f), a_)
shutil.rmtree(W)
for n, hv in log:
    print("%-34s %s" % (n, ("(%.2f, %.2f)" % hv) if isinstance(hv, tuple) else "%.2f" % hv))
print("measured text from", sys.argv[4] if len(sys.argv) > 4 else "(none: estimates)", "| wrote", OUT)
