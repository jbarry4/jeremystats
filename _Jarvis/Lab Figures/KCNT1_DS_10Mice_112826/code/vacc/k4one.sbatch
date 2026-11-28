#!/bin/bash
#SBATCH -p general
#SBATCH -t 03:00:00
#SBATCH -c 4
#SBATCH --mem=48G
#SBATCH -o /gpfs2/scratch/sakhava1/kcnt1_n10/logs/%x_%j.out
# One recording's raw reads, so the ten run side by side:
#   sbatch -J m0 k4one.sbatch m0 <halo wf> <halo run v> <strict wf> <strict run v>   (Root Canal events, menus/rc_events.pkl)
#   sbatch -J rd_m306 k4one.sbatch reads m306     (2 kHz reads of every Halo-workflow event; menus/reads)
#   sbatch -J bd_m306 k4one.sbatch band m306      (the Halo set under seven filters; battery/extract/bandread)
#   sbatch -J ar_m306 k4one.sbatch around m306    (+-500 ms around every Halo event and random moments; battery/extract/around)
#   sbatch -J bd_build k4one.sbatch build         (the filter sets, once every band read is in)
set -e
W=/gpfs2/scratch/sakhava1/kcnt1_n10
export JAPP=$W/app KBAT=$W/battery KSCR=$W/deep KROOM=dentate_spike_kcnt1 KV=3 Jarvis_MACHINE=home-14fe PYTHONIOENCODING=utf-8
PY="$W/k/py $W/k/krun.py"
case "$1" in
  m0) cd $W/menus && K_HALO_WF=$2 K_HALO_V=$3 K_STRICT_WF=$4 K_STRICT_V=$5 $PY m0_data.py ;;
  reads) cd $W/menus && $PY m2_extract.py "$2" ;;
  band) cd $W/battery/extract && $PY band_read.py "$2" ;;
  around) cd $W/battery/extract && $PY around_read.py "$2" ;;
  build) cd $W/battery/extract && $PY band_build.py ;;
esac
echo "== $1 $2 DONE $(date +%T)"
