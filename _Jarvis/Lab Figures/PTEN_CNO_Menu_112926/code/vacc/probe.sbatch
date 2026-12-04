#!/bin/bash
#SBATCH -p short
#SBATCH -t 00:30:00
#SBATCH -c 1
#SBATCH --mem=2G
#SBATCH -J cno_probe
#SBATCH -o /gpfs2/scratch/sakhava1/pten_cno/logs/%x_%j.out
# What is on netfiles for this run: the CNO recordings and the frozen PTEN menu files.
N=/netfiles/bigdata_jbarry
B="$N/Jarvis Data (Non VACC)/Beyond Lock Steps"
echo "== Beyond Lock Steps"; ls "$B"
echo "== battery/data"; ls -la "$B/DS_PTEN_figures_2026-11-16/battery/data" | head -40
echo "== menu"; ls "$B/claude_scratch_PTEN_2026-11-11_to_11-25/" | head -50
ls -la "$B/claude_scratch_PTEN_2026-11-11_to_11-25/menu" | head -120
echo "== CNO recordings"
while IFS=$'\t' read -r gid net; do
  d="$N/$net"
  if [ -d "$d" ]; then
    echo "$gid OK $(ls "$d" | wc -l) files, ncs $(ls "$d"/*.ncs 2>/dev/null | wc -l), $(du -sh --apparent-size "$d" | cut -f1)  $(ls "$d" | grep -v -i '\.ncs$' | tr '\n' ' ' | cut -c1-200)"
  else
    echo "$gid MISSING $d"; ls "$(dirname "$d")" 2>&1 | head -5
  fi
done < /gpfs2/scratch/sakhava1/pten_cno/k/rec_list.txt
echo "== scratch use"
du -sh --apparent-size /gpfs2/scratch/sakhava1/kcnt1_prelim/rec /gpfs2/scratch/sakhava1/sextant_112826/rec 2>/dev/null
lfs quota -h -u sakhava1 /gpfs2 2>/dev/null; mmlsquota --block-size auto 2>/dev/null | head; df -h /gpfs2/scratch/sakhava1 | tail -1
echo DONE
