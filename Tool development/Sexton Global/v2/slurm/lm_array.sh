#!/bin/bash
#SBATCH --partition=short
#SBATCH --time=03:00:00
#SBATCH --cpus-per-task=3
#SBATCH --mem=12G
#SBATCH --requeue
#SBATCH --signal=B:USR1@300
#SBATCH --job-name=sg2_lm
#SBATCH --output=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_global/logs/lm_%A_%a.log
# v2 landmarks: stream each featurized shank again. Usage: sbatch --array=0-39 lm_array.sh <sources> <ntasks> [extra]
# A task stops taking units 5 min before its limit and requeues itself; finished units are skipped on restart.
set -u
source /gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_global/code_v2/slurm/env.sh
SOURCES=${1:?sources}
NT=${2:-40}
shift 2
cd $T/code_v2
$PY -B -m sg.run_lm --sources "$SOURCES" --task ${SLURM_ARRAY_TASK_ID} --ntasks $NT --minutes 165 "$@" &
child=$!
requeue() { kill -USR1 "$child" 2>/dev/null || true; wait "$child" || true; scontrol requeue "${SLURM_ARRAY_JOB_ID}_${SLURM_ARRAY_TASK_ID}"; exit 0; }
trap requeue USR1 TERM
wait "$child"
rm -rf "$SG_TMP"
