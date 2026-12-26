#!/bin/bash
#SBATCH --job-name=dsr_loc
#SBATCH --partition=short
#SBATCH --time=03:00:00
#SBATCH --mem=24G
#SBATCH --cpus-per-task=8
#SBATCH --output=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/dsreview/logs/loc_%j.log
export LD_LIBRARY_PATH=/users/s/a/sakhava1/jarvis/env/lib
export OMP_NUM_THREADS=8
cd /gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/dsreview
~/sexton_venv/bin/python code/loc_shards.py list.json loc
~/sexton_venv/bin/python code/merge_calls.py list.json loc list_full.json
