#!/bin/bash
#SBATCH -p general
#SBATCH -t 04:00:00
#SBATCH -c 4
#SBATCH --mem=48G
#SBATCH -o /gpfs2/scratch/sakhava1/kcnt1_n10/logs/b4_%x_%j.out
# FOUR IED BORDERS (2026-11-29). The user's two rules for every run from now on:
#   1. contacts 42 and 43 are always made again (KFILL43=1: the cubic through 40, 41, 44, 45, in every raw read), and that now
#      includes Root Canal's own reads (amplitude, fast power, half-width), which every earlier round took from the 11-28 reads;
#   2. no IED is ever taken out of the pool; only the IEDs a border is DRAWN from are chosen.
# Its own workspace ($W/b4, a private copy of Jarvis that never syncs). Two copies of the app, so the two branches never write the
# same store at once: app (every event read, extracted and measured) and apprc (Root Canal read again, the four borders).
#   sbatch -J <step> b4_job.sbatch <step>
set -e
W=/gpfs2/scratch/sakhava1/kcnt1_n10
V=$W/b4
S0=$W/iedv
export Jarvis_MACHINE=home-14fe PYTHONIOENCODING=utf-8 KROOM=dentate_spike_kcnt1 KFILL43=1
unset KDROP87
PYW="$V/k/py"
PY="$V/k/py $V/k/krun.py"
say() { echo "== $* $(date +%T)"; }
ids() { $PYW -c "import json; print(json.load(open('$V/ids.json'))['$1'])"; }
env_x() { export JAPP=$V/app KBAT=$V/battery KSCR=$V/deep KDEEP=$V/deep KMENU=$V/menus; }
env_rc() { export JAPP=$V/apprc; }
STEP=$1
case "$STEP" in
setup)
  mkdir -p $V/code $V/out $V/xcache_side
  rm -rf $V/app $V/apprc
  say "copy app (the 11-28 run's, every artifact as it was)"; cp -r $W/app $V/app
  mkdir -p $V/deep $V/battery/extract $V/battery/data $V/menus $V/prelude
  cp $S0/battery/*.py $S0/battery/*.json $S0/battery/*.md $V/battery/; cp -r $S0/battery/qc_source $V/battery/ 2>/dev/null || true
  cp $S0/battery/extract/*.py $V/battery/extract/
  cp $S0/deep/*.py $V/deep/
  cp $S0/menus/*.py $S0/menus/aa_per_mouse.csv $V/menus/ 2>/dev/null || true
  for f in $V/app/GUI_logs/.cache/extraction/direct__* $V/app/GUI_logs/.cache/extraction/theta__*; do [ -e "$f" ] && mv "$f" $V/xcache_side/; done
  say "copy app for Root Canal"; cp -r $V/app $V/apprc
  mkdir -p $V/k
  cp $W/k/krun.py $W/k/kmice.json $V/k/; cp $S0/k/kmice.py $V/k/ 2>/dev/null || true
  cp $S0/code/vaccpatch.py $V/k/vaccpatch.py
  cp $S0/code/vaccpatch.py $S0/code/iedv_xray.py $S0/code/bands.json $S0/code/ied87.json $V/code/
  sed "s#$S0/k#$V/k#g" $S0/k/py > $V/k/py; chmod +x $V/k/py; cat $V/k/py
  cp $W/k1_ids.json $V/ids.json
  JAPP=$V/app $V/k/py -c "import vaccpatch as V; from backend import nlx; print('patched:', nlx.read_ncs_range.__module__, 'fill', V.FILL43, 'drop', V.DROP87)"
  say "SETUP DONE" ;;
folder)
  env_x; cd $V/code
  $PYW $V/code/b4_folder.py $V/ids.json ;;
xr_all)
  env_x; cd $V/code
  $PYW $V/code/iedv_xray.py $V/ids.json all ;;
extract_all)
  env_x; cd $V/code
  $PYW $V/code/b4_extract.py $V/ids.json $V/code/bands.json ;;
freeze_all)
  env_x; VV=$(ids room_v_all); export KV=$VV
  cd $V/deep
  for s in deep_extract.py deep_extra.py deep_pca2.py deep_opt.py deep_opt2.py deep_ds3.py; do
    say "room v$VV $s"
    if [ $s = deep_extract.py ]; then $PY $s $VV; else $PY $s; fi
  done
  cd $V/battery; say "build_dataset v$VV"; $PYW build_dataset.py $VV
  say "FREEZE DONE" ;;
around)
  env_x; export KV=$(ids room_v_all)
  LABS=(m1619 m526 m531 m1609 m576 m1606 m530 m1603 m306 m1604); L=${LABS[$SLURM_ARRAY_TASK_ID]}
  cd $V/battery/extract && $PY around_read.py $L
  say "around $L DONE" ;;
export)
  env_x; VV=$(ids room_v_all)
  cd $V/battery
  say "csd"; $PYW $V/code/b4_export.py v$VV $V/out/csd_all.npz
  say "evar"; $PYW $V/code/ev_around.py $V/battery/extract/around $V/out/evar_all.npz
  say "EXPORT DONE" ;;
tight)
  # the Tight border's story menu (2026-11-29): time-frequency power around every event, reduced over the Tight border's DS;
  # and the after-over-before change at every depth, every event (the layers held as the stories hold them)
  env_x; VV=$(ids room_v_all)
  cd $V/battery
  say "tf"; $PYW $V/code/ev_tf.py $V/battery/extract/around $V/out/evtf_all.npz v$VV
  say "tf, the Tight border's DS"; $PYW $V/code/tf_reduce_mask.py $V/out/evtf_all.npz $V/code/tight_ds.json $V/out/tf_tight.npz
  say "depth"; $PYW $V/code/ev_depth.py $V/battery/extract/around $V/code/layers_held.json $V/out/depth_all.npz
  say "TIGHT DONE" ;;
rcread)
  env_rc; cd $V/code
  $PYW $V/code/b4_rcread.py $V/ids.json $V/out ;;
borders)
  env_rc; cd $V/code
  $PYW $V/code/b4_borders.py $V/ids.json $V/code/ied87.json $V/out ;;
esac
