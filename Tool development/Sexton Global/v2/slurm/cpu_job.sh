#!/bin/bash
#SBATCH --partition=short
#SBATCH --time=03:00:00
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --job-name=sg2_cpu
#SBATCH --output=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_global/logs/cpu_%j.log
# Generic CPU step: sbatch cpu_job.sh -m sg.plan ibl allen_vc
set -u
source /gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_global/code_v2/slurm/env.sh
cd $T/code_v2
$PY -B "$@"
rm -rf "$SG_TMP"
