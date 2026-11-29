#!/bin/bash
#SBATCH -p general
#SBATCH -t 01:00:00
#SBATCH -c 2
#SBATCH --mem=40G
#SBATCH --array=0-9
#SBATCH -J c43_fix
#SBATCH -o /gpfs2/scratch/sakhava1/kcnt1_n10/logs/%x_%A_%a.out
# Contact 43's gain and the two remedies, one recording per task (read-only copies on scratch; writes $V/c43fix only).
W=/gpfs2/scratch/sakhava1/kcnt1_n10
LABS=(m1619 m526 m531 m1609 m576 m1606 m530 m1603 m306 m1604)
export PYTHONPATH=/gpfs2/scratch/sakhava1/kcnt1_prelim/pylib PYTHONIOENCODING=utf-8 JAPP=$W/app
/users/s/a/sakhava1/jarvis/env/bin/python $W/iedv/code/c43_fix_check.py $W/ied/all.json ${LABS[$SLURM_ARRAY_TASK_ID]} $W/iedv/c43fix
