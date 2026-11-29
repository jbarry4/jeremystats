"""Second story, poster panel: after each dentate spike the dentate's gamma (30-60 Hz) swells in WT mice; with KCNT1 gene dose
that swell fades, and in Hom it turns into a dip. Poster style (v11 style.py). Light: reads the before / after battery's
per-mouse values (around.pkl) and the peri-DS time courses (peri_profile.py's file), both made on the VACC.

  python fig_gamma.py <around.pkl> <peri.npz> <set: v6> <out stem>
"""
import ast
import os
import pickle
import sys

import numpy as np
from scipy import stats as st

POSTER = r"C:\Users\info\Desktop\JeremyStats\_Jarvis\Lab Figures\_KCNT1 POSTER\code\v11"
sys.path.insert(0, POSTER)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import style as S  # noqa: E402
import perm  # noqa: E402

apath, ppath, es, stem = sys.argv[1:5]
A = pickle.load(open(apath, "rb"))["measures"]
Z = np.load(ppath)
LABS = ["m1619", "m526", "m1609", "m576", "m1606", "m530", "m1603", "m306", "m1604"]
GENO = {"m1619": "WT", "m526": "WT", "m1609": "Het", "m576": "Het", "m1606": "Het", "m530": "Het", "m1603": "Hom", "m306": "Hom",
        "m1604": "Hom"}
DOSE = np.array([{"WT": 0, "Het": 1, "Hom": 2}[GENO[l]] for l in LABS], float)
GORD = ("WT", "Het", "Hom")


def vals(name):
    m = A["around|%s|%s||all" % (name, es)]
    v = m["values"]
    if isinstance(v, str):
        v = ast.literal_eval(v.replace("nan", "None"))
    return np.array([np.nan if v.get(l) is None else float(v[l]) for l in LABS])


# the family: 30-60 Hz after over before, every depth and both windows (the battery's 14 measures)
fam = [k.split("|")[1] for k in A if k.startswith("around|prepost_30-60_") and k.endswith("|%s||all" % es)]
X = np.array([vals(n) for n in fam])
keep = [i for i in range(len(fam)) if np.isfinite(X[i]).sum() >= 8]
fam, X = [fam[i] for i in keep], X[keep]


def mean_rho(x_rows, g):
    return np.mean([st.spearmanr(g[np.isfinite(r)], r[np.isfinite(r)])[0] for r in x_rows])


obs = mean_rho(X, DOSE)
null = np.array([mean_rho(X, g) for g in perm.PERMS])
p_fam = float(np.mean(np.abs(null) >= abs(obs) - 1e-12))
neg = int(sum(st.spearmanr(DOSE[np.isfinite(r)], r[np.isfinite(r)])[0] < 0 for r in X))

W, H = 13.0, 4.75
fig = S.figure(W, H)
TOP, HH = 0.62, 3.25
t = np.arange(101) * 10 - 500.0
# ---------------------------------------------------------------- a: the time course, whole shank, each mouse on its own before
ax = S.ax_at(fig, 1.15, TOP, 3.4, HH)
curves = {}
for l in LABS:
    ev = Z[l + "|ev_mean"][3]                      # 30-60 Hz, contacts x time
    ok = np.isfinite(ev).all(axis=1) & (ev.mean(axis=1) > 0)
    c = ev[ok].mean(axis=0)
    base = c[(t >= -150) & (t <= -50)].mean()
    curves[l] = 100 * (c / base - 1)
for g in GORD:
    C = np.array([curves[l] for l in LABS if GENO[l] == g])
    m = C.mean(axis=0)
    if len(C) > 1:
        se = C.std(axis=0) / np.sqrt(len(C))
        ax.fill_between(t, m - se, m + se, color=S.GENO[g], alpha=0.15, lw=0)
    ax.plot(t, m, color=S.GENO[g], lw=2.6, label="%s (%d)" % (g, len(C)))
ax.axvspan(-150, -50, color=S.GRID, zorder=0, lw=0)
ax.axvspan(50, 150, color="#DCE9F5", zorder=0, lw=0)
ax.axhline(0, color=S.FAINT, lw=1.0)
ax.axvline(0, color=S.FAINT, lw=1.0, ls=(0, (3, 3)))
ax.set_xlim(-300, 300)
ax.set_ylim(-35, 95)
ax.set_xlabel("Time from the DS peak (ms)", fontsize=S.LABEL)
ax.set_ylabel("30-60 Hz power\n(% change from before)", fontsize=S.LABEL)
ax.text(-100, -31, "before", ha="center", fontsize=S.SMALL, color=S.SOFT)
ax.text(100, -31, "after", ha="center", fontsize=S.SMALL, color="#2171B5")
ax.legend(loc="upper left", fontsize=S.NOTE, title="mice", title_fontsize=S.SMALL)
S.text_at(fig, 0.12, 0.05, "a", fontsize=S.TITLE + 3, fontweight="bold")
S.text_at(fig, 0.42, 0.09, "Gamma around each dentate spike", fontsize=S.TITLE, fontweight="bold")

