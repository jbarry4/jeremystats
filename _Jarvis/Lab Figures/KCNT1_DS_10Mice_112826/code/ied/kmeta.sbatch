#!/bin/bash
#SBATCH -p general
#SBATCH -t 12:00:00
#SBATCH -c 12
#SBATCH --mem=64G
#SBATCH -J kmeta
#SBATCH -o /gpfs2/scratch/sakhava1/kcnt1_n10/logs/%x_%j.out
# Root Canal's Meta Workflow on KCNT1 (kmeta_vacc.py). The ten Root Canal reads are unpacked from the lab shelf
# (_answers/rootcanal, left as it is) into $W/ied/meta/reads; everything is written under $W/ied/meta.
W=/gpfs2/scratch/sakhava1/kcnt1_n10
SHELF="/gpfs2/scratch/sakhava1/Jarvis Data/_answers/rootcanal"
M=$W/ied/meta
mkdir -p $M/reads
for f in $(python3 -c "import json;print(' '.join(sorted({s['file'] for s in json.load(open('$M/kmeta_specs.json'))['specs']})))"); do
  if [ ! -s "$M/reads/$f" ]; then gunzip -c "$SHELF/$f.gz" > "$M/reads/$f.part" && mv "$M/reads/$f.part" "$M/reads/$f"; fi
done
ls -la $M/reads
export PYTHONPATH=/gpfs2/scratch/sakhava1/kcnt1_prelim/pylib MPLBACKEND=Agg PYTHONIOENCODING=utf-8 JAPP=$W/app NW=10
/users/s/a/sakhava1/jarvis/env/bin/python -u $W/ied/kmeta_vacc.py $M/kmeta_specs.json $M/reads $M/out
