"""CNO 1c (12-17). Is each recording's DS geometry stationary? Both sessions of every CNO mouse.

  python cn1c_stationary.py      -> data/cno_stationary.json

The pipeline corrects probe drift from the spikes (drift1_estimate: Kilosort-style rigid registration, 60 s blocks).
That catches the probe moving; it does not catch the dentate's laminae moving past a probe that has not, which the
baseline round already saw in m26 (its DS source and both sinks slide 22-33 um while its units stay put). The CSD-based
registration, which the baseline round keeps only as a check, sees that: each DS's own CSD profile against the
session's mean, running median of 15 DSs.

What it is for here. The report takes one typical DS2 per recording, so a recording whose geometry walks during the
session is not one measurement. In m13's CNO recording the sinks move about 50 um apart in the last third - the upper
one inward, the lower one outward, amplitudes unchanged - and both typings then call most of that third DS1; m61's
upper sink walks outward through its CNO recording the same way. The spikes show nothing in either. This writes, per
mouse and session, what the spikes say, what the CSD says, and the first-fifth-to-last-fifth shift, so that the menu
can say which mice that touches and show the numbers without them.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cn0_common as N  # noqa: E402
import drift1_estimate as DR  # noqa: E402

D = os.path.join(os.path.dirname(HERE), "data")
WALK = 20.0                     # um of first-to-last shift from which a recording is called "walks"

if __name__ == "__main__":
    SPK = np.load(os.path.join(D, "cno_spk.npz"))
    DRB = np.load(os.path.join(D, "drift1.npz"))
    out = {"walk_um": WALK, "mice": {}}
    print("%-5s %-9s %9s %9s %11s" % ("lab", "session", "spikes um", "CSD um", "first-last"))
    for lab in N.LABS:
        out["mice"][lab] = {}
        for sess in ("base", "cno"):
            r = N.BASE[lab] if sess == "base" else N.R[lab]
            sp = DRB["d|" + lab] if sess == "base" else SPK["d|" + lab]
            c = DR.csd_check(r)
            o = np.argsort(np.asarray(r.times_s, float))
            q = np.array_split(o, 5)
            fl = float(np.median(c[q[-1]]) - np.median(c[q[0]]))
            out["mice"][lab][sess] = dict(spikes_range=float(sp.max() - sp.min()), csd_range=float(c.max() - c.min()),
                                          first_to_last=fl, walks=abs(fl) >= WALK)
            print("%-5s %-9s %9.1f %9.1f %11.1f%s" % (lab, sess, sp.max() - sp.min(), c.max() - c.min(), fl,
                                                      "  walks" if abs(fl) >= WALK else ""), flush=True)
    out["walkers_cno"] = [l for l in N.LABS if out["mice"][l]["cno"]["walks"]]
    out["walkers_base"] = [l for l in N.LABS if out["mice"][l]["base"]["walks"]]
    json.dump(out, open(os.path.join(D, "cno_stationary.json"), "w"), indent=1)
    print("\nwalks during the CNO recording: %s | during the baseline recording: %s" % (
        ", ".join(out["walkers_cno"]) or "none", ", ".join(out["walkers_base"]) or "none"))
