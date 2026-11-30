#!/bin/bash
#SBATCH -p general
#SBATCH -t 01:00:00
#SBATCH -c 2
#SBATCH --mem=32G
#SBATCH -J cno_c2b
#SBATCH -o /gpfs2/scratch/sakhava1/pten_cno/logs/%x_%j.out
export JAPP=/gpfs2/scratch/sakhava1/pten_cno/app Jarvis_MACHINE=home-14fe
cd /gpfs2/scratch/sakhava1/pten_cno/k
./py c2b_fix.py && ./py c3_xray.py folder
