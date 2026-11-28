#!/bin/bash
#SBATCH -p general
#SBATCH -t 03:00:00
#SBATCH -c 4
#SBATCH --mem=128G
#SBATCH -J c43_amber
#SBATCH -o /gpfs2/scratch/sakhava1/kcnt1_n10/logs/%x_%j.out
# The contact 43 check, step 3: the prelude's numbers and classification pages for the private room version ($1), and
# the ML bundle of the contact 43 battery (Halo, with the raw event), built into er2home43 and taken home.
set -e
V=$1
W=/gpfs2/scratch/sakhava1/kcnt1_n10
export JAPP=$W/app3 KBAT=$W/battery43 KSCR=$W/deep43 KDEEP=$W/deep43 KMENU=$W/menus43 KROOM=dentate_spike_kcnt1 KBAD_CONTACTS=43 Jarvis_MACHINE=home-14fe PYTHONIOENCODING=utf-8
PY="$W/k/py $W/k/krun.py"
say() { echo "== $* $(date +%T)"; }
mkdir -p $W/prelude43
cp $W/prelude/*.py $W/prelude/k1_ids.json $W/prelude43/
cd $W/prelude43
say "kprelude_data"; $PY kprelude_data.py
say "kqc"; KV=$V KSET=v6 KQC_OUT=$W/prelude43/qc $PY kqc.py
export LOCALAPPDATA=$W/er2home43
mkdir -p $LOCALAPPDATA
cd $W/app3
say "amber"; $W/k/py -c "import sys; sys.path.insert(0, '.'); from backend.er2 import amber as A; m = A.build('$W/battery43', event_set='v6', raw=True); print('built', m['version'], m['n_events'], [x['lab'] for x in m['mice']])"
python3 -c "
import json, os
root = os.path.join(os.environ['LOCALAPPDATA'], 'Jarvis', 'er2', 'amber')
for d in sorted(os.listdir(root)):
    p = os.path.join(root, d, 'manifest.json'); m = json.load(open(p)); m['study'] = 'ds_kcnt1'
    m['note'] = 'contact 43 treated as bad (a private room version read again outside the shared records)'
    json.dump(m, open(p, 'w'), indent=1); print(d, m['n_events'])
"
say "C43 C DONE"
