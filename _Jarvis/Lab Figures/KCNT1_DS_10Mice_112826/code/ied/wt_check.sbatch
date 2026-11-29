#!/bin/bash
#SBATCH -p general
#SBATCH -t 03:00:00
#SBATCH -c 2
#SBATCH --mem=40G
#SBATCH --array=0-1
#SBATCH -J wt_check
#SBATCH -o /gpfs2/scratch/sakhava1/kcnt1_n10/logs/%x_%A_%a.out
# The WT events the new KCNT1 IED border puts in the IED class, checked for artifacts (one array task per WT mouse with any).
# Reads the read-only copies on scratch; writes only to $W/ied/wt_out.
W=/gpfs2/scratch/sakhava1/kcnt1_n10
LABS=(m526 m1619)
export PYTHONPATH=/gpfs2/scratch/sakhava1/kcnt1_prelim/pylib MPLBACKEND=Agg PYTHONIOENCODING=utf-8 JAPP=$W/app
/users/s/a/sakhava1/jarvis/env/bin/python $W/ied/wt_check.py $W/ied/wt.json ${LABS[$SLURM_ARRAY_TASK_ID]} $W/ied/wt_out
