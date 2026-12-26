#!/bin/bash
# Clean reruns after the 2026-12-14 contamination audit (EXCLUDED_MUTANTS.csv enforced in the loader, excluded
# shards quarantined). Same settings as rounds 1-3; new run names (suffix c) so nothing resumes a contaminated
# checkpoint.
#   bash launch_clean.sh [steps]
# Round 1 (features only / raw only / both) and the trees baseline start now; round 2 (the six ablations), the
# two leave-one-source-out runs (000165, 000638; the Buzsaki databank is excluded) and the post-run readings
# follow round 1; round 3 is the public-only pretraining arm only ("with our recordings" waits for the user's
# confirmation of each group of our WT recordings).
set -e
STEPS=${1:-20000}
T=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v3
cd $T
G=code/v3/slurm/train_gpu.sh
TR=$(sbatch --parsable --job-name=sx3c_trees code/v3/slurm/cpu_job.sh tools/baseline_trees.py --fold 0)
F=$(sbatch --parsable --job-name=sx3c_r1feat $G --run r1c_feat_f0 --fold 0 --steps $STEPS --no-raw)
R=$(sbatch --parsable --job-name=sx3c_r1raw $G --run r1c_raw_f0 --fold 0 --steps $STEPS --no-feat)
B=$(sbatch --parsable --job-name=sx3c_r1both $G --run r1c_both_f0 --fold 0 --steps $STEPS)
D=afterany:$F:$R:$B
C="--fold 0 --steps $STEPS --units-from r1c_both_f0"
for arm in "nocsd --no-csd" "fixedfb --fixed-fb" "nolm --w-lm 0" "noextra --no-extra" "shift --shift-um B:75,C:100" \
           "featshift --no-raw --shift-um B:75,C:100"; do
  set -- $arm
  name=$1
  shift
  sbatch --parsable --dependency=$D --job-name=sx3c_r2$name $G --run r2c_${name}_f0 $C "$@"
done
for s in aeryjones2021_000165 shuman_000638; do
  sbatch --parsable --dependency=$D --job-name=sx3c_loso_${s:0:8} $G --run losoc_$s --steps $STEPS --units-from r1c_both_f0 --loso $s
done
for r in r1c_feat_f0 r1c_raw_f0 r1c_both_f0; do
  sbatch --parsable --dependency=$D --job-name=sx3c_post code/v3/slurm/post_run.sh $r
done
PUB=shuman_000638,aeryjones2021_000165,ibl,ibl_agg,allen_vc_raw,allen_vbn,openscope_dandi,shield_001051,map_000363,steinmetz,pfcmap_001260,buzsaki_dandi,peyrache_000939,cp_002096,singer_001371,dvorak2021
P=$(sbatch --parsable --dependency=$D --job-name=sx3c_r3prepub $G --run r3c_pre_pub_f0 --fold 0 --steps $STEPS --pretrain --sources $PUB)
sbatch --parsable --dependency=afterok:$P --job-name=sx3c_r3ftpub $G --run r3c_ft_pub_f0 --fold 0 --steps $STEPS --units-from r1c_both_f0 --init $T/store/runs/r3c_pre_pub_f0/best.pt
echo "round 1: $F $R $B; trees $TR; pretraining $P"
