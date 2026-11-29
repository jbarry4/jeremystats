#!/bin/bash
#SBATCH -p general
#SBATCH -t 08:00:00
#SBATCH -c 8
#SBATCH --mem=96G
#SBATCH -J k5_battery
#SBATCH -o /gpfs2/scratch/sakhava1/kcnt1_n10/logs/%x_%j.out
# K4: the test battery on the KCNT1 sets, in run5.sh's order (filter sets by k4one band/build, before / after reads by
# k4one around, first): measures (Halo + Strict), measures under the filters, before / after measures, analyze x3; then
# the CSC 43 check (contact 43 put back at its neighbours' gain, battery/dsdata.py FIX_CONTACTS) measured and analyzed.
set -e
W=/gpfs2/scratch/sakhava1/kcnt1_n10
export JAPP=$W/app KBAT=$W/battery KSCR=$W/deep KROOM=dentate_spike_kcnt1 KV=3 Jarvis_MACHINE=home-14fe PYTHONIOENCODING=utf-8
PY="$W/k/py"
say() { echo "== $* $(date +%T)"; }
mkdir -p $W/battery/data/around
cp $W/battery/extract/around/m*.npz $W/battery/data/around/ 2>/dev/null || true
rm -f $W/battery/data/around/*.part.npz
cd $W/battery
say "measures (Halo + Strict)"; $PY measures.py
say "measures (filters)"; BATTERY_SETS=b_ds,b_none,b_1_100,b_1_300,b_5_300,b_5_50,b_10_40 BATTERY_OUT=results_filters $PY measures.py waveform laminar structure
say "measures (before/after)"; $PY around_measures.py
say "analyze"; $PY analyze.py
say "analyze (filters)"; BATTERY_OUT=results_filters BATTERY_MERGED=merged_filters $PY analyze.py
say "analyze (before/after)"; BATTERY_OUT=results_around BATTERY_MERGED=merged_around $PY analyze.py
say "CSC 43 check: measures"; KFIX_CONTACTS=43 BATTERY_OUT=results_fix43 $PY measures.py waveform laminar structure
say "CSC 43 check: analyze"; BATTERY_OUT=results_fix43 BATTERY_MERGED=merged_fix43 $PY analyze.py
say "CSC 43 gains"; KFIX_CONTACTS=43 $PY -c "import json, dsdata; dsdata.load('v6'); json.dump(dsdata.GAINS, open('data/gains_43.json', 'w'), indent=1, default=float); print(dsdata.GAINS)"
say "K5 DONE"
