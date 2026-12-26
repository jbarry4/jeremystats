"""KEEP: the data and metadata behind the narrative pages of 12-21/12-22, saved as a read-only snapshot.

  python ki21_keep_snapshot.py
    -> IED Forms/data/KEEP_narrative_1222/  (copies; every file read-only)
         data/    the event table, the measured features and every result JSON the kept pages read
         cache/   the %LOCALAPPDATA%/Jarvis/ki caches the kept pages read (traces, curves, maps)
         code/    the scripts that built them (+ bat_fig.py, kscommon.py)
         KEEP_MANIFEST.json  every file: size, sha256, where it came from, what it backs
         README_KEEP.md
    -> Menus, etc/IED_State_121826/IED_Narrative_KEEP_manifest.json (the same manifest, plus the reports' hashes)

The originals stay where they are and stay writable (re-runs keep working); the snapshot is the frozen copy.
Not copied (too large or not ours to freeze): the Kilosort sorts (%LOCALAPPDATA%/Jarvis/ks_cache, from netfiles
bigdata_jbarry/Kilosort Data and the VACC), the raw recordings, fine_maps.npz (495 MB, rebuilt by ki1b_fine.py and
not read by the kept pages). Their paths and sizes are recorded.
"""
import glob
import hashlib
import json
import os
import shutil
import stat
import datetime as dt

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
TRD = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ki")
KSC = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ks_cache")
LIB = r"c:\Users\Z390\Desktop\jeremystats\Tool development\ICA\DS Signatures\code"
REP = r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\PTEN POSTER\Menus, etc\IED_State_121826"
KEEP = os.path.join(DATA, "KEEP_narrative_1222")
LABS = ["m2", "m21", "m22", "m26", "m59", "m60", "m61", "m13", "m28", "m3", "m5", "m34"]

DATA_FILES = ["ki_events_final.csv", "io_meta.json", "io_events.csv", "layers.json", "borders.json",
              "ki_final.json", "ki_results.json", "ki_v2.json", "ki_v3.json", "ki_v4.json", "ki_v5.json",
              "ki_low.json", "ki_low2.json", "ki_low3.json", "ki_low_pairs.csv", "ki_pairs_final.csv", "ki_ramp.json",
              "ki_matched.csv", "ki_wt.csv", "ki_extra.csv", "ki_auc.csv", "ki_univariate.csv", "ki_robust.csv",
              "ki_window.json", "ki_pooled.json", "ki_roc.json", "ki_units.json", "ki_recruit.json",
              "ki_recruit_events.csv", "ki_why.json"] + ["ki_features_%s.csv" % l for l in LABS]
CACHE_FILES = ["%s_traces.npz" % l for l in LABS] + ["ramp_%s.npz" % l for l in LABS] + [
    "ramp_summary.npz", "low_maps.npz", "v2_curves.npz", "v3_curves.npz", "v4_curves.npz", "v5_curves.npz",
    "window_curves.npz", "pooled_curves.npz", "roc_curves.npz", "units_curves.npz", "why_curves.npz", "extract.log"]
CODE_FILES = sorted(os.path.basename(p) for p in glob.glob(os.path.join(HERE, "ki*.py")))
LIB_FILES = ["bat_fig.py", "kscommon.py"]
REPORTS = ["IED_State_Final_Answer_v6.pdf", "IED_State_Final_Answer_v5.pdf", "IED_Firing_Before_Pooled.pdf", "IED_Firing_ROC.pdf",
           "IED_Firing_Units.pdf", "IED_State_Final_Answer_v2.pdf", "IED_State_Final_Answer_v3.pdf",
           "IED_State_Final_Answer_v4.pdf", "IED_State_Final_Answer.pdf", "IED_State_Supplement.pdf"]

