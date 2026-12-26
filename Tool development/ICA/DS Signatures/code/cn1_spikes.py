"""CNO 1 (12-17). The spike side of the CNO round: the Kilosort sorts of the 13 CNO recordings, fetched from the VACC,
and the per-event numbers the typing pipeline needs, exactly as the baseline round builds them.

  python cn1_spikes.py fetch     copy the sorts from the VACC into %LOCALAPPDATA%/Jarvis/ks_cache (never into git)
  python cn1_spikes.py           -> data/cno_spk.npz

The sorts: Kilosort 4.0.37 with the lab's Config B ops, the same converter and environment as the baseline control
sorts (VACC /gpfs3tmp/pi/jbarry4/sakhava1/ks_cno, ks_cno.sbatch; the baseline ones are in ../ks_ctl).

Per recording, on the Neuralynx clock the battery's DS times use:
  d        probe drift at each DS (drift1_estimate's Kilosort-style rigid registration of the spikes, 60 s blocks)
  rec      recruitment: dentate units' spikes in -10..+15 ms over their mean baseline count (-500..-100 ms), log2
  size     the DS's deepest sink at its peak, on the dentate rows
  res      residual recruitment: rec minus the Theil-Sen line on log2 size (what ev4 and pipe1b read as "the cells")
  units    per unit: counts in the window and the session-average count, depth u, rate (the final report's units
           measure, u1_units_audit.py's fields)
"""
import os
import subprocess
import sys

import numpy as np
from scipy.ndimage import median_filter
from scipy.stats import theilslopes

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sigcommon as C  # noqa: E402
import kscommon as K  # noqa: E402
import cn0_common as N  # noqa: E402
import drift1_estimate as DR  # noqa: E402

D = os.path.join(os.path.dirname(HERE), "data")
REMOTE = "/gpfs3tmp/pi/jbarry4/sakhava1/ks_cno"
KEY = os.path.expanduser(r"~\.ssh\id_ed25519")
FILES = ["spike_times.npy", "spike_clusters.npy", "spike_positions.npy", "amplitudes.npy", "cluster_KSLabel.tsv",
         "cluster_ContamPct.tsv", "channel_map.npy", "channel_positions.npy", "kilosort4.log", "params.py",
         "timestamps.mat"]
# the CNO session of each mouse, named as the sort folder (cmice.json cno_key)
SESS = {"m2": "M2_s8", "m21": "M21_s6", "m22": "M22_s6", "m26": "M26_s5", "m59": "M59_s10", "m60": "M60_s4",
        "m61": "M61_s7", "m8": "M8_s9", "m33": "M33_s8", "m13": "M13_s17", "m28": "M28_s7", "m5": "M5_s7",
        "m34": "M34_s8"}
LO, HI, B0, B1 = -0.010, 0.015, -0.5, -0.1


def sort_of(lab):
    """The CNO sort, through kscommon.Sort (which keys on its own session table)."""
    key = lab + "_cno"
    K.SESS[key] = SESS[lab]
    return K.Sort(key, "nlx")


def fetch(labs):
    for lab in labs:
        out = os.path.join(K.KS, SESS[lab])
        os.makedirs(out, exist_ok=True)
        src = ["sakhava1@login.vacc.uvm.edu:%s/%s/binary/kilosort_tl6_tu7_fs30000.0/%s" % (REMOTE, SESS[lab], f)
               for f in FILES]
        r = subprocess.run(["scp", "-i", KEY, "-o", "BatchMode=yes"] + src + [out], stdin=subprocess.DEVNULL,
                           capture_output=True, text=True)
        print("%-4s %-8s %s" % (lab, SESS[lab], "ok" if r.returncode == 0 else r.stderr.strip()[-300:]), flush=True)


def measures(lab):
    r = N.R[lab]
    s = sort_of(lab)
    T0 = np.asarray(r.times_s, float)
    rows = N.rows(r)
    L = r.landmarks
    span = float(L["L"] - L["U"])
    # drift, from the spikes, as the baseline round does it
    H, ctr = DR.hist_blocks(s.t, s.row * C.PITCH, r.dur_s, r.bad_rows)
    sh = median_filter(DR.register(H, ctr), 3, mode="nearest")
    bt = (np.arange(len(sh)) + 0.5) * DR.BLOCK
    d = np.interp(T0, bt, sh)
    d = d - np.median(d)
    # recruitment of the dentate units
    dent = np.array([rows[0] <= s.unit_row[u] <= rows[-1] for u in s.units])
    ui = {u: i for i, u in enumerate(s.units)}
    M = np.zeros((r.n, s.units.size))
    Bm = np.zeros_like(M)
    for e, t0 in enumerate(T0):
        a, b = s.window_idx(t0, LO, HI)
        np.add.at(M[e], [ui[u] for u in s.clu[a:b]], 1)
        a, b = s.window_idx(t0, B0, B1)
        np.add.at(Bm[e], [ui[u] for u in s.clu[a:b]], 1)
    Bm *= (HI - LO) / (B1 - B0)
    rec = np.log2((M[:, dent].sum(axis=1) + 1) / (Bm[:, dent].sum(axis=1).mean() + 1))
    X = C.dsdata.fill_bad(np.asarray(r.csd_peak, float), list(r.bad_rows))
    size = -X[:, rows].min(axis=1)
    sl, ic, _, _ = theilslopes(rec, np.log2(size))
    res = rec - (ic + sl * np.log2(size))
    # per unit, for the units measure (rate in the DS window against the session average)
    U = []
    for q in s.units:
        tq = s.t[s.clu == q]
        cnt = np.searchsorted(tq, T0 + HI) - np.searchsorted(tq, T0 + LO)
        U.append([float(np.mean(cnt)), float(tq.size / s.dur * (HI - LO)), float((s.unit_row[q] - L["U"]) / span),
                  float(tq.size / s.dur), float(q in s.good)])
    return dict(d=d, rec=rec, size=size, res=res, units=np.array(U, float), dur=s.dur, n_units=s.units.size,
                n_dent=int(dent.sum()))


if __name__ == "__main__":
    labs = [a for a in sys.argv[1:] if a in SESS] or N.LABS
    if "fetch" in sys.argv[1:]:
        fetch(labs)
        sys.exit(0)
    p = os.path.join(D, "cno_spk.npz")
    save = dict(np.load(p)) if os.path.isfile(p) else {}
    for lab in labs:
        m = measures(lab)
        for k in ("d", "rec", "size", "res", "units"):
            save["%s|%s" % (k, lab)] = m[k]
        uu = m["units"]
        inb = (uu[:, 2] >= -0.6) & (uu[:, 2] <= 1.6) & (uu[:, 3] > 0.05)
        print("%-4s %4d DSs | %3d units (%d in the dentate band, %d in the DS frame) | drift %.1f um | recruitment "
              "%.2f log2 | units recruited %.2f" % (
                  lab, N.R[lab].n, m["n_units"], m["n_dent"], inb.sum(), np.abs(m["d"]).max(), np.median(m["rec"]),
                  np.mean(uu[inb, 0] >= 2 * uu[inb, 1]) if inb.any() else np.nan), flush=True)
        np.savez_compressed(p, **save)
    print("saved", p)
