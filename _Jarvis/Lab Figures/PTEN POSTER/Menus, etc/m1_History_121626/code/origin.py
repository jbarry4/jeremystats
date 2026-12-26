"""m1's three-axis distance from the controls, using all its DS2s and each detector's share of them."""
import json, os, sys
import numpy as np, pandas as pd
D = r"C:\Users\Z390\Desktop\jeremystats\Tool development\ICA\DS Signatures\data"
E = pd.read_pickle(os.path.join(D, "fu_compass.pkl"))
res = json.load(open(os.path.join(D, "fu_compass.json")))
CTL = ["m26", "m61", "m60", "m59", "m22", "m21", "m2"]
j = json.load(open(r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\app\GUI_logs\event_bank\pten_m1_s2_bfa98498290b@desktop-4h65ai7-d565.json", encoding="utf-8"))
ev = sorted(((e["start"], e.get("origin"), e.get("align_flag"), e.get("from_t")) for e in j["events"] if e["label"] == "Spike"))
ts = np.array([e[0] for e in ev])
m1 = E[E.lab == "m1"].copy()
print("m1 DS2s in the compass:", len(m1), "t range", m1.t.min(), m1.t.max())
k = np.clip(np.searchsorted(ts, m1.t.values), 1, ts.size - 1)
k = np.where(np.abs(ts[k - 1] - m1.t.values) <= np.abs(ts[k] - m1.t.values), k - 1, k)
d = np.abs(ts[k] - m1.t.values) * 1000
print("matched within 1 ms:", (d < 1).sum(), "of", len(m1), "max", d.max())
m1["origin"] = [ev[i][1] for i in k]
m1["moved"] = [ev[i][3] is not None for i in k]
print(m1.origin.value_counts().to_dict(), "moved by Lock:", int(m1.moved.sum()))
C3 = E.groupby("lab")[["x", "y", "h"]].median()
ref = C3.loc[CTL]
Cc = ref.to_numpy()
rng = np.random.default_rng(1)
sim = []
for _ in range(20000):
    kk = rng.multivariate_normal(Cc.mean(0), np.cov(Cc.T), size=7)
    sim.append(np.sqrt((((kk[6] - kk[:6].mean(0)) / kk[:6].std(0, ddof=1)) ** 2).sum()))
sim = np.array(sim)
def score(sub, name):
    c = sub[["x", "y", "h"]].median()
    # same as fu2: m1 against all 7 controls
    z = (c - ref.mean()) / ref.std(ddof=1)
    dist = float(np.sqrt((z ** 2).sum()))
    print("%-34s n=%3d  balance %+.1f  size %+.1f  fast %+.1f  -> distance %.2f  P %.3f" % (name, len(sub), z.x, z.y, z.h, dist, (sim >= dist).mean()))
    return dict(n=len(sub), balance=float(z.x), size=float(z.y), fast=float(z.h), dist=dist, p=float((sim >= dist).mean()))
out = {}
out["all"] = score(m1, "all DS2s (as in the report)")
out["incisor"] = score(m1[m1.origin.isin(["incisor", "both"])], "found by the DS detector (Incisor)")
out["doppler"] = score(m1[m1.origin == "doppler"], "found only by the IED detector")
out["unmoved"] = score(m1[~m1.moved], "not moved by Lock")
out["moved"] = score(m1[m1.moved], "moved by Lock")
print("report: m1 dist", res["whole"]["dist"]["m1"], "P", res["whole"]["single_p"]["m1"], "controls", {l: round(res["whole"]["dist"][l], 2) for l in CTL})
# per-origin raw medians against the control pattern
for o, g in m1.groupby("origin"):
    print(o, len(g), "median a %.2f b %.2f h %.2f dB" % (g.a.median(), g.b.median(), g.h.median()))
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "origin.json"), "w"), indent=1)
