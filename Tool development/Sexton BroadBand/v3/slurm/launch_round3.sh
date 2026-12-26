#!/bin/bash
# Round 3 (no-label pretraining): masked filterbank-power prediction on every development unit, then fine-tuning
# on round 1's labelled units. Two arms: with our own recordings (D1: KCNT1 and non-baseline PTEN days) and
# public data only. Fold 0's development mice and the test mice are never in the pretraining.
#   bash launch_round3.sh <dependency job ids a:b:c> [steps]
set -e
DEP=$1
STEPS=${2:-20000}
T=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v3
cd $T
G=code/v3/slurm/train_gpu.sh
PUB=shuman_000638,aeryjones2021_000165,ibl,ibl_agg,allen_vc_raw,allen_vbn,openscope_dandi,shield_001051,map_000363,steinmetz,pfcmap_001260,buzsaki_dandi,buzsaki_globus,peyrache_000939,cp_002096,singer_001371,dvorak2021
A=$(sbatch --parsable --dependency=afterany:$DEP --job-name=sx3_r3preall $G --run r3_pre_all_f0 --fold 0 --steps $STEPS --pretrain)
P=$(sbatch --parsable --dependency=afterany:$DEP --job-name=sx3_r3prepub $G --run r3_pre_pub_f0 --fold 0 --steps $STEPS --pretrain --sources $PUB)
sbatch --dependency=afterok:$A --job-name=sx3_r3ftall $G --run r3_ft_all_f0 --fold 0 --steps $STEPS --units-from r1_both_f0 --init $T/store/runs/r3_pre_all_f0/best.pt
sbatch --dependency=afterok:$P --job-name=sx3_r3ftpub $G --run r3_ft_pub_f0 --fold 0 --steps $STEPS --units-from r1_both_f0 --init $T/store/runs/r3_pre_pub_f0/best.pt
echo pretrain jobs $A $P
