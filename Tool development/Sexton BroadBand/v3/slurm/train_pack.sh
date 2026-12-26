#!/bin/bash
# Several Sexton-T runs on ONE GPU at once (round 6, 2026-12-15: GPU priority is the bottleneck, and a size-S run
# leaves an H200 mostly idle while its data workers run, so three or four runs share one allocation).
#   sbatch [-p nvgpu,gpu-preempt | -p gpu-debug --time=3:00:00] train_pack.sh <list file>
# The list file has one train.py argument line per run (each with its own --run). Data workers are split evenly.
# Checkpoints, SIGUSR1 and --requeue work as in train_gpu.sh: on a signal every run saves and stops; on the
# restart each resumes from its own last.pt (a finished run just re-saves and exits).
#SBATCH --job-name=sx3_pack
#SBATCH --partition=nvgpu,gpu-preempt
#SBATCH --gpus=1
#SBATCH --constraint=GPU_ANY
#SBATCH --exclude=r6node01,r6node02,r6node03,r6node04,r6node05,r6node06
#SBATCH --cpus-per-task=48
#SBATCH --mem=220G
#SBATCH --time=2-00:00:00
#SBATCH --requeue
#SBATCH --signal=B:USR1@300
#SBATCH --output=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v3/logs/%x_%j.log
T=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v3
export LD_LIBRARY_PATH=/users/s/a/sakhava1/jarvis/env/lib
export SEXTON_V2=$T/code/v2 SEXTON_V1=$T/code/model SEXTON_CODE1=$T/code/code
export LOCALAPPDATA=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v2/appdata
export SEXTON3_ROOT=$T/store
export OMP_NUM_THREADS=1
LIST="$1"
cd $T/code/v3
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
mapfile -t LINES < <(grep -v '^[[:space:]]*$' "$LIST" | grep -v '^#')
N=${#LINES[@]}
W=$(( (SLURM_CPUS_PER_TASK - N) / N ))
[ $W -lt 2 ] && W=2
PIDS=()
for i in "${!LINES[@]}"; do
  line="${LINES[$i]}"
  name=$(echo "$line" | sed -n 's/.*--run[ =]\([^ ]*\).*/\1/p')
  export SEXTON3_TMP=${TMPDIR:-/tmp}/sx3_pack_${SLURM_JOB_ID}_$i
  mkdir -p "$SEXTON3_TMP"
  # shellcheck disable=SC2086
  ~/sexton_venv/bin/python -u sexton/train.py --workers $W $line > $T/logs/${SLURM_JOB_NAME}_${SLURM_JOB_ID}_${name}.log 2>&1 &
  PIDS+=($!)
  echo "started $name (pid $!, $W workers)"
done
trap 'for p in "${PIDS[@]}"; do kill -USR1 $p 2>/dev/null; done' USR1 TERM
RC=0
for p in "${PIDS[@]}"; do
  while true; do
    wait $p
    r=$?
    if [ $r -lt 128 ] || ! kill -0 $p 2>/dev/null; then break; fi
  done
  [ $r -ne 0 ] && RC=$r
done
rm -rf ${TMPDIR:-/tmp}/sx3_pack_${SLURM_JOB_ID}_*
exit $RC
