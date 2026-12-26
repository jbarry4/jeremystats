#!/bin/bash
#SBATCH --partition=short
#SBATCH --time=01:30:00
#SBATCH --cpus-per-task=12
#SBATCH --mem=24G
#SBATCH --requeue
#SBATCH --signal=B:USR1@240
set -eu
cd "$SLURM_SUBMIT_DIR"
export LD_LIBRARY_PATH=$HOME/jarvis/env/lib
root="$(cd .. && pwd)"
if [ "$(basename "$(dirname "$root")")" = "stages" ]; then
    root="$(cd "$root/../.." && pwd)"
fi
export SEXTON3_ROOT="$(cd "$root/../sexton_v3/store" && pwd)"
export SEXTON4_ROOT="$root/store"
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export PYTHONUNBUFFERED=1
"$HOME"/sexton_venv/bin/python -B "$@" &
child=$!
trap 'kill -USR1 "$child" 2>/dev/null || true; wait "$child" || true; scontrol requeue "$SLURM_JOB_ID"; exit' USR1 TERM
wait "$child"
