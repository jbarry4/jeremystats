#!/bin/bash
#SBATCH -p general
#SBATCH -t 04:00:00
#SBATCH -c 8
#SBATCH --mem=8G
#SBATCH -J cno_stage
#SBATCH -o /gpfs2/scratch/sakhava1/pten_cno/logs/%x_%j.out
# Copy (read only) each CNO recording's .ncs files (and its event and log files) off /netfiles onto GPFS scratch: the
# X-ray reader seeks every channel per event, which over the NFS mount of netfiles is about 100 times too slow. Video,
# figures and the lab's processed sub-folders are left behind. Also copies the frozen PTEN menu and battery files.
N=/netfiles/bigdata_jbarry
R=/gpfs2/scratch/sakhava1/pten_cno/rec
mkdir -p $R
cp_one() {
  mkdir -p "$R/$1"
  t0=$(date +%s)
  rsync -a --include='*.ncs' --include='*.nev' --include='CheetahLogFile.txt' --include='*.cfg' --exclude='*' "$N/$2/" "$R/$1/"
  echo "$1 $(ls "$R/$1"/*.ncs | wc -l) ncs $(du -sh --apparent-size "$R/$1" | cut -f1) in $(( $(date +%s) - t0 )) s"
}
export -f cp_one
export N R
B="$N/Jarvis Data (Non VACC)/Beyond Lock Steps"
F=/gpfs2/scratch/sakhava1/pten_cno/data/pten_frozen
mkdir -p $F/menu $F/battery
( rsync -a "$B/claude_scratch_PTEN_2026-11-11_to_11-25/menu/" $F/menu/ --exclude='archive_*' --exclude='bandread*' --exclude='around*' --exclude='blobs' --exclude='band_split_cache' ;
  rsync -a "$B/DS_PTEN_figures_2026-11-16/battery/data/meta.json" "$B/DS_PTEN_figures_2026-11-16/battery/data/lab_fields.json" "$B/DS_PTEN_figures_2026-11-16/battery/data/ds_v6.pkl" "$B/DS_PTEN_figures_2026-11-16/battery/data/ds_v8.pkl" $F/battery/ ;
  rsync -a --exclude='data' --exclude='merged*' --exclude='battery_reports' --exclude='round*' "$B/DS_PTEN_figures_2026-11-16/battery/" $F/battery_code/ ;
  echo "frozen $(du -sh $F | cut -f1)" ) &
cat /gpfs2/scratch/sakhava1/pten_cno/k/rec_list.txt | xargs -P 5 -L 1 bash -c 'cp_one "$0" "$1"'
wait
echo STAGED
