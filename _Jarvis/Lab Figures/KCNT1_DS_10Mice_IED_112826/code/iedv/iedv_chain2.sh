#!/bin/bash
# The KCNT1 IED-border variant, second start (2026-11-28 evening): the user's bands (code/bands.json) and contact 43 made
# again from its neighbours in every read. Setup and step 1 (the IED border, the sets, the folders) are done; this submits
# the rest, each step after the one it needs (afterok). No contact 43 side run: the fix is in the main run.
#   bash iedv_chain2.sh
set -e
C=/gpfs2/scratch/sakhava1/kcnt1_n10/iedv/code
cd $C
sub() { local name=$1; shift; local dep=$1; shift; local extra=$1; shift
  local d=""; [ -n "$dep" ] && d="--dependency=afterok:$dep"
  sbatch --parsable -J $name $d $extra iedv_job.sbatch "$@"; }
K=$(sub ksetup "" "-c 2 --mem=16G -t 00:30:00" ksetup)
XH=$(sub xr_halo $K "-c 4 --mem=48G -t 08:00:00" xr_halo)
XS=$(sub xr_strict $K "-c 4 --mem=48G -t 08:00:00" xr_strict)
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
echo "ksetup $K xr $XH $XS extract $EX freeze $FZ m0 $M0 reads $RD band $BD around $AR build $BU battery $BA menu $MN amber $AM"
