#!/bin/bash
#SBATCH --job-name=dsr_sep
#SBATCH --partition=short
#SBATCH --time=01:30:00
#SBATCH --mem=20G
#SBATCH --cpus-per-task=2
#SBATCH --output=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/dsreview/logs/sep_%A_%a.log
export LD_LIBRARY_PATH=/users/s/a/sakhava1/jarvis/env/lib
export OMP_NUM_THREADS=2
cd /gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/dsreview/code
~/sexton_venv/bin/python ds_sep.py ../list_full.json $SLURM_ARRAY_TASK_ID ../data ../results ../sep
