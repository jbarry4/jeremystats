#!/bin/bash
#SBATCH -p general
#SBATCH -t 01:00:00
#SBATCH -c 2
#SBATCH --mem=4G
#SBATCH -J stage310
#SBATCH -o /gpfs2/scratch/sakhava1/kcnt1_n10/logs/%x_%j.out
# Read-only copy of m310 s2 off netfiles onto scratch, beside the other KCNT1 recordings (the IED candidate read seeks every
# channel per event, too slow over the NFS mount). Nothing is written to netfiles.
R=/gpfs2/scratch/sakhava1/kcnt1_prelim/rec
mkdir -p $R/s979147ba0040
rsync -a "/netfiles/bigdata_jbarry/Jeremy3/KCNT1/Spring'26/KCNT1_hom310/Kcbt1hom310s2mar2/2026-03-02_18-07-06/" $R/s979147ba0040/
du -sh $R/s979147ba0040
echo STAGED
