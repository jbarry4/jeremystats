#!/bin/bash
#SBATCH -p general
#SBATCH -t 05:00:00
#SBATCH -c 8
#SBATCH --mem=40G
#SBATCH -J sextant
#SBATCH -o /gpfs2/scratch/sakhava1/sextant_112826/logs/%x_%A_%a.out
# Sextant, one recording per array task (index into cohort_vacc.json).
cd /gpfs2/scratch/sakhava1/sextant_112826
./py sx_task.py "$SLURM_ARRAY_TASK_ID"
