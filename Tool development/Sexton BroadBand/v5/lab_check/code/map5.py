# -*- coding: utf-8 -*-
"""Where Sexton v5 (final) thinks each lab probe sat (2026-12-24), for the v5 hit-check decks.

The Miss check map (the picture of v3/tools/pten_map.py, as v3/tools/loc_map.py draws it for the Localizer) driven by
the final v5 reading's per-contact layer probabilities (lab5.py, bundle pspl: 50 frozen fold models, 144 windows over
the recording) instead of the Localizer's. Every candidate straight probe through the atlas is scored against those
probabilities (no landmarks, the craniotomy as a loose prior); the most likely line is drawn dark blue and the rest
as a haze. On the line: the recording's own DS sinks (triangles), DS source (circle) and cell firing (star).

Reading only, frozen models, nothing trains (the user's 12-24 go-ahead for the lab-check decks). v3's code is imported
and never changed. The haze width uses the temperature calibrated for Sexton v2's readings (v3 maps/calibration.json);
it is not recalibrated for v5.

    python map5.py [--keys k1,k2] [--jobs 3] [--redo]
Writes E:\\Sexton Data\\v5\\lab_check\\maps_v5\\<key>.png and <key>.json.
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[1]
SB = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(SB / "v3" / "tools"))
import pten_map as PM  # noqa: E402

BASE = Path(r"E:\Sexton Data\v5\lab_check")
V5 = BASE / "v5pspl"
OUT = BASE / "maps_v5"
SUMMARY = BASE / "summary_v3.json"
SINK, SOURCE, CELLS = "#1f3f8f", "#b5442f", "#e08a00"

_G = {}


def _setup():
    if _G:
        return _G
    cfg = json.load(open(os.path.join(PM.V2_FINAL, "config.json")))
    calj = json.load(open(os.path.join(PM.OUT, "calibration.json")))
    cj = calj.get("chosen_joint") or {}
    _G.update(cal=cfg["calibration"], calj=calj, tau=float(cj.get("tau") or calj.get("chosen_tau", PM.PP.TAU)),
              sigma=float(cj.get("sigma_um") or 0.0), L=PM.PP.atlas_grid(), S=PM.Sections())
    return _G


def marks_for(k, it, ds_reading):
    """The recording's own DS sinks and source (summary_v3 rows, 1-based) and where cells fire most (the DS reading's
    multiunit peak, 1-based)."""
    m = []
    rows = (it.get("ds") or {}).get("rows") or {}
    if rows.get("up") is not None:
        m.append({"contact": int(round(rows["up"])), "marker": "v", "color": SINK, "label": "DS sink (upper)"})
    if rows.get("src") is not None:
        m.append({"contact": int(round(rows["src"])), "marker": "o", "color": SOURCE, "label": "DS source"})
    if rows.get("lo") is not None:
        m.append({"contact": int(round(rows["lo"])), "marker": "^", "color": SINK, "label": "DS sink (lower)"})
    sub = "dsreview" if ds_reading == "dsreview" else "labcheck5"
    try:
        sep = json.load(open(BASE / "ds" / sub / "sep" / k / "sep.json", encoding="utf-8"))
    except (OSError, ValueError):
        sep = None
    mp = ((sep or {}).get("mua_peak") or {}).get("mua_all") if (sep or {}).get("found") else None
    if mp:
        m.append({"contact": int(mp), "marker": "*", "color": CELLS, "ms": 10, "label": "cells fire"})
    return m


def posterior(k):
    """The map's posterior over straight probes for one recording: every candidate line (CCF um tops, tilts,
    stretch, atlas classes at its 64 contacts) and its weight. one() draws the map from it; xsec5.py draws the
    cross-sections from the same numbers."""
    g = _setup()
    J = json.load(open(V5 / (k + ".json"), encoding="utf-8"))
    Pm = np.asarray(J["probability"], float)
    ci = {c: i for i, c in enumerate(J["classes"])}
    em = np.log(np.maximum(Pm[:, [ci.get(c, ci["other"]) for c in PM.C.CLASSES]], 1e-9))
    bad = np.zeros(len(em), bool)
    for c in J.get("bad_contacts") or []:
        if 1 <= c <= len(bad):
            bad[c - 1] = True
    em[bad] = 0.0
    if em.shape[0] < 64:
        em = np.pad(em, ((0, 64 - em.shape[0]), (0, 0)))
    tops, tilts, st, cls, score = PM.candidates(g["L"], em, {}, g["cal"], anchor_w=0.0)
    w = PM.smooth_depth(PM.weights(score, g["tau"]), PM.candidates.shape, g["sigma"])
    return J, tops, tilts, st, cls, w


def one(k, it, ds_reading):
    g = _setup()
    J, tops, tilts, st, cls, w = posterior(k)
    i = int(np.argmax(w))
    apc, mlc = PM.ap_ml(tops)
    depth = (tops[:, 1] - PM.PP.BREGMA["dv"]) / 1000.0
    Qc = np.zeros((64, len(PM.C.CLASSES)))
    for c in range(64):
        Qc[c] = np.bincount(cls[:, c], weights=w, minlength=len(PM.C.CLASSES))
    cells = {}
    for nm in ("ca1sp", "gcl"):
        pc = Qc[:, PM.C.CI[nm]]
        j = int(np.argmax(pc))
        lo_c, hi_c = j, j
        while lo_c > 0 and pc[lo_c - 1] >= 0.5 * pc[j]:
            lo_c -= 1
        while hi_c < 63 and pc[hi_c + 1] >= 0.5 * pc[j]:
            hi_c += 1
        cells[nm] = {"p_cross": float(np.sum(w[(cls == PM.C.CI[nm]).any(axis=1)])), "peak_contact": j + 1,
                     "peak_p": float(pc[j]), "contacts": [lo_c + 1, hi_c + 1]}
    # a blade counts as crossed when the line puts at least 2 contacts (40 um) in it, the decks' "places" rule
    n_up = (cls == PM.C.CI["ml_up"]).sum(axis=1) + 0
    n_lo = (cls == PM.C.CI["ml_lo"]).sum(axis=1) + 0
    blades = {"p_upper": float(np.sum(w[(cls == PM.C.CI["ml_up"]).any(axis=1)])),
              "p_lower": float(np.sum(w[(cls == PM.C.CI["ml_lo"]).any(axis=1)])),
              "p_hilus": float(np.sum(w[(cls == PM.C.CI["hil"]).any(axis=1)])),
              "p_both2": float(np.sum(w[(n_up >= 2) & (n_lo >= 2)]))}
    title = it["title"]
    rec = {"mouse": title, "gid": k, "date": "", "tau": g["tau"], "sigma_um": g["sigma"], "blades": blades,
           "source": "Sexton v5 final (pspl: 50 frozen fold models, 144 windows over the recording)",
           "cal_probes": g["calj"].get("probes"),
           "cal_in90": (g["calj"].get("chosen_joint") or {}).get("in90") or
           g["calj"].get("by_tau", {}).get(str(g["tau"]), {}).get("along", {}).get("in90"),
           "title": "%s: where Sexton v5 thinks the probe sat" % title,
           "footer": "Sexton BroadBand v5 (final) / hit check / haze width set for Sexton v2, not yet recalibrated for v5",
           "map": {"ap_mm": float(apc[i]), "ml_mm": float(mlc[i]), "top_depth_mm": float(depth[i]),
                   "tilt_ap_deg": float(tilts[i, 0]), "tilt_ml_deg": float(tilts[i, 1]), "stretch": float(st[i]),
                   "top_ccf_um": tops[i].tolist()},
           "range90": {"ap_mm": PM.wquant(apc, w, (0.05, 0.95)), "ml_mm": PM.wquant(mlc, w, (0.05, 0.95)),
                       "top_depth_mm": PM.wquant(depth, w, (0.05, 0.95))},
           "range50": {"ap_mm": PM.wquant(apc, w, (0.25, 0.75)), "ml_mm": PM.wquant(mlc, w, (0.25, 0.75)),
                       "top_depth_mm": PM.wquant(depth, w, (0.25, 0.75))},
           "contact_layers_prob": np.round(Qc, 4).tolist(), "contact_layer": [PM.C.CLASSES[q] for q in Qc.argmax(1)],
           "cell_layers": cells, "landmarks_used": {}, "n_lines": int(len(w)), "eff_lines": float(1.0 / np.sum(w ** 2)),
           "marks": marks_for(k, it, ds_reading),
           # one line only: a second one runs into the front view's title when that panel fills its height
           # (the haze-width caveat moved to the footer, 2026-12-24)
           "extra_lines": ["On the line, from the recording itself: triangles = DS sinks, circle = DS source, "
                           "star = where cells fire most."],
           "v5_bundle": J.get("bundle"), "bad_contacts": J.get("bad_contacts"),
           "note": "Reading only, frozen models; nothing trains on this recording (the user's 12-24 go-ahead)."}
    OUT.mkdir(parents=True, exist_ok=True)
    tmp = OUT / (k + ".json.tmp")
    tmp.write_text(json.dumps(rec, indent=1), encoding="utf-8")
    tmp.replace(OUT / (k + ".json"))
    rec.update({"_tops": tops, "_tilts": tilts, "_st": st, "_w": w})
    PM.draw(rec, g["S"], str(OUT / (k + ".png")))
    return rec


def _job(args):
    k, it, dsr = args
    t0 = time.time()
    rec = one(k, it, dsr)
    b = rec["blades"]
    return "%-22s upper %3.0f%% lower %3.0f%% both(2+) %3.0f%% hilus %3.0f%%; %.0f s" % (
        k, 100 * b["p_upper"], 100 * b["p_lower"], 100 * b["p_both2"], 100 * b["p_hilus"], time.time() - t0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--keys", default="")
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--redo", action="store_true")
    a = ap.parse_args()
    summ = json.load(open(SUMMARY, encoding="utf-8"))
    recs = {r["key"]: r for r in json.load(open(HERE / "data" / "recordings.json", encoding="utf-8"))}
    keys = [k for k in (a.keys.split(",") if a.keys else sorted(summ)) if k]
    todo = [(k, summ[k], recs[k].get("ds_reading")) for k in keys
            if a.redo or not (OUT / (k + ".png")).exists()]
    print(time.strftime("%H:%M:%S"), "%d maps to draw" % len(todo), flush=True)
    if a.jobs > 1:
        from multiprocessing import Pool
        with Pool(a.jobs) as pool:
            for line in pool.imap_unordered(_job, todo):
                print(time.strftime("%H:%M:%S"), line, flush=True)
    else:
        for t in todo:
            print(time.strftime("%H:%M:%S"), _job(t), flush=True)


if __name__ == "__main__":
    main()
