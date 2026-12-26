#!/bin/bash
#SBATCH --job-name=lc5_extract
#SBATCH --partition=short
#SBATCH --time=03:00:00
#SBATCH --mem=14G
#SBATCH --cpus-per-task=2
#SBATCH --array=0-15
#SBATCH --output=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/labcheck5/logs/extract_%A_%a.log
# Lab check 2026-12-24 (v5/lab_check): Miss check v2 steps on the 16 KCNT1 recordings with no DS reading yet.
# Reading only; nothing trains.
export LD_LIBRARY_PATH=/users/s/a/sakhava1/jarvis/env/lib
export OMP_NUM_THREADS=2
cd /gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/labcheck5 && ~/sexton_venv/bin/python code/extract.py list.json $SLURM_ARRAY_TASK_ID data
