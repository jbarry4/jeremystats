#!/bin/bash
#SBATCH -p general
#SBATCH -t 08:00:00
#SBATCH -c 4
#SBATCH --mem=48G
#SBATCH -o /gpfs2/scratch/sakhava1/pten_cno/logs/%x_%j.out
# usage: sbatch -J xr_g1 c3r.sbatch <gid> [<gid> ...]
export JAPP=/gpfs2/scratch/sakhava1/pten_cno/app Jarvis_MACHINE=home-14fe
cd /gpfs2/scratch/sakhava1/pten_cno/k
./py c3_xray.py read "$@"
