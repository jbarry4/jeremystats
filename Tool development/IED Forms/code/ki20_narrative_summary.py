"""WHAT SETS UP AN IED: the narrative of 12-21 to 12-22, with the pages kept for it.

  python ki21_keep_snapshot.py      (first: freezes the data + writes the manifest this summary lists)
  python ki20_narrative_summary.py  -> Menus, etc/IED_State_121826/IED_Narrative_Summary_1222.pdf

Pages: 1 the story; 2 the kept pages and the follow-ups set aside; 3-8 the six kept pages, copied as vectors from their
reports (stamped "Kept page n of 8"); 1 the story; 2 the index; 3 the saved data and metadata; 4-11 the eight kept
pages. (v6 page 4f, "why the cells add nothing", was removed from the summary on 12-22 at the user's request.)
"""
import json
import os
import sys

import fitz
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402

sys.path.insert(0, r"c:\Users\Z390\Desktop\jeremystats\Tool development\ICA\DS Signatures\code")
import bat_fig as F_  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
OUT = r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\PTEN POSTER\Menus, etc\IED_State_121826"
MAN = json.load(open(os.path.join(DATA, "KEEP_narrative_1222", "KEEP_MANIFEST.json"), encoding="utf-8"))
WHY = json.load(open(os.path.join(DATA, "ki_why.json")))
NK = len(MAN["kept_pages"])
plt.rcParams.update({"font.family": "Arial", "pdf.fonttype": 42})
F_.FOOTER = ("What sets up an IED \u00b7 the narrative, 12-21 to 12-22 \u00b7 7 WT and 5 IED+ recordings \u00b7 "
             "exploratory, P values uncorrected \u00b7 2026-12-22")
INK, SOFT, KEEPC, LUMP = F_.INK, F_.SOFT, "#b2245a", "#b2245a"
TMP = os.path.join(OUT, "_summary_text_pages.pdf")


def put(fig, x, y, txt, w, size=6.4, color=INK, weight="normal"):
    return F_.put(fig, x, y, txt, w, size=size, color=color, weight=weight)


def block(fig, y, head, tag, body, w=7.5):
    put(fig, 0.5, y, head, 5.9, size=7.0, weight="bold")
    if tag:
        put(fig, 6.45, y + 0.01, tag, 1.55, size=6.0, color=KEEPC, weight="bold")
    y += 0.2
    for b in body:
        put(fig, 0.6, y, "\u2022", 0.1, size=6.3, color=SOFT)
        h = put(fig, 0.75, y, b, w - 0.25, size=6.3, color="#374151")
        y += max(h, 0.11) + 0.05
    return y + 0.1


tp = PdfPages(TMP)
# ================================================================================================================ p1
fig, y = F_.page("What sets up an IED, as it stands after two days: an amplifying circuit, a dentate a little more "
                 "active in the last second, an upper blade firing fast in the last 130 ms, and a current whose size "
                 "sets the odds", "THE NARRATIVE \u00b7 12-21 TO 12-22", 1)
y += 0.05
put(fig, 0.5, y, "The question: the same entorhinal input (the two DS2 sinks) sometimes gives a dentate spike (DS) and "
    "sometimes an IED or a BT (borderline transient) in the 5 IED+ mice (m13, m28, m3, m5, m34; 151 IEDs, 174 BTs, "
    "1,677 DSs), and almost never in the 7 WT mice (1,857 DSs). What has to be true for an event to become an IED? "
    "Pages 4 to 11 of this file are the eight pages we keep for the story (two of them amended on 12-22); "
    "the text below says what each one shows.",
    7.5, size=6.4, color="#374151")
