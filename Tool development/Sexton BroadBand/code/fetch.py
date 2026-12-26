# -*- coding: utf-8 -*-
"""Resumable, budgeted, parallel downloader that writes straight to netfiles.

    python -I fetch.py <queue.json> [--workers 4] [--budget-gb 700]

queue.json is a list of {"url", "dest" (relative to the Sexton Data root),
"size" (bytes, from a HEAD or an API), "group", "why"}. Items are taken in
order; an item is skipped (logged, not fetched) when it would push the
running total of everything already on disk under raw/ past the budget.

Writes go to <dest>.part in 32 MB blocks (small writes to the SMB share run at
~1 MB/s; 32-64 MB writes at ~50 MB/s per stream, measured 2026-12-11), and the
.part is renamed only once its size matches. A rerun resumes each .part with
an HTTP Range request, so the queue can be stopped and restarted freely.

Every finished file is appended to _manifest/downloads.jsonl (url, dest,
bytes, seconds, sha256 of nothing -- hashing 700 GB over SMB would double the
time; sizes are checked instead).
"""
import argparse
import json
import os
import sys
import threading
import time

import requests

ROOT = r'\\netfiles03.uvm.edu\bigdata_jbarry\Jarvis Data (Non VACC)\Sexton Data'
UA = {'User-Agent': 'sexton-broadband/0.1 (research data catalogue)'}
CHUNK = 32 << 20
LOCK = threading.Lock()


def now():
    return time.strftime('%Y-%m-%d %H:%M:%S')


def log(path, rec):
    with LOCK:
        with open(path, 'ab') as f:
            f.write((json.dumps(rec) + '\n').encode('utf-8'))


def on_disk(root):
    tot = 0
    for d, _, fs in os.walk(os.path.join(root, 'raw')):
        for f in fs:
            try:
                tot += os.path.getsize(os.path.join(d, f))
            except OSError:
                pass
    return tot


def fetch_one(sess, item, status):
    dest = os.path.join(ROOT, item['dest'])
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    size = int(item.get('size') or 0)
    if os.path.exists(dest) and (not size or os.path.getsize(dest) == size):
        return 'have', 0
    part = dest + '.part'
    have = os.path.getsize(part) if os.path.exists(part) else 0
    if size and have > size:
        os.remove(part)
        have = 0
    t0 = time.time()
    tries = 0
    while True:
        try:
            hdr = dict(UA)
            off = item.get('offset')  # a byte slice of a bigger remote file (a tar member)
            if off is not None:
                hdr['Range'] = 'bytes=%d-%d' % (off + have, off + size - 1)
            elif have:
                hdr['Range'] = 'bytes=%d-' % have
            with sess.get(item['url'], headers=hdr, stream=True, timeout=120,
                          allow_redirects=True) as r:
                if off is not None and r.status_code != 206:
                    raise RuntimeError('slice wanted, HTTP %d' % r.status_code)
                if r.status_code == 200 and have:
                    have = 0  # server ignored the range: start over
                    mode = 'wb'
                elif r.status_code in (200, 206):
                    mode = 'ab' if have else 'wb'
                else:
                    raise RuntimeError('HTTP %d' % r.status_code)
                if not size:
                    cl = r.headers.get('Content-Length')
                    size = (int(cl) + have) if cl else 0
                buf = bytearray()
                with open(part, mode) as f:
                    for b in r.iter_content(1 << 20):
                        buf += b
                        if len(buf) >= CHUNK:
                            f.write(buf)
                            have += len(buf)
                            status[item['dest']] = have
                            buf = bytearray()
                    if buf:
                        f.write(buf)
                        have += len(buf)
                        status[item['dest']] = have
            if size and have != size:
                raise RuntimeError('short: %d of %d' % (have, size))
            os.replace(part, dest)
            return 'ok', time.time() - t0
        except Exception as e:  # noqa: BLE001 -- retry anything
            tries += 1
            if tries > 8:
                raise
            time.sleep(min(60, 5 * tries))
            have = os.path.getsize(part) if os.path.exists(part) else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('queue')
    ap.add_argument('--workers', type=int, default=4)
    ap.add_argument('--budget-gb', type=float, default=700.0)
    a = ap.parse_args()
    queue = json.load(open(a.queue, 'rb'))
    mani = os.path.join(ROOT, '_manifest')
    os.makedirs(mani, exist_ok=True)
    logp = os.path.join(mani, 'downloads.jsonl')
    statp = os.path.join(mani, 'progress_%s.json' % os.path.splitext(os.path.basename(a.queue))[0])
    budget = a.budget_gb * 1e9
    used = on_disk(ROOT)
    # Decide the plan up front so parallel workers never overshoot.
    plan = []
    planned = used
    for it in queue:
        dest = os.path.join(ROOT, it['dest'])
        size = int(it.get('size') or 0)
        if os.path.exists(dest) and (not size or os.path.getsize(dest) == size):
            continue
        part = dest + '.part'
        have = os.path.getsize(part) if os.path.exists(part) else 0
        need = max(0, size - have)
        if planned + need > budget:
            log(logp, {'t': now(), 'dest': it['dest'], 'skip': 'budget',
                       'size': size, 'planned_gb': planned / 1e9})
            continue
        planned += need
        plan.append(it)
    print('%s on disk %.1f GB, plan %d files, %.1f GB more, ends at %.1f GB of %.0f'
          % (now(), used / 1e9, len(plan), (planned - used) / 1e9, planned / 1e9,
             a.budget_gb), flush=True)

    status = {}
    done = {'ok': 0, 'fail': 0, 'bytes': 0}
    idx = [0]
    t_start = time.time()

    def worker():
        sess = requests.Session()
        while True:
            with LOCK:
                if idx[0] >= len(plan):
                    return
                it = plan[idx[0]]
                idx[0] += 1
            try:
                res, sec = fetch_one(sess, it, status)
                sz = os.path.getsize(os.path.join(ROOT, it['dest']))
                status.pop(it['dest'], None)
                with LOCK:
                    done['ok'] += 1
                    done['bytes'] += sz if res == 'ok' else 0
                log(logp, {'t': now(), 'dest': it['dest'], 'url': it['url'], 'bytes': sz,
                           'sec': round(sec, 1), 'group': it.get('group'), 'res': res})
                print('%s %s %s %.2f GB %.0f s' % (now(), res, it['dest'], sz / 1e9, sec),
                      flush=True)
            except Exception as e:  # noqa: BLE001
                with LOCK:
                    done['fail'] += 1
                log(logp, {'t': now(), 'dest': it['dest'], 'url': it['url'], 'error': repr(e)})
                print('%s FAIL %s %r' % (now(), it['dest'], e), flush=True)

    ths = [threading.Thread(target=worker, daemon=True) for _ in range(a.workers)]
    for t in ths:
        t.start()
    while any(t.is_alive() for t in ths):
        time.sleep(30)
        moved = done['bytes'] + sum(status.values())
        el = time.time() - t_start
        snap = {'t': now(), 'queue': a.queue, 'files_done': done['ok'], 'files_failed': done['fail'],
                'files_planned': len(plan), 'elapsed_s': round(el),
                'approx_MBps': round(moved / max(el, 1) / 1e6, 1)}
        try:
            with open(statp + '.tmp', 'wb') as f:
                f.write(json.dumps(snap).encode('utf-8'))
            os.replace(statp + '.tmp', statp)
        except OSError:
            pass
    print('%s finished: %d ok, %d failed' % (now(), done['ok'], done['fail']), flush=True)


if __name__ == '__main__':
    sys.exit(main())