ROLE = {
    "ki_events_final.csv": "every event (3,859: 7 WT, 5 IED+) with its two sinks and measured state; input to all pages",
    "io_meta.json": "each recording's sink rows (up/lo/mid): which units are dentate",
    "ki_v5.json": "kept pages 1-5 (Final Answer v5)", "v5_curves.npz": "kept pages 1-5 (Final Answer v5)",
    "ki_pooled.json": "kept page 6 (pooled time course)", "pooled_curves.npz": "kept page 6 (pooled time course)",
    "ki_roc.json": "follow-up: IED_Firing_ROC", "roc_curves.npz": "follow-up: IED_Firing_ROC",
    "ki_units.json": "follow-up: IED_Firing_Units", "units_curves.npz": "follow-up: IED_Firing_Units",
    "ki_recruit.json": "follow-up: recruitment beyond rate (no page)",
    "ki_recruit_events.csv": "follow-up: recruitment beyond rate, per event",
    "ki_why.json": "v6 page 4f, why the cells add nothing (removed from the summary 12-22)",
    "why_curves.npz": "v6 page 4f, why the cells add nothing (removed from the summary 12-22)",
    "ki_window.json": "Final Answer v5 page 4e (2 to 1 s before)", "window_curves.npz": "Final Answer v5 pages 4c/4e",
    "low_maps.npz": "small-current CSD maps (kept page 3 a)", "ramp_summary.npz": "small-current timing (kept pages 3-4)",
}
for l in LABS:
    ROLE["%s_traces.npz" % l] = "pre-event trajectories of %s (firing, fast power); kept pages 3, 4, 6" % l
    ROLE["ki_features_%s.csv" % l] = "measured state before each event of %s" % l


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def keep(src, sub, origin):
    os.makedirs(os.path.join(KEEP, sub), exist_ok=True)
    dst = os.path.join(KEEP, sub, os.path.basename(src))
    if os.path.exists(dst):
        os.chmod(dst, stat.S_IWRITE | stat.S_IREAD)
    shutil.copy2(src, dst)
    os.chmod(dst, stat.S_IREAD)
    n = os.path.basename(src)
    return {"file": "%s/%s" % (sub, n), "bytes": os.path.getsize(dst), "sha256": sha(dst), "origin": origin,
            "role": ROLE.get(n, "")}


rows, missing = [], []
for n in DATA_FILES:
    p = os.path.join(DATA, n)
    (rows.append(keep(p, "data", "Tool development/IED Forms/data/" + n)) if os.path.exists(p) else missing.append(p))
for n in CACHE_FILES:
    p = os.path.join(TRD, n)
    (rows.append(keep(p, "cache", "%LOCALAPPDATA%/Jarvis/ki/" + n)) if os.path.exists(p) else missing.append(p))
for n in CODE_FILES:
    rows.append(keep(os.path.join(HERE, n), "code", "Tool development/IED Forms/code/" + n))
for n in LIB_FILES:
    rows.append(keep(os.path.join(LIB, n), "code", "Tool development/ICA/DS Signatures/code/" + n))

reports = []
for n in REPORTS:
    p = os.path.join(REP, n)
    if os.path.exists(p):
        reports.append({"file": n, "bytes": os.path.getsize(p), "sha256": sha(p)})

ks = []
import sys  # noqa: E402
sys.path.insert(0, LIB)
import kscommon as K  # noqa: E402
for l in LABS:
    d = os.path.join(KSC, K.SESS[l])
    size = sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(d) for f in fs) if os.path.isdir(d) else 0
    ks.append({"lab": l, "session": K.SESS[l], "path": d, "bytes": size, "present": os.path.isdir(d)})

