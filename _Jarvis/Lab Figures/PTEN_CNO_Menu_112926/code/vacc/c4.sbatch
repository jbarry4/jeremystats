#!/bin/bash
#SBATCH -p general
#SBATCH -t 06:00:00
#SBATCH -c 4
#SBATCH --mem=48G
#SBATCH -o /gpfs2/scratch/sakhava1/pten_cno/logs/%x_%j.out
# usage: sbatch -J rd_g1 c4.sbatch <lab> [<lab> ...]
export JAPP=/gpfs2/scratch/sakhava1/pten_cno/app Jarvis_MACHINE=home-14fe
cd /gpfs2/scratch/sakhava1/pten_cno/k
./py c4_reads.py "$@"