y += 0.62
y = block(fig, y, "1  The circuit amplifies, in every IED+ mouse and in no WT mouse", "Kept page 1", [
    "At the same sink, the dentate spikes of every IED+ mouse carry more fast power (250\u2013475 Hz) than any WT mouse's: "
    "\u00d72.5\u2013\u00d74.1 the median WT mouse at the upper blade (WT \u00d70.6\u2013\u00d71.4), \u00d71.8\u2013\u00d74.5 at "
    "the lower blade (WT \u00d70.7\u2013\u00d71.6). Complete separation at both blades (exact Mann\u2013Whitney, 7 against "
    "5, P 0.0025); the mice rank the same at the two blades (r 0.96).",
    "This is the mouse-level answer to \"why never in WT\". The gap is narrower at the lower blade (m34 \u00d71.8 against "
    "WT m2 \u00d71.6)."])
y = block(fig, y, "2  The moment: the upper blade is already firing fast (amended 12-22)", "Kept pages 2 and 3", [
    "Against a DS of its own mouse with the same two sinks, the upper blade's 100\u2013220 Hz activity over 130\u201330 ms "
    "is up before an IED or BT in all five IED+ mice (P 5e-05). Interneurons, bursts and dentate firing rise too, but "
    "in 4/5 mice (m28 goes the other way), mostly in the last second and mostly before BTs; page 2 now says so (its "
    "title and a note were amended on 12-22).",
    "Without partners (page 3, IEDs alone): current AUC 0.71, fast activity 0.67, cell activity 0.59; current + fast "
    "0.74, and adding cell activity leaves it at 0.74."])
y = block(fig, y, "3  The current sets the odds, most when both sinks are big", "Kept page 4", [
    "104 of the 151 IEDs (69%) and 109 of the 174 BTs fall where both sinks are above the mouse's median DS; there 24% of "
    "events are an IED or BT, against 15% (upper only), 11% (lower only) and 10% (both small). The two sinks interact "
    "(P 9e-12): the lower sink counts most when the upper one is big too.",
    "As a single predictor the upper sink is as good as any combination (within-mouse AUC 0.71; both together 0.70). "
    "23% of IEDs + BTs ride a current smaller than the mouse's typical DS, so the current is not the whole story."])
y = block(fig, y, "4  Small currents land on an upper blade already firing fast", "Kept pages 5 and 6", [
    "The 75 small-current IEDs + BTs (34 IEDs, 41 BTs) have the same two sinks, in the same place, as DSs of the same "
    "size (CSD profile r 0.94). What differs is timing: the upper blade's 100\u2013220 Hz activity is up from about "
    "130 ms before the peak (130\u201330 ms: 5/5 mice, P 0.002); nothing differs from 1 s to 130 ms before, and the last "
    "30 ms belong to the event itself. The lower blade: 4/5 mice, P 0.053.",
    "Mouse by mouse, the share of small-current events that are an IED or BT about doubles in the fastest third of "
    "upper-blade activity (7% to 14%, 4/5 mice; the state index 6% to 15%, 5/5). WT DSs pass through equally fast "
    "moments and make no IEDs: the moment matters only in a circuit that amplifies."])
y = block(fig, y, "5  Not two kinds of IED", "Kept page 7", [
    "Where both sinks are small (29 IEDs, mostly m13 and m28) the same upper-blade fast activity predicts an IED as "
    "strongly as where both are big (pooled AUC 0.66 against 0.62); no measure works differently in the two quadrants "
    "(interaction P \u2265 0.37). Weak-input IEDs are rarer (4% of events against 12%) because the current is small, "
    "not because they are a different event."])
y = block(fig, y, "6  The dentate fires a little more in the last second (the key finding of 12-22)", "Kept page 8", [
    "Pooled over all events, the dentate units' firing before IEDs + BTs rises above that before IED+ DSs from 0.91 to "
    "0.26 s before the peak (cluster permutation P 0.0005), and the IEDs + BTs' curve skips the 2\u20130.8 s dip. "
    "Before WT DSs the firing sits higher than before IED+ DSs from 3 to 1.3 s before (P 0.0005) and its late rise "
    "starts later (0.65 s against 0.93 s before). The up-and-down before IEDs alone was sampling: with BTs added it "
    "is gone (wiggle and phase tests, P 0.34 and 0.96).",
    "Caveat: pooled WT-against-IED+ P values treat about 3,500 events from 12 mice as independent."])
