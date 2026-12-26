"""The final DS profiles of the 16 mice in the ICA menus, on all 64 contacts (lab check, 2026-12-24). Reading only.

    python -B ica_profiles.py      (miniconda python; reads Tool development/ICA/DS Signatures in place)

From the DS Signatures pipeline (pipe2_figures.data): every DS of the battery (v6, the Halo set), typed at step 3
(ICA + Kilosort, `both|<lab>` in data/pipe.npz: 1 = DS1, 2 = DS2, 3 = DS3), the types every ICA menu since 12-14 uses
("stop the final pipeline at step 3"; step 4 is never applied), with the lab's DS1 rule (4 or fewer DS1s = DS2 only;
step 3: m22, m21, m2, m5, m34) and DS3s kept apart, drift-corrected CSD at the DS peak, x 2.5 for uA/mm2 on the H3's 20 um contacts (the final figure's
scale). Also each mouse's mean DS2 CSD over time (-25..25 ms, not drift-corrected) for a picture, the battery's DS
landmarks, and Sextant's layers (the lab's own placement, shown for comparison; not a label).

Writes E:\\Sexton Data\\v5\\lab_check\\ica_profiles.npz and ica_profiles.json.
"""
import json
import os
import sys

import numpy as np

DSS = r"C:\Users\Z390\Desktop\jeremystats\Tool development\ICA\DS Signatures\code"
OUT = r"E:\Sexton Data\v5\lab_check"
sys.path.insert(0, DSS)
os.chdir(DSS)
import pipe2_figures as P2  # noqa: E402
import sigcommon as C  # noqa: E402

LABS = ["m26", "m61", "m60", "m59", "m22", "m21", "m2", "m8", "m33", "m1", "m13", "m28", "m7", "m3", "m5", "m34"]


def main():
    arrays, meta = {}, {}
    for lab in LABS:
        r, raw, cor, a_raw, a_cor, typs = P2.data(lab)
        t = np.asarray(typs[3], int).copy()                      # step 3: ICA + Kilosort
        rule = int((t == 1).sum()) < 5
        n_set_aside = int((t == 1).sum()) if rule else 0
        if rule:
            t[t == 1] = 0
        tm = np.asarray(r.t_ms, float)
        keep = (tm >= -25) & (tm <= 25)
        X = C.dsdata.fill_bad(np.moveaxis(np.asarray(r.csd, float), 1, -1), list(r.bad_rows))  # events x T x 64
        info = dict(gid=str(r.gid), contacts=[int(c) for c in r.contacts], bad_rows=[int(b) for b in r.bad_rows],
                    n_ds1=int((t == 1).sum()), n_ds2=int((t == 2).sum()), n_ds3=int((t == 3).sum()),
                    ds1_rule=rule, n_ds1_set_aside=n_set_aside,
                    rule_note=("DS2 only: no DS1s" if rule and not n_set_aside else
                               "DS2 only: %d DS1%s set aside (fewer than 5)" % (n_set_aside, "" if n_set_aside == 1 else "s")
                               if rule else ""), ko=P2.KO.get(lab),
                    group="PTEN KO" if lab in P2.KO else "control",
                    landmarks={k: (float(v) if isinstance(v, (int, float, np.floating, np.integer)) else None)
                               for k, v in (r.landmarks or {}).items() if k in ("U", "L", "GU", "GL")})
        try:
            info["sextant"] = list(C.layers_of(r))
        except Exception as e:  # noqa: BLE001
            info["sextant"] = None
            info["sextant_error"] = str(e)
        for k, name in ((1, "ds1"), (2, "ds2")):
            m = t == k
            if m.sum() == 0:
                continue
            P = cor[m] * P2.CSD_UNIT
            arrays["%s|%s_mean" % (lab, name)] = P.mean(0)
            arrays["%s|%s_se" % (lab, name)] = P.std(0) / np.sqrt(max(1, m.sum() - 1))
        m2 = t == 2
        arrays["%s|ds2_time" % lab] = (X[m2][:, keep].mean(0) * P2.CSD_UNIT).T      # 64 x T
        arrays["%s|t_ms" % lab] = tm[keep]
        meta[lab] = info
        print(lab, info["group"], "DS1", info["n_ds1"], "DS2", info["n_ds2"], "rule" if info["ds1_rule"] else "",
              "sextant" if info["sextant"] else "no sextant", flush=True)
    os.makedirs(OUT, exist_ok=True)
    np.savez_compressed(os.path.join(OUT, "ica_profiles.npz"), **arrays)
    json.dump(meta, open(os.path.join(OUT, "ica_profiles.json"), "w"), indent=1)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
