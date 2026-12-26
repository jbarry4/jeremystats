#!/bin/bash
# Round 4 (scale): the winning round 1-3 setup at sizes S, M and L on all development data (no --units-from:
# every shard present when the run starts), fold 0, longer training. Extra train.py flags (for example the
# winning ablation or --init <pretrained best.pt>) are passed through after the step count.
#   bash launch_round4.sh <dependency job ids a:b:c> [steps] [extra train.py flags ...]
set -e
DEP=$1
STEPS=${2:-60000}
shift 2 || shift $#
T=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v3
cd $T
G=code/v3/slurm/train_gpu.sh
for SZ in S M L; do
  sbatch --dependency=afterany:$DEP --job-name=sx3_r4_$SZ $G --run r4_${SZ}_f0 --size $SZ --fold 0 --steps $STEPS "$@"
done
