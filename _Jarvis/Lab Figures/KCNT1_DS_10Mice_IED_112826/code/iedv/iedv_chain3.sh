#!/bin/bash
# Third start: the battery again (measures.py now leaves out, and names, a recording with no landmarks in a set), then the
# menu, the prelude and the ER2 bundles. Everything before the battery is done (chain 2).
set -e
C=/gpfs2/scratch/sakhava1/kcnt1_n10/iedv/code
cd $C
sub() { local name=$1; shift; local dep=$1; shift; local extra=$1; shift
  local d=""; [ -n "$dep" ] && d="--dependency=afterok:$dep"
  sbatch --parsable -J $name $d $extra iedv_job.sbatch "$@"; }
BA=$(sub battery "" "" battery)
MN=$(sub menu $BA "" menu)
AM=$(sub amber $BA "-c 4 --mem=128G -t 04:00:00" amber)
echo "battery $BA menu $MN amber $AM"
