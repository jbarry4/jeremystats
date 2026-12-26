#!/bin/bash
# Common environment for Sexton Global jobs on the VACC (sourced by every job script).
T=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_global
export SG_ROOT=$T/store
export SG_TMP=${TMPDIR:-/tmp}/sg_${SLURM_JOB_ID:-x}_${SLURM_ARRAY_TASK_ID:-0}
export SG_V3CODE=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v3/code/v3
export SEXTON_NETROOT="/netfiles/bigdata_jbarry/Jarvis Data (Non VACC)/Sexton Data"
export SEXTON3_ROOT=$T/store/v3root
export SEXTON3_TMP=$SG_TMP/v3tmp
export SEXTON_V2=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v3/code/v2
export SEXTON_V1=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v3/code/model
export LD_LIBRARY_PATH=/users/s/a/sakhava1/jarvis/env/lib
export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
export OMP_NUM_THREADS=${SLURM_CPUS_PER_TASK:-2} OPENBLAS_NUM_THREADS=${SLURM_CPUS_PER_TASK:-2} MKL_NUM_THREADS=1
export PYTHONPATH=$T/code_v2
mkdir -p "$SG_TMP" "$SEXTON3_TMP"
PY=/users/s/a/sakhava1/sexton_venv/bin/python
