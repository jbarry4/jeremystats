#!/bin/bash
#SBATCH -p general
#SBATCH -t 03:00:00
#SBATCH -c 4
#SBATCH --mem=64G
#SBATCH -J cno_rootcanal
#SBATCH -o /gpfs2/scratch/sakhava1/pten_cno/logs/%x_%j.out
export JAPP=/gpfs2/scratch/sakhava1/pten_cno/app Jarvis_MACHINE=home-14fe
cd /gpfs2/scratch/sakhava1/pten_cno/k
./py c2_rootcanal.py
