# -*- coding: utf-8 -*-
"""Probe orientations as labs report them: insertion angles from the methods of open-access papers (VACC job).

    python -m sg.litft harvest      # -> <store>/literature/orientations_ft.jsonl + orientations_ft_summary.json

Abstracts rarely give insertion angles; methods sections do. This searches PubMed Central's open-access subset
(full text) for mouse papers with high-density or silicon probes that mention an angle, streams each article's
XML, keeps only the methods sentences that tie an angle to a probe insertion, and stores those sentences with
the angle values, the target regions they name (the region groups of sg.lit) and any stereotaxic coordinates.
Nothing else from the articles is kept. NCBI E-utilities without a key (3 requests a second), no e-mail.
"""
import json
import os
import re
import sys
import time
from collections import Counter, defaultdict

from . import cfg
from .lit import PM, REGIONS, _pm

TERM = ('(Neuropixels[All Fields] OR "silicon probe"[All Fields] OR "silicon probes"[All Fields] OR '
        '"multi-shank"[All Fields] OR "laminar probe"[All Fields] OR "linear probe"[All Fields] OR '
        '"multisite"[All Fields] OR "NeuroNexus"[All Fields] OR "Cambridge NeuroTech"[All Fields]) AND '
        '(mouse[All Fields] OR mice[All Fields]) AND (angle[All Fields] OR angled[All Fields] OR tilted[All Fields] '
        'OR degrees[All Fields]) AND "open access"[filter]')

RX_ANGLE = re.compile(r'(\d{1,2}(?:\.\d)?)\s*(?:°|º|˚|degrees?|deg\b)', re.I)
RX_INSERT = re.compile(r'insert|penetrat|lowered|advanced|implant|angle|tilt|trajector|approach', re.I)
RX_PROBE = re.compile(r'probe|electrode|shank|neuropixels|array|tetrode', re.I)
RX_NOT = re.compile(r'head[- ]?fix|heat|°C|celsius|rotation of the|visual angle|degrees of visual|deg/s|°/s|'
                    r'azimuth of the stim|grating|phase of|degrees of freedom', re.I)
RX_COORD = re.compile(r'(AP|ML|DV|anteroposterior|mediolateral|dorsoventral)[^.;]{0,25}?[-−–+]?\d+(?:\.\d+)?\s*mm',
                      re.I)
RX_PLANE = re.compile(r'coronal|sagittal|horizontal|rostro-?caudal|medio-?lateral|posterior(?:ly)?|anterior(?:ly)?|'
                      r'lateral(?:ly)?|medial(?:ly)?|vertical|perpendicular|from the midline', re.I)


def _txt(e):
    return ' '.join(''.join(e.itertext()).split()) if e is not None else ''


def search():
    out = []
    lo, hi = 2010, 2027
    for yr in range(lo, hi + 1):  # by year: esearch hands out at most 9,999 ids
        r = _pm(PM + 'esearch.fcgi', {'db': 'pmc', 'term': TERM, 'retmax': 9999, 'retmode': 'json',
                                       'datetype': 'pdat', 'mindate': str(yr), 'maxdate': str(yr),
                                       'tool': 'sexton-global'}).json()['esearchresult']
        ids = r.get('idlist', [])
        out += ids
        print('year', yr, 'count', r.get('count'), 'ids', len(ids), flush=True)
    return sorted(set(out), key=int)


def sentences_of(art):
    """Methods sentences (whole body if no methods section) of one JATS article."""
    body = art.find('body')
    if body is None:
        return []
    secs = [s for s in body.iter('sec') if re.search(r'method|procedure|surgery|electrophysiolog|recording',
                                                       _txt(s.find('title')), re.I)]
    blocks = secs or [body]
    out = []
    for b in blocks:
        for p in b.iter('p'):
            out += re.split(r'(?<=[.;])\s+(?=[A-Z(])', _txt(p))
    return out


