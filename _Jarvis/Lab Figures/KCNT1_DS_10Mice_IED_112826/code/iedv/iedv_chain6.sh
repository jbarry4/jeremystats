#!/bin/bash
# Sixth start (2026-11-28 night, "Okay Good to Go Bud!"): round 2's data (contacts 42 and 43 made again, room v9 / v10,
# frozen) through the per-event, filter and before / after reads, the battery, the menus (tight layers only) and the ER2
# bundles. Round 1's outputs of those steps are moved aside first (their scripts skip a mouse whose file exists).
set -e
V=/gpfs2/scratch/sakhava1/kcnt1_n10/iedv
C=$V/code
SIDE=$V/round1_side
mkdir -p $SIDE/extract $SIDE/data $SIDE/menus
cd $V/battery/extract
for d in bandread around band_split_cache; do [ -e $d ] && mv $d $SIDE/extract/; done
mkdir -p bandread around
cd $V/battery/data
[ -d around ] && mv around $SIDE/data/ ; mkdir -p around
for f in ds_b_*.pkl gains_43.json; do [ -e $f ] && mv $f $SIDE/data/; done
cd $V/menus
for f in jeremy_battery.pkl jeremy_battery_tight.pkl jeremy_freq.pkl jeremy_freq_tight.pkl kres2.pkl tight_layers.json layers.json profiles_ds.pkl uprof.pkl reads; do [ -e $f ] && mv $f $SIDE/menus/; done
echo "moved aside:"; find $SIDE -maxdepth 2 | head -40
cd $C
sub() { local name=$1; shift; local dep=$1; shift; local extra=$1; shift
  local d=""; [ -n "$dep" ] && d="--dependency=afterok:$dep"
  sbatch --parsable -J $name $d $extra iedv_job.sbatch "$@"; }
M0=$(sub m0 "" "-c 2 --mem=32G -t 01:00:00" m0)
RD=$(sub reads $M0 "-c 4 --mem=48G -t 03:00:00 --array=0-9" reads)
BD=$(sub band "" "-c 4 --mem=48G -t 03:00:00 --array=0-9" band)
AR=$(sub around "" "-c 4 --mem=48G -t 03:00:00 --array=0-9" around)
BU=$(sub build $BD "-c 4 --mem=48G -t 02:00:00" build)
BA=$(sub battery $BU:$AR:$RD "" battery)
MN=$(sub menu $BA "" menu)
AM=$(sub amber $BA "-c 4 --mem=128G -t 04:00:00" amber)
echo "m0 $M0 reads $RD band $BD around $AR build $BU battery $BA menu $MN amber $AM"
