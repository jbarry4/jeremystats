#!/bin/bash
#SBATCH -p short
#SBATCH -t 01:00:00
#SBATCH -c 2
#SBATCH --mem=24G
#SBATCH -J cno_sinks
#SBATCH -o /gpfs2/scratch/sakhava1/pten_cno/logs/%x_%j.out
cd /gpfs2/scratch/sakhava1/pten_cno/k
./py c1_sinks.py dedupe_pairs.json /gpfs2/scratch/sakhava1/pten_cno/data/dedupe_sinks.json