y = block(fig, y, "7  Event by event against pooled: open", "", [
    "The firing rise is real in the average of hundreds of events but small per event (effect size d 0.22, about a "
    "fifth of an SD): firing alone separates IEDs + BTs from DSs at AUC 0.55 pooled, 0.50 within mouse. Measuring it "
    "better from single units does not help (every unit class lifts by the same d 0.22\u20130.23; synchrony nothing; a "
    "model of every unit 0.51; recruitment of quiet units is the rate re-expressed).",
    "Open: in the pooled view the late epoch (0.9 to 0.3 s before) is where IED+ DSs and WT DSs ride suppressed "
    "firing and IEDs + BTs do not, so the cortical current arrives on a dentate that is already active. Event by event "
    "that shift is small against the noise of about 50 sorted units. How the late epoch and the upper blade's fast "
    "activity relate, and whether a narrower 300\u2013500 ms epoch carries more, is the next question."])
put(fig, 0.5, y + 0.02, "One recipe: a circuit that amplifies (every IED+ mouse, no WT mouse), a dentate firing a little "
    "more for the last second, an upper blade firing fast in the last 130 ms, and a current whose size sets the odds. "
    "Exploratory throughout: 5 IED+ and 7 WT mice, raw P values.", 7.5, size=6.9, color=LUMP, weight="bold")
tp.savefig(fig)
plt.close(fig)

# ================================================================================================================ p2
fig, y = F_.page("What we keep, and where it lives: eight pages for the story, four follow-ups recorded but set aside",
                 "THE NARRATIVE \u00b7 INDEX", 2)
y += 0.1
put(fig, 0.5, y, "Kept pages (pages 4 to 11 of this file, copied unchanged from their reports)", 7.5, size=7.0,
    weight="bold")
y += 0.24
cx = [0.5, 0.85, 3.3, 5.45]
for c_, h_ in zip(cx, ["#", "page", "from", "built by \u00b7 reads"]):
    put(fig, c_, y, h_, 2.4, size=5.8, weight="bold")
y += 0.2
BUILT = {"the circuit": "ki11/ki23 \u00b7 ki_v5.json, v5_curves.npz",
         "the moment, amended 12-22": "ki23_v6_report.py \u00b7 ki_final.json, ki_v2.json, *_traces.npz",
         "the current": "ki23_v6_report.py \u00b7 ki_events_final.csv, ki_final.json",
         "the small currents": "ki23_v6_report.py \u00b7 ki_low2.json, low_maps.npz, *_traces.npz",
         "the small currents, mouse by mouse": "ki23_v6_report.py \u00b7 ki_low3.json, ki_ramp.json, ramp_summary.npz",
         "not two types": "ki7_v3_compute.py, ki23 \u00b7 ki_v3.json, v3_curves.npz",
         "the dentate's firing before the event (the key finding)": "ki13, ki14 \u00b7 ki_pooled.json, pooled_curves.npz"}
KP = []
for kp in MAN["kept_pages"]:
    w_ = kp["what"]
    b_ = BUILT.get(w_, "ki22_why_cells_compute.py, ki24_why_page.py \u00b7 ki_why.json, why_curves.npz"
                   if "why" in w_ else "ki10_v5_compute.py, ki23 \u00b7 ki_v5.json, v5_curves.npz")
    KP.append(("%d" % kp["n"], w_[0].upper() + w_[1:], "%s, page %d" % (kp["source"], kp["pdf_page"]), b_))
