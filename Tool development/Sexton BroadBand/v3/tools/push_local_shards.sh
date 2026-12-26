#!/bin/bash
# Send shards built on the lab PC (E:) to the VACC store, with their status files, so training sees them.
#   bash tools/push_local_shards.sh [source ...]      (default: every source in E:\Sexton Data\v3\shards)
# One ssh stream (six parallel Python ssh threads hung in v2). tar merges into the existing folders.
set -e
L="/e/Sexton Data/v3"
T=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v3/store
SSH="ssh -i $HOME/.ssh/id_ed25519 -o IdentitiesOnly=yes -o BatchMode=yes sakhava1@login.vacc.uvm.edu"
cd "$L"
SRCS="$@"
if [ -z "$SRCS" ]; then SRCS=$(ls shards); fi
for s in $SRCS; do
  [ -d "shards/$s" ] || continue
  tar cf - --exclude='*.partial' "shards/$s" "status/$s" 2>/dev/null | $SSH "mkdir -p $T && tar xf - -C $T && echo pushed $s"
done
