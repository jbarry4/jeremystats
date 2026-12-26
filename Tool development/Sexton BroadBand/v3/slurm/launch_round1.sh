#!/bin/bash
# Phase 4 baseline and round 1 (inputs: features only / raw only / both), queued to start when the given
# ingest jobs have ended (afterany), all on development fold 0 with the small model.
#   bash launch_round1.sh <jobid:jobid:...> [steps]
set -e
DEP=$1
STEPS=${2:-20000}
T=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v3
cd $T
sbatch --dependency=afterany:$DEP --job-name=sx3_trees code/v3/slurm/cpu_job.sh tools/baseline_trees.py --fold 0
sbatch --dependency=afterany:$DEP --job-name=sx3_r1feat code/v3/slurm/train_gpu.sh --run r1_feat_f0 --fold 0 --steps $STEPS --no-raw
sbatch --dependency=afterany:$DEP --job-name=sx3_r1raw code/v3/slurm/train_gpu.sh --run r1_raw_f0 --fold 0 --steps $STEPS --no-feat
sbatch --dependency=afterany:$DEP --job-name=sx3_r1both code/v3/slurm/train_gpu.sh --run r1_both_f0 --fold 0 --steps $STEPS
