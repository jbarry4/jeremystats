#!/bin/bash
# Train Sexton-T on one GPU (SEXTON_V3_PLAN.md 8; Constitution 6.5).
#   sbatch train_gpu.sh --run <name> [train.py arguments]
# Checkpoints every 10 minutes to <store>/runs/<name>/last.pt; SIGUSR1 five minutes before the limit makes
# train.py save and exit, and --requeue starts it again from last.pt. rtx6000 nodes are excluded (the
# cu126 PyTorch wheel has no kernels for them).
#SBATCH --job-name=sx3_train
#SBATCH --partition=nvgpu
#SBATCH --gpus=1
#SBATCH --constraint=GPU_ANY
#SBATCH --exclude=r6node01,r6node02,r6node03,r6node04,r6node05,r6node06
#SBATCH --cpus-per-task=12
#SBATCH --mem=128G
#SBATCH --time=2-00:00:00
#SBATCH --requeue
#SBATCH --signal=B:USR1@300
#SBATCH --output=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v3/logs/%x_%j.log
T=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v3
export LD_LIBRARY_PATH=/users/s/a/sakhava1/jarvis/env/lib
export SEXTON3_ROOT=$T/store SEXTON3_TMP=${TMPDIR:-/tmp}/sx3_train_$SLURM_JOB_ID
export SEXTON_V2=$T/code/v2 SEXTON_V1=$T/code/model SEXTON_CODE1=$T/code/code
export LOCALAPPDATA=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v2/appdata
export OMP_NUM_THREADS=1
mkdir -p "$SEXTON3_TMP"
cd $T/code/v3
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
~/sexton_venv/bin/python -u sexton/train.py --workers 10 "$@" &
PID=$!
RC=
trap 'kill -USR1 $PID 2>/dev/null; wait $PID; RC=$?' USR1 TERM
wait $PID
W=$?
[ -z "$RC" ] && RC=$W
rm -rf "$SEXTON3_TMP"
# train.py's own exit code, so afterok dependencies see a crash (12-14: arm D crashed at step 1,000 and its
# report started anyway, because this script used to end with rm's 0)
exit $RC
