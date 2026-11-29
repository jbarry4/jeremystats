"""Bring the KCNT1 IED-border ER2 bundles home from the VACC (built there by iedv_job.sbatch amber / c43c) into
%LOCALAPPDATA%/Jarvis/er2/amber as the next free versions: Halo -> v10, Strict -> v11, contact 43 -> v12 (refuses if taken).
Writes k_ml_c43.json beside this file. Light: a copy of a few files.

  python take_home.py
"""
import base64
import io
import json
import os
import sys
import tarfile

APP = r"c:\Users\info\Desktop\JeremyStats\_Jarvis\app"
S = os.path.dirname(os.path.abspath(__file__))
os.chdir(APP)
sys.path.insert(0, APP)
from backend import vacc  # noqa: E402

AMBER = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "er2", "amber")
cfg = vacc.load_config(os.path.join(APP, "GUI_logs"))
V = "/gpfs2/scratch/sakhava1/kcnt1_n10/iedv"
PLAN = [(V + "/er2home/Jarvis/er2/amber", "v6", 10), (V + "/er2home/Jarvis/er2/amber", "v8", 11), (V + "/er2home43/Jarvis/er2/amber", "v6", 12)]
for root, es, want in PLAN:
    dst = os.path.join(AMBER, "v%d" % want)
    if os.path.isdir(dst):
        sys.exit("v%d is already taken in %s" % (want, AMBER))
    lst = vacc._ssh(cfg, "bash -s", stdin="cd %s && for d in v*; do python3 -c \"import json;m=json.load(open('$d/manifest.json'));print('$d',m['event_set'])\"; done" % root, timeout=120)
    src = next(ln.split()[0] for ln in lst.splitlines() if ln.strip().endswith(" " + es))
    txt = vacc._ssh(cfg, "bash -s", stdin="cd %s/%s && tar -cf - manifest.json amber.npz | base64 -w0" % (root, src), timeout=3600)
    os.makedirs(dst)
    with tarfile.open(fileobj=io.BytesIO(base64.b64decode("".join(txt.split())))) as tar:
        for m in tar.getmembers():
            open(os.path.join(dst, m.name), "wb").write(tar.extractfile(m).read())
    man = json.load(open(os.path.join(dst, "manifest.json")))
    man["version"] = want
    man["study"] = "ds_kcnt1"
    json.dump(man, open(os.path.join(dst, "manifest.json"), "w"), indent=1)
    print("v%d <- %s/%s (%s): %d events, mice %s" % (want, root, src, es, man["n_events"], [m["lab"] for m in man["mice"]]))
json.dump({"version": 12}, open(os.path.join(S, "k_ml_c43.json"), "w"))
