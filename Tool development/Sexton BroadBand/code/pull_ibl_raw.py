# -*- coding: utf-8 -*-
"""Bring IBL raw-LF outputs made on the VACC down to E:, then delete them there.

    python -I pull_ibl_raw.py [--streams 6]

Loops until the VACC array has finished and nothing is left: lists finished
probes (a .json exists only after its .npy is complete), streams each .npy and
.json over its own ssh connection (one connection carries ~10 MB/s; six carry
~80), checks the size, then removes the VACC copy. Probes already on E: are
removed from the VACC without copying.
"""
import argparse
import os
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor

SSH = r'C:\Program Files\Git\usr\bin\ssh.exe'
HOST = 'sakhava1@login.vacc.uvm.edu'
KEY = os.path.expanduser(r'~\.ssh\id_ed25519')
REMOTE = '/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_ibl/out'
LOCAL = r'E:\Sexton Data\raw\ibl_raw_lf'


def ssh(cmd, out=None, timeout=3600):
    args = [SSH, '-i', KEY, '-o', 'IdentitiesOnly=yes', '-o', 'BatchMode=yes', '-o', 'ServerAliveInterval=30', HOST, cmd]
    if out is None:
        return subprocess.run(args, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=timeout)
    with open(out, 'wb') as f:
        return subprocess.run(args, stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.PIPE, timeout=timeout)


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


def listing():
    r = ssh('cd %s && for j in *.json; do [ -e "$j" ] || continue; p=${j%%.json}; '
            '[ -e "$p.npy" ] && echo "$p $(stat -c %%s $p.npy) $(stat -c %%s $j)"; done' % REMOTE)
    out = []
    for line in r.stdout.split('\n'):
        parts = line.split()
        if len(parts) == 3:
            out.append((parts[0], int(parts[1]), int(parts[2])))
    return out


def pull(item):
    pid, n_npy, n_js = item
    dst = os.path.join(LOCAL, pid + '.npy')
    if not (os.path.exists(dst) and os.path.exists(os.path.join(LOCAL, pid + '.json'))):
        for ext, n in (('.npy', n_npy), ('.json', n_js)):
            tmp = os.path.join(LOCAL, pid + ext + '.pull')
            for attempt in range(3):
                ssh('cat %s/%s%s' % (REMOTE, pid, ext), out=tmp)
                if os.path.getsize(tmp) == n:
                    break
                time.sleep(10)
            else:
                return pid, 'FAIL size %s' % ext
        os.replace(os.path.join(LOCAL, pid + '.npy.pull'), dst)
        os.replace(os.path.join(LOCAL, pid + '.json.pull'), os.path.join(LOCAL, pid + '.json'))
        how = 'pulled %.2f GB' % (n_npy / 1e9)
    else:
        how = 'already local'
    ssh('rm -f %s/%s.npy %s/%s.json' % (REMOTE, pid, REMOTE, pid))
    return pid, how


def array_running():
    r = ssh('squeue -u sakhava1 -h -n ibl_raw | wc -l')
    try:
        return int(r.stdout.strip() or 0) > 0
    except ValueError:
        return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--streams', type=int, default=6)
    a = ap.parse_args()
    total = 0
    while True:
        items = listing()
        if items:
            with ThreadPoolExecutor(a.streams) as ex:
                for pid, how in ex.map(pull, items):
                    total += 1
                    log(total, pid, how)
        elif not array_running():
            log('array finished and nothing left; done')
            break
        else:
            time.sleep(60)


if __name__ == '__main__':
    main()
