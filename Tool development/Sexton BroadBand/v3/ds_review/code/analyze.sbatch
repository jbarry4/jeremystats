#!/bin/bash
#SBATCH --job-name=dsr_analyze
#SBATCH --partition=short
#SBATCH --time=02:00:00
#SBATCH --mem=24G
#SBATCH --cpus-per-task=2
#SBATCH --output=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/dsreview/logs/analyze_%A_%a.log
export LD_LIBRARY_PATH=/users/s/a/sakhava1/jarvis/env/lib
export OMP_NUM_THREADS=2
cd /gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/dsreview/code
I=$(sed -n "$((SLURM_ARRAY_TASK_ID+1))p" ../new_idx.txt)
~/sexton_venv/bin/python analyze.py ../list_full.json $I ../data ../results
