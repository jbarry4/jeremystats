#!/bin/bash
# Round 6, exploration (EXPLORE.md; the user, 2026-12-15: "try out all these different ideas and some other novel
# creative methods ... Different data sets. More signals from the literature. Different ways of filtering and
# constructing everything"). Screen at size S with the reduced anchors (the base: trk_anc_reduced_f*,
# trk_Ered0_loso_*), on both held-out labs first; arms that help go on to five folds and size L.
#   bash launch_round6.sh            (on the VACC, from the store's parent)
# Four runs share each GPU (slurm/train_pack.sh). gpu-debug takes one job at a time (3 h, two queued at most);
# the others wait for nvgpu or the pre-emptible H200s.
set -e
T=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v3
cd $T
mkdir -p lists
P=code/v3/slurm/train_pack.sh
C="--size S --steps 20000 --lr 5e-4 --units-from r1c_both_f0 --anchors reduced"
arm() {  # arm <name> <options>: both held-out labs
  echo "--run r6_$1_loso_shuman --loso shuman_000638 $C $2"
  echo "--run r6_$1_loso_aery --loso aeryjones2021_000165 $C $2"
}
# gpu-debug allows 32 CPUs per job: three runs there (9 workers each); four elsewhere (48 CPUs, 11 each)
{ arm lp "--lowpass-all"; arm pitch "--pitch-aug 0.5" | head -1; } > lists/r6_packA.txt
{ arm pitch "--pitch-aug 0.5" | tail -1; arm dann "--dann 0.3"; } > lists/r6_packB.txt
{ arm edge "--anchor-edge-rows 2 --crop-ca1 0.2"; arm lit "--no-layer-sources allen_vc_raw,steinmetz,ibl,ibl_agg"; } > lists/r6_packC.txt
{ arm lsd "--label-sd A:60"; arm inv "--lowpass-all --pitch-aug 0.5 --dann 0.3"; } > lists/r6_packD.txt
A=$(sbatch --parsable -p gpu-debug --time=3:00:00 --cpus-per-task=32 --mem=200G --job-name=sx3_r6A $P $T/lists/r6_packA.txt)
B=$(sbatch --parsable -p gpu-debug --time=3:00:00 --cpus-per-task=32 --mem=200G --job-name=sx3_r6B $P $T/lists/r6_packB.txt)
Cj=$(sbatch --parsable --job-name=sx3_r6C $P $T/lists/r6_packC.txt)
Dj=$(sbatch --parsable --job-name=sx3_r6D $P $T/lists/r6_packD.txt)
echo "packs: A $A (gpu-debug), B $B (gpu-debug), C $Cj, D $Dj"
