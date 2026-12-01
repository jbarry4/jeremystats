#!/bin/bash
#SBATCH -p general
#SBATCH -t 06:00:00
#SBATCH -c 8
#SBATCH --mem=96G
#SBATCH -J cno_freeze2
#SBATCH -o /gpfs2/scratch/sakhava1/pten_cno/logs/%x_%j.out
# PTEN CNO, steps 5-6 again with m61's CNO card at its baseline band (c5_band.py): the deep round, the battery's data,
# then the Jeremy menu's numbers for CNO (profiles, landmarks, tight layers, j1 and j2, both layer rules).
set -e
W=/gpfs2/scratch/sakhava1/pten_cno
export JAPP=$W/app KROOM=dentate_spike_cno KSCR=$W/deep CBAT=$W/battery CMICE=$W/k/cmice.json Jarvis_MACHINE=home-14fe PYTHONIOENCODING=utf-8
export PTEN_META=$W/data/pten_frozen/battery/meta.json BASE_TIGHT=$W/data/pten_frozen/menu/tight_layers.json
PY="$W/k/py $W/k/crun.py"
say() { echo "== $* $(date +%T)"; }
cd $W/k
say "m61 band"; $PY c5_band.py
V=$($W/k/py -c "import json; print(json.load(open('$W/data/c3_ids.json'))['room_v'])")
export KV=$V
cd $W/deep
for s in deep_extract.py deep_extra.py deep_pca2.py deep_opt.py deep_opt2.py deep_ds3.py; do
  say "room v$V $s"
  if [ $s = deep_extract.py ]; then $PY $s $V; else $PY $s; fi
done
cd $W/battery
say "build_dataset v$V"; $W/k/py build_dataset.py $V
cp -f data/ds_v$V.pkl data/ds_v6.pkl
say "meta"
$W/k/py -c "
import json, dsdata
m = dsdata.meta(dsdata.load('v6'))
json.dump(m, open('data/meta.json', 'w'), indent=1, default=float)
for r in m: print(r['lab'], r['n'], r['band_contacts'], r['blade_um'])
"
cd $W/menu
cp $W/k/menu/*.py .
cp -f $W/data/rc_cno_events.pkl rc_events.pkl
say "m3_profiles"; $W/k/py m3_profiles.py
say "m7_uprof"; $W/k/py m7_uprof.py
say "tight_layers"; $W/k/py tight_layers.py
say "j1"; $W/k/py j1_battery.py
say "j1 tight"; JM_LAYERS=tight $W/k/py j1_battery.py
say "j2"; $W/k/py j2_freq.py
say "j2 tight"; JM_LAYERS=tight $W/k/py j2_freq.py
say "C5B DONE"
