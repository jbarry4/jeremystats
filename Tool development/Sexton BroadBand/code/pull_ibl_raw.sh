#!/bin/bash
# Bring IBL raw-LF outputs made on the VACC down to E:, then delete them there.
# One ssh stream (Git Bash's OpenSSH carries ~90 MB/s; several at once from
# Python hung). Loops until the VACC job named ibl_raw is gone and nothing is left.
#   bash pull_ibl_raw.sh <remote dir>
REMOTE=${1:-/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_ibl/raw/ibl_raw_lf}
LOCAL="/e/Sexton Data/raw/ibl_raw_lf"
S="ssh -i $HOME/.ssh/id_ed25519 -o IdentitiesOnly=yes -o BatchMode=yes -o ServerAliveInterval=30 sakhava1@login.vacc.uvm.edu"
n=0
while true; do
  list=$($S "cd $REMOTE 2>/dev/null && for j in *.json; do [ -e \"\$j\" ] || continue; p=\${j%.json}; [ -e \"\$p.npy\" ] && echo \"\$p \$(stat -c %s \$p.npy) \$(stat -c %s \$j)\"; done" < /dev/null)
  if [ -z "$list" ]; then
    running=$($S "squeue -u sakhava1 -h -n ibl_raw | wc -l" < /dev/null)
    if [ "$running" = "0" ]; then echo "$(date +%T) nothing left and the array is done"; break; fi
    sleep 60; continue
  fi
  while read -r pid nn nj; do
    [ -z "$pid" ] && continue
    if [ -e "$LOCAL/$pid.npy" ] && [ -e "$LOCAL/$pid.json" ]; then
      $S "rm -f $REMOTE/$pid.npy $REMOTE/$pid.json" < /dev/null; echo "$(date +%T) $pid already local"; continue
    fi
    ok=1
    for ext in npy json; do
      want=$nn; [ $ext = json ] && want=$nj
      for try in 1 2 3; do
        $S "cat $REMOTE/$pid.$ext" < /dev/null > "$LOCAL/$pid.$ext.pull"
        got=$(stat -c %s "$LOCAL/$pid.$ext.pull")
        [ "$got" = "$want" ] && break
      done
      [ "$got" = "$want" ] || ok=0
    done
    if [ $ok = 1 ]; then
      mv -f "$LOCAL/$pid.npy.pull" "$LOCAL/$pid.npy"; mv -f "$LOCAL/$pid.json.pull" "$LOCAL/$pid.json"
      $S "rm -f $REMOTE/$pid.npy $REMOTE/$pid.json" < /dev/null
      n=$((n+1)); echo "$(date +%T) $n $pid pulled $nn bytes"
    else
      echo "$(date +%T) $pid FAILED size check"
    fi
  done <<< "$list"
done
