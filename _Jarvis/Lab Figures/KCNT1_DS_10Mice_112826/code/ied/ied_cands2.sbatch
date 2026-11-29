#!/bin/bash
#SBATCH -p general
#SBATCH -t 04:00:00
#SBATCH -c 2
#SBATCH --mem=40G
#SBATCH --array=0-3
#SBATCH -J ied_cands2
#SBATCH -o /gpfs2/scratch/sakhava1/kcnt1_n10/logs/%x_%A_%a.out
# IED candidates for the four KCNT1 Hom recordings with Lock done (one array task each). Reads the read-only copies on
# scratch; writes only to $W/ied/out.
W=/gpfs2/scratch/sakhava1/kcnt1_n10
LABS=(m1603 m306 m1604 m310)
export PYTHONPATH=/gpfs2/scratch/sakhava1/kcnt1_prelim/pylib MPLBACKEND=Agg PYTHONIOENCODING=utf-8 JAPP=$W/app
/users/s/a/sakhava1/jarvis/env/bin/python $W/ied/ied_cands2.py $W/ied/hom.json ${LABS[$SLURM_ARRAY_TASK_ID]} $W/ied/out2
