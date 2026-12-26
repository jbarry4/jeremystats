#!/bin/bash
# One GPU with the Sexton v3 environment, for the tools that read recordings with a finished run's model:
#   sbatch gpu_job.sh tools/track_report.py --run trk_C_f0
#   sbatch gpu_job.sh tools/conv_check.py --run trk_fakeD_f0 --base trk_D_f0
#SBATCH --job-name=sx3_gpu
#SBATCH --partition=nvgpu
#SBATCH --gpus=1
#SBATCH --constraint=GPU_ANY
#SBATCH --exclude=r6node01,r6node02,r6node03,r6node04,r6node05,r6node06
#SBATCH --cpus-per-task=12
#SBATCH --mem=64G
#SBATCH --time=08:00:00
#SBATCH --output=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v3/logs/%x_%j.log
T=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v3
export LD_LIBRARY_PATH=/users/s/a/sakhava1/jarvis/env/lib
export SEXTON3_ROOT=$T/store SEXTON3_TMP=${TMPDIR:-/tmp}/sx3_gpu_$SLURM_JOB_ID
export SEXTON_V2=$T/code/v2 SEXTON_V1=$T/code/model SEXTON_CODE1=$T/code/code
export LOCALAPPDATA=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v2/appdata
export OMP_NUM_THREADS=2
mkdir -p "$SEXTON3_TMP"
cd $T/code/v3
RC=0
~/sexton_venv/bin/python -u "$@" || RC=$?
rm -rf "$SEXTON3_TMP"
exit $RC  # the Python exit code, so afterok dependencies see a failure
