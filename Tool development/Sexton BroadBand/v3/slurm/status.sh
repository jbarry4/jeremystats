#!/bin/bash
# Unit states per source on the VACC store, the queue, and the temp quota (login node; light).
T=/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v3
export LD_LIBRARY_PATH=/users/s/a/sakhava1/jarvis/env/lib
export SEXTON3_ROOT=$T/store SEXTON3_TMP=/tmp/sx3_status_$USER
cd $T/code/v3
~/sexton_venv/bin/python -c "
import sys, json; sys.path.insert(0, '.')
from sexton import claims
s = claims.summary()
for k, v in sorted(s.items()):
    print('%-24s %s' % (k, json.dumps(v)))
"
echo '--- queue'
squeue -u $USER -o '%.14i %.12j %.8T %.10M %R' | head -30
echo '--- temp quota (GiB used of 1000)'
mmlsquota -g pi-jbarry4 --block-size 1G gpfs3tmp 2>/dev/null | tail -1 | awk '{print $3}'
echo '--- store size'
du -sh $T/store/shards 2>/dev/null
