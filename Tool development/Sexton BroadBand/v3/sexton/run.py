# -*- coding: utf-8 -*-
"""Plan and build shards, safely resumable (SEXTON_V3_PLAN.md sections 4 and 5).

    python -m sexton.run plan  <source> [--replan]
    python -m sexton.run build <source> [--shard i/n] [--limit N] [--budget-s S] [--unit ID] [--redo-failed]
    python -m sexton.run status [<source>]

build: claims a unit (O_EXCL lock with a heartbeat), builds its shard, writes its status, releases it, and
moves on; stops taking units when the time budget is nearly spent or the quota guard says no. SIGTERM and
SIGUSR1 (sent by SLURM before the time limit) abort the current unit cleanly: its scratch is removed and its
lock released, so the next job takes it again.
"""
import argparse
import json
import os
import signal
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from sexton import cfg, claims, guards  # noqa: E402
from sexton.shard import Interrupted, Unusable, build  # noqa: E402
from sexton.sources import registry  # noqa: E402
from sexton.httpfile import HttpError  # noqa: E402
from sexton.util import log, safe  # noqa: E402

STOP = {'flag': False}


def _stop(signum, frame):
    STOP['flag'] = True
    log('signal %d: finishing up' % signum)


def units_path(source):
    return os.path.join(cfg.UNITS, safe(source) + '.jsonl')


def load_units(source):
    p = units_path(source)
    if not os.path.exists(p):
        return None
    with open(p, encoding='utf-8') as f:
        return [json.loads(ln) for ln in f if ln.strip()]


def dedupe_ids(units):
    """Unit ids must be unique: SHIELD files carry no session id, so repeated insertions of one mouse all
    became '<mouse>_None_<probe>' and 143 of 242 were skipped as done (2026-12-14). The first unit keeps
    its id (it may already be built); later ones get the asset file name added."""
    seen = {}
    out = []
    for u in units:
        k = u['unit']
        if k in seen:
            seen[k] += 1
            src = u.get('path') or u.get('url') or u.get('lfp_url') or ''
            tag = os.path.splitext(os.path.basename(str(src)))[0][-40:] or str(seen[k])
            new = '%s__%s' % (k, tag)
            while new in seen:
                new += '_%d' % seen[k]
            u = dict(u, unit=new, id_note='renamed from %s (duplicate id)' % k)
            seen[new] = 0
        else:
            seen[k] = 0
        out.append(u)
    n = sum(1 for u in out if 'id_note' in u)
    if n:
        log('renamed %d duplicate unit ids' % n)
    return out


def plan(source, replan=False):
    cfg.ensure_dirs()
    old = load_units(source)
    if old is not None and not replan:
        return old
    plan_f, _ = registry()[source]
    units = dedupe_ids(plan_f())
    p = units_path(source)
    tmp = p + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        for u in units:
            f.write(json.dumps(u, default=str) + '\n')
    os.replace(tmp, p)
    log('planned', source, len(units), 'units;', sum(1 for u in units if u.get('include', True)), 'included')
    return units


