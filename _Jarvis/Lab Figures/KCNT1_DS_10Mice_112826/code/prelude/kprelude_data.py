"""KCNT1 prelude, the numbers (run on the VACC after the freeze and the menu data): everything the Root Canal, X-ray and
Extraction Room steps made, in one small file the prelude pages are drawn from (prelude.pkl), plus the gain of every
contact (the cubic test of the PTEN "low contacts" check).

  KBAT=<battery> KDEEP=<deep folder> KMENU=<menus folder> python kprelude_data.py
"""
import json
import os
import pickle
import sys
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
BAT = os.environ["KBAT"]
DEEP = os.environ["KDEEP"]
MENU = os.environ["KMENU"]
sys.path.insert(0, BAT)
import dsdata  # noqa: E402
import kmice  # noqa: E402

OUT = {"labs": kmice.LABS, "geno": kmice.GENO, "sex": kmice.SEX, "date": kmice.DATE, "session": kmice.SESSION,
       "entry": kmice.ENTRY, "gid": kmice.GIDS}
OUT["meta"] = {m["lab"]: m for m in json.load(open(os.path.join(BAT, "data", "meta.json")))}
_rc = pd.read_pickle(os.path.join(MENU, "rc_events.pkl"))
OUT["rc"] = {c: (_rc[c].astype(str).to_numpy() if _rc[c].dtype == object else _rc[c].to_numpy()) for c in _rc.columns}   # plain arrays (pandas differs on the desk)
OUT["rc_borders"] = json.load(open(os.path.join(MENU, "rc_borders.json"), encoding="utf-8"))
OUT["ids"] = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "k1_ids.json"))) if os.path.isfile(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "k1_ids.json")) else {}


def gains(V, base, bad_rows):
    """Each contact's LFP against the cubic prediction from two neighbours a side (-1, 4, 4, -1 over 6), outside +-30 ms
    of the DS peak: the slope (1 = in line with its neighbours)."""
    nr = V.shape[1]
    g = np.full(nr, np.nan)
    for r0 in range(2, nr - 2):
        if any(rr in bad_rows for rr in (r0 - 2, r0 - 1, r0, r0 + 1, r0 + 2)):
            continue
        pred = (-V[:, r0 - 2] + 4 * V[:, r0 - 1] + 4 * V[:, r0 + 1] - V[:, r0 + 2]) / 6.0
        pb, yb = pred[:, base].ravel(), V[:, r0][:, base].ravel()
        g[r0] = float((pb @ yb) / (pb @ pb)) if (pb @ pb) > 0 else np.nan
    return g


for es, tag in (("v6", "halo"), ("v8", "strict")):
    recs = dsdata.load(es)
    per = {}
    for r in recs:
        d = {"n": int(r.n), "ok": bool(r.ok), "band": tuple(int(x) for x in r.band), "contacts": [int(c) for c in r.contacts],
             "bad": [int(b) for b in r.bad], "hump_cut_row": r.hump_cut_row, "landmarks": r.landmarks, "dur_min": float(r.dur_min),
             "winner": r.winner, "winner_row": r.winner_row, "winner_si": r.winner_si, "group": r.group}
        cl = {}
        for k in dsdata.CLASSIFIERS:
            if r.has(k):
                L = r.labels[k]
                t = np.asarray(L["types"], int)
                cl[k] = {"si": float(L["si"]) if L.get("si") is not None else np.nan, "n1": int((t == 1).sum()), "n2": int((t == 2).sum()),
                         "eligible": bool(L.get("eligible", False)), "naming": (r.naming.get(k) or {}).get("verdict")}
        d["classifiers"] = cl
        if r.winner:
            t = r.types("winner")
            s = np.asarray((r.ds3w.get("winner") or {}).get("score", np.full(r.n, np.nan)), float)
            d3 = np.isfinite(s) & (np.abs(s) <= 0.5)
            d["types"] = {"ds1": int(((t == 1) & ~d3).sum()), "ds2": int(((t == 2) & ~d3).sum()), "ds3": int(d3.sum()),
                          "unscored": int((~np.isfinite(s)).sum())}
            d["winner_of"] = r.labels["winner"].get("winner_of")
        if tag == "halo":
            mu = np.asarray(r.csd_peak, float).mean(axis=0)
            d["mean_csd_peak"] = mu.astype(np.float32)
            d["mean_csd"] = np.asarray(r.csd, float).mean(axis=0).astype(np.float32)        # rows x time
            d["mean_lfp"] = np.asarray(r.lfp, float).mean(axis=0).astype(np.float32)
            d["t_ms"] = np.asarray(r.t_ms, np.float32)
            base = np.abs(np.asarray(r.t_ms, float)) > 30
            d["gain"] = gains(np.asarray(r.lfp, float), base, list(r.bad_rows)).astype(np.float32)
            if r.winner:
                t = r.types("winner")
                for c in (1, 2):
                    if (t == c).sum() >= 3:
                        d["mean_csd_peak_ds%d" % c] = np.asarray(r.csd_peak, float)[t == c].mean(axis=0).astype(np.float32)
        per[r.lab] = d
        print(tag, r.lab, r.n, r.winner, r.winner_row, None if r.winner_si is None else round(r.winner_si, 3), flush=True)
    OUT[tag] = per
pickle.dump(OUT, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "prelude.pkl"), "wb"), protocol=4)
print("saved prelude.pkl")
