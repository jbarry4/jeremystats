# -*- coding: utf-8 -*-
"""Mouse and lab of every planned IBL insertion, from the public IBL database (VACC job, metadata only).

    python -m sg.iblsubj        # -> <store>/ibl_tables/pid_subjects.json  {pid: {eid, subject, lab, probe}}

The v1 catalogue has no session or mouse for 323 of its 1,049 IBL insertions (stored as the text 'nan'), and
those insertions are not in the Alyx or Brain Wide Map tables we hold. Without the mouse they would all count as
one mouse in the splits. The public database resolves each insertion to its session and mouse.
"""
import json
import os

from . import cfg
from .readers import load_plan


def main():
    cfg.use_v3()
    from sexton.sources.ibl import one as v3one
    one = v3one()
    known = {}
    try:
        import pandas as pd
        a = pd.read_parquet(os.path.join(cfg.IBL_TABLES, 'alyx_insertions.parquet'))
        for r in a.itertuples():
            known[str(r.pid)] = {'eid': str(r.eid), 'subject': str(r.subject), 'lab': str(r.lab),
                                 'probe': str(r.probe), 'from': 'alyx_insertions'}
    except Exception as e:  # noqa: BLE001
        print('alyx table not read:', e, flush=True)
    out = {}
    miss = []
    for u in load_plan('ibl'):
        pid = u['pid']
        if pid in known:
            out[pid] = known[pid]
            continue
        try:
            eid, pname = one.pid2eid(pid)
            d = one.get_details(str(eid))
            out[pid] = {'eid': str(eid), 'subject': str(d.get('subject')), 'lab': str(d.get('lab')),
                        'probe': str(pname), 'from': 'openalyx'}
        except Exception as e:  # noqa: BLE001
            miss.append(pid)
            print('unresolved', pid, e, flush=True)
    cfg.atomic_json(os.path.join(cfg.IBL_TABLES, 'pid_subjects.json'), out)
    print('resolved', len(out), 'unresolved', len(miss), 'mice', len({v['subject'] for v in out.values()}),
          flush=True)


if __name__ == '__main__':
    main()
