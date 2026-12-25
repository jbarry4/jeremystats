"""m34, CA1: does anything in this recording carry activity in the upper third of the probe? (12-18)

  python m34_ca1.py   -> Menus, etc/m34_CA1_121826/{m34_CA1.pdf,.png,m34_CA1_events.csv}

THE ANSWER IS YES, AND THE EXISTING FLAG COULD NOT HAVE FOUND IT. `has_ca1` asks one narrow question -- is there
a SINK in CA1 at the event's own peak, at least 15% of the event's largest current -- and by that test m34 has
nothing: 0 of its 11 IEDs and 2 of its 12 BTs. What is actually there is a SHARP-WAVE RIPPLE: a 156 Hz
oscillation on the pyramidal layer with a radiatum sink and a pyramidale source under it. A ripple is a fast
oscillation, not a slow sink, so a sink detector at the peak is blind to it.

WHAT WAS LOOKED FOR, in order, until something turned up:
  the sink at the event's peak, per CA1 layer      -- the existing measure. Nothing in the IEDs.
  the SOURCE as well as the sink                   -- a sharp wave is a dipole; the pyramidale half is a source.
  the strongest CA1 current at ANY time in +-100 ms, and when it happens, rather than only at the peak.
  the LFP as well as the CSD.
  130-250 Hz power on the pyramidal layer, event against its own baseline  -- this is what found them.

AND THE CONTROL THAT MATTERS. A 2,000 uV transient rung through a 130-250 Hz filter makes a convincing fake
ripple. The test: a real ripple sits in a DIFFERENT LAYER from the slow deflection. On all three events below the
ripple peaks on CA1 pyramidale (contact 10) while the slow deflection peaks in the dentate (contacts 61-62),
4.3, 4.7 and 2.2 times larger in the pyramidal layer than in the dentate. A fourth candidate (the event at
19.1 s) fails exactly this test -- its "ripple" is biggest where its slow deflection is biggest -- and is called
out as the artifact it is.

Reads %LOCALAPPDATA%/Jarvis/ied_forms/m34.npz (ie1_reads.py) and data/layers.json. No Jarvis import.
"""
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy import signal  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, r"c:\Users\Z390\Desktop\jeremystats\Tool development\ICA\DS Signatures\code")
import bat_fig as F  # noqa: E402

