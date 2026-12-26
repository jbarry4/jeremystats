#!/bin/bash
# Round 6, third plan (2026-12-15 18:30, the user: "limited recordings add complementary info/training; high quality
# recordings will be modified to match the limited recordings as part of this. But limited recordings should not be
# tested as a measure of performance"). So:
#   - Shuman (000638) and Aery Jones (000165) stay in training and are never a score; their hold-out runs are cancelled
#     (round 6 pack A, round 5 _loso_shuman/_loso_aery).
#   - New arm "lim": high-quality probes shown as limited ones (train.py --limited: 400 Hz low-pass, no spike band,
#     no sort, rows thinned, common-average reference), with and without the anchors.
#   - New arm "nox": the ICA, theta-gamma, waveform and spike-sort features hidden (train.py --no-extra), to measure
#     what ICA and the Kilosort sorts add on recordings like ours.
# Rewrites the pending packs G-J (B-F stay: every run in them is IBL or Allen held out).
set -e
T=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v3
cd $T
P=code/v3/slurm/train_pack.sh
B="--size S --steps 20000 --lr 5e-4 --units-from r1c_both_f0"
IBL="--loso ibl,ibl_agg --dev-max 200"
ALN="--loso allen_vc_raw,allen_vbn,openscope_dandi,shield_001051 --dev-max 300"
run() {
  case $2 in ibl) h="$IBL";; allen) h="$ALN";; esac
  echo "--run r6_$1_loso_$2 $h $B $3"
}
A="--anchors reduced"
{ run lsd allen "$A --label-sd A:60"; run lim ibl "$A --limited 0.3"; run lim allen "$A --limited 0.3"; run nox ibl "$A --no-extra"; } > lists/r6_packG.txt
{ run nox allen "$A --no-extra"; run plim ibl "--limited 0.3"; run plim allen "--limited 0.3"; run pe2 ibl "--extra2"; } > lists/r6_packH.txt
{ run pe2 allen "--extra2"; run pinv ibl "--lowpass-all --pitch-aug 0.5 --dann 0.3 --limited 0.3"; run pinv allen "--lowpass-all --pitch-aug 0.5 --dann 0.3 --limited 0.3"; run pnox ibl "--no-extra"; } > lists/r6_packI.txt
{ run pnox allen "--no-extra"; } > lists/r6_packJ.txt
wc -l lists/r6_pack*.txt | tail -5
