#!/bin/bash
# Round 7 (2026-12-15 22:10): confirm round 6's best at size L, and measure run-to-run noise at size S.
# Round 6 at size S on the unseen main-test labs (v3/r6_summary.md): no arm is a big step; the reduced anchors help on
# unseen labs (+1.9 points, mean of IBL and Allen held out) and the lab-blind trunk (DANN) adds +0.9 more, the only arm
# above the base. So, at size L (the within-lab winner):
#   L plain, L + reduced anchors, L + reduced anchors + DANN 0.3, each with IBL held out and the Allen pipeline held out;
#   L + reduced anchors + DANN on five folds (the main test within a lab, against r4_L_both_f* and r4_LancRed_f*).
# And a second seed of round 6's base and DANN at size S (is +0.9 more than run-to-run noise?).
set -e
T=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v3
cd $T
P=code/v3/slurm/train_pack.sh
L="--size L --steps 20000 --lr 2e-4 --units-from r1c_both_f0"
S="--size S --steps 20000 --lr 5e-4 --units-from r1c_both_f0"
IBL="--loso ibl,ibl_agg --dev-max 200"
ALN="--loso allen_vc_raw,allen_vbn,openscope_dandi,shield_001051 --dev-max 300"
{ echo "--run r7_L_loso_ibl $IBL $L"; echo "--run r7_L_loso_allen $ALN $L"; } > lists/r7_A.txt
{ echo "--run r7_Lanc_loso_ibl $IBL $L --anchors reduced"; echo "--run r7_Lanc_loso_allen $ALN $L --anchors reduced"; } > lists/r7_B.txt
{ echo "--run r7_LancDann_loso_ibl $IBL $L --anchors reduced --dann 0.3"; echo "--run r7_LancDann_loso_allen $ALN $L --anchors reduced --dann 0.3"; } > lists/r7_C.txt
{ for k in 0 1; do echo "--run r7_LancDann_f$k --fold $k $L --anchors reduced --dann 0.3"; done; } > lists/r7_D.txt
{ for k in 2 3; do echo "--run r7_LancDann_f$k --fold $k $L --anchors reduced --dann 0.3"; done; } > lists/r7_E.txt
{ echo "--run r7_LancDann_f4 --fold 4 $L --anchors reduced --dann 0.3"; } > lists/r7_F.txt
{ echo "--run r7_base_s1_loso_ibl $IBL $S --anchors reduced --seed 1"; echo "--run r7_base_s1_loso_allen $ALN $S --anchors reduced --seed 1";
  echo "--run r7_dann_s1_loso_ibl $IBL $S --anchors reduced --dann 0.3 --seed 1"; echo "--run r7_dann_s1_loso_allen $ALN $S --anchors reduced --dann 0.3 --seed 1"; } > lists/r7_G.txt
for x in A B C D E; do sbatch --parsable --job-name=sx3_r7$x --cpus-per-task=36 --mem=200G $P $T/lists/r7_$x.txt; done
sbatch --parsable --job-name=sx3_r7F --cpus-per-task=24 --mem=120G $P $T/lists/r7_F.txt
sbatch --parsable --job-name=sx3_r7G $P $T/lists/r7_G.txt