import fitz  # noqa: E402
V6, POOL = "IED_State_Final_Answer_v6.pdf", "IED_Firing_Before_Pooled.pdf"
KEEP_WANT = [  # (source, text on the page, png, what)
    (V6, "THE FINAL ANSWER \u00b7 THE CIRCUIT", "png/v6_p3.png", "the circuit"),
    (V6, "THE MOMENT (AMENDED 12-22)", "png/v6_p4.png", "the moment, amended 12-22"),
    (V6, "Predicting IEDs: current and fast activity together", "png/v6_p4d.png",
     "no partners: current + fast, cells add nothing (closing line amended 12-22)"),
    (V6, "THE FINAL ANSWER \u00b7 THE CURRENT", "png/v6_p5.png", "the current"),
    (V6, "THE FINAL ANSWER \u00b7 THE SMALL CURRENTS\n", "png/v6_p6.png", "the small currents"),
    (V6, "THE SMALL CURRENTS, SHOWN", "png/v6_p7.png", "the small currents, mouse by mouse"),
    (V6, "VERSION 3 \u00b7 TWO TYPES?", "png/v6_p12.png", "not two types"),
    (POOL, "IEDs and BTs lumped \u00b7 The time course, pooled", "png/pool_p4.png",
     "the dentate's firing before the event (the key finding)"),
]
KEPT = []
for n, (src_, key, png, what) in enumerate(KEEP_WANT, 1):
    d_ = fitz.open(os.path.join(REP, src_))
    hits = [i + 1 for i in range(d_.page_count) if key.strip() in d_[i].get_text().replace("\u00b7", "\u00b7")]
    d_.close()
    assert len(hits) >= 1, (src_, key)
    KEPT.append({"n": n, "source": src_, "pdf_page": hits[0], "png": png, "what": what, "hits": hits})
    print(n, src_, key.strip(), hits)

fine = os.path.join(TRD, "fine_maps.npz")
MAN = {
    "what": "KEEP: data and metadata behind 'What sets up an IED' narrative pages, 12-21 to 12-22 (PTEN IED+ vs WT)",
    "important": True,
    "made": dt.datetime.now().isoformat(timespec="seconds"),
    "summary_pdf": "Menus, etc/IED_State_121826/IED_Narrative_Summary_1222.pdf",
    "snapshot": "Tool development/IED Forms/data/KEEP_narrative_1222 (read-only copies)",
    "kept_pages": KEPT,
    "files": rows,
    "reports": reports,
    "not_copied": {
        "kilosort_sorts": ks,
        "fine_maps.npz": {"path": fine, "bytes": os.path.getsize(fine) if os.path.exists(fine) else 0,
                          "note": "495 MB; rebuilt by ki1b_fine.py; not read by the kept pages"},
        "raw_recordings": "Neuralynx CSC files of the 12 sessions (netfiles PTEN tree); read by ki1_extract.py"},
    "missing": missing,
    "rebuild": ["ki1_extract.py (features + traces)", "ki10_v5_compute.py -> ki11_v5_report.py (pages 1-5)",
                "ki13_pooled_compute.py -> ki14_pooled_report.py (page 6)", "ki15/ki16 (ROC)", "ki17/ki18 (units)",
                "ki19 (recruitment)", "ki22_why_cells_compute.py -> ki23_v6_report.py + ki24_why_page.py (v6: 4a, 4d amended; 4f, not in the summary)",
                "ki20_narrative_summary.py (this summary)"],
}
os.makedirs(KEEP, exist_ok=True)
for p in (os.path.join(KEEP, "KEEP_MANIFEST.json"), os.path.join(REP, "IED_Narrative_KEEP_manifest.json")):
    if os.path.exists(p):
        os.chmod(p, stat.S_IWRITE | stat.S_IREAD)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(MAN, f, indent=1)
    os.chmod(p, stat.S_IREAD)
rd = os.path.join(KEEP, "README_KEEP.md")
if os.path.exists(rd):
    os.chmod(rd, stat.S_IWRITE | stat.S_IREAD)
with open(rd, "w", encoding="utf-8") as f:
    f.write("# KEEP: important, do not delete\n\nFrozen copy (%s) of the data, caches and code behind the narrative "
            "pages of 'What sets up an IED', 12-21 to 12-22.\nSummary: _Jarvis/Lab Figures/PTEN POSTER/Menus, etc/"
            "IED_State_121826/IED_Narrative_Summary_1222.pdf\n\nEvery file is read-only. KEEP_MANIFEST.json lists each "
            "file's sha256, where it came from and what it backs. The Kilosort sorts and raw recordings are not "
            "copied; their paths are in the manifest.\n" % MAN["made"][:10])
os.chmod(rd, stat.S_IREAD)
tot = sum(r["bytes"] for r in rows)
print("kept %d files, %.1f MB; missing %d %s" % (len(rows), tot / 1e6, len(missing), missing))
