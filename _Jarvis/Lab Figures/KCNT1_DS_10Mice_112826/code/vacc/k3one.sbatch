#!/bin/bash
#SBATCH -p general
#SBATCH -t 04:00:00
#SBATCH -c 8
#SBATCH --mem=96G
#SBATCH -o /gpfs2/scratch/sakhava1/kcnt1_n10/logs/%x_%j.out
# K3 for one room version: the deep-round pickles and battery/data/ds_v<V>.pkl.   sbatch -J k3_v3 k3one.sbatch 3
# Then:  sbatch -J k3_fin k3one.sbatch fin 3 4   (ds_v3 -> ds_v6 Halo, ds_v4 -> ds_v8 Strict, and meta.json)
set -e
W=/gpfs2/scratch/sakhava1/kcnt1_n10
export JAPP=$W/app KBAT=$W/battery KSCR=$W/deep KROOM=dentate_spike_kcnt1 Jarvis_MACHINE=home-14fe PYTHONIOENCODING=utf-8
PY="$W/k/py $W/k/krun.py"
say() { echo "== $* $(date +%T)"; }
if [ "$1" = fin ]; then
  cd $W/battery/data
  cp -f ds_v$2.pkl ds_v6.pkl
  cp -f ds_v$3.pkl ds_v8.pkl
  cd $W/battery
  say "meta"; $W/k/py make_meta.py
  say "K3 FIN DONE"
  exit 0
fi
V=$1
export KV=$V
cd $W/deep
for s in deep_extract.py deep_extra.py deep_pca2.py deep_opt.py deep_opt2.py deep_ds3.py; do
  say "room v$V $s"
  if [ $s = deep_extract.py ]; then $PY $s $V; else $PY $s; fi
done
cd $W/battery
say "build_dataset v$V"
$W/k/py build_dataset.py $V
say "K3 v$V DONE"
