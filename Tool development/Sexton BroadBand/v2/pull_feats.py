# -*- coding: utf-8 -*-
"""Copy feature files made on the VACC into E:\\Sexton Data\\v2_features.

    python -I pull_feats.py [--loop]

Lists <temp>/sexton_v2/feats/<dataset>/*.npz, fetches the ones not yet here
as one tar stream per batch, and leaves the VACC copies in place (they are
small). With --loop it repeats every 5 minutes until the Allen array is done.
"""
import argparse
import io
import os
import subprocess
import sys
import tarfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import paths as P  # noqa: E402

SSH = r'C:\Program Files\Git\usr\bin\ssh.exe'
HOST = 'sakhava1@login.vacc.uvm.edu'
KEY = os.path.expanduser(r'~\.ssh\id_ed25519')
REMOTE = '/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v2/feats'


def ssh(cmd, binary=False, timeout=3600):
    args = [SSH, '-i', KEY, '-o', 'IdentitiesOnly=yes', '-o', 'BatchMode=yes', HOST, cmd]
    return subprocess.run(args, stdin=subprocess.DEVNULL, capture_output=True, text=not binary, timeout=timeout)


def once():
    r = ssh('cd %s && find . -name "*.npz" -size +1k | sed "s|^./||"' % REMOTE)
    remote = [x.strip() for x in r.stdout.split('\n') if x.strip().endswith('.npz') and '.tmp.' not in x]
    want = [x for x in remote if not os.path.exists(os.path.join(P.FEATS, x.replace('/', os.sep)))]
    got = 0
    for i in range(0, len(want), 100):
        batch = want[i:i + 100]
        r = ssh('cd %s && tar cf - %s' % (REMOTE, ' '.join(batch)), binary=True)
        with tarfile.open(fileobj=io.BytesIO(r.stdout)) as t:
            for m in t.getmembers():
                if not m.isfile():
                    continue
                dst = os.path.join(P.FEATS, m.name.replace('/', os.sep))
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                with open(dst + '.part', 'wb') as f:
                    f.write(t.extractfile(m).read())
                os.replace(dst + '.part', dst)
                got += 1
    return len(remote), got


def running():
    r = ssh('squeue -u sakhava1 -h -n allen_v2 | wc -l')
    try:
        return int(r.stdout.strip() or 0) > 0
    except ValueError:
        return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--loop', action='store_true')
    a = ap.parse_args()
    while True:
        n, got = once()
        print(time.strftime('%H:%M:%S'), 'remote feature files', n, 'copied now', got, flush=True)
        if not a.loop or not running():
            if a.loop:
                n, got = once()
                print(time.strftime('%H:%M:%S'), 'final pass copied', got, flush=True)
            break
        time.sleep(300)


if __name__ == '__main__':
    main()
