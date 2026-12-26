#!/bin/bash
# Build Sexton v3 shards for one source as a SLURM job array (SEXTON_V3_PLAN.md 4.1).
#   sbatch --array=0-19%20 build_array.sh <source> <n_tasks> [extra args for run.py]
# Each task takes every n-th unit (--shard i/n), claims units through lock files, stops 20 minutes
# before its time limit (budget), and on SIGTERM/SIGUSR1 rolls back the unit in progress. --requeue
# puts preempted tasks back in the queue; finished units are skipped on the rerun.
#SBATCH --job-name=sx3_build
#SBATCH --partition=general
#SBATCH --time=12:00:00
#SBATCH --cpus-per-task=2
#SBATCH --mem=24G
#SBATCH --requeue
#SBATCH --signal=B:USR1@300
#SBATCH --output=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v3/logs/%x_%A_%a.log
set -u
SRC=$1
N=$2
shift 2
T=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v3
export LD_LIBRARY_PATH=/users/s/a/sakhava1/jarvis/env/lib
export SEXTON3_ROOT=$T/store
export SEXTON3_TMP=${TMPDIR:-/tmp}/sx3_${SLURM_JOB_ID}_${SLURM_ARRAY_TASK_ID:-0}
export SEXTON_V2=$T/code/v2 SEXTON_V1=$T/code/model SEXTON_CODE1=$T/code/code
export SEXTON_NETROOT="/netfiles/bigdata_jbarry/Jarvis Data (Non VACC)/Sexton Data"
export LOCALAPPDATA=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v2/appdata
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2
mkdir -p "$SEXTON3_TMP"
cd $T/code/v3
# 12 h limit: stop taking units after 11 h (budget) so the last one finishes in time
~/sexton_venv/bin/python -u sexton/run.py build "$SRC" --shard ${SLURM_ARRAY_TASK_ID:-0}/$N --budget-s 39600 "$@" &
PID=$!
trap 'kill -USR1 $PID 2>/dev/null; wait $PID' USR1 TERM
wait $PID
rm -rf "$SEXTON3_TMP"