for row in KP:
    hs = [put(fig, c_, y, t_, w_, size=5.8, color=INK if i < 2 else "#374151", weight="bold" if i == 0 else "normal")
          for i, (c_, t_, w_) in enumerate(zip(cx, row, [0.3, 2.35, 2.1, 2.55]))]
    y += max(hs) + 0.09
y += 0.15
put(fig, 0.5, y, "Follow-ups recorded but not kept as story pages (their reports stay in the same folder)", 7.5,
    size=7.0, weight="bold")
y += 0.24
FU = [
      ("2 to 1 s before (Final Answer v5, page 4e)",
       "Before IEDs the firing is more variable than before DSs in the same mice (log2 Fano factor +0.39, 4/5, P 0.005); "
       "WT DSs come at the same rate as IED+ DSs (P 0.84) but steadier (CV P 0.03)."),
      ("Rhythm (IED_Firing_Before_Pooled, pages 3 and 5)",
       "A 6\u20137 Hz firing rhythm before every kind of event, stronger in IED+ than WT mice (P 0.0002); not clearly "
       "stronger before IEDs + BTs than before DSs of the same mice (P 0.12)."),
      ("Prediction from the firing (IED_Firing_ROC)",
       "Firing windows alone AUC 0.55 pooled, 0.50 within mouse; the whole curve does no better; added to current + "
       "fast 0.721 to 0.725 pooled (P 0.036), nothing within mouse (P 0.88)."),
      ("Single units and recruitment (IED_Firing_Units; ki19)",
       "Every unit class lifts by the same d 0.22\u20130.23; synchrony none; each-unit model 0.51. Recruitment of quiet "
       "units is the rate re-expressed (r 0.84\u20130.91 inside mice; beyond rate d +0.06, P 0.95). Correction: its "
       "P 3.9e-05 in IED_Firing_Units was event-level; weighting each mouse equally it is P 0.18, 4/5 mice.")]
for a, b in FU:
    put(fig, 0.5, y, a, 2.5, size=5.9, weight="bold")
    h = put(fig, 3.1, y, b, 4.9, size=5.9, color="#374151")
    y += max(h, 0.12) + 0.1
y += 0.12
put(fig, 0.5, y, "How to read the kept pages", 7.5, size=7.0, weight="bold")
y += 0.22
put(fig, 0.5, y, "Each kept page carries a pink stamp at its top right: \"Kept page n of 8\" and the report and page it "
    "comes from. Kept pages 2 and 3 were amended on 12-22 in version 6 of the Final Answer (page 2: title and a "
    "note; page 3: its closing line). The pages are copied as they are, so their own footers and page numbers are those of their reports. "
    "Terms: IED+ mice make IEDs (m13, m28, m3, m5, m34); a BT is a borderline transient, between a DS and an IED; "
    "\"both sinks big\" means the upper and the lower DS2 sink are both above the mouse's median DS; the upper-blade "
    "fast activity is the 100\u2013220 Hz power at the upper DS2 sink's contact over 130\u201330 ms before the peak.",
    7.5, size=6.0, color="#374151")
tp.savefig(fig)
plt.close(fig)

# ================================================================================================================ p9
fig, y = F_.page("The data and metadata behind these pages are saved as a read-only snapshot, marked KEEP",
                 "THE NARRATIVE \u00b7 SAVED DATA", 3)
rows = MAN["files"]
grp = {}
for r in rows:
    grp.setdefault(r["file"].split("/")[0], []).append(r)
y += 0.1
put(fig, 0.5, y, "Where: Tool development/IED Forms/data/KEEP_narrative_1222/ (every file read-only, with README_KEEP.md "
    "and KEEP_MANIFEST.json). The manifest is also in this folder as IED_Narrative_KEEP_manifest.json. For every file "
    "it holds the size, sha256, where the original lives and what it backs. The originals stay where they are and stay "
    "writable, so re-runs keep working; the snapshot is the frozen copy made %s." % MAN["made"].replace("T", " "),
    7.5, size=6.2, color="#374151")
