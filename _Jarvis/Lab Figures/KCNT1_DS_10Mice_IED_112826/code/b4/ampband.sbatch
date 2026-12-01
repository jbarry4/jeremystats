#!/bin/bash
#SBATCH -p short
#SBATCH -t 01:30:00
#SBATCH -c 2
#SBATCH --mem=32G
#SBATCH -J ampband
#SBATCH -o /gpfs2/scratch/sakhava1/kcnt1_n10/logs/ampband_%j.out
# Other filters and bands for every event of the KCNT1 10-mouse pool (the poster's Figure 6 question, 2026-11-30).
# Reads only Root Canal's cached reads in the b4 private copy (apprc); writes one npz to b4/out.
set -e
W=/gpfs2/scratch/sakhava1/kcnt1_n10
V=$W/b4
export Jarvis_MACHINE=home-14fe PYTHONIOENCODING=utf-8 MPLBACKEND=Agg
export PYTHONPATH=/gpfs2/scratch/sakhava1/kcnt1_prelim/pylib
/users/s/a/sakhava1/jarvis/env/bin/python $V/code/ampband.py $V/apprc $V/k/kmice.json $V/out/ampband.npz
echo "== AMPBAND DONE $(date +%T)"
