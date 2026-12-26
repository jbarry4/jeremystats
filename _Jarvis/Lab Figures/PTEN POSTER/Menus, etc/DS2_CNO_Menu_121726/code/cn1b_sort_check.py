"""CNO 1b (12-17). Our Kilosort of a CNO recording against the lab's own sort of that same recording.

  python cn1b_sort_check.py [lab ...]     default m26

The 13 CNO recordings were sorted again on the VACC so that all of them are sorted the same way (the lab has its own
sorts for 9 of them and none for m22, m59, m60, m61). This asks what that costs where both exist: the lab's sort is
copied from netfiles into ks_cache as <SESSION>_lab and compared with ours on the same recording - how many units each
finds, how many spikes land within half a millisecond of one another, and the number the report actually uses, the
share of dentate units the DSs recruit.

m26's CNO recording (2026-12-17): 44 units each, 97% of spikes matched within 0.5 ms, units recruited 0.93 both ways.
"""
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kscommon as K  # noqa: E402
import cn0_common as N  # noqa: E402
import cn1_spikes as S  # noqa: E402

KEY = os.path.expanduser(r"~\.ssh\id_ed25519")
FILES = "spike_times.npy,spike_clusters.npy,spike_positions.npy,amplitudes.npy,cluster_KSLabel.tsv,cluster_ContamPct.tsv"
LO, HI = -0.010, 0.015


def fetch_lab(lab):
    """The lab's own sort of that CNO recording, from netfiles through the VACC."""
    out = os.path.join(K.KS, S.SESS[lab] + "_lab")
    os.makedirs(out, exist_ok=True)
    if os.path.isfile(os.path.join(out, "spike_times.npy")):
        return out
    src = "/netfiles/bigdata_jbarry/ProcessedPtenData/%s/binary/kilosort_tl6_tu7_fs30000.0/{%s}" % (
        N.CM[lab]["net"].split("ProcessedPtenData/")[-1], FILES)
    r = subprocess.run(["scp", "-i", KEY, "-o", "BatchMode=yes", "sakhava1@login.vacc.uvm.edu:" + src, out],
                       stdin=subprocess.DEVNULL, capture_output=True, text=True)
    if r.returncode:
        print(lab, "no lab sort:", r.stderr.strip()[-200:], flush=True)
        return None
    subprocess.run(["scp", "-i", KEY, "-o", "BatchMode=yes",
                    "sakhava1@login.vacc.uvm.edu:/netfiles/bigdata_jbarry/ProcessedPtenData/%s/binary/timestamps.mat"
                    % N.CM[lab]["net"].split("ProcessedPtenData/")[-1], out], stdin=subprocess.DEVNULL,
                   capture_output=True, text=True)
    return out


def recruited(s, r):
    """the share of dentate units in the DS frame whose spike count in the DS window is at least twice their
    session-average count (the report's rule), over all the recording's DSs."""
    T = np.asarray(r.times_s, float)
    L = r.landmarks
    span = float(L["L"] - L["U"])
    out = []
    for q in s.units:
        u = (s.unit_row[q] - L["U"]) / span
        tq = s.t[s.clu == q]
        if not (-0.6 <= u <= 1.6) or tq.size / s.dur <= 0.05:
            continue
        cw = np.mean(np.searchsorted(tq, T + HI) - np.searchsorted(tq, T + LO))
        out.append(cw >= 2 * (tq.size / s.dur * (HI - LO)))
    return len(out), float(np.mean(out)) if out else np.nan


if __name__ == "__main__":
    for lab in (sys.argv[1:] or ["m26"]):
        d = fetch_lab(lab)
        if d is None:
            continue
        K.SESS[lab + "_cno_lab"] = os.path.basename(d)
        ours, their = S.sort_of(lab), K.Sort(lab + "_cno_lab", "nlx")
        r = N.R[lab]
        print("%s CNO (%s)" % (lab, S.SESS[lab]))
        for s, name in ((their, "lab "), (ours, "ours")):
            n, sh = recruited(s, r)
            print("  %s %3d units (%d good), %8d spikes | %2d in the DS frame, %.2f recruited over all its DSs"
                  % (name, s.units.size, len(s.good), s.t.size, n, sh))
        for a, b, name in ((their.t, ours.t, "lab spike -> ours"), (ours.t, their.t, "our spike -> lab")):
            sb = np.sort(b)
            j = np.clip(np.searchsorted(sb, a), 1, sb.size - 1)
            g = np.minimum(np.abs(sb[j] - a), np.abs(sb[j - 1] - a))
            print("  %s: %.1f%% within 0.5 ms" % (name, 100 * np.mean(g <= 0.0005)))
