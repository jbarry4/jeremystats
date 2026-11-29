#!/bin/bash
#SBATCH -p general
#SBATCH -t 04:00:00
#SBATCH -c 8
#SBATCH --mem=96G
#SBATCH -J k6_menu
#SBATCH -o /gpfs2/scratch/sakhava1/kcnt1_n10/logs/%x_%j.out
# The menu's data (after k4 reads and the filter sets): profiles, tight layers, the per-mouse battery numbers and the
# frequency numbers, each with the old layer rule and the tight one.
set -e
W=/gpfs2/scratch/sakhava1/kcnt1_n10
export JAPP=$W/app KBAT=$W/battery KSCR=$W/deep KROOM=dentate_spike_kcnt1 KV=3 Jarvis_MACHINE=home-14fe PYTHONIOENCODING=utf-8
PY="$W/k/py"
say() { echo "== $* $(date +%T)"; }
cd $W/menus
say "m3_profiles"; $PY m3_profiles.py
say "m7_uprof"; $PY m7_uprof.py
say "tight_layers"; $PY tight_layers.py
say "j1 (old rule)"; $PY j1_battery.py
say "j1 (tight)"; JM_LAYERS=tight $PY j1_battery.py
say "j2 (old rule)"; $PY j2_freq.py
say "j2 (tight)"; JM_LAYERS=tight $PY j2_freq.py
say "K6 DONE"
