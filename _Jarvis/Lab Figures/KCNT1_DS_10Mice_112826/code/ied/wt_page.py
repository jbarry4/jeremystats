"""The WT artifact check page: <review folder>/wt_check.html, from wt_data/wt_table.json and the images wt_render.py drew.

  python wt_page.py <review folder>
"""
import html
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REV = sys.argv[1]
T = json.load(open(os.path.join(HERE, "wt_data", "wt_table.json")))
CLIP = json.load(open(os.path.join(HERE, "wt_data", "hom_clip.json")))
for r in T:
    if r["grp"] == "Hom IED (passed)":
        r["clip_contacts"] = int(sum(f > 0 for f in CLIP[r["id"]]["clip_frac"]))
VERDICT = {
    "m526_03": ("artifact", "The whole shank saturates at once: 60 of 64 contacts hit the rail, the cortex moves as much as the dentate, "
                "and the trace steps from the positive rail to -2,100 µV and decays. A step, not a spike. Listed twice in the Lock set "
                "(16.5 ms apart), so it counts as two IED-class events."),
    "m526_04": ("artifact", "The same event as m526_03, a second Lock entry 16.5 ms later."),
    "m1619_00": ("real DS, clipped", "A real dentate spike whose top is flat at the rail on 13 contacts. The Lock time sits 47 ms after "
                 "the peak (the reader's own peak search misses it, hence its odd numbers here); Root Canal's 3,233 µV and 26.5 dB "
                 "come from the clipped peak."),
    "m526_00": ("real DS, touches rail", "A large, isolated DS with the usual sink-source pattern, local to the dentate. Touches the rail on 8 contacts."),
    "m526_01": ("real DS, touches rail", "A clean, large DS; the usual CSD pattern. Touches the rail on 5 contacts."),
    "m526_02": ("real DS, touches rail", "A large DS in a busy stretch; the usual CSD pattern. Touches the rail on 1 contact."),
    "m526_05": ("real DS", "A large, clean DS; nothing clipped."),
    "m526_06": ("real DS, touches rail", "A large DS 200 ms after a smaller one; the usual CSD pattern. Touches the rail on 9 contacts."),
    "m1619_01": ("real DS", "A large, clean DS; nothing clipped."),
    "m1619_02": ("real DS", "A large, clean DS; nothing clipped."),
    "m1619_03": ("real DS, touches rail", "A large DS, top flat at the rail on 11 contacts."),
}
COLS = [("amp", "amplitude µV", 0), ("hw", "half-width ms", 1), ("sink_ms", "sink ms", 1), ("hf_ratio", "fast power peak/around", 1),
        ("common_mode", "common mode", 2), ("same_sign", "same sign", 2), ("spread", "reach", 2), ("isolation", "isolation", 1),
        ("clip_contacts", "contacts at rail", 0)]
GROUPS = ["WT in IED class", "WT largest, not IED", "WT ordinary DS", "Hom IED (passed)"]


def fmt(v, d):
    return "" if v is None or (isinstance(v, float) and not np.isfinite(v)) else ("%.*f" % (d, v))


def card(r):
    v = VERDICT.get(r["id"])
    vh = ""
    if v:
        cls = "bad" if v[0] == "artifact" else ("warn" if "rail" in v[0] or "clipped" in v[0] else "ok")
        vh = '<p class="v %s"><b>%s.</b> %s</p>' % (cls, html.escape(v[0][0].upper() + v[0][1:]), html.escape(v[1]))
    nums = " · ".join("%s %s" % (lab, fmt(r.get(k), d)) for k, lab, d in COLS if r.get(k) is not None)
    rc = "Root Canal %.0f µV, %.1f dB, %.1f ms; old %s → new %s; rank %d of %d by size" % (
        r["rc_amp"], r["rc_hf"], r["rc_hw"], r["old"], r["new"], r["rank_amp"], r["n_lock"])
    return ('<div class="card"><div class="ch"><b>%s</b> <span class="small">t = %.3f s</span></div>%s'
            '<img loading="lazy" src="wt_check/img/%s.png" alt="%s">'
            '<p class="small">%s</p><p class="small">%s</p></div>') % (r["id"], r["t"], vh, r["id"], r["id"], html.escape(rc), html.escape(nums))


rows = "".join("<tr><td>%s</td><td>%d</td>%s</tr>" % (g, sum(r["grp"] == g for r in T), "".join(
    "<td>%s</td>" % fmt(float(np.nanmedian([np.nan if r.get(k) is None else r[k] for r in T if r["grp"] == g])), d) for k, _, d in COLS))
    for g in GROUPS)
