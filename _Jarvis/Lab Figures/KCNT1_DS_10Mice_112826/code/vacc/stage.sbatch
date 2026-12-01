#!/bin/bash
#SBATCH -p general
#SBATCH -t 02:00:00
#SBATCH -c 6
#SBATCH --mem=8G
#SBATCH -J stage
#SBATCH -o /gpfs2/scratch/sakhava1/kcnt1_n10/logs/%x_%j.out
# Copy (read only) the four recordings the preliminary run did not use off /netfiles onto GPFS scratch, beside the
# six already there: the X-ray reader seeks every channel per event, which over the NFS mount of netfiles read 115 GB
# for one 11 GB recording in an hour.
N=/netfiles/bigdata_jbarry/Jeremy3/KCNT1
R=/gpfs2/scratch/sakhava1/kcnt1_prelim/rec
mkdir -p $R
cp_one() {
  mkdir -p "$R/$1"
  t0=$(date +%s)
  rsync -a "$2/" "$R/$1/"
  echo "$1 $(du -sh "$R/$1" | cut -f1) in $(( $(date +%s) - t0 )) s"
}
cp_one s69cf561a98cf "$N/Summer'26/KCNT1_m0531/KCNT1m531_s1_072226/2026-07-22_13-10-48" &
cp_one s9a8f6138b49e "$N/Summer'26/KCNT1_m1606/KCNT1_m1606_s01_080426/2026-08-04_11-20-06" &
cp_one sbe6942b19db2 "$N/Spring'26/KCNT1_het_cre_m530/KCNT1_het530_s1_040726/2026-04-07_11-35-53" &
cp_one s7581e004cecd "$N/Summer'26/KCNT1_m1604/KCNT1_m1604_s2_062926/2026-06-29_15-16-25" &
wait
echo STAGED
