#!/bin/bash
# post_run.sh on CPUs, for when the GPUs are all taken by training runs (the readings are small: about 150
# held-out 64-row windows and 12 PTEN baselines).
#   sbatch post_run_cpu.sh <run> [ckpt]
#SBATCH --job-name=sx3_postc
#SBATCH --partition=general
#SBATCH --cpus-per-task=16
#SBATCH --mem=48G
#SBATCH --time=12:00:00
#SBATCH --output=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v3/logs/%x_%j.log
RUN=$1
CK=${2:-best.pt}
T=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v3
export LD_LIBRARY_PATH=/users/s/a/sakhava1/jarvis/env/lib
export SEXTON3_ROOT=$T/store SEXTON3_TMP=${TMPDIR:-/tmp}/sx3_postc_$SLURM_JOB_ID
export SEXTON_V2=$T/code/v2 SEXTON_V1=$T/code/model SEXTON_CODE1=$T/code/code
export OMP_NUM_THREADS=16
mkdir -p "$SEXTON3_TMP"
cd $T/code/v3
RC=0
~/sexton_venv/bin/python -u tools/v3_oof.py --run "$RUN" --ckpt "$CK" || RC=$?
~/sexton_venv/bin/python -u tools/predict_pten.py --run "$RUN" --ckpt "$CK" || RC=$?
rm -rf "$SEXTON3_TMP"
exit $RC  # the Python exit code, so afterok dependencies see a failure
