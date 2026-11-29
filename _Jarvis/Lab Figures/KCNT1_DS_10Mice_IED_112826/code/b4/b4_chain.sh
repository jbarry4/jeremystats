#!/bin/bash
# Four IED borders (2026-11-29): every step of b4_job.sbatch, in order. Two branches after setup:
#   every event:  folder -> X-ray read -> extract (+ the user's bands) -> freeze -> before / after reads -> export
#   Root Canal:   reads made again (contacts 42 and 43 rebuilt) -> pool measured again -> the four borders
set -e
C=/gpfs2/scratch/sakhava1/kcnt1_n10/b4/code
cd $C
sub() { local name=$1; shift; local dep=$1; shift; local extra=$1; shift
  local d=""; [ -n "$dep" ] && d="--dependency=afterok:$dep"
  sbatch --parsable -J $name $d $extra b4_job.sbatch "$@"; }
SU=$(sub b4setup "" "-c 2 --mem=8G -t 00:40:00" setup)
FO=$(sub b4folder $SU "-c 2 --mem=16G -t 00:20:00" folder)
XR=$(sub b4xr $FO "-c 4 --mem=48G -t 04:00:00" xr_all)
EX=$(sub b4extract $XR "-c 4 --mem=48G -t 01:00:00" extract_all)
FZ=$(sub b4freeze $EX "-c 4 --mem=48G -t 02:00:00" freeze_all)
AR=$(sub b4around $EX "-c 4 --mem=48G -t 03:00:00 --array=0-9" around)
EP=$(sub b4export $FZ:$AR "-c 2 --mem=32G -t 01:00:00" export)
RC=$(sub b4rcread $SU "-c 4 --mem=48G -t 04:00:00" rcread)
BO=$(sub b4borders $RC "-c 4 --mem=32G -t 04:00:00" borders)
echo "setup $SU folder $FO xr $XR extract $EX freeze $FZ around $AR export $EP rcread $RC borders $BO"
