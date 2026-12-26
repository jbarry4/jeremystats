#!/bin/bash
#SBATCH --job-name=dsr_extract
#SBATCH --partition=short
#SBATCH --time=03:00:00
#SBATCH --mem=14G
#SBATCH --cpus-per-task=2
#SBATCH --output=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/dsreview/logs/extract_%A_%a.log
export LD_LIBRARY_PATH=/users/s/a/sakhava1/jarvis/env/lib
export OMP_NUM_THREADS=2
cd /gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/dsreview
I=$(sed -n "$((SLURM_ARRAY_TASK_ID+1))p" new_idx.txt)
~/sexton_venv/bin/python code/extract.py list.json $I data
