#!/bin/bash
#SBATCH -p short
#SBATCH -t 01:00:00
#SBATCH -c 2
#SBATCH --mem=16G
#SBATCH -J sx_finish
#SBATCH -o /gpfs2/scratch/sakhava1/sextant_112826/logs/%x_%j.out
# The controls' normal range of the dentate stretch, the index, then the PDFs.
R=/gpfs2/scratch/sakhava1/sextant_112826
export SEXTANT_COHORT=$R/cohort_vacc.json
cd $R/app
$R/py tools/sextant/run.py --write-normal
cd $R
./py sx_pages.py app/web/seahorse/sextant cohort_vacc.json status out
