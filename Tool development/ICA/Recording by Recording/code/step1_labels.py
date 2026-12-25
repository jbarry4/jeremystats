"""STEP 1. Every event of one recording with its class and DS type, from the same sources as the posters. Read only.

  python step1_labels.py PTEN m28
  python step1_labels.py KCNT1 m1604

Writes data/<lab>_labels.npz with:
  t        event time (s, the Root Canal / Lock stamp)
  cls      DS / BT / IED / outside  (PTEN: Halo run 6fa7fef7b7a3 v5, as PTEN poster v13; KCNT1: the tight border, as the
           KCNT1 poster's Figure 7, via b4data)
  drawn    True for the events the IED border was drawn from (KCNT1: the 30 hand-sorted Hom IEDs)
  dstype   1 DS1, 2 DS2, 3 DS3, 0 none: the battery's winner classifier (dsdata Rec.types("winner") with the DS3 cut at
           +-0.5), matched by time within 5 ms (DS events of the Halo set only)
and the recording's landmarks, band, bad contacts and contacts list from the frozen battery.
"""
import json
import os
import pickle
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "data")
LF = r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures"
SNAP = r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\app\GUI_logs\artifacts\snap"

proj, lab = sys.argv[1], sys.argv[2]

if proj == "PTEN":
    sys.path.insert(0, r"C:\Users\Z390\Desktop\DS_PTEN_figures_2026-11-16\battery")
    import dsdata  # noqa: E402
    run = json.load(open(os.path.join(SNAP, "6fa7fef7b7a3", "v5__df3d47cbc136.json"), encoding="utf-8"))["run"]
    cols = run["cols"]
    mouse = np.array(cols["mouse"])
    m = mouse == "PTEN|" + lab
    t = np.asarray(cols["t"], float)[m]
    raw = np.array(cols["cls"])[m]
    MAP = {"ds": "DS", "halo_ds": "DS", "both": "BT", "halo_amb": "BT", "pspike": "IED", "halo_pspike": "IED",
           "neither": "outside"}
    cls = np.array([MAP.get(c, "outside") for c in raw])
    drawn = np.zeros(t.size, bool)          # the 39 hand-picked IEDs are Root Canal stamps too; not marked separately here
    member = [x for x in run["members"] if x["mouse_key"] == "PTEN|" + lab][0]
    entry_id, gid = member["entry_id"], member["gid"]
    recs = dsdata.by_lab(dsdata.load("v6"))
else:
    sys.path.insert(0, os.path.join(LF, "KCNT1_DS_10Mice_IED_112826", "code", "b4"))
    import b4data as BD  # noqa: E402
    E = BD.events()
    kind = BD.kind("tight")
    m = E["lab"] == lab
    t = E["t"][m]
    cls = kind[m]
    d_all = np.zeros(E["t"].size, bool)
    d_all[np.array(BD.borders()["borders"][BD.KEYS["tight"]]["drawn_from"], int)] = True
    drawn = d_all[m]
    pre = pickle.load(open(os.path.join(LF, "KCNT1_DS_10Mice_112826", "code", "prelude", "prelude.pkl"), "rb"))
    entry_id, gid = pre["entry"][lab], pre["gid"][lab]
    bdir = os.path.join(LF, "KCNT1_DS_10Mice_112826", "code", "battery")
    sys.path.insert(0, bdir)
    import dsdata  # noqa: E402
    dsdata.DATA = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ica_cache", "kcnt1_battery")
    recs = dsdata.by_lab(dsdata.load("v6"))

r = recs[lab]
tw = r.types("winner")
s = (r.ds3w.get("winner") or {}).get("score")
if s is not None:
    s = np.asarray(s, float)
    tw = np.where(np.isfinite(s) & (np.abs(s) <= 0.5), 3, tw)
rt = np.asarray(r.times_s, float)
dstype = np.zeros(t.size, int)
for i, ti in enumerate(t):
    j = int(np.argmin(np.abs(rt - ti)))
    if abs(rt[j] - ti) <= 0.005:
        dstype[i] = tw[j]

os.makedirs(OUT, exist_ok=True)
np.savez(os.path.join(OUT, lab + "_labels.npz"), t=t, cls=cls, drawn=drawn, dstype=dstype,
         contacts=np.array(r.contacts), bad=np.array(r.bad), band=np.array(r.band),
         mean_csd_peak=r.mean_csd_peak, csd_ds_mean=r.csd.mean(axis=0), t_ms=r.t_ms,
         landmarks=json.dumps({k: (float(v) if np.isscalar(v) else list(map(float, v))) for k, v in r.landmarks.items()}),
         winner=str(r.winner), winner_si=float(r.winner_si or np.nan), entry_id=entry_id, gid=gid, proj=proj)
u, c = np.unique(cls, return_counts=True)
print(lab, dict(zip(u, c)), "drawn", int(drawn.sum()))
print("DS types (winner %s, SI %.3f):" % (r.winner, r.winner_si or np.nan),
      {k: int((dstype[cls == "DS"] == k).sum()) for k in (0, 1, 2, 3)})
print("matched DS events %d of battery %d" % (int((dstype > 0).sum()), rt.size))
print("contacts[:6]", list(r.contacts)[:6], "bad", r.bad, "band", r.band)