def harvest():
    import xml.etree.ElementTree as ET
    ids = search()
    print('articles', len(ids), flush=True)
    rx_reg = {k: re.compile('|'.join(r'\b%s\b' % re.escape(x.strip('"')) for x in syn), re.I)
              for k, _, syn in REGIONS}
    p = os.path.join(cfg.LIT, 'orientations_ft.jsonl')
    n_art = n_hit = 0
    with open(p + '.tmp', 'w') as f:
        for i in range(0, len(ids), 20):
            try:
                x = _pm(PM + 'efetch.fcgi', {'db': 'pmc', 'id': ','.join(ids[i:i + 20]), 'retmode': 'xml',
                                              'tool': 'sexton-global'}, post=True).content
                root = ET.fromstring(x)
            except Exception as e:  # noqa: BLE001
                print('batch failed', i, e, flush=True)
                continue
            for art in root.iter('article'):
                n_art += 1
                meta = art.find('front/article-meta')
                aid = {e.get('pub-id-type'): e.text for e in meta.findall('article-id')} if meta is not None else {}
                title = _txt(meta.find('title-group/article-title')) if meta is not None else ''
                yr = meta.findtext('pub-date/year') if meta is not None else None
                hits = []
                for s in sentences_of(art):
                    if len(s) > 900 or not RX_ANGLE.search(s) or not RX_INSERT.search(s) or not RX_PROBE.search(s):
                        continue
                    if RX_NOT.search(s):
                        continue
                    angles = [float(a) for a in RX_ANGLE.findall(s) if float(a) <= 90]
                    if not angles:
                        continue
                    hits.append({'s': s, 'angles': angles,
                                 'regions': [k for k, rx in rx_reg.items() if rx.search(s)],
                                 'coords': [m.group(0) for m in RX_COORD.finditer(s)][:6],
                                 'plane_words': sorted({m.group(0).lower() for m in RX_PLANE.finditer(s)})})
                if hits:
                    n_hit += 1
                    f.write(json.dumps({'pmcid': aid.get('pmc') or aid.get('pmcid'), 'pmid': aid.get('pmid'),
                                        'doi': aid.get('doi'), 'title': title, 'year': yr, 'sentences': hits[:12]})
                            + '\n')
            if (i // 20) % 25 == 0:
                print('fetched', min(i + 20, len(ids)), 'of', len(ids), 'articles with angles', n_hit, flush=True)
    os.replace(p + '.tmp', p)
    summarize()
    print('articles read', n_art, 'with insertion angles', n_hit, flush=True)


def summarize():
    recs = [json.loads(ln) for ln in open(os.path.join(cfg.LIT, 'orientations_ft.jsonl'))]
    ang = Counter()
    by_reg = defaultdict(Counter)
    planes = Counter()
    for r in recs:
        seen = set()
        for h in r['sentences']:
            for a in h['angles']:
                b = int(round(a / 5.0) * 5)
                if (b, None) not in seen:
                    ang[b] += 1
                    seen.add((b, None))
                for g in h['regions']:
                    if (b, g) not in seen:
                        by_reg[g][b] += 1
                        seen.add((b, g))
            for w in h['plane_words']:
                planes[w] += 1
    out = {'articles_with_angles': len(recs),
           'angle_mentions_by_5deg_articles': {str(k): v for k, v in sorted(ang.items())},
           'by_region_group': {g: {str(k): v for k, v in sorted(c.items())} for g, c in
                               sorted(by_reg.items(), key=lambda kv: -sum(kv[1].values()))},
           'plane_words': dict(planes.most_common(30))}
    cfg.atomic_json(os.path.join(cfg.LIT, 'orientations_ft_summary.json'), out)
    print(json.dumps({k: out[k] for k in ('articles_with_angles', 'angle_mentions_by_5deg_articles')}), flush=True)


if __name__ == '__main__':
    {'harvest': harvest, 'summarize': summarize}[sys.argv[1]]()
