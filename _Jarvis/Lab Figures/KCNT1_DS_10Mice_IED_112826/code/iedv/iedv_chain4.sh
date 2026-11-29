#!/bin/bash
# Fourth start: the Strict dataset built again and put in its place (fixds), then the battery, the menu and prelude, and the
# ER2 bundles (from a cleared bundle folder).
set -e
C=/gpfs2/scratch/sakhava1/kcnt1_n10/iedv/code
cd $C
sub() { local name=$1; shift; local dep=$1; shift; local extra=$1; shift
  local d=""; [ -n "$dep" ] && d="--dependency=afterok:$dep"
  sbatch --parsable -J $name $d $extra iedv_job.sbatch "$@"; }
FX=$(sub fixds "" "-c 4 --mem=64G -t 02:00:00" fixds)
BA=$(sub battery $FX "" battery)
MN=$(sub menu $BA "" menu)
AM=$(sub amber $BA "-c 4 --mem=128G -t 04:00:00" amber)
echo "fixds $FX battery $BA menu $MN amber $AM"
