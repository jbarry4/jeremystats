#!/bin/bash
#SBATCH -p general
#SBATCH -t 06:00:00
#SBATCH -c 8
#SBATCH --mem=96G
#SBATCH -J c43_freeze
#SBATCH -o /gpfs2/scratch/sakhava1/kcnt1_n10/logs/%x_%j.out
# The contact 43 check, step 2: freeze the private room version ($1) the PTEN way (deep43/), the battery's data
# (battery43/data/ds_v6.pkl), the filter reads, the battery (Halo set, every family, before / after reused from the main
# run), the menu's data (menus43/) and the menu's numbers.
set -e
V=$1
W=/gpfs2/scratch/sakhava1/kcnt1_n10
export JAPP=$W/app3 KBAT=$W/battery43 KSCR=$W/deep43 KROOM=dentate_spike_kcnt1 KV=$V KBAD_CONTACTS=43 Jarvis_MACHINE=home-14fe PYTHONIOENCODING=utf-8
PY="$W/k/py $W/k/krun.py"
say() { echo "== $* $(date +%T)"; }
mkdir -p $W/deep43 $W/battery43 $W/menus43
cp $W/deep/*.py $W/deep43/
cp -r $W/battery/*.py $W/battery/*.json $W/battery/extract $W/battery43/ 2>/dev/null || true
rm -rf $W/battery43/extract/bandread $W/battery43/extract/around
mkdir -p $W/battery43/data/around
cp $W/battery/data/around/*.npz $W/battery43/data/around/
cd $W/deep43
for s in deep_extract.py deep_extra.py deep_pca2.py deep_opt.py deep_opt2.py deep_ds3.py; do
  say "room v$V $s"
  if [ $s = deep_extract.py ]; then $PY $s $V; else $PY $s; fi
done
cd $W/battery43
say "build_dataset v$V"; $W/k/py build_dataset.py $V
cp -f data/ds_v$V.pkl data/ds_v6.pkl
cp -f $W/battery/data/ds_v8.pkl data/ds_v8.pkl   # the Strict set as recorded: only its event times are used here (which Halo events it also holds)
say "meta"; $W/k/py make_meta.py
cd $W/battery43/extract
for l in m1619 m526 m531 m1609 m576 m1606 m530 m1603 m306 m1604; do $PY band_read.py $l & done; wait
say "band_build"; $PY band_build.py
cd $W/battery43
say "measures"; $W/k/py measures.py
say "measures (filters)"; BATTERY_SETS=b_ds,b_none,b_1_100,b_1_300,b_5_300,b_5_50,b_10_40 BATTERY_OUT=results_filters $W/k/py measures.py waveform laminar structure
say "measures (before/after)"; $W/k/py around_measures.py
say "analyze"; $W/k/py analyze.py
say "analyze (filters)"; BATTERY_OUT=results_filters BATTERY_MERGED=merged_filters $W/k/py analyze.py
say "analyze (before/after)"; BATTERY_OUT=results_around BATTERY_MERGED=merged_around $W/k/py analyze.py
cd $W/menus43
cp $W/menus/*.py $W/menus/*.csv $W/menus/rc_events.pkl $W/menus/rc_borders.json $W/menus/layers.json . 2>/dev/null || true
ln -sfn $W/menus/reads reads
say "m3_profiles"; $W/k/py m3_profiles.py
say "m7_uprof"; $W/k/py m7_uprof.py
say "tight_layers"; $W/k/py tight_layers.py
say "j1"; $W/k/py j1_battery.py
say "j1 tight"; JM_LAYERS=tight $W/k/py j1_battery.py
say "j2"; $W/k/py j2_freq.py
say "j2 tight"; JM_LAYERS=tight $W/k/py j2_freq.py
say "kcompute2"; KAA=$W/menus43/aa_per_mouse.csv $PY kcompute2.py
say "C43 FREEZE DONE"
