#!/bin/bash
# A CPU job with the Sexton v3 environment:  sbatch cpu_job.sh <script.py> [args]
#SBATCH --job-name=sx3_cpu
#SBATCH --partition=general
#SBATCH --time=24:00:00
#SBATCH --cpus-per-task=16
#SBATCH --mem=160G
#SBATCH --output=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v3/logs/%x_%j.log
T=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v3
export LD_LIBRARY_PATH=/users/s/a/sakhava1/jarvis/env/lib
export SEXTON3_ROOT=$T/store SEXTON3_TMP=${TMPDIR:-/tmp}/sx3_cpu_$SLURM_JOB_ID
export SEXTON_V2=$T/code/v2 SEXTON_V1=$T/code/model SEXTON_CODE1=$T/code/code
export LOCALAPPDATA=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v2/appdata
mkdir -p "$SEXTON3_TMP"
cd $T/code/v3
RC=0
~/sexton_venv/bin/python -u "$@" || RC=$?
rm -rf "$SEXTON3_TMP"
exit $RC  # the Python exit code, so afterok dependencies see a failure
