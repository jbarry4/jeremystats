#!/bin/bash
#SBATCH -p general
#SBATCH -t 02:00:00
#SBATCH -c 4
#SBATCH --mem=128G
#SBATCH -J kqc_again
#SBATCH -o /gpfs2/scratch/sakhava1/kcnt1_n10/logs/%x_%j.out
# The PTEN-style classification pages drawn again with the page fixes of 2026-11-28 (the footnotes wrapped at one size,
# the index line clear of panel b's letter, "1 event"): Halo (room v3) and Strict (v4) as recorded, and the Halo set with
# contact 43 treated as bad (the private room version 5). New folders qc2; the first pages stay where they were.
set -e
W=/gpfs2/scratch/sakhava1/kcnt1_n10
PY="$W/k/py $W/k/krun.py"
say() { echo "== $* $(date +%T)"; }
export Jarvis_MACHINE=home-14fe PYTHONIOENCODING=utf-8 KROOM=dentate_spike_kcnt1
cd $W/prelude
say "Halo as recorded"; JAPP=$W/app KBAT=$W/battery KSCR=$W/deep KDEEP=$W/deep KMENU=$W/menus KV=3 KSET=v6 KQC_OUT=$W/prelude/qc2 $PY kqc.py
say "Strict as recorded"; JAPP=$W/app KBAT=$W/battery KSCR=$W/deep KDEEP=$W/deep KMENU=$W/menus KV=4 KSET=v8 KQC_OUT=$W/prelude/qc2 $PY kqc.py
cd $W/prelude43
say "Halo, contact 43 treated as bad"; JAPP=$W/app3 KBAT=$W/battery43 KSCR=$W/deep43 KDEEP=$W/deep43 KMENU=$W/menus43 KBAD_CONTACTS=43 KV=5 KSET=v6 KQC_OUT=$W/prelude43/qc2 $PY kqc.py
say "KQC AGAIN DONE"