def run_build(source, shard='0/1', limit=0, budget_s=0.0, only=None, redo_failed=False, min_unit_s=900.0,
              where=None, redo_all=False, redo_missing=False):
    cfg.ensure_dirs()
    signal.signal(signal.SIGTERM, _stop)
    if hasattr(signal, 'SIGUSR1'):
        signal.signal(signal.SIGUSR1, _stop)
    claims.janitor()
    units = load_units(source)
    if units is None:
        units = plan(source)
    _, reader_f = registry()[source]
    i, n = (int(v) for v in shard.split('/'))
    todo = [u for k, u in enumerate(units) if k % n == i and u.get('include', True)]
    # HARD RULE: recordings on v3/EXCLUDED_MUTANTS.csv as excluded or pending are not built into the store
    # (their shards live in quarantine; the PTEN baselines, score_only, still build for scoring)
    from sexton.data import exclusions
    excl = exclusions()
    held = [u for u in todo if excl.get((source, u['unit'])) in ('excluded', 'pending')]
    if held:
        log('skipping %d units on the exclusion list' % len(held))
        todo = [u for u in todo if excl.get((source, u['unit'])) not in ('excluded', 'pending')]
    if only:
        todo = [u for u in todo if u['unit'] == only]
    for cond in (where or []):  # key=value filters on the unit spec
        k, v = cond.split('=', 1)
        todo = [u for u in todo if str(u.get(k)) == v]
    t0 = time.time()
    done = 0
    fails_in_row = 0
    log('build', source, 'shard', shard, 'units', len(todo))
    for u in todo:
        if STOP['flag']:
            break
        if fails_in_row >= 4:
            # a systematic fault (code, credentials, a host down) would otherwise use up every unit's
            # attempts in minutes: stop this task and leave the rest for a fixed rerun
            log('four failures in a row: stopping this task')
            break
        if budget_s and time.time() - t0 > budget_s - min_unit_s:
            log('time budget nearly spent; stopping')
            break
        if limit and done >= limit:
            break
        if not claims.should_run(source, u['unit'], redo_failed, redo_all, redo_missing):
            continue
        ok, why = guards.room_ok(2.0)
        if not ok:
            log('guard:', why, '- stopping')
            break
        if not claims.claim(source, u['unit']):
            continue
        reader = None
        try:
            with claims.Heartbeat(source, u['unit']):
                t1 = time.time()
                reader = reader_f(u)
                info = build(u, reader, stop=lambda: STOP['flag'])
                claims.finish(source, u['unit'], 'done', **info)
                done += 1
                fails_in_row = 0
                log('done', u['unit'], '%.0f s' % (time.time() - t1))
        except Interrupted:
            log('interrupted', u['unit'], '(will be redone)')
        except Unusable as e:
            claims.finish(source, u['unit'], 'skipped', error=str(e))
            log('skipped', u['unit'], e)
        except HttpError as e:
            state = 'missing' if getattr(e, 'status', None) == 404 else 'failed'
            claims.finish(source, u['unit'], state, error=str(e)[:500])
            log(state, u['unit'], e)
            fails_in_row += state == 'failed'
        except Exception as e:  # noqa: BLE001
            claims.finish(source, u['unit'], 'failed', error='%s: %s' % (type(e).__name__, str(e)[:400]),
                          trace=traceback.format_exc(limit=6)[-2000:])
            log('FAILED', u['unit'], type(e).__name__, e)
            fails_in_row += 1
        finally:
            if reader is not None:
                try:
                    reader.close()
                except Exception:  # noqa: BLE001
                    pass
            claims.release(source, u['unit'])
    log('build ended', source, 'shard', shard, 'built', done, 'in %.0f s' % (time.time() - t0))
    return done


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['plan', 'build', 'status'])
    ap.add_argument('source', nargs='?', default='')
    ap.add_argument('--replan', action='store_true')
    ap.add_argument('--shard', default='0/1')
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--budget-s', type=float, default=0.0)
    ap.add_argument('--unit', default='')
    ap.add_argument('--redo-failed', action='store_true')
    ap.add_argument('--where', action='append', default=[], help='key=value filter on unit specs (repeatable)')
    ap.add_argument('--redo', action='store_true', help='rebuild units even when they are done')
    ap.add_argument('--redo-missing', action='store_true', help='try units marked missing again (new fallbacks)')
    a = ap.parse_args()
    if a.cmd == 'plan':
        plan(a.source, a.replan)
    elif a.cmd == 'build':
        run_build(a.source, a.shard, a.limit, a.budget_s, a.unit or None, a.redo_failed, where=a.where,
                  redo_all=a.redo, redo_missing=a.redo_missing)
    else:
        print(json.dumps(claims.summary(a.source or None), indent=1))


if __name__ == '__main__':
    main()
