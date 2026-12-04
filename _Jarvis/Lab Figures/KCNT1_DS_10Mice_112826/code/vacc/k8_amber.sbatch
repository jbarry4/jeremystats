#!/bin/bash
#SBATCH -p general
#SBATCH -t 04:00:00
#SBATCH -c 4
#SBATCH --mem=128G
#SBATCH -J k8_amber
#SBATCH -o /gpfs2/scratch/sakhava1/kcnt1_n10/logs/%x_%j.out
# K5: the Extraction Room 2.0 bundles of the KCNT1 battery, with the raw event (as PTEN's amber v5 / v6): v1 = Halo,
# v2 = Strict. Built here, into this folder's own er2 store, and taken home to %LOCALAPPDATA%/Jarvis/er2/amber.
set -e
W=/gpfs2/scratch/sakhava1/kcnt1_n10
export LOCALAPPDATA=$W/er2home PYTHONIOENCODING=utf-8
mkdir -p $LOCALAPPDATA
cd $W/app
for ES in v6 v8; do
  echo "== amber $ES $(date +%T)"
  $W/k/py -c "import sys; sys.path.insert(0, '.'); from backend.er2 import amber as A; m = A.build('$W/battery', event_set='$ES', raw=True); print('built', m['version'], m['n_events'], len(m['event_features']), len(m['mouse_features']), [x['lab'] for x in m['mice']])"
done
python3 - <<'PY'
import json, os
root = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "er2", "amber")
for d in sorted(os.listdir(root)):
    p = os.path.join(root, d, "manifest.json")
    m = json.load(open(p))
    m["study"] = "ds_kcnt1"
    json.dump(m, open(p, "w"), indent=1)
    print(d, m["event_set"], m["n_events"], [(x["lab"], x["group"], x["ko"]) for x in m["mice"]])
PY
echo "== K8 DONE $(date +%T)"
