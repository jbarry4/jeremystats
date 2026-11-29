#!/bin/bash
# Variant B (2026-11-29, the user: "off my handpicked IEDs you choose some and create a border where Homs have a lot of BTs, Hets
# have some and WT have very little"): a KCNT1 IED border from the hand-sorted IEDs chosen by the WT mice alone (iedv_sweepB.py),
# everything else as round 3, in its own workspace ($W/iedvB) so it runs beside round 3 without touching it.
set -e
export IEDV=/gpfs2/scratch/sakhava1/kcnt1_n10/iedvB
C=/gpfs2/scratch/sakhava1/kcnt1_n10/iedv/code
cd $C
sub() { local name=$1; shift; local dep=$1; shift; local extra=$1; shift
  local d=""; [ -n "$dep" ] && d="--dependency=afterok:$dep"
  sbatch --parsable --export=ALL -J $name $d $extra iedv_job.sbatch "$@"; }
SU=$(sub setupB "" "-c 2 --mem=16G -t 01:00:00" setup)
OV=$(sub overlayB $SU "-c 1 --mem=4G -t 00:30:00" overlay)
K=$(sub ksetupB $OV "-c 2 --mem=16G -t 00:30:00" ksetup)
S1=$(sub s1cB $K "-c 4 --mem=48G -t 02:00:00" s1c)
XH=$(sub xr_haloB $S1 "-c 4 --mem=48G -t 08:00:00" xr_halo)
XS=$(sub xr_strictB $S1 "-c 4 --mem=48G -t 08:00:00" xr_strict)
EX=$(sub extractB $XH:$XS "-c 4 --mem=48G -t 02:00:00" extract)
FZ=$(sub freezeB $EX "" freeze)
M0=$(sub m0B $EX "-c 2 --mem=32G -t 01:00:00" m0)
RD=$(sub readsB $M0 "-c 4 --mem=48G -t 03:00:00 --array=0-9" reads)
BD=$(sub bandB $EX "-c 4 --mem=48G -t 03:00:00 --array=0-9" band)
AR=$(sub aroundB $EX "-c 4 --mem=48G -t 03:00:00 --array=0-9" around)
BU=$(sub buildB $FZ:$BD "-c 4 --mem=48G -t 02:00:00" build)
BA=$(sub batteryB $BU:$AR:$RD "" battery)
MN=$(sub menuB $BA "" menu)
AM=$(sub amberB $BA "-c 4 --mem=128G -t 04:00:00" amber)
echo "setup $SU overlay $OV ksetup $K s1c $S1 xr $XH $XS extract $EX freeze $FZ m0 $M0 reads $RD band $BD around $AR build $BU battery $BA menu $MN amber $AM"