head = "<tr><th>group (medians)</th><th>n</th>%s</tr>" % "".join("<th>%s</th>" % l for _, l, _ in COLS)
check = [r for r in T if r["grp"] == "WT in IED class"]
order = ["m526_03", "m526_04", "m1619_00"]
check.sort(key=lambda r: (order.index(r["id"]) if r["id"] in order else 9, r["id"]))
left = [r for r in T if r["grp"] == "WT largest, not IED"]
ordin = [r for r in T if r["grp"] == "WT ordinary DS"]
page = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>WT IED-Class Check</title>
<style>
:root { --bg:#f6f7f9; --panel:#fff; --ink:#1d2433; --soft:#5a6273; --line:#e3e6eb; --accent:#2f6db5; --bad:#b03a2e; --warn:#a86b00; --ok:#2e7d4f; }
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) { --bg:#14171d; --panel:#1d2129; --ink:#e8eaee; --soft:#a9b0bc; --line:#2e333d; --accent:#7aa8e6; --bad:#e57367; --warn:#e0a640; --ok:#6cc08f; } }
:root[data-theme="dark"] { --bg:#14171d; --panel:#1d2129; --ink:#e8eaee; --soft:#a9b0bc; --line:#2e333d; --accent:#7aa8e6; --bad:#e57367; --warn:#e0a640; --ok:#6cc08f; }
* { box-sizing:border-box; }
body { margin:0; background:var(--bg); color:var(--ink); font:14px/1.45 system-ui,-apple-system,"Segoe UI",Arial,sans-serif; }
header { background:var(--panel); border-bottom:1px solid var(--line); padding:10px 16px; display:flex; flex-wrap:wrap; gap:10px 18px; align-items:center; }
header h1 { font-size:16px; margin:0; } a { color:var(--accent); }
main { max-width:1500px; margin:0 auto; padding:16px; }
section { background:var(--panel); border:1px solid var(--line); border-radius:10px; padding:14px 16px; margin-bottom:16px; }
section h2 { font-size:15px; margin:0 0 10px; }
.notes p, .notes li { max-width:110ch; } .small { font-size:12px; color:var(--soft); margin:4px 0; }
table { border-collapse:collapse; width:100%%; font-size:13px; } .tw { overflow-x:auto; }
th,td { text-align:right; padding:4px 7px; border-bottom:1px solid var(--line); white-space:nowrap; }
th:first-child,td:first-child { text-align:left; } th { color:var(--soft); font-weight:600; }
.cards { display:grid; grid-template-columns:repeat(auto-fill,minmax(560px,1fr)); gap:12px; }
.card { border:1px solid var(--line); border-radius:8px; padding:10px; background:var(--panel); }
.card img { width:100%%; height:auto; background:#fff; border-radius:4px; display:block; margin:6px 0; }
.v { margin:6px 0; font-size:13px; } .v.bad b { color:var(--bad); } .v.warn b { color:var(--warn); } .v.ok b { color:var(--ok); }
details summary { cursor:pointer; font-weight:600; margin-bottom:8px; }
@media (max-width:620px) { .cards { grid-template-columns:1fr; } main { padding:10px; } }
</style></head><body>
<header><h1>The WT events the new KCNT1 IED border calls IED</h1><a href="borders.html">← IED border: old vs new</a><a href="index.html">IED review</a></header>
<main>
<section class="notes"><h2>What they are</h2>
<p>Under the new border, 11 Lock events from the two WT mice land in the IED class: 7 in m526, 4 in m1619. (m531 has only 10 Lock events, none there.) I read both recordings again, all 64 contacts, and measured them as I did your Hom IEDs. I also checked the raw samples for clipping at the amplifier's rail of ±3,000 µV, the wheel encoder, the video tracker and Cheetah's event marks.</p>
<ul>
<li><b>2 of the 11 are one artifact, counted twice</b> (m526 at 1271.82 s). The whole shank saturates at once, as a step. Under the old border it sat outside both borders. The new border's top corner (high amplitude, high fast power) reaches it.</li>
<li><b>9 are real dentate spikes, the biggest each WT mouse has</b>: in the top 22 of 802 events (m526) and the top 5 of 168 (m1619). The CSD shows the usual DS sinks and sources, local to the dentate, single and isolated. On every shape number they match the WT DS that the border leaves out, and differ from those only in being a little narrower.</li>
<li><b>Clipping is common to big events, not a sign of artifact.</b> 6 of the 9 touch the rail on a few dentate contacts; so do 9 of the 10 largest WT DS the border leaves out, and 33 of your 87 Hom IEDs. At about 3,000 µV the recordings cap amplitude, and the border's top edge partly reflects that cap.</li>
<li>The encoder shows the same steady oscillation at every event, and the video tracker never found the animal, so neither shows movement. Cheetah's marks are only start and stop.</li>
<li><b>Duplicated Lock entries are a separate problem.</b> Across the ten mice, 105 pairs of Lock events sit less than 25 ms apart, some 0 ms apart: m1604 47, m1609 15, m526 14, m306 13. They likely come from the Doppler and Incisor detections merged in Confluence and not deduplicated. They inflate counts and rates, most in m1604 (about 5%%).</li>
</ul>
<p>With the artifact removed, 9 WT events (0.9%%) stay in the IED class, just inside the 1%% limit. They are real DS, which is what the border cannot tell apart on amplitude, fast power and half-width. The numbers below show how your Hom IEDs differ: narrower (half-width 7.9 against 10–12 ms), a shorter sink (7.5 against 10–11 ms), and fast power far above their surroundings (11× against 3–5×). These overlap; none separates the groups cleanly.</p>
</section>
<section><h2>Medians by group (shape numbers from the same 64-contact windows)</h2><div class="tw"><table>%s%s</table></div>
<p class="small">Common mode: median |deflection| over the largest, across live contacts (near 1 when the whole shank moves together). Same sign: share of contacts deflecting the same way as the measured contact (a real DS reverses across the dentate). Fast power peak/around: 240–420 Hz power at the peak over the rest of the 600 ms window. Contacts at rail: within ±100 ms, raw samples within 1%% of ±3,000 µV.</p></section>
<section><h2>The 11 WT events in the IED class</h2><p class="small">a, CSD over the DS band; b, all 64 contacts (red: hit the rail); c, the measured contact with its fast power; d, 3 s around it.</p><div class="cards">%s</div></section>
<section><details><summary>For comparison: the largest WT DS the border leaves out (%d)</summary><div class="cards">%s</div></details></section>
<section><details><summary>For comparison: ordinary WT DS, each mouse's median Lock event (%d)</summary><div class="cards">%s</div></details></section>
</main></body></html>
""" % (head, rows, "".join(card(r) for r in check), len(left), "".join(card(r) for r in left), len(ordin), "".join(card(r) for r in ordin))
open(os.path.join(REV, "wt_check.html"), "w", encoding="utf-8").write(page)
print("wrote wt_check.html")
