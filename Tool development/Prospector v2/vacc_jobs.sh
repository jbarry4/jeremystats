#!/bin/bash
# Prospector v2, step 5d: the recording-level transformer, all on the VACC.
# Run on a login node from /gpfs2/scratch/sakhava1/prospector_v2:
#     bash vacc_jobs.sh
# 25 CPU jobs read +-5 s around every event from netfiles (read only), then
# 1 GPU job pretrains, then 20 GPU fits (2 versions x 10 held-out sessions).
cd /gpfs2/scratch/sakhava1/prospector_v2
mkdir -p logs data runs
JPY=/users/s/a/sakhava1/jarvis/env/bin/python          # the lab's Jarvis Python
# + torch; the conda C++ library, or scipy (under sklearn) will not load
TPY="env LD_LIBRARY_PATH=/users/s/a/sakhava1/jarvis/env/lib /gpfs2/scratch/sakhava1/prospector_v2/venv/bin/python"
READS=25
if [ -n "$1" ]; then rd=$1; else       # reads already submitted: pass the job id
rd=$(sbatch --parsable --partition=general --cpus-per-task=2 --mem=16G --time=4:00:00 \
     --job-name=pv2-read --array=0-$((READS - 1)) --output=logs/read_%A_%a.out \
     --wrap "$JPY vacc_read.py \$SLURM_ARRAY_TASK_ID $READS")
fi
echo "read jobs $rd"
GPU="--partition=nvgpu --gpus=1 --constraint=GPU_ANY --cpus-per-task=4 --mem=48G"
pre=$(sbatch --parsable $GPU --time=3:00:00 --job-name=pv2-pre \
      --dependency=afterok:$rd --output=logs/pretrain_%j.out \
      --wrap "$TPY vacc_rectf.py pretrain")
echo "pretraining job $pre"
fits=$(sbatch --parsable $GPU --time=4:00:00 --job-name=pv2-fit \
       --dependency=afterok:$pre --array=0-19 --output=logs/fit_%A_%a.out \
       --wrap 'if [ $SLURM_ARRAY_TASK_ID -lt 10 ]; then V=rec_wide; else V=rec_all; fi;
               '"$TPY"' vacc_rectf.py fit $V $((SLURM_ARRAY_TASK_ID % 10))')
echo "fit jobs $fits"
