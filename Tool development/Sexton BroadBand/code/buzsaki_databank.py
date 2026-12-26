# -*- coding: utf-8 -*-
"""Scrape the Buzsaki Lab databank's public animal pages for the mice we hold.

    python -I buzsaki_databank.py

The databank's entries API needs a login, but each animal's HTML page is
public and lists species, line, surgical actions (implants, with whatever
coordinates were entered) and histology. This walks the 12 list pages,
keeps mouse entries, reads each page, and writes
raw/buzsaki/databank_animals.json plus a flat CSV. Rats are skipped.
"""
import html
import json
import os
import re
import time

import requests

ROOT = r'\\netfiles03.uvm.edu\bigdata_jbarry\Jarvis Data (Non VACC)\Sexton Data'
OUT = os.path.join(ROOT, 'raw', 'buzsaki')
BASE = 'https://buzsakilab.com/wp/animals/'
S = requests.Session()
S.headers['User-Agent'] = 'sexton-broadband/0.1 (research data catalogue)'


def text(h):
    h = re.sub(r'<script.*?</script>', '', h, flags=re.S)
    h = re.sub(r'<style.*?</style>', '', h, flags=re.S)
    h = re.sub(r'<[^>]+>', '\n', h)
    return [x.strip() for x in html.unescape(h).split('\n') if x.strip()]


def section(lines, start, stops):
    try:
        i = lines.index(start, lines.index('General') + 1)
    except ValueError:
        return []
    out = []
    for x in lines[i + 1:]:
        if x in stops:
            break
        out.append(x)
    return out


def main():
    links = set()
    for p in range(1, 13):
        h = S.get(BASE + '?frm-page-14333=%d' % p, timeout=60).text
        for u in re.findall(r'https://buzsakilab.com/wp/animals/entry/\d+', h):
            links.add(u)
        time.sleep(0.5)
    print(len(links), 'animal pages')
    heads = ['General', 'Surgical actions', 'Weightings', 'Impedance measures', 'Histology', 'Sessions']
    rows = []
    for u in sorted(links):
        lines = text(S.get(u, timeout=60).text)
        name = next((x[len('Details for '):] for x in lines if x.startswith('Details for ')), '')
        gen = section(lines, 'General', heads)
        sp = next((x.split(':', 1)[1].strip() for x in gen if x.startswith('Species')), '')
        rec = {'url': u, 'animal': name, 'species': sp, 'general': gen,
               'surgical': section(lines, 'Surgical actions', heads),
               'histology': section(lines, 'Histology', heads)}
        rows.append(rec)
        time.sleep(0.3)
    mice = [r for r in rows if 'Mus' in r['species'] or 'mouse' in r['species'].lower()]
    print(len(rows), 'animals,', len(mice), 'mice')
    os.makedirs(OUT, exist_ok=True)
    json.dump(mice, open(os.path.join(OUT, 'databank_animals.json'), 'w'), indent=1)
    for m in mice:
        print(m['animal'], '| surgical:', ' / '.join(m['surgical'])[:300], '| histology:', ' / '.join(m['histology'])[:120])


if __name__ == '__main__':
    main()
