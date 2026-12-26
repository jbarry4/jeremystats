#!/bin/bash
# Leadline on a Slurm cluster: one array task per recording of a CSV list.
#
#   sbatch --array=0-$(( $(wc -l < recordings.csv) - 2 )) hpc/leadline_array.sh recordings.csv results/
#
# recordings.csv columns (header row first): recording, probe, channel_order, ap_mm, ml_mm, depth_mm, tip_dv_mm,
# ap_tilt_deg, ml_tilt_deg, bad, out (all but recording optional; see examples/recordings.csv).
# A task that finds leadline_result.json in its output folder skips the recording, so a rerun resumes.
# CPU is enough (about 1 to 3 minutes per probe); add --gres=gpu:1 and LEADLINE_DEVICE=cuda for faster track searches.
#SBATCH --job-name=leadline
#SBATCH --time=01:00:00
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --output=leadline_%A_%a.log
set -euo pipefail
LIST=${1:?give the CSV list}
OUT=${2:-leadline_out}
# Models: $LEADLINE_MODELS, or ~/.leadline/models (install once: leadline models --fetch <url> --sha256 <hex>)
export OMP_NUM_THREADS=${SLURM_CPUS_PER_TASK:-4}
${LEADLINE_PYTHON:-python} -m leadline.cli batch "$LIST" --index "${SLURM_ARRAY_TASK_ID:-0}" --out "$OUT" \
    --device "${LEADLINE_DEVICE:-cpu}"
