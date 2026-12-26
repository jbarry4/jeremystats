#!/bin/bash
# Leave-one-source-out (the overfitting guard across labs): the round-1 "both" setup trained on every other
# source and scored on one whole source it never saw, on exactly round 1's units (--units-from r1_both_f0).
#   bash launch_loso.sh <dependency job ids a:b:c> [steps] [source ...]
set -e
DEP=$1
STEPS=${2:-20000}
shift 2 || shift $#
SRCS=${@:-aeryjones2021_000165 shuman_000638 buzsaki_globus}
T=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v3
cd $T
G=code/v3/slurm/train_gpu.sh
for s in $SRCS; do
  sbatch --dependency=afterany:$DEP --job-name=sx3_loso_${s:0:8} $G --run loso_${s} --steps $STEPS --units-from r1_both_f0 --loso $s
done
