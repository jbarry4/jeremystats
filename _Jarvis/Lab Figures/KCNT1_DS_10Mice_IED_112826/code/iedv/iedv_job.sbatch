#!/bin/bash
#SBATCH -p general
#SBATCH -t 10:00:00
#SBATCH -c 8
#SBATCH --mem=96G
#SBATCH -o /gpfs2/scratch/sakhava1/kcnt1_n10/logs/iedv_%x_%j.out
# The KCNT1 IED-border variant: the 10-mouse run again with ONE change, the IED (P-spike) border (the user's 87 curated
# IEDs instead of PTEN's), every step as the original sbatch files ran it (code/vacc), each in its own folder under $V, in a
# private copy of Jarvis that never syncs. The original run's folders are only read.
#   sbatch -J <step> iedv_job.sbatch <step> [mouse]
set -e
W=/gpfs2/scratch/sakhava1/kcnt1_n10
V=${IEDV:-$W/iedv}      # variant B (2026-11-29) runs in its own workspace: IEDV=$W/iedvB
export Jarvis_MACHINE=home-14fe PYTHONIOENCODING=utf-8 KROOM=dentate_spike_kcnt1
# 2026-11-28 evening: this run's own k/ (its vaccpatch.py makes contact 43 again from its neighbours when KFILL43=1)
PYW="$V/k/py"
PY="$V/k/py $V/k/krun.py"
say() { echo "== $* $(date +%T)"; }
ids() { $PYW -c "import json; print(json.load(open('$V/ids.json'))['$1'])"; }
main_env() { export JAPP=$V/app KBAT=$V/battery KSCR=$V/deep KDEEP=$V/deep KMENU=$V/menus KFILL43=1 KDROP87=$V/code/ied87.json; }   # (KMIN_N=2, the 2-event floor, is set for the classification pages only: the user, 2026-11-28)
c43_env() { export JAPP=$V/app43 KBAT=$V/battery43 KSCR=$V/deep43 KDEEP=$V/deep43 KMENU=$V/menus43 KBAD_CONTACTS=43; }
STEP=$1
case "$STEP" in
setup)
  mkdir -p $V
  say "copy app"; rm -rf $V/app; cp -r $W/app $V/app
  mkdir -p $V/deep $V/battery/extract $V/battery/data/around $V/menus $V/prelude
  cp $W/deep/*.py $V/deep/
  cp $W/battery/*.py $W/battery/*.json $W/battery/*.md $V/battery/; cp -r $W/battery/qc_source $V/battery/
  cp $W/battery/extract/*.py $V/battery/extract/
  cp $W/menus/*.py $W/menus/aa_per_mouse.csv $V/menus/
  cp $W/prelude/*.py $V/prelude/
  say "SETUP DONE" ;;
overlay)
  # variant B: this workspace's code made the round 3 code (the setup step copies the 11-28 run's), and the extraction cache the
  # 11-28 app copy carries moved aside (a cached room result would be reused for the same events and band)
  S0=$W/iedv
  cp $S0/battery/*.py $V/battery/; cp $S0/battery/extract/*.py $V/battery/extract/
  cp $S0/menus/*.py $V/menus/; cp $S0/prelude/*.py $S0/prelude/k1_ids.json $V/prelude/
  cp $S0/deep/*.py $V/deep/
  mkdir -p $V/code; cp $S0/code/*.py $S0/code/*.json $S0/code/*.sbatch $S0/code/*.sh $V/code/ 2>/dev/null || true
  mkdir -p $V/xcache_side
  for f in $V/app/GUI_logs/.cache/extraction/direct__* $V/app/GUI_logs/.cache/extraction/theta__*; do [ -e "$f" ] && mv "$f" $V/xcache_side/; done
  say "OVERLAY DONE" ;;
ksetup)
  mkdir -p $V/k
  cp $W/k/krun.py $W/k/kmice.json $W/k/kmice.py $V/k/ 2>/dev/null || cp $W/k/krun.py $W/k/kmice.json $V/k/
  cp $V/code/vaccpatch.py $V/k/vaccpatch.py
  sed "s#/gpfs2/scratch/sakhava1/kcnt1_n10/k\$#$V/k#; s#:/gpfs2/scratch/sakhava1/kcnt1_n10/k\b#:$V/k#" $W/k/py > $V/k/py
  chmod +x $V/k/py; cat $V/k/py
  KFILL43=1 JAPP=$V/app $V/k/py -c "import vaccpatch as V; from backend import nlx; print('patched:', nlx.read_ncs_range.__module__, V.FILL43)"
  say "KSETUP DONE" ;;
s1)
  main_env; cd $V/k
  $PYW $V/code/iedv_s1.py $V/code/ied87.json $V/ids.json ;;
s1c)
  # variant B: the KCNT1 IED border from the hand-sorted IEDs the sweep chose by the WT rule (iedv_sweepB.py)
  main_env; cd $V/k
  $PYW $V/code/iedv_s1c.py $W/iedv/variantB/sweep.json $V/ids.json ;;
s1b)
  # round 3 (2026-11-29): PTEN's borders again, the user's 87 hand-sorted IEDs left out of the pool (KDROP87)
  main_env; cd $V/k
  $PYW $V/code/iedv_s1b.py $V/ids.json ;;
xr_halo|xr_strict)
  main_env; cd $V/k
  $PYW $V/code/iedv_xray.py $V/ids.json ${STEP#xr_} ;;
extract)
  main_env; cd $V/k
  $PYW $V/code/iedv_extract.py $V/ids.json $V/prelude/k1_ids.json $V/code/bands.json ;;
freeze)
  main_env; VH=$(ids room_v_halo); VS=$(ids room_v_strict)
  for VV in $VH $VS; do
    export KV=$VV
    cd $V/deep
    for s in deep_extract.py deep_extra.py deep_pca2.py deep_opt.py deep_opt2.py deep_ds3.py; do
      say "room v$VV $s"
      if [ $s = deep_extract.py ]; then $PY $s $VV; else $PY $s; fi
    done
    cd $V/battery; say "build_dataset v$VV"; $PYW build_dataset.py $VV
  done
  # Strict first: with room versions 5 and 6, ds_v6.pkl IS the Strict set's own file until the Halo copy lands on it
  # (room versions 7 and 8: the Strict file already IS ds_v8.pkl, so only copy when the names differ)
  cd $V/battery/data; [ "$VS" != 8 ] && cp -f ds_v$VS.pkl ds_v8.pkl; [ "$VH" != 6 ] && cp -f ds_v$VH.pkl ds_v6.pkl
  cd $V/battery; say "meta"; $PYW make_meta.py
  say "FREEZE DONE" ;;
freezetail)
  main_env; VH=$(ids room_v_halo); VS=$(ids room_v_strict)
  cd $V/battery/data; if [ "$VS" != 8 ]; then cp -f ds_v$VS.pkl ds_v8.pkl; fi; if [ "$VH" != 6 ]; then cp -f ds_v$VH.pkl ds_v6.pkl; fi
  $PYW -c "import pickle; a=pickle.load(open('ds_v6.pkl','rb')); b=pickle.load(open('ds_v8.pkl','rb')); print('Halo', {d['lab']: d['n'] for d in a}); print('Strict', {d['lab']: d['n'] for d in b})"
  cd $V/battery; say "meta"; $PYW make_meta.py
  say "FREEZETAIL DONE" ;;
fixds)
  # the first freeze (chain 2) copied the Halo set over ds_v6.pkl before the Strict set's ds_v6.pkl reached ds_v8: build
  # the Strict set's dataset again, then put each where it belongs
  main_env; VH=$(ids room_v_halo); VS=$(ids room_v_strict)
  cd $V/battery; export KV=$VS; say "build_dataset v$VS (Strict)"; $PYW build_dataset.py $VS
  cd $V/battery/data; cp -f ds_v$VS.pkl ds_v8.pkl; cp -f ds_v$VH.pkl ds_v6.pkl
  $PYW -c "import pickle; a=pickle.load(open('ds_v6.pkl','rb')); b=pickle.load(open('ds_v8.pkl','rb')); print('Halo', {d['lab']: d['n'] for d in a}); print('Strict', {d['lab']: d['n'] for d in b})"
  cd $V/battery; say "meta"; $PYW make_meta.py
  say "FIXDS DONE" ;;
m0)
  main_env; export KV=$(ids room_v_halo)
  cd $V/menus && K_HALO_WF=$(ids halo) K_HALO_V=$(ids halo_run_v) K_STRICT_WF=$(ids strict) K_STRICT_V=$(ids strict_run_v) $PY m0_data.py
  say "M0 DONE" ;;
reads|band|around)
  main_env; export KV=$(ids room_v_halo)
  LABS=(m1619 m526 m531 m1609 m576 m1606 m530 m1603 m306 m1604); L=${LABS[$SLURM_ARRAY_TASK_ID]}
  case "$STEP" in
    reads) cd $V/menus && $PY m2_extract.py $L ;;
    band) cd $V/battery/extract && $PY band_read.py $L ;;
    around) cd $V/battery/extract && $PY around_read.py $L ;;
  esac
  say "$STEP $L DONE" ;;
build)
  main_env; export KV=$(ids room_v_halo)
  cd $V/battery/extract && $PY band_build.py
  say "BUILD DONE" ;;
battery)
  main_env; export KV=$(ids room_v_halo)
  cp $V/battery/extract/around/m*.npz $V/battery/data/around/ 2>/dev/null || true
  rm -f $V/battery/data/around/*.part.npz
  cd $V/battery
  say "measures (Halo + Strict)"; $PYW measures.py
  say "measures (filters)"; BATTERY_SETS=b_ds,b_none,b_1_100,b_1_300,b_5_300,b_5_50,b_10_40 BATTERY_OUT=results_filters $PYW measures.py waveform laminar structure
  say "measures (before/after)"; $PYW around_measures.py
  say "analyze"; $PYW analyze.py
  say "analyze (filters)"; BATTERY_OUT=results_filters BATTERY_MERGED=merged_filters $PYW analyze.py
  say "analyze (before/after)"; BATTERY_OUT=results_around BATTERY_MERGED=merged_around $PYW analyze.py
  # (the contact 43 gain-only side check is dropped, 2026-11-28: contacts 42 and 43 are made again in every read)
  say "BATTERY DONE" ;;
menu)
  main_env; export KV=$(ids room_v_halo)
  cd $V/menus
  say "m3_profiles"; $PYW m3_profiles.py
  say "m7_uprof"; $PYW m7_uprof.py
  say "tight_layers"; $PYW tight_layers.py
  # the tight layer rule only (the user, 2026-11-28); kcompute2 takes the layer-free measures from the tight run
  say "j1 (tight)"; JM_LAYERS=tight $PYW j1_battery.py
  say "j2 (tight)"; JM_LAYERS=tight $PYW j2_freq.py
  say "kcompute2"; KAA=$V/menus/aa_per_mouse.csv $PY kcompute2.py
  cd $V/prelude
  say "kprelude_data"; KMIN_N=2 $PY kprelude_data.py
  say "kqc Halo"; KMIN_N=2 KV=$(ids room_v_halo) KSET=v6 KQC_OUT=$V/prelude/qc2 $PY kqc.py
  say "kqc Strict"; KMIN_N=2 KV=$(ids room_v_strict) KSET=v8 KQC_OUT=$V/prelude/qc2 $PY kqc.py
  say "MENU DONE" ;;
qc)
  # 2026-11-28 review round 2: only the classification pages again (contacts 42 and 43 filled, KMIN_N=2), nothing after
  main_env; export KV=$(ids room_v_halo) KMIN_N=2
  cd $V/prelude
  say "kprelude_data"; $PY kprelude_data.py
  say "kqc Halo"; KV=$(ids room_v_halo) KSET=v6 KQC_OUT=$V/prelude/qc3 $PY kqc.py
  say "kqc Strict"; KV=$(ids room_v_strict) KSET=v8 KQC_OUT=$V/prelude/qc3 $PY kqc.py
  say "QC DONE" ;;
amber)
  export LOCALAPPDATA=$V/er2home; rm -rf $LOCALAPPDATA; mkdir -p $LOCALAPPDATA
  cd $V/app
  for ES in v6 v8; do
    say "amber $ES"
    $PYW -c "import sys; sys.path.insert(0, '.'); from backend.er2 import amber as A; m = A.build('$V/battery', event_set='$ES', raw=True); print('built', m['version'], m['n_events'], [x['lab'] for x in m['mice']])"
  done
  $PYW -c "
import json, os
root = os.path.join(os.environ['LOCALAPPDATA'], 'Jarvis', 'er2', 'amber')
for d in sorted(os.listdir(root)):
    p = os.path.join(root, d, 'manifest.json'); m = json.load(open(p)); m['study'] = 'ds_kcnt1'
    m['note'] = 'KCNT1 IED border (the 87 curated IEDs), private copy of Jarvis on the VACC'
    json.dump(m, open(p, 'w'), indent=1); print(d, m['event_set'], m['n_events'])
"
  say "AMBER DONE" ;;
c43a)
  rm -rf $V/app43; cp -r $V/app $V/app43
  c43_env; cd $V
  $PYW $W/k/c43_read_extract.py $(ids xm_halo)
  say "C43A DONE" ;;
c43b)
  VV=$($PYW -c "import json; print(json.load(open('$V/c43_room.json'))['version'])")
  c43_env; export KV=$VV
  mkdir -p $V/deep43 $V/battery43 $V/menus43
  cp $V/deep/*.py $V/deep43/
  cp -r $V/battery/*.py $V/battery/*.json $V/battery/extract $V/battery43/ 2>/dev/null || true
  rm -rf $V/battery43/extract/bandread $V/battery43/extract/around
  mkdir -p $V/battery43/data/around
  cp $V/battery/data/around/*.npz $V/battery43/data/around/
  cd $V/deep43
  for s in deep_extract.py deep_extra.py deep_pca2.py deep_opt.py deep_opt2.py deep_ds3.py; do
    say "room v$VV $s"
    if [ $s = deep_extract.py ]; then $PY $s $VV; else $PY $s; fi
  done
  cd $V/battery43
  say "build_dataset v$VV"; $PYW build_dataset.py $VV
  cp -f data/ds_v$VV.pkl data/ds_v6.pkl
  cp -f $V/battery/data/ds_v8.pkl data/ds_v8.pkl
  say "meta"; $PYW make_meta.py
  cd $V/battery43/extract
  for l in m1619 m526 m531 m1609 m576 m1606 m530 m1603 m306 m1604; do $PY band_read.py $l & done; wait
  say "band_build"; $PY band_build.py
  cd $V/battery43
  say "measures"; $PYW measures.py
  say "measures (filters)"; BATTERY_SETS=b_ds,b_none,b_1_100,b_1_300,b_5_300,b_5_50,b_10_40 BATTERY_OUT=results_filters $PYW measures.py waveform laminar structure
  say "measures (before/after)"; $PYW around_measures.py
  say "analyze"; $PYW analyze.py
  say "analyze (filters)"; BATTERY_OUT=results_filters BATTERY_MERGED=merged_filters $PYW analyze.py
  say "analyze (before/after)"; BATTERY_OUT=results_around BATTERY_MERGED=merged_around $PYW analyze.py
  cd $V/menus43
  cp $V/menus/*.py $V/menus/*.csv $V/menus/rc_events.pkl $V/menus/rc_borders.json $V/menus/layers.json . 2>/dev/null || true
  ln -sfn $V/menus/reads reads
  say "m3_profiles"; $PYW m3_profiles.py
  say "m7_uprof"; $PYW m7_uprof.py
  say "tight_layers"; $PYW tight_layers.py
  say "j1"; $PYW j1_battery.py
  say "j1 tight"; JM_LAYERS=tight $PYW j1_battery.py
  say "j2"; $PYW j2_freq.py
  say "j2 tight"; JM_LAYERS=tight $PYW j2_freq.py
  say "kcompute2"; KAA=$V/menus43/aa_per_mouse.csv $PY kcompute2.py
  say "C43B DONE" ;;
c43c)
  VV=$($PYW -c "import json; print(json.load(open('$V/c43_room.json'))['version'])")
  c43_env
  mkdir -p $V/prelude43
  cp $V/prelude/*.py $V/prelude/k1_ids.json $V/prelude43/
  cd $V/prelude43
  say "kprelude_data"; $PY kprelude_data.py
  say "kqc"; KV=$VV KSET=v6 KQC_OUT=$V/prelude43/qc2 $PY kqc.py
  export LOCALAPPDATA=$V/er2home43; mkdir -p $LOCALAPPDATA
  cd $V/app43
  say "amber"; $PYW -c "import sys; sys.path.insert(0, '.'); from backend.er2 import amber as A; m = A.build('$V/battery43', event_set='v6', raw=True); print('built', m['version'], m['n_events'], [x['lab'] for x in m['mice']])"
  $PYW -c "
import json, os
root = os.path.join(os.environ['LOCALAPPDATA'], 'Jarvis', 'er2', 'amber')
for d in sorted(os.listdir(root)):
    p = os.path.join(root, d, 'manifest.json'); m = json.load(open(p)); m['study'] = 'ds_kcnt1'
    m['note'] = 'KCNT1 IED border; contact 43 treated as bad (a private room version read again outside the shared records)'
    json.dump(m, open(p, 'w'), indent=1); print(d, m['n_events'])
"
  say "C43C DONE" ;;
esac