y += 0.55
desc = {"data": "the event table, the measured state per event and recording, every result JSON the pages read",
        "cache": "pre-event trajectories (firing, fast power) per recording, curves, CSD maps (from %LOCALAPPDATA%"
                 "/Jarvis/ki, a cache that is not backed up)",
        "code": "the ki*.py scripts that built every page and follow-up, with bat_fig.py and kscommon.py"}
for g in ("data", "cache", "code"):
    rs = grp.get(g, [])
    put(fig, 0.5, y, "%s/ \u00b7 %d files \u00b7 %.1f MB" % (g, len(rs), sum(r["bytes"] for r in rs) / 1e6), 2.5,
        size=6.4, weight="bold")
    h = put(fig, 2.6, y, desc[g], 5.4, size=6.0, color="#374151")
    y += max(h, 0.12) + 0.06
    names = ", ".join(r["file"].split("/")[1] for r in rs)
    h = put(fig, 0.6, y, names, 7.4, size=5.0, color=SOFT)
    y += h + 0.14
y += 0.05
put(fig, 0.5, y, "Not copied (recorded in the manifest)", 7.5, size=6.6, weight="bold")
y += 0.2
ks = MAN["not_copied"]["kilosort_sorts"]
put(fig, 0.5, y, "The Kilosort sorts of the 12 sessions (%s; %.1f GB in %%LOCALAPPDATA%%/Jarvis/ks_cache, copied from "
    "netfiles bigdata_jbarry/Kilosort Data and the VACC); the raw Neuralynx recordings (netfiles); fine_maps.npz "
    "(495 MB, rebuilt by ki1b_fine.py, not read by the kept pages). Their paths and sizes are in the manifest."
    % (", ".join("%s %s" % (k["lab"], k["session"]) for k in ks), sum(k["bytes"] for k in ks) / 1e9), 7.5, size=6.0,
    color="#374151")
y += 0.5
put(fig, 0.5, y, "Reports in this folder (hashes in the manifest)", 7.5, size=6.6, weight="bold")
y += 0.2
put(fig, 0.5, y, ", ".join(r["file"] for r in MAN["reports"]) + ".", 7.5, size=6.0, color="#374151")
tp.savefig(fig)
plt.close(fig)
tp.close()

# ================================================================================================= assemble with fitz
src = fitz.open(TMP)
doc = fitz.open()
doc.insert_pdf(src, from_page=0, to_page=2)
for kp in MAN["kept_pages"]:
    s = fitz.open(os.path.join(OUT, kp["source"]))
    doc.insert_pdf(s, from_page=kp["pdf_page"] - 1, to_page=kp["pdf_page"] - 1)
    pg = doc[-1]
    r = pg.rect
    stamp = "Kept page %d of %d%s  \u00b7  %s, page %d" % (kp["n"], NK, " (final)" if kp["n"] == NK else "",
                                                         kp["source"], kp["pdf_page"])
    pg.insert_textbox(fitz.Rect(r.width - 330, 12, r.width - 36, 26), stamp, fontsize=7, fontname="helv",
                      color=(0.70, 0.14, 0.35), align=fitz.TEXT_ALIGN_RIGHT)
    s.close()
src.close()
dst = os.path.join(OUT, "IED_Narrative_Summary_1222.pdf")
doc.set_metadata({"title": "What sets up an IED: the narrative, 12-21 to 12-22 (KEEP)",
                  "subject": "Kept pages and saved data; manifest IED_Narrative_KEEP_manifest.json",
                  "keywords": "KEEP, important, IED, PTEN"})
doc.save(dst, garbage=3, deflate=True)
doc.close()
os.remove(TMP)
d = fitz.open(dst)
for i in (0, 1, 2, 4):
    d[i].get_pixmap(dpi=110).save(os.path.join(OUT, "png", "narr_p%d.png" % (i + 1)))
print("written", dst, d.page_count, "pages")
