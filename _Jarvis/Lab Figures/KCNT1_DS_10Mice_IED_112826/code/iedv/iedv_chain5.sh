#!/bin/bash
# Fifth start (2026-11-28, after the user's separation review): contacts 42 and 43 both made again from 40, 41, 44, 45;
# DS1/DS2 worked out under the 5-event floor (KMIN_N=2). X-ray, the room with the user's bands, the freeze, then ONLY the
# classification pages (qc). The battery, menus and ER2 bundles wait for the user's review.
set -e
C=/gpfs2/scratch/sakhava1/kcnt1_n10/iedv/code
cd $C
sub() { local name=$1; shift; local dep=$1; shift; local extra=$1; shift
  local d=""; [ -n "$dep" ] && d="--dependency=afterok:$dep"
  sbatch --parsable -J $name $d $extra iedv_job.sbatch "$@"; }
K=$(sub ksetup "" "-c 2 --mem=16G -t 00:30:00" ksetup)
XH=$(sub xr_halo $K "-c 4 --mem=48G -t 08:00:00" xr_halo)
XS=$(sub xr_strict $K "-c 4 --mem=48G -t 08:00:00" xr_strict)
EX=$(sub extract $XH:$XS "-c 4 --mem=48G -t 02:00:00" extract)
FZ=$(sub freeze $EX "" freeze)
QC=$(sub qc $FZ "-c 4 --mem=64G -t 02:00:00" qc)
echo "ksetup $K xr $XH $XS extract $EX freeze $FZ qc $QC"
