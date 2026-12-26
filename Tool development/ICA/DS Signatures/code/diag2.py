import sys, os, numpy as np, warnings
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sigcommon as C
from scipy.ndimage import gaussian_filter1d
from sklearn.decomposition import PCA, FastICA
from sklearn.metrics import roc_auc_score
def evica(r, kind, k=None, smooth=0.8, var=0.95):
    bad = list(r.bad_rows); rows = C.dentate_rows(r)
    X = C.dsdata.fill_bad(np.asarray(r.lfp_peak if kind == "lfp" else r.csd_peak, float), bad)
    if smooth: X = gaussian_filter1d(X, smooth, axis=1, mode="nearest")
    X = X[:, rows]
    p = PCA().fit(X - X.mean(0))
    if k is None: k = int(np.clip(np.searchsorted(np.cumsum(p.explained_variance_ratio_), var) + 1, 2, 8))
    ica = FastICA(n_components=k, whiten="unit-variance", max_iter=5000, random_state=0).fit(X)
    S = ica.transform(X); A = ica.mixing_
    from scipy.stats import kurtosis, skew
    return S, A, rows, k, skew(S, axis=0), kurtosis(S, axis=0)
for kind in ("lfp", "csd"):
    print("=====", kind)
    for lab in C.TEMPL + C.TARGETS:
        r = C.R[lab]; t = C.old_types(r); S, A, rows, k, sk, ku = evica(r, kind)
        m = (t == 1) | (t == 2)
        auc = [roc_auc_score((t[m] == 1).astype(int), S[m, j]) if (t[m] == 1).sum() > 1 and (t[m] == 2).sum() > 1 else np.nan for j in range(k)]
        print(lab, "K", k, "AUC", np.round(auc, 2), "skew", np.round(sk, 1), "kurt", np.round(ku, 1))
