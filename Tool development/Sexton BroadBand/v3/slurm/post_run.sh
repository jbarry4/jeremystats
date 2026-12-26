#!/bin/bash
# After a run finishes: its held-out H3-like windows (for calibrating the PTEN maps) and its readings of the
# 12 PTEN baselines (never trained on), both on one GPU.
#   sbatch post_run.sh <run> [ckpt]
# Writes <store>/runs/<run>/oof_h3.pkl and <store>/runs/<run>/predict_pten_baselines/*.json. The maps are drawn
# on the lab PC (tools/pten_map.py calibrate --oof ... ; tools/pten_map.py map --from v3 --run <run>).
#SBATCH --job-name=sx3_post
#SBATCH --partition=nvgpu
#SBATCH --gpus=1
#SBATCH --constraint=GPU_ANY
#SBATCH --exclude=r6node01,r6node02,r6node03,r6node04,r6node05,r6node06
#SBATCH --cpus-per-task=4
#SBATCH --mem=48G
#SBATCH --time=06:00:00
#SBATCH --output=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v3/logs/%x_%j.log
RUN=$1
CK=${2:-best.pt}
T=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v3
export LD_LIBRARY_PATH=/users/s/a/sakhava1/jarvis/env/lib
export SEXTON3_ROOT=$T/store SEXTON3_TMP=${TMPDIR:-/tmp}/sx3_post_$SLURM_JOB_ID
export SEXTON_V2=$T/code/v2 SEXTON_V1=$T/code/model SEXTON_CODE1=$T/code/code
export OMP_NUM_THREADS=2
mkdir -p "$SEXTON3_TMP"
cd $T/code/v3
RC=0
~/sexton_venv/bin/python -u tools/v3_oof.py --run "$RUN" --ckpt "$CK" || RC=$?
~/sexton_venv/bin/python -u tools/predict_pten.py --run "$RUN" --ckpt "$CK" || RC=$?
rm -rf "$SEXTON3_TMP"
exit $RC  # the Python exit code, so afterok dependencies see a failure
