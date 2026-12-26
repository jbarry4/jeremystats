#!/bin/bash
# Copy the Sexton Global code to the VACC (run from Git Bash on the lab PC):  bash slurm/deploy.sh
# The tar lands in a staging folder and rsync swaps each file in by rename, so a running job never imports a
# half-written module (the v3 lesson of 2026-12-14). Shell scripts get their CRLF stripped on the cluster.
set -e
G="/c/Users/Z390/Desktop/jeremystats/Tool development/Sexton Global/v2"
T=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_global
SSH="ssh -i $HOME/.ssh/id_ed25519 -o IdentitiesOnly=yes -o BatchMode=yes -o ConnectTimeout=20 sakhava1@login.vacc.uvm.edu"
cd "$G"
tar czf - --exclude='__pycache__' -C code sg -C "$G" slurm \
  | $SSH "set -e; mkdir -p $T/code_v2 $T/logs; S=\$(mktemp -d $T/.stage_XXXXXX); tar xzf - -C \$S; \
          find \$S -name '*.sh' -exec sed -i 's/\r\$//' {} +; rsync -a --delay-updates \$S/ $T/code_v2/; rm -rf \$S; echo deployed"
