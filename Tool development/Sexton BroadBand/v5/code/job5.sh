#!/bin/bash
#SBATCH --partition=short
#SBATCH --time=01:30:00
#SBATCH --cpus-per-task=8
#SBATCH --mem=24G
#SBATCH --requeue
#SBATCH --signal=B:USR1@240
# Sexton v5. Reads the v4 code and store in place; writes only under sexton_v5/store.
set -eu
cd "$SLURM_SUBMIT_DIR"
BASE="$(cd ../.. && pwd)"
export LD_LIBRARY_PATH=$HOME/jarvis/env/lib
export SEXTON3_ROOT="$BASE/sexton_v3/store"
export SEXTON4_ROOT="$BASE/sexton_v4/store"
export SEXTON4_CODE="$BASE/sexton_v4/v4"
export SEXTON5_ROOT="$BASE/sexton_v5/store"
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=${SLURM_CPUS_PER_TASK:-4} MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export PYTHONUNBUFFERED=1
"$HOME"/sexton_venv/bin/python -B "$@" &
child=$!
trap 'kill -USR1 "$child" 2>/dev/null || true; wait "$child" || true; scontrol requeue "$SLURM_JOB_ID"; exit' USR1 TERM
wait "$child"
