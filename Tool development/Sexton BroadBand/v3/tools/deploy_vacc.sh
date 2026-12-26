#!/bin/bash
# Copy the Sexton code (v3 package, v2 and v1 modules it reuses) and the planned unit lists to the VACC.
#   bash tools/deploy_vacc.sh            (run from Git Bash on the lab PC)
# Code goes to <temp>/sexton_v3/code/{v3,v2,model,code}; unit lists to <temp>/sexton_v3/store/units.
# Line endings are converted on the cluster (files written on Windows may carry CRLF).
# Jobs import this code while others start, so nothing is overwritten in place: the tar lands in a staging
# folder and rsync swaps each file in by rename (a job never reads a half-written module; on 2026-12-14 an
# in-place extract made one build fail with FileNotFoundError). Unit lists only replace older copies (-u),
# so a list replanned on the VACC is never overwritten by an older one from the PC.
set -e
SB="/c/Users/Z390/Desktop/jeremystats/Tool development/Sexton BroadBand"
T=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v3
SSH="ssh -i $HOME/.ssh/id_ed25519 -o IdentitiesOnly=yes -o BatchMode=yes sakhava1@login.vacc.uvm.edu"
cd "$SB"
tar czf - --exclude='__pycache__' v3/sexton v3/tools v3/slurm v3/sources_v3.csv v3/test_set.json v3/scans \
  v3/EXCLUDED_MUTANTS.csv v3/lab_labels.json v3/lab_folds.json v3/public_exclusions.csv v3/anchors_v3.csv v3/atlas_spacing.json \
  v2/*.py model/*.py code/*.py \
  | $SSH "set -e; mkdir -p $T/code $T/store/units $T/logs; S=\$(mktemp -d $T/.stage_XXXXXX); tar xzf - -C \$S; \
          find \$S -name '*.sh' -exec sed -i 's/\r\$//' {} +; rsync -a --delay-updates \$S/ $T/code/; rm -rf \$S; echo code ok"
if ls "/e/Sexton Data/v3/units/"*.jsonl >/dev/null 2>&1; then
  tar czf - -C "/e/Sexton Data/v3" units \
    | $SSH "set -e; S=\$(mktemp -d $T/.stage_XXXXXX); tar xzf - -C \$S; rsync -a -u --delay-updates \$S/units/ $T/store/units/; \
            rm -rf \$S; echo units ok"
fi
