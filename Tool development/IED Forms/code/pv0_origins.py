"""IED PROVENANCE 0 (12-18, rewritten). Which Jarvis detector found each event of the pooled Root Canal space.

  python pv0_origins.py      -> data/pv_origins.csv, data/pv_origins_report.json

THE FIRST PASS GUESSED, AND THE NUMBERS DID NOT ADD UP. The run artifact (6fa7fef7b7a3 v5, the PTEN baseline Halo
run, 5,100 events over 18 baseline recordings) carries no origin column, and sixteen of the eighteen pooled entries
it was built from had lost the `origin` their events once had -- a version's snapshot holds a time and a label
(eventbank.SNAP_FIELDS), so Lock's alignment, which reads from a version, wrote its new events without it. The
first pass went looking for a *sibling* pooling of the same recording that still had origins and joined by time.
That placed 63% of the events, left four recordings with nothing, and had to throw out a fifth, so no column of
counts ever summed to the whole.

THIS PASS DOES NOT GUESS. A pooled entry records exactly what it was made of -- both detector entries, both
versions, the merge window, whose stamp a merged event keeps -- so the pool is simply RUN AGAIN from those two
sets (backend/confluence.py, unchanged) and the origins are read off it. Checked, not trusted: the rebuilt counts
must reproduce the counts the pool itself recorded when it was made, or the rebuild is thrown away. All eighteen
reproduce them exactly, and every event of every pooled set now has an origin.

That rebuild now lives in Jarvis, not here (`app._pool_origins_rebuilt`, used by `app._rootcanal_origins`), so
the app's own origin counts and this figure cannot drift apart. See the CHANGELOG entry for 2026-12-18.

TWO ORIGINS, NOT THREE. A merged event (the Confluence) is one both detectors found, so it belongs to BOTH
detectors' lists rather than to a third thing of its own:

    Incisor origin  =  found by Incisor      =  incisor-only  +  merged
    Doppler origin  =  found by Doppler      =  doppler-only  +  merged

`inc` and `dop` are those two flags; `origin` keeps the raw three-way word the bank uses.

Read only: nothing is written inside Jarvis.
"""
import collections
import json
import os
import re
import sys
import warnings

warnings.filterwarnings("ignore")
APP = r"c:\Users\Z390\Desktop\jeremystats\_Jarvis\app"
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "data")
os.makedirs(OUT, exist_ok=True)
os.chdir(APP)
sys.path.insert(0, APP)
import logging  # noqa: E402
logging.getLogger("werkzeug").setLevel(logging.ERROR)
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from backend import app as A  # noqa: E402
from backend import confluence as CF  # noqa: E402
from backend import curation  # noqa: E402

TK = curation._tkey
WF, VER = "6fa7fef7b7a3", 5
KIND = {"ds": "DS", "halo_ds": "DS", "both": "BT", "halo_amb": "BT",
        "pspike": "IED", "halo_pspike": "IED", "neither": "far"}
STATS_KEYS = ("n", "n_ds", "n_ied", "merged", "incisor_only", "doppler_only")


def lab_of(label):
    """'m28' out of 'PTEN m28 s2 2024-06-18'."""
    m = re.search(r"\bm(\d+)\b", str(label or ""))
    return "m" + m.group(1) if m else str(label or "?")


# ------------------------------------------------------------------ the run
run = A.ARTIFACTS.payload(WF, VER)["run"]
c = run["cols"]
gids = c["gids"]
df = pd.DataFrame({"i": c["i"], "m": c["m"], "gid": [gids[k] for k in c["g"]], "mouse": c["mouse"],
                   "amp": c["amp"], "hf": c["hf"], "hw": c["hw"], "cls": c["cls"], "t": c["t"],
                   "ga": c["ga"], "gb": c["gb"]})
df["kind"] = df["cls"].map(KIND).fillna("none")
df["tkey"] = [TK(t) for t in df["t"]]
assert len(df) == run["n"], "row count does not match run['n']"
print("run %s v%d: %d events, %d recordings, by %s, %s"
      % (WF, VER, len(df), df.gid.nunique(), run.get("by"), run.get("at")))
print("classes:", {k: int(v) for k, v in df.kind.value_counts().items()})

