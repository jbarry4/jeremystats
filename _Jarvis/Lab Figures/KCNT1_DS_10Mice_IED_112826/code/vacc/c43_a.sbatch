#!/bin/bash
#SBATCH -p general
#SBATCH -t 04:00:00
#SBATCH -c 4
#SBATCH --mem=64G
#SBATCH -J c43_read
#SBATCH -o /gpfs2/scratch/sakhava1/kcnt1_n10/logs/%x_%j.out
# The contact 43 check, step 1: a private copy of Jarvis (app3) reads the Halo folder again with contact 43 treated as
# bad, and extracts it into its own next version of the KCNT1 room. app3 never syncs and is never copied back.
set -e
W=/gpfs2/scratch/sakhava1/kcnt1_n10
if [ ! -d $W/app3 ]; then cp -r $W/app $W/app3; fi
export JAPP=$W/app3 KBAD_CONTACTS=43 Jarvis_MACHINE=home-14fe PYTHONIOENCODING=utf-8
cd $W/k
./py c43_read_extract.py xm-44fcfa16ac
echo "== C43 READ DONE $(date +%T)"
