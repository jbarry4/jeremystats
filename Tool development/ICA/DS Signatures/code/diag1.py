import sys, os, json, numpy as np, warnings
warnings.filterwarnings("ignore")
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
sys.path.insert(0, r"C:\Users\Z390\Desktop\DS_PTEN_figures_2026-11-16\battery"); import dsdata
from sklearn.decomposition import PCA, FastICA
from sklearn.metrics import roc_auc_score
SX = r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\app\web\seahorse\sextant"
R = dsdata.by_lab(dsdata.load("v6"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
labs = ["m26", "m61", "m2", "m21", "m22", "m59", "m60"]
def old_types(r):
    c = "winner" if r.winner else max([k for k in dsdata.CLASSIFIERS if r.has(k) and r.si(k) is not None], key=r.si)
    t = np.asarray(r.types(c), int); s = (r.ds3w.get(c) or {}).get("score")
    if s is not None:
        s = np.asarray(s, float); t = np.where(np.isfinite(s) & (np.abs(s) <= 0.5), 3, t)
    return t
def csd_rows(V):
    C = np.full_like(V, np.nan); C[1:-1] = -(V[:-2] - 2 * V[1:-1] + V[2:]); C[0], C[-1] = C[1], C[-2]; return C
fig, axs = plt.subplots(len(labs), 14, figsize=(30, 4.2 * len(labs)))
for row, lab in enumerate(labs):
    r = R[lab]; t = old_types(r); bad = list(r.bad_rows)
    L = json.load(open(os.path.join(SX, str(r.gid) + ".json")))["answer"]["layers"]
    lfp = dsdata.fill_bad(np.asarray(r.lfp, float), bad); good = np.array([i for i in range(64) if i not in bad])
    Z = np.concatenate([lfp[i][good] for i in range(r.n)], axis=1).T
    p = PCA().fit(Z - Z.mean(0)); k = int(np.clip(np.searchsorted(np.cumsum(p.explained_variance_ratio_), 0.99) + 1, 4, 12))
    ica = FastICA(n_components=k, whiten="unit-variance", max_iter=3000, random_state=0).fit(Z)
    A = np.zeros((64, k)); A[good] = ica.mixing_
    pk = np.abs(r.t_ms) <= 3
    act = np.stack([ica.transform(lfp[i][good].T).T[:, pk].mean(1) for i in range(r.n)])
    cp = dsdata.fill_bad(np.asarray(r.csd_peak, float), bad)
    a = axs[row, 0]; y = np.arange(64)
    for ty, c in ((1, "b"), (2, "orange"), (3, "g")):
        if (t == ty).sum(): a.plot(cp[t == ty].mean(0), y, color=c, label="DS%d n=%d" % (ty, (t == ty).sum()))
    a.set_ylim(63, 0); a.set_yticks(range(0, 64, 2)); a.set_yticklabels([L[i] for i in range(0, 64, 2)], fontsize=5); a.legend(fontsize=6); a.set_title(lab + " old means", fontsize=8)
    a.axvline(0, color="k", lw=.5)
    for j in range(k):
        a = axs[row, j + 1]; m = csd_rows(A[:, j]); s = np.sign(act[:, j].mean()) or 1
        a.plot(s * m, y, color="k"); a.set_ylim(63, 0); a.axvline(0, color="k", lw=.5); a.set_yticks([])
        tt = (t == 1) | (t == 2)
        au = roc_auc_score((t[tt] == 1).astype(int), s * act[tt, j]) if (t[tt] == 1).sum() > 1 and (t[tt] == 2).sum() > 1 else np.nan
        a.set_title("IC%d AUC %.2f\nmean act DS1 %.1f DS2 %.1f DS3 %.1f" % (j, au, *(s * act[t == q, j].mean() if (t == q).any() else np.nan for q in (1, 2, 3))), fontsize=6.5)
        for i, l in enumerate(L):
            if l.startswith("gcl"): a.axhspan(i - .5, i + .5, color="#D8E8C8", lw=0, zorder=0)
            if l.startswith("mml"): a.axhspan(i - .5, i + .5, color="#F6C9CE", lw=0, zorder=0)
            if l.startswith("oml"): a.axhspan(i - .5, i + .5, color="#F7D2BD", lw=0, zorder=0)
    for j in range(k + 1, 14): axs[row, j].axis("off")
fig.tight_layout(); fig.savefig(r"..\out\diag_components.png", dpi=70)
