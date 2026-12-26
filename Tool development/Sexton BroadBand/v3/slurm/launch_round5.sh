#!/bin/bash
# Round 5 (2026-12-15, the user's comments on the overnight deck): two tests on the candidate model,
# size L with the reduced anchors (r4_LancRed_*), same settings and budget.
#   LancDS:   reduced anchors + the dentate-spike reversal (A11) in the loss. DS1/DS2 typing (A09/A10) stays out.
#             Five folds and both held-out labs.
#   LancNoAJ: Aery Jones's (000165) layer borders never train the layer head; its subfield and region labels
#             still do. Five folds and Shuman (000638) held out: does an unseen lab do better without them?
#   bash launch_round5.sh
set -e
T=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v3
cd $T
G=code/v3/slurm/train_gpu.sh
COMMON="--size L --steps 20000 --lr 2e-4 --units-from r1c_both_f0"
for k in 0 1 2 3 4; do
  sbatch --job-name=sx3_r5_ds_f$k $G --run r5_LancDS_f$k --fold $k $COMMON --anchors A01,A03,A04,A11
done
sbatch --job-name=sx3_r5_ds_lsh $G --run r5_LancDS_loso_shuman --loso shuman_000638 $COMMON --anchors A01,A03,A04,A11
sbatch --job-name=sx3_r5_ds_lae $G --run r5_LancDS_loso_aery --loso aeryjones2021_000165 $COMMON --anchors A01,A03,A04,A11
for k in 0 1 2 3 4; do
  sbatch --job-name=sx3_r5_noaj_f$k $G --run r5_LancNoAJ_f$k --fold $k $COMMON --anchors reduced \
    --no-layer-sources aeryjones2021_000165
done
sbatch --job-name=sx3_r5_noaj_lsh $G --run r5_LancNoAJ_loso_shuman --loso shuman_000638 $COMMON --anchors reduced \
  --no-layer-sources aeryjones2021_000165
