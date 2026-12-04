#!/bin/bash
#SBATCH -p general
#SBATCH -t 04:00:00
#SBATCH -c 8
#SBATCH --mem=96G
#SBATCH -J cno_menu
#SBATCH -o /gpfs2/scratch/sakhava1/pten_cno/logs/%x_%j.out
# PTEN CNO, step 6: the Jeremy menu's numbers for CNO from the frozen CNO battery (profiles, landmarks, tight layers, j1, j2;
# both layer rules). A recording without landmarks (m61's CNO) is left out of these.
set -e
W=/gpfs2/scratch/sakhava1/pten_cno
export JAPP=$W/app CBAT=$W/battery CMICE=$W/k/cmice.json Jarvis_MACHINE=home-14fe PYTHONIOENCODING=utf-8
export PTEN_META=$W/data/pten_frozen/battery/meta.json BASE_TIGHT=$W/data/pten_frozen/menu/tight_layers.json
say() { echo "== $* $(date +%T)"; }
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
say "C5C DONE"
