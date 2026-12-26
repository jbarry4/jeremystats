#!/bin/bash
#SBATCH --partition=nvgpu
#SBATCH --gres=gpu:1
#SBATCH --time=06:00:00
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --exclude=r6node[01-06]
#SBATCH --job-name=sg_gpu
#SBATCH --output=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_global/logs/gpu_%j.log
# Generic GPU step: sbatch gpu_job.sh -m sg.train ...   (rtx6000 nodes excluded: the cu126 wheel, constitution 10.1)
set -u
source /gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_global/code/slurm/env.sh
cd $T/code
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
$PY -B "$@"
rm -rf "$SG_TMP"
