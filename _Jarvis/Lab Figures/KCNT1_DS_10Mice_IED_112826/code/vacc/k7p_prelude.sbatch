#!/bin/bash
#SBATCH -p general
#SBATCH -t 02:00:00
#SBATCH -c 4
#SBATCH --mem=96G
#SBATCH -J k7p_prelude
#SBATCH -o /gpfs2/scratch/sakhava1/kcnt1_n10/logs/%x_%j.out
# The prelude's numbers (kprelude_data.py) and the PTEN-style classification pages (kqc.py): Halo (room v$1), Strict (v$2).
set -e
W=/gpfs2/scratch/sakhava1/kcnt1_n10
export JAPP=$W/app KBAT=$W/battery KSCR=$W/deep KDEEP=$W/deep KMENU=$W/menus KROOM=dentate_spike_kcnt1 Jarvis_MACHINE=home-14fe PYTHONIOENCODING=utf-8
PY="$W/k/py $W/k/krun.py"
say() { echo "== $* $(date +%T)"; }
cd $W/prelude
say "kprelude_data"; $PY kprelude_data.py
say "kqc Halo"; KV=$1 KSET=v6 KQC_OUT=$W/prelude/qc $PY kqc.py
say "kqc Strict"; KV=$2 KSET=v8 KQC_OUT=$W/prelude/qc $PY kqc.py
say "K7P DONE"
