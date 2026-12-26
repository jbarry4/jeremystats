#!/bin/bash
# Spike-sorted unit features for shards whose source published a sort (sexton/units_feats.py):
#   sbatch --array=0-5%6 units_array.sh <n_tasks> [--source a,b] [--redo]
#SBATCH --job-name=sx3_units
#SBATCH --partition=general
#SBATCH --time=12:00:00
#SBATCH --cpus-per-task=2
#SBATCH --mem=16G
#SBATCH --requeue
#SBATCH --output=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v3/logs/%x_%A_%a.log
N=$1
shift
T=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v3
export LD_LIBRARY_PATH=/users/s/a/sakhava1/jarvis/env/lib
export SEXTON3_ROOT=$T/store SEXTON3_TMP=${TMPDIR:-/tmp}/sx3_un_${SLURM_JOB_ID}_${SLURM_ARRAY_TASK_ID:-0}
export SEXTON_V2=$T/code/v2 SEXTON_V1=$T/code/model SEXTON_CODE1=$T/code/code
export LOCALAPPDATA=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v2/appdata
mkdir -p "$SEXTON3_TMP"
cd $T/code/v3
~/sexton_venv/bin/python -u sexton/units_feats.py --shard ${SLURM_ARRAY_TASK_ID:-0}/$N "$@"
rm -rf "$SEXTON3_TMP"