# ---------------------------------------------------------------- b: mouse by mouse, after over before (50-150 ms), whole shank
bx = S.ax_at(fig, 5.95, TOP, 2.55, HH)
x = vals("prepost_30-60_near_shank")
pc = 100 * (2 ** x - 1)
for i, g in enumerate(GORD):
    ls = [j for j, l in enumerate(LABS) if GENO[l] == g]
    v = pc[ls]
    o = np.argsort(v)
    xs = i + (np.linspace(-0.14, 0.14, len(v)) if len(v) > 1 else np.zeros(1))
    bx.scatter(xs, v[o], s=110, color=S.GENO[g], edgecolor="white", lw=1.2, zorder=4)
    bx.plot([i - 0.24, i + 0.24], [np.median(v)] * 2, color=S.INK, lw=2.2, zorder=3)
    ys, last = [], -1e9
    for v_ in v[o]:                                   # labels kept apart (at least 0.9 points of the axis) so none overlap
        y_ = max(v_, last + 0.9)
        ys.append(y_)
        last = y_
    for y_, j in zip(ys, [ls[k] for k in o]):
        bx.text(i + 0.29, y_, LABS[j][1:], fontsize=S.SMALL, color=S.SOFT, va="center")
bx.axhline(0, color=S.FAINT, lw=1.0)
bx.set_xticks(range(3))
bx.set_xticklabels(GORD)
for tl, g in zip(bx.get_xticklabels(), GORD):
    tl.set_color(S.GENO[g])
    tl.set_fontweight("bold")
bx.set_xlim(-0.5, 2.65)
bx.set_ylabel("Gamma after the DS\n(% of before, median DS)", fontsize=S.LABEL)
rho, prho = perm.dose_rho(DOSE, x)
bx.text(0.03, 0.03, "gene dose ρ %+.2f\nP %s (exact)" % (rho, perm.pf(prho)), transform=bx.transAxes, fontsize=S.SMALL, va="bottom",
        ha="left")
S.text_at(fig, 5.08, 0.05, "b", fontsize=S.TITLE + 3, fontweight="bold")
S.text_at(fig, 5.38, 0.09, "Mouse by mouse", fontsize=S.TITLE, fontweight="bold")

# ---------------------------------------------------------------- c: every depth and window of the battery: the gene-dose rho
cx = S.ax_at(fig, 10.15, TOP, 2.6, HH)
lab = []
rs = []
for n, r in zip(fam, X):
    rr = st.spearmanr(DOSE[np.isfinite(r)], r[np.isfinite(r)])[0]
    win = "50-150 ms" if "_near_" in n else "200-500 ms"
    where = n.split("_", 3)[-1].replace("near_", "").replace("far_", "")
    lab.append((win, where))
    rs.append(rr)
order = sorted(range(len(rs)), key=lambda i: (lab[i][0] != "50-150 ms", lab[i][1]))
cols = ["#2171B5" if lab[i][0] == "50-150 ms" else "#9ECAE1" for i in order]
cx.barh(range(len(order)), [rs[i] for i in order], color=cols, height=0.7)
cx.axvline(0, color=S.INK, lw=1.0)
cx.set_yticks(range(len(order)))
cx.set_yticklabels([("whole shank" if lab[i][1] == "shank" else "u " + lab[i][1].lstrip("u").replace("_", " to ")) for i in order],
                   fontsize=S.SMALL)
cx.invert_yaxis()
cx.set_xlim(-1, 0.75)
cx.set_xlabel("Gene-dose ρ", fontsize=S.LABEL)
n_near = sum(1 for i in order if lab[i][0] == "50-150 ms")
cx.text(0.06, 0.0, "50-150 ms\nafter", fontsize=S.SMALL, color="#2171B5", va="top", fontweight="bold")
cx.text(0.06, n_near, "200-500 ms\nafter", fontsize=S.SMALL, color="#6BAED6", va="top", fontweight="bold")
S.text_at(fig, 8.97, 0.4, "%d of %d negative; family P %s (exact)" % (neg, len(rs), perm.pf(p_fam)), fontsize=S.NOTE, color=S.INK)
cx.set_ylabel("depth (u: 0 upper sink, 1 lower sink)", fontsize=S.SMALL)
S.text_at(fig, 8.65, 0.05, "c", fontsize=S.TITLE + 3, fontweight="bold")
S.text_at(fig, 8.95, 0.09, "At every depth, after / before", fontsize=S.TITLE, fontweight="bold")
fig.savefig(stem + ".png", dpi=300)
fig.savefig(stem + ".pdf")
print("saved", stem, "| after/before %:", {l: round(v, 1) for l, v in zip(LABS, pc)}, "rho %.2f P %s | family mean rho %.2f P %s, %d/%d negative" % (
    rho, perm.pf(prho), obs, perm.pf(p_fam), neg, len(rs)))
