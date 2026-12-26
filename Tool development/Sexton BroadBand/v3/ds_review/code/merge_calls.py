# -*- coding: utf-8 -*-
"""Put Sexton's layer call (loc_shards.py output) into the list for recordings that had no Localizer localization.

    python merge_calls.py <list.json> <loc_dir> <out.json>
"""
import json
import os
import sys


def main():
    lst = json.load(open(sys.argv[1]))
    n = 0
    for r in lst:
        p = os.path.join(sys.argv[2], r['key'] + '.json')
        if r.get('call') is None and os.path.exists(p):
            r['call'] = json.load(open(p))['call']
            n += 1
    json.dump(lst, open(sys.argv[3], 'w'), indent=1)
    print('calls added:', n, 'still without a call:', [r['key'] for r in lst if r.get('call') is None])


if __name__ == '__main__':
    main()
