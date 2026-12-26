"""KS 11 (12-14). Fetch the VACC Kilosort 4.0.37 sorts of the three unsorted controls (m61 M61_s1, m60 M60_s1, m59
M59_s4) into ks_cache, plus the replication check (M26_s2 sorted again from its raw .ncs, kept apart as M26_s2_vacc).

Made on the VACC (an H200) by convert_ncs.py (the lab's perpl_NLX2Binary.m in numpy: per-channel ADBitVolts to uV,
/0.195, int16, valid samples only, sample-major; timestamps.mat in seconds) and run_ks.py (the lab's Config B ops,
copied from their PTEN sorts' kilosort4.log; channels 7, 37, 58 dropped). Scripts: scratchpad vacc_ks/, VACC
/gpfs3tmp/pi/jbarry4/sakhava1/ks_ctl/.

  python ks11_vacc_fetch.py      -> ks_cache/M61_s1, M60_s1, M59_s4, M26_s2_vacc; prints the m26 replication check
"""
import os
import subprocess
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
KS = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ks_cache")
REMOTE = "/gpfs3tmp/pi/jbarry4/sakhava1/ks_ctl"
FILES = ["spike_times.npy", "spike_clusters.npy", "spike_positions.npy", "amplitudes.npy", "cluster_KSLabel.tsv",
         "cluster_ContamPct.tsv", "channel_map.npy", "channel_positions.npy", "kilosort4.log", "params.py", "timestamps.mat"]
KEY = os.path.expanduser(r"~\.ssh\id_ed25519")
for sess, local in (("M61_s1", "M61_s1"), ("M60_s1", "M60_s1"), ("M59_s4", "M59_s4"), ("M26_s2", "M26_s2_vacc")):
    out = os.path.join(KS, local)
    os.makedirs(out, exist_ok=True)
    src = ["sakhava1@login.vacc.uvm.edu:%s/%s/binary/kilosort_tl6_tu7_fs30000.0/%s" % (REMOTE, sess, f) for f in FILES]
    r = subprocess.run(["scp", "-i", KEY, "-o", "BatchMode=yes"] + src + [out], stdin=subprocess.DEVNULL, capture_output=True,
                       text=True)
    print(sess, "->", local, "ok" if r.returncode == 0 else r.stderr[-400:], flush=True)

# replication: the lab's M26_s2 sort against ours, same raw data
import kscommon as K  # noqa: E402
K.SESS["m26_vacc"] = "M26_s2_vacc"
a, b = K.Sort("m26", "nlx"), K.Sort("m26_vacc", "nlx")
print("lab sort: %d units (%d good), %d spikes | ours: %d units (%d good), %d spikes" % (
    a.units.size, len(a.good), a.t.size, b.units.size, len(b.good), b.t.size))
st_a = np.load(os.path.join(KS, "M26_s2", "spike_times.npy")).ravel()
st_b = np.load(os.path.join(KS, "M26_s2_vacc", "spike_times.npy")).ravel()
sb = np.sort(st_b)
j = np.clip(np.searchsorted(sb, st_a), 1, sb.size - 1)
d = np.minimum(np.abs(sb[j] - st_a), np.abs(sb[j - 1] - st_a))
print("lab spikes with one of ours within 0.5 ms: %.1f%%" % (100 * np.mean(d <= 15)))
ra = np.array([a.unit_row[u] for u in a.units])
rb = np.array([b.unit_row[u] for u in b.units])
print("unit depth (row) quartiles lab", np.percentile(ra, [25, 50, 75]).round(1), "ours", np.percentile(rb, [25, 50, 75]).round(1))
