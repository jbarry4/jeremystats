#!/bin/bash
# Round 2 (built-in hippocampal knowledge): each ablation is the round-1 "both" setup with one piece removed,
# on exactly round 1's units (--units-from r1_both_f0), fold 0, small model.
#   bash launch_round2.sh <dependency job ids a:b:c> [steps]
set -e
DEP=$1
STEPS=${2:-20000}
T=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v3
cd $T
G=code/v3/slurm/train_gpu.sh
C="--fold 0 --steps $STEPS --units-from r1_both_f0"
sbatch --dependency=afterany:$DEP --job-name=sx3_r2nocsd $G --run r2_nocsd_f0 $C --no-csd
sbatch --dependency=afterany:$DEP --job-name=sx3_r2fixfb $G --run r2_fixedfb_f0 $C --fixed-fb
sbatch --dependency=afterany:$DEP --job-name=sx3_r2nolm $G --run r2_nolm_f0 $C --w-lm 0
sbatch --dependency=afterany:$DEP --job-name=sx3_r2noext $G --run r2_noextra_f0 $C --no-extra
