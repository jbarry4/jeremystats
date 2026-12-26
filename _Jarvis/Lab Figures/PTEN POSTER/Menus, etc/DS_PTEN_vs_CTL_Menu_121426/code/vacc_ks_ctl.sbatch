#!/bin/bash
#SBATCH --job-name=ks_ctl
#SBATCH --partition=nvgpu
#SBATCH --gpus=1
#SBATCH --constraint=GPU_ANY
#SBATCH --exclude=r6node[01-06]
#SBATCH --cpus-per-task=8
#SBATCH --mem=96G
#SBATCH --time=03:00:00
#SBATCH --array=0-3
#SBATCH --output=/gpfs3tmp/pi/jbarry4/sakhava1/ks_ctl/logs/ks_%a.out

W=/gpfs3tmp/pi/jbarry4/sakhava1/ks_ctl
NF=/netfiles/bigdata_jbarry/ProcessedPtenData
SESS=(M61_s1 M60_s1 M59_s4 M26_s2)
SRC=($NF/PTENDKOM61/m61s1jul11/2025-07-11_12-16-56 $NF/PTENDKOM60/m60s1jul10/2025-07-10_11-41-45 $NF/PTENDKOM59/m59s4jul7/2025-07-07_12-52-42 $NF/m26_ptenblind/m26s2jun28/2024-06-28_12-00-26)
S=${SESS[$SLURM_ARRAY_TASK_ID]}
OUT=$W/$S/binary
PY=$W/ks4env/bin/python
echo "$S on $(hostname) $(date)"
nvidia-smi -L
if [ ! -f $OUT/timestamps.mat ]; then
  $PY $W/convert_ncs.py ${SRC[$SLURM_ARRAY_TASK_ID]} $OUT || exit 1
fi
$PY $W/run_ks.py $OUT || exit 1
cp $OUT/timestamps.mat $OUT/kilosort_tl6_tu7_fs30000.0/
echo "finished $(date)"
