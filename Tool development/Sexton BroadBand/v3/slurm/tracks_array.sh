#!/bin/bash
# Candidate tracks for every atlas probe (tools/candidate_tracks.py, TRACK_ANCHORED.md 1a):
#   sbatch --array=0-19%20 tracks_array.sh <n_tasks> [--source s1,s2] [--redo]
#SBATCH --job-name=sx3_tracks
#SBATCH --partition=general
#SBATCH --time=12:00:00
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --requeue
#SBATCH --output=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v3/logs/%x_%A_%a.log
N=$1
shift
T=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v3
export LD_LIBRARY_PATH=/users/s/a/sakhava1/jarvis/env/lib
export SEXTON3_ROOT=$T/store SEXTON3_TMP=${TMPDIR:-/tmp}/sx3_tr_${SLURM_JOB_ID}_${SLURM_ARRAY_TASK_ID:-0}
export SEXTON_V2=$T/code/v2 SEXTON_V1=$T/code/model SEXTON_CODE1=$T/code/code
export LOCALAPPDATA=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v2/appdata
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2
mkdir -p "$SEXTON3_TMP"
cd $T/code/v3
~/sexton_venv/bin/python -u tools/candidate_tracks.py --shard ${SLURM_ARRAY_TASK_ID:-0}/$N "$@"
rm -rf "$SEXTON3_TMP"
