#!/bin/bash
#SBATCH -p general
#SBATCH -t 04:00:00
#SBATCH -c 8
#SBATCH --mem=96G
#SBATCH -J k7_compute
#SBATCH -o /gpfs2/scratch/sakhava1/kcnt1_n10/logs/%x_%j.out
# The menu's numbers and tests (kcompute2.py), after the battery (k5) and the menu data (k6). The prelude's numbers and
# pages are made by k7p_prelude.sbatch.
#   sbatch k7_compute.sbatch
set -e
W=/gpfs2/scratch/sakhava1/kcnt1_n10
export JAPP=$W/app KBAT=$W/battery KSCR=$W/deep KDEEP=$W/deep KMENU=$W/menus KROOM=dentate_spike_kcnt1 Jarvis_MACHINE=home-14fe PYTHONIOENCODING=utf-8
PY="$W/k/py $W/k/krun.py"
say() { echo "== $* $(date +%T)"; }
cd $W/menus
say "kcompute2"; KAA=$W/menus/aa_per_mouse.csv $PY kcompute2.py
say "K7 DONE"