# ------------------------------------------------------------------ the origins, per recording
lab_by_m, origins, routes = {}, [None] * len(df), [None] * len(df)
report = []
for m_i, mem in enumerate(run["members"]):
    eid = mem.get("entry_id")
    rec = A.BANK.get(eid) or {}
    lab = lab_of(mem.get("session_label"))
    lab_by_m[m_i] = lab
    idx = df.index[df.m == m_i]
    keys = [df.tkey[k] for k in idx]
    p = (rec.get("source") or {}).get("parameters") or {}
    want = p.get("stats") or {}

    # what the entry's own events still say, and what the rebuild says
    said = {}
    for ev in (rec.get("events") or []):
        if ev.get("origin"):
            for t in (ev.get("start"), ev.get("from_t")):
                k = TK(t)
                if k is not None:
                    said.setdefault(k, ev["origin"])
    rebuilt = A._pool_origins_rebuilt(rec)
    org = A._rootcanal_origins(rec, None)

    # the rebuild's own counts, against the counts the pool recorded when it was made
    check, got_stats = None, {}
    if rebuilt:
        for ds_v, ied_v in ((p.get("ds_version_id") or p.get("ds_version"),
                             p.get("ied_version_id") or p.get("ied_version")), (None, None)):
            try:
                inp = A._cf_inputs({"gid": rec.get("gid"), "ds_entry": p.get("ds_entry"),
                                    "ied_entry": p.get("ied_entry"), "ds_version": ds_v,
                                    "ied_version": ied_v, "window_ms": p.get("window_ms"),
                                    "keep": p.get("keep") or "incisor"})
                _ev, st = CF.pool(inp["ds_events"], inp["ied_events"], inp["win"], inp["keep"])
            except Exception:                                      # noqa: BLE001
                continue
            if all(want.get(k) == st.get(k) for k in STATS_KEYS if want.get(k) is not None):
                got_stats = {k: st[k] for k in STATS_KEYS}
                check = "exact" if ds_v is not None else "exact (read at the tip: the recorded version name " \
                                                         "no longer resolves)"
                break

    for ix, k in zip(idx, keys):
        o = org.get(k)
        origins[ix] = o
        routes[ix] = ("recorded" if said.get(k) else ("rebuilt" if o else None))
    n_ok = sum(1 for k in keys if org.get(k))
    live = rec.get("events") or []
    n_live = sum(1 for ev in live if org.get(TK(ev.get("start"))) or org.get(TK(ev.get("from_t"))))
    report.append({
        "m": m_i, "lab": lab, "gid": rec.get("gid"), "entry": eid,
        "session_label": mem.get("session_label"),
        "pooled_from": {k: p.get(k) for k in ("ds_entry", "ds_version", "ds_version_id", "ied_entry",
                                              "ied_version", "ied_version_id", "window_ms", "keep")},
        "recorded_stats": {k: want.get(k) for k in STATS_KEYS},
        "rebuilt_stats": got_stats, "check": check,
        "n_events_still_saying": len(said), "n_rebuilt_keys": len(rebuilt),
        "n_live": len(live), "n_live_with_origin": n_live,
        "n_run": len(keys), "n_run_with_origin": n_ok,
    })
    print("%-5s %-26s run %4d/%4d   live %4d/%4d   pool said %4d   rebuilt %5d   counts %s"
          % (lab, (mem.get("session_label") or "")[:26], n_ok, len(keys), n_live, len(live),
             len(said), len(rebuilt), check or "COULD NOT REBUILD"), flush=True)

df["lab"] = df["m"].map(lab_by_m)
df["origin"] = pd.Series(origins, index=df.index)
df["route"] = pd.Series(routes, index=df.index)
df["inc"] = df.origin.isin(["incisor", "both"])
df["dop"] = df.origin.isin(["doppler", "both"])

got = df.origin.notna()
print("\ncoverage: %d / %d events carry an origin (%.1f%%)" % (got.sum(), len(df), 100.0 * got.mean()))
print("by origin:", {str(k): int(v) for k, v in df.origin.value_counts(dropna=False).items()})
print("by route :", {str(k): int(v) for k, v in df.route.value_counts(dropna=False).items()})

# ---- the numbers have to add up, per recording and over the whole run
bad = []
for m_i, g in df.groupby("m"):
    n = len(g)
    s = int((g.origin == "incisor").sum()) + int((g.origin == "both").sum()) + int((g.origin == "doppler").sum())
    if s != n:
        bad.append((lab_by_m[m_i], n, s))
print("per recording, incisor-only + merged + doppler-only == all events:",
      "yes, all 18" if not bad else "NO: %s" % bad)
print("over the run: %d + %d + %d = %d of %d"
      % ((df.origin == "incisor").sum(), (df.origin == "both").sum(), (df.origin == "doppler").sum(),
         int(got.sum()), len(df)))

print("\nclass x origin:")
tab = pd.crosstab(df.kind, df.origin.fillna("(none)"))
print(tab.to_string())
print("\nclass x detector (a merged event is in both columns):")
two = pd.DataFrame({"Incisor origin": df.groupby("kind").inc.sum(), "Doppler origin": df.groupby("kind").dop.sum(),
                    "all": df.groupby("kind").size()})
print(two.to_string())

ied = df[df.kind == "IED"]
print("\nTHE QUESTION: of %d IED-class events, %d were found by Incisor (%.0f%%) -- %d by Incisor alone, %d by "
      "both; %d were Doppler's alone (%.0f%%)"
      % (len(ied), int(ied.inc.sum()), 100.0 * ied.inc.mean(), int((ied.origin == "incisor").sum()),
         int((ied.origin == "both").sum()), int((ied.origin == "doppler").sum()),
         100.0 * (ied.origin == "doppler").mean()))
print("\nIEDs per mouse by origin:")
print(pd.crosstab(ied.lab, ied.origin).to_string())

df.drop(columns=["tkey"]).to_csv(os.path.join(OUT, "pv_origins.csv"), index=False)
json.dump({"run": {"wf": WF, "ver": VER, "n": int(run["n"]), "at": run.get("at"), "by": run.get("by")},
           "coverage": {"n": int(len(df)), "with_origin": int(got.sum()),
                        "by_origin": {str(k): int(v) for k, v in df.origin.value_counts(dropna=False).items()},
                        "by_route": {str(k): int(v) for k, v in df.route.value_counts(dropna=False).items()},
                        "adds_up": not bad},
           "class_by_origin": {k: {kk: int(vv) for kk, vv in v.items()} for k, v in tab.to_dict("index").items()},
           "recordings": report},
          open(os.path.join(OUT, "pv_origins_report.json"), "w"), indent=1, default=str)
print("\nsaved to", OUT)