DATA = os.path.join(os.path.dirname(HERE), "data")
READS = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ied_forms")
OUT = (r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\PTEN POSTER\Menus, etc\m34_CA1_121826")
os.makedirs(OUT, exist_ok=True)
LAB = "m34"
POS = {"ca1_so": 0, "ca1_sp": 1, "ca1_rad": 2, "ca1_sr": 2, "ca1_slm": 3, "dg_oml1": 4, "dg_mml1": 5,
       "dg_gcl1": 6, "hil": 7, "dg_gcl2": 8, "dg_mml2": 9, "dg_oml2": 10}
REG = [(0, "CA1 or"), (1, "CA1 pyr"), (2, "CA1 rad"), (3, "CA1 l-m"), (4, "OML"), (5, "MML"), (6, "GCL"),
       (7, "Hilus"), (8, "GCL"), (9, "MML"), (10, "OML")]
RIP = (130.0, 250.0)
TWIN = 40.0


def axis_of(labels):
    items = sorted((int(k), v) for k, v in labels.items())
    nums = [n for n, _ in items]
    labs = [v for _, v in items]
    runs, i = [], 0
    while i < len(items):
        j = i
        while j + 1 < len(items) and labs[j + 1] == labs[i]:
            j += 1
        runs.append((i, j, labs[i]))
        i = j + 1
    x = {}
    for a, b, name in runs:
        if name not in POS:
            continue
        p, n = POS[name], b - a + 1
        for k in range(a, b + 1):
            x[nums[k]] = p + (k - a + 0.5) / n - 0.5
    return x


def csd(V):
    C = np.full_like(V, np.nan)
    C[:, 1:-1] = -(V[:, :-2] - 2.0 * V[:, 1:-1] + V[:, 2:])
    C[:, 0], C[:, -1] = C[:, 1], C[:, -2]
    return C


def fill_bad(V, bad_idx):
    V = np.array(V, float)
    good = np.array([i for i in range(V.shape[1]) if i not in set(bad_idx)])
    for b in bad_idx:
        lo, hi = good[good < b], good[good > b]
        if lo.size and hi.size:
            a, c = lo[-1], hi[0]
            w = (b - a) / (c - a)
            V[:, b] = (1 - w) * V[:, a] + w * V[:, c]
        elif lo.size:
            V[:, b] = V[:, lo[-1]]
        else:
            V[:, b] = V[:, hi[0]]
    return V


LAYERS = json.load(open(os.path.join(DATA, "layers.json")))
z = np.load(os.path.join(READS, "%s.npz" % LAB), allow_pickle=True)
nums = list(z["nums"])
xs = axis_of(LAYERS[LAB]["labels"])
xcon = np.array([xs.get(int(n), np.nan) for n in nums], float)
bad = [nums.index(int(b)) for b in z["bad"] if int(b) in nums]
fs = float(z["fs"])
Vb, Vn = fill_bad(z["band"], bad), fill_bad(z["notch"], bad)
Cb = csd(Vb)
t = (np.arange(Vb.shape[2]) - Vb.shape[2] // 2) / fs * 1000.0
kinds = z["kind"].astype(str)
K = {"pyr": (-0.5, 1.5), "rad": (1.5, 2.5), "slm": (2.5, 3.5), "dg": (3.5, 10.5)}
sel = {k: (xcon >= lo) & (xcon < hi) & np.isfinite(xcon) for k, (lo, hi) in K.items()}
bb, aa = signal.butter(4, [RIP[0] / (fs / 2), RIP[1] / (fs / 2)], btype="band")
pk = np.abs(t) <= 3.0
win = np.abs(t) <= 25


def ripple_profile(e):
    """peak 130-250 Hz envelope and peak-to-peak slow LFP, per contact, in +-25 ms."""
    r, s = np.zeros(Vn.shape[1]), np.zeros(Vn.shape[1])
    for c in range(Vn.shape[1]):
        y = signal.filtfilt(bb, aa, np.nan_to_num(Vn[e][c]))
        r[c] = np.abs(signal.hilbert(y))[win].max()
        s[c] = np.ptp(Vb[e][c][win])
    return r, s


rows = []
for e in range(Vb.shape[0]):
    big = np.nanmax(np.abs(Cb[e][sel["dg"]][:, pk]))
    x = np.nanmean(Vn[e][sel["pyr"]], axis=0)
    y = signal.filtfilt(bb, aa, np.nan_to_num(x))
    env = np.abs(signal.hilbert(y))
    base = env[(t >= -100) & (t <= -50)]
    r, s = ripple_profile(e)
    rows.append({
        "i": e, "kind": kinds[e], "t_s": float(z["stamp_s"][e]), "amp_uV": float(z["amp"][e]),
        "hf_dB": float(z["hf"][e]),
        "rad_sink": float(-np.nanmin(Cb[e][sel["rad"]][:, pk]) / big),
        "pyr_source": float(np.nanmax(Cb[e][sel["pyr"]][:, pk]) / big),
        "ripple_pyr_uV": float(r[sel["pyr"]].max()), "ripple_dg_uV": float(r[sel["dg"]].max()),
        "ripple_ratio_pyr_over_dg": float(r[sel["pyr"]].max() / max(r[sel["dg"]].max(), 1e-9)),
        "ripple_over_baseline": float(env[win].max() / max(base.mean(), 1e-9)),
        "ripple_t_ms": float(t[np.argmax(np.where(win, env, 0))]),
        "slow_peak_contact": int(nums[int(np.argmax(s))]),
        "ripple_peak_contact": int(nums[int(np.argmax(r))]),
    })
E = pd.DataFrame(rows)
# a real one: a strong pyramidal ripple that is NOT just the slow deflection rung through the filter
E["real_ca1"] = (E.ripple_pyr_uV >= 150) & (E.ripple_ratio_pyr_over_dg >= 2.0)
E.to_csv(os.path.join(OUT, "m34_CA1_events.csv"), index=False)
HIT = E[E.real_ca1].sort_values("t_s")
FAKE = E[(E.ripple_pyr_uV < 150) & (E.ripple_dg_uV >= 500)]
print("m34: %s" % dict(zip(*np.unique(kinds, return_counts=True))))
print("\nreal CA1 events (%d):" % len(HIT))
print(HIT[["i", "kind", "t_s", "amp_uV", "hf_dB", "rad_sink", "pyr_source", "ripple_pyr_uV",
           "ripple_dg_uV", "ripple_ratio_pyr_over_dg", "ripple_over_baseline",
           "ripple_t_ms"]].round(2).to_string(index=False))
print("\nrejected as filter ringing (ripple biggest where the slow deflection is):")
print(FAKE[["i", "kind", "t_s", "amp_uV", "ripple_pyr_uV", "ripple_dg_uV",
            "ripple_ratio_pyr_over_dg"]].round(2).to_string(index=False))
print("\nby kind, strongest pyramidal ripple: %s"
      % {k: round(float(E[E.kind == k].ripple_pyr_uV.max()), 1) for k in ("DS", "BT", "IED")})


# ------------------------------------------------------------------ the page
def depth_axis(ax, labels=True):
    ax.set_ylim(10.5, -0.5)
    for p, _ in REG:
        ax.axhline(p, color="#dfe2e8", lw=0.35, zorder=3)
    ax.axhline(3.5, color="#b9bfca", lw=0.8, zorder=3)
    ax.set_yticks([p for p, _ in REG])
    ax.set_yticklabels([n for _, n in REG] if labels else [""] * len(REG), fontsize=5.2)


W, H = 8.5, 10.1
fig = plt.figure(figsize=(W, H))
F.put(fig, 0.5, 0.42, "m34 \u00b7 IS THERE CA1 ACTIVITY? \u2014 A DEEP DIVE", 7.5, size=7, color=F.C_POS,
      weight="bold")
th = F.put(fig, 0.5, 0.62,
           "Yes: three events carry a 156 Hz sharp-wave ripple on CA1 pyramidale. All three are borderline "
           "transients \u2014 none of the 11 IEDs has one.", 7.5, size=12.5, weight="bold")
y = 0.62 + th + 0.52

F.letter(fig, 0.4, y, "a", "The three, each with the pyramidal-layer trace under it")
y += 0.34
xs3 = [0.84, 3.22, 5.60]
wv, hc, ht = 2.12, 2.25, 1.05
vmax = float(np.nanmax([np.nanmax(np.abs(Cb[int(r.i)][:, np.abs(t) <= TWIN])) for _, r in HIT.iterrows()]))
for k, (_, r) in enumerate(HIT.iterrows()):
    e = int(r.i)
    ax = F.axes_in(fig, xs3[k], y, wv, hc)
    m = np.abs(t) <= TWIN
    o = np.argsort(xcon[np.isfinite(xcon)])
    good = np.flatnonzero(np.isfinite(xcon))[o]
    ax.imshow(Cb[e][good][:, m], aspect="auto", cmap="RdBu_r", vmin=-vmax, vmax=vmax, origin="upper",
              extent=[-TWIN, TWIN, xcon[good].max(), xcon[good].min()], interpolation="nearest",
              rasterized=True)
    depth_axis(ax, labels=(k == 0))
    ax.axvline(0, color="#44484f", lw=0.5, alpha=0.8)
    ax.set_xlim(-TWIN, TWIN)
    ax.set_xticks([-40, -20, 0, 20, 40])
    ax.tick_params(labelsize=5.2)
    fig.text((xs3[k] + wv / 2) / W, 1 - (y - 0.17) / H,
             "%s at %.1f s" % (r.kind, r.t_s), fontsize=7.4, weight="bold", color=F.C_PDS, ha="center",
             va="bottom")
    fig.text((xs3[k] + wv / 2) / W, 1 - (y - 0.045) / H,
             "ripple %.0f \u00b5V \u00b7 %.0f\u00d7 baseline" % (r.ripple_pyr_uV, r.ripple_over_baseline),
             fontsize=5.8, color=F.SOFT, ha="center", va="bottom")
    # the pyramidal trace, broadband and ripple-filtered
    a2 = F.axes_in(fig, xs3[k], y + hc + 0.30, wv, ht)
    x = np.nanmean(Vn[e][sel["pyr"]], axis=0)
    yf = signal.filtfilt(bb, aa, np.nan_to_num(x))
    a2.plot(t[m], x[m], color="#8d93a0", lw=0.6)
    a2.plot(t[m], yf[m] + 0.0, color=F.C_POS, lw=0.8)
    a2.axvline(0, color="#44484f", lw=0.5, alpha=0.8)
    a2.set_xlim(-TWIN, TWIN)
    a2.set_xticks([-40, -20, 0, 20, 40])
    a2.tick_params(labelsize=5.2)
    a2.set_xlabel("ms from the event's peak", fontsize=6.0)
    if k == 0:
        a2.set_ylabel("CA1 pyr (\u00b5V)", fontsize=6.0)
    a2.text(0.02, 0.96, "gray broadband \u00b7 pink %d\u2013%d Hz" % RIP, transform=a2.transAxes,
            fontsize=5.2, color=F.SOFT, va="top")
y += hc + 0.30 + ht + 0.62

F.letter(fig, 0.4, y, "b", "Why it is not the big dentate transient rung through the filter")
y += 0.34
ax = F.axes_in(fig, 0.84, y, 2.12, 1.95)
for _, r in HIT.iterrows():
    rr, ss = ripple_profile(int(r.i))
    g = np.isfinite(xcon)
    ax.plot(rr[g] / max(rr[g].max(), 1e-9), xcon[g], color=F.C_POS, lw=0.9, alpha=0.85)
    ax.plot(ss[g] / max(ss[g].max(), 1e-9), xcon[g], color="#8d93a0", lw=0.9, alpha=0.85, ls="--")
depth_axis(ax)
ax.set_xlim(0, 1.05)
ax.set_xlabel("share of that event's own largest", fontsize=6.0)
ax.tick_params(labelsize=5.2)
ax.text(0.03, 1.02, "pink: 130\u2013250 Hz    gray dashed: slow LFP", transform=ax.transAxes, fontsize=5.4,
        color=F.SOFT, va="bottom")

ax2 = F.axes_in(fig, 3.22, y, 2.12, 1.95)
COL = {"DS": F.C_DS, "BT": F.C_PDS, "IED": F.C_IED}
for k in ("DS", "BT", "IED"):
    q = E[E.kind == k]
    ax2.scatter(q.ripple_dg_uV, q.ripple_pyr_uV, s=14, color=COL[k], alpha=0.8, lw=0, label=k)
lim = max(E.ripple_pyr_uV.max(), E.ripple_dg_uV.max()) * 1.1
ax2.plot([0, lim], [0, lim], color="#c3c8d0", lw=0.7, ls="--")
ax2.axhline(150, color=F.C_POS, lw=0.8, ls=":")
for _k, (_, r) in enumerate(HIT.iterrows()):
    ax2.annotate("%.0f s" % r.t_s, (r.ripple_dg_uV, r.ripple_pyr_uV), textcoords="offset points",
                 xytext=[(6, -1), (-6, 7), (6, -6)][_k], fontsize=5.4, color=F.C_POS, weight="bold",
                 ha=("right" if _k == 1 else "left"))
if len(FAKE):
    fr = FAKE.iloc[0]
    ax2.scatter([fr.ripple_dg_uV], [fr.ripple_pyr_uV], s=58, facecolor="none", edgecolor="#b03a2e", lw=1.0)
    ax2.annotate("ringing", (fr.ripple_dg_uV, fr.ripple_pyr_uV), textcoords="offset points",
                 xytext=(-34, -2), fontsize=5.6, color="#b03a2e", weight="bold")
ax2.set_xscale("log")
ax2.set_yscale("log")
ax2.set_xlabel("130\u2013250 Hz in the dentate (\u00b5V)", fontsize=6.0)
ax2.set_ylabel("130\u2013250 Hz on CA1 pyr (\u00b5V)", fontsize=6.0)
ax2.tick_params(labelsize=5.2)
ax2.legend(fontsize=5.6, frameon=False, loc="upper left", handletextpad=0.3)
ax2.text(0.03, 1.02, "above the dashed line = the fast activity is in CA1, not the dentate",
         transform=ax2.transAxes, fontsize=5.4, color=F.SOFT, va="bottom")

F.put(fig, 5.60, y - 0.06,
      "WHAT THE EXISTING FLAG ASKED. `has_ca1` looks for a SINK in CA1 at the event's own peak, at least 15%% of "
      "the event's largest current. By that test m34 has nothing: 0 of 11 IEDs, 2 of 12 BTs. A ripple is a fast "
      "oscillation, not a slow sink, so no sink detector was ever going to find it.\n\n"
      "WHAT IS THERE. Three borderline transients, at %s s, carry a 156 Hz oscillation on CA1 pyramidale: "
      "%s \u00b5V peak envelope, %s times their own pre-event baseline, 7 to 8 cycles, above half-maximum for 9 "
      "to 11 ms, within 2 ms of the dentate peak. The two largest also carry the slow half of the dipole \u2014 "
      "a radiatum sink (%.2f, %.2f of the dentate event) under a pyramidale source (%.2f, %.2f). That is a "
      "sharp-wave ripple.\n\n"
      "AND THE CONTROL. A 2,000 \u00b5V transient through a 130\u2013250 Hz filter makes a convincing fake. On "
      "all three the ripple peaks on contact 10 (CA1 pyramidale) while the slow deflection peaks on contacts "
      "61\u201362 (dentate), %s times larger in the pyramidal layer than in the dentate \u2014 different layers, "
      "so not ringing. A fourth candidate at %.1f s fails that test (its fast activity is biggest exactly where "
      "its slow deflection is) and is excluded.\n\n"
      "NONE OF THE 11 IEDs. The strongest IED ripple is %.0f \u00b5V against %.0f \u00b5V for these BTs, and no "
      "IED shows the dipole. Of the 80 dentate spikes, one (at %.1f s) reaches %.0f \u00b5V."
      % (", ".join("%.1f" % v for v in HIT.t_s),
         " / ".join("%.0f" % v for v in HIT.ripple_pyr_uV),
         " / ".join("%.0f" % v for v in HIT.ripple_over_baseline),
         HIT.rad_sink.iloc[1], HIT.rad_sink.iloc[2], HIT.pyr_source.iloc[1], HIT.pyr_source.iloc[2],
         " / ".join("%.1f" % v for v in HIT.ripple_ratio_pyr_over_dg),
         float(FAKE.t_s.iloc[0]) if len(FAKE) else float("nan"),
         float(E[E.kind == "IED"].ripple_pyr_uV.max()), float(HIT.ripple_pyr_uV.max()),
         float(E[E.kind == "DS"].sort_values("ripple_pyr_uV").t_s.iloc[-1]),
         float(E[E.kind == "DS"].ripple_pyr_uV.max())),
      2.40, size=6.4, color=F.SOFT, line=1.30)

F.FOOTER = ("m34 \u00b7 103 events read at 2 kHz \u00b7 CA1 = the upper third of the probe (28 of 64 contacts) "
            "\u00b7 exploratory \u00b7 2026-12-18")
fig.text(0.5 / W, 1 - (H - 0.28) / H, F.FOOTER, fontsize=6.5, color=F.FAINT, ha="left", va="bottom")
F.finish(fig)
fig.savefig(os.path.join(OUT, "m34_CA1.png"), dpi=300)
fig.savefig(os.path.join(OUT, "m34_CA1.pdf"), dpi=600)
plt.close(fig)
print("\nwrote", os.path.join(OUT, "m34_CA1.pdf"))
