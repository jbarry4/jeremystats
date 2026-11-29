#!/bin/bash
# Submit the KCNT1 IED-border variant end to end, each step after the one it needs (afterok). Run on the login node:
#   bash iedv_chain.sh
set -e
C=/gpfs2/scratch/sakhava1/kcnt1_n10/iedv/code
cd $C
sub() { local name=$1; shift; local dep=$1; shift; local extra=$1; shift
  local d=""; [ -n "$dep" ] && d="--dependency=afterok:$dep"
  sbatch --parsable -J $name $d $extra iedv_job.sbatch "$@"; }
S0=$(sub setup "" "-c 2 --mem=8G -t 01:00:00" setup)
S1=$(sub s1 $S0 "-c 2 --mem=32G -t 01:00:00" s1)
XH=$(sub xr_halo $S1 "-c 4 --mem=48G -t 06:00:00" xr_halo)
XS=$(sub xr_strict $S1 "-c 4 --mem=48G -t 06:00:00" xr_strict)
EX=$(sub extract $XH:$XS "-c 2 --mem=32G -t 01:00:00" extract)
FZ=$(sub freeze $EX "" freeze)
M0=$(sub m0 $EX "-c 2 --mem=32G -t 01:00:00" m0)
RD=$(sub reads $M0 "-c 4 --mem=48G -t 03:00:00 --array=0-9" reads)
BD=$(sub band $EX "-c 4 --mem=48G -t 03:00:00 --array=0-9" band)
AR=$(sub around $EX "-c 4 --mem=48G -t 03:00:00 --array=0-9" around)
BU=$(sub build $FZ:$BD "-c 4 --mem=48G -t 02:00:00" build)
BA=$(sub battery $BU:$AR:$RD "" battery)
MN=$(sub menu $BA "" menu)
AM=$(sub amber $BA "-c 4 --mem=128G -t 04:00:00" amber)
CA=$(sub c43a $EX "-c 4 --mem=64G -t 04:00:00" c43a)
CB=$(sub c43b $CA:$BA "" c43b)
CC=$(sub c43c $CB:$MN "-c 4 --mem=128G -t 03:00:00" c43c)
echo "setup $S0 s1 $S1 xr $XH $XS extract $EX freeze $FZ m0 $M0 reads $RD band $BD around $AR build $BU battery $BA menu $MN amber $AM c43 $CA $CB $CC"
