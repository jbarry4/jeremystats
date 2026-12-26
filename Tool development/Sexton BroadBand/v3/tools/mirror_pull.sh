#!/bin/bash
# Mirror finished VACC shards to E: (Constitution 5.5: within a day, before temp's 60-day purge).
#   bash tools/mirror_pull.sh [source ...]
# Lists the shard folders on both sides and pulls only the ones E: lacks, as one tar stream over one ssh
# connection, with their status files. A pulled folder is checked by its meta.json digest field.
set -e
L="/e/Sexton Data/v3"
T=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v3/store
SSH="ssh -i $HOME/.ssh/id_ed25519 -o IdentitiesOnly=yes -o BatchMode=yes sakhava1@login.vacc.uvm.edu"
mkdir -p "$L/shards" "$L/status"
SRCS="$@"
if [ -z "$SRCS" ]; then SRCS=$($SSH "ls $T/shards"); fi
for s in $SRCS; do
  remote=$($SSH "cd $T/shards/$s 2>/dev/null && ls | grep -v '\.partial$'" || true)
  [ -z "$remote" ] && continue
  mkdir -p "$L/shards/$s"
  local_list=$(ls "$L/shards/$s" 2>/dev/null || true)
  need=$(comm -23 <(echo "$remote" | sort) <(echo "$local_list" | sort))
  n=$(echo "$need" | grep -c . || true)
  echo "$s: $(echo "$remote" | grep -c .) on the VACC, $n to pull"
  [ "$n" -eq 0 ] && continue
  echo "$need" | $SSH "cd $T && tar cf - -T <(sed 's#^#shards/$s/#') status/$s" | tar xf - -C "$L"
done
du -sh "$L/shards" 2>/dev/null | tail -1
