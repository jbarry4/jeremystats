#!/bin/bash
# Round 6, re-planned (2026-12-15 18:20, the user: "the main test should be done on the high recording LFP data sets
# ... similar to ours ... not the limited weird ones"). The unseen-lab screen moves to the dense wide-band sets:
#   IBL held out        --loso ibl,ibl_agg                                             (scored on 200 probes)
#   Allen held out      --loso allen_vc_raw,allen_vbn,openscope_dandi,shield_001051    (scored on 300 probes)
# (both capped by train.py --dev-max, probes holding CA1 pyramidale and the granule layer first). The Shuman and
# Aery Jones hold-outs stay as secondary checks, after the main ones. Size S, reduced anchors unless "plain".
#   bash launch_round6b.sh      (on the VACC; rewrites the pending packs B-D and adds E-J)
set -e
T=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v3
cd $T
P=code/v3/slurm/train_pack.sh
B="--size S --steps 20000 --lr 5e-4 --units-from r1c_both_f0"
IBL="--loso ibl,ibl_agg --dev-max 200"
ALN="--loso allen_vc_raw,allen_vbn,openscope_dandi,shield_001051 --dev-max 300"
run() {  # run <arm> <setting: ibl|allen|shuman|aery> <options>
  case $2 in
    ibl) h="$IBL";; allen) h="$ALN";; shuman) h="--loso shuman_000638";; aery) h="--loso aeryjones2021_000165";;
  esac
  echo "--run r6_$1_loso_$2 $h $B $3"
}
A="--anchors reduced"
{ run base ibl "$A"; run base allen "$A"; run plain ibl ""; } > lists/r6_packB.txt
{ run plain allen ""; run inv ibl "$A --lowpass-all --pitch-aug 0.5 --dann 0.3"; run inv allen "$A --lowpass-all --pitch-aug 0.5 --dann 0.3"; run e2 ibl "$A --extra2"; } > lists/r6_packC.txt
{ run e2 allen "$A --extra2"; run lp ibl "$A --lowpass-all"; run lp allen "$A --lowpass-all"; run pitch ibl "$A --pitch-aug 0.5"; } > lists/r6_packD.txt
{ run pitch allen "$A --pitch-aug 0.5"; run dann ibl "$A --dann 0.3"; run dann allen "$A --dann 0.3"; run edge ibl "$A --anchor-edge-rows 2 --crop-ca1 0.2"; } > lists/r6_packE.txt
{ run edge allen "$A --anchor-edge-rows 2 --crop-ca1 0.2"; run lit ibl "$A --no-layer-sources allen_vc_raw,steinmetz,ibl,ibl_agg"; run lit allen "$A --no-layer-sources allen_vc_raw,steinmetz,ibl,ibl_agg"; run lsd ibl "$A --label-sd A:60"; } > lists/r6_packF.txt
{ run lsd allen "$A --label-sd A:60"; run pitch aery "$A --pitch-aug 0.5"; run dann shuman "$A --dann 0.3"; run dann aery "$A --dann 0.3"; } > lists/r6_packG.txt
{ run edge shuman "$A --anchor-edge-rows 2 --crop-ca1 0.2"; run edge aery "$A --anchor-edge-rows 2 --crop-ca1 0.2"; run lit shuman "$A --no-layer-sources allen_vc_raw,steinmetz,ibl,ibl_agg"; run lit aery "$A --no-layer-sources allen_vc_raw,steinmetz,ibl,ibl_agg"; } > lists/r6_packH.txt
{ run lsd shuman "$A --label-sd A:60"; run lsd aery "$A --label-sd A:60"; run inv shuman "$A --lowpass-all --pitch-aug 0.5 --dann 0.3"; run inv aery "$A --lowpass-all --pitch-aug 0.5 --dann 0.3"; } > lists/r6_packI.txt
{ run e2 shuman "$A --extra2"; run e2 aery "$A --extra2"; } > lists/r6_packJ.txt
for x in E F G H I; do sbatch --parsable --job-name=sx3_r6$x $P $T/lists/r6_pack$x.txt; done
sbatch --parsable --job-name=sx3_r6J --cpus-per-task=24 --mem=120G $P $T/lists/r6_packJ.txt
wc -l lists/r6_pack*.txt
