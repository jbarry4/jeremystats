#!/bin/bash
# Round 3 (2026-11-29, "remove all the IEDs I hand sorted to make the distribution comparable to PTEN ... rerun the battery"):
# PTEN's borders (the 10-mouse run's Halo v3 / Strict v2 definitions) on the pool without the user's 87 hand-sorted Hom IEDs;
# contacts 42 and 43 made again; the user's bands; tight layers. Everything after Root Canal made again. Round 2's outputs and
# every cache a step could reuse are moved aside first (never deleted).
set -e
V=/gpfs2/scratch/sakhava1/kcnt1_n10/iedv
C=$V/code
SIDE=$V/round2_side
mkdir -p $SIDE/extract $SIDE/data $SIDE/menus $SIDE/xcache $SIDE/prelude
cp -f $V/ids.json $SIDE/ids_round2.json
cd $V/app/GUI_logs/.cache/extraction && for f in direct__* theta__*; do [ -e "$f" ] && mv "$f" $SIDE/xcache/; done; true
mkdir -p $SIDE/battery
cd $V/battery && for d in results results_filters results_around merged merged_filters merged_around; do [ -e $d ] && cp -r $d $SIDE/battery/; done
cd $V/battery/extract
for d in bandread around band_split_cache; do [ -e $d ] && mv $d $SIDE/extract/; done
mkdir -p bandread around
cd $V/battery/data
[ -d around ] && mv around $SIDE/data/ ; mkdir -p around
for f in ds_b_*.pkl; do [ -e $f ] && mv $f $SIDE/data/; done
cd $V/menus
for f in jeremy_battery_tight.pkl jeremy_freq_tight.pkl kres2.pkl tight_layers.json layers.json profiles_ds.pkl uprof.pkl reads rc_events.pkl rc_borders.json; do [ -e $f ] && mv $f $SIDE/menus/; done
cd $V/prelude
for f in prelude.pkl qc2 qc3; do [ -e $f ] && mv $f $SIDE/prelude/; done
echo "moved aside:"; find $SIDE -maxdepth 2 | head -60
cd $C
sub() { local name=$1; shift; local dep=$1; shift; local extra=$1; shift
  local d=""; [ -n "$dep" ] && d="--dependency=afterok:$dep"
  sbatch --parsable -J $name $d $extra iedv_job.sbatch "$@"; }
K=$(sub ksetup "" "-c 2 --mem=16G -t 00:30:00" ksetup)
S1=$(sub s1b $K "-c 4 --mem=48G -t 02:00:00" s1b)
XH=$(sub xr_halo $S1 "-c 4 --mem=48G -t 08:00:00" xr_halo)
XS=$(sub xr_strict $S1 "-c 4 --mem=48G -t 08:00:00" xr_strict)
EX=$(sub extract $XH:$XS "-c 4 --mem=48G -t 02:00:00" extract)
FZ=$(sub freeze $EX "" freeze)
M0=$(sub m0 $EX "-c 2 --mem=32G -t 01:00:00" m0)
RD=$(sub reads $M0 "-c 4 --mem=48G -t 03:00:00 --array=0-9" reads)
BD=$(sub band $EX "-c 4 --mem=48G -t 03:00:00 --array=0-9" band)
AR=$(sub around $EX "-c 4 --mem=48G -t 03:00:00 --array=0-9" around)
BU=$(sub build $FZ:$BD "-c 4 --mem=48G -t 02:00:00" build)
BA=$(sub battery $BU:$AR:$RD "" battery)
MN=$(sub menu $BA "" menu)
AM=$(sub amber $BA "-c 4 --mem=128G -t 04:00:00" amber)
echo "ksetup $K s1b $S1 xr $XH $XS extract $EX freeze $FZ m0 $M0 reads $RD band $BD around $AR build $BU battery $BA menu $MN amber $AM"
