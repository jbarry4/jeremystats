# -*- coding: utf-8 -*-
"""Literature harvest for Sexton Global (VACC job; Europe PMC REST, no account, generic client name).

    python -m sg.lit harvest            # every query below -> <store>/literature/records.jsonl + queries.json
    python -m sg.lit summarize          # tables: region x topic counts, top-cited per region, datasets, methods

Europe PMC indexes PubMed, PubMed Central and preprints (bioRxiv, medRxiv). Each query is run on titles and
abstracts only. Records keep metadata and the abstract; full texts are not stored (streamed only when a
curated fact is checked). Every record carries the query groups that found it.
"""
import json
import os
import re
import sys
import time
from collections import Counter, defaultdict

import requests

from . import cfg

API = 'https://www.ebi.ac.uk/europepmc/webservices/rest/search'
MOUSE = '(mouse OR mice OR murine)'
RODENT = '(mouse OR mice OR murine OR rat OR rats OR rodent OR rodents)'
EPHYS = ('("local field potential" OR LFP OR "current source density" OR CSD OR oscillation OR oscillations OR '
         'oscillatory OR rhythm OR "firing rate" OR "firing pattern" OR "spike waveform" OR "extracellular recording" '
         'OR "extracellular recordings" OR "single-unit" OR "single unit" OR "multi-unit" OR "multiunit" OR '
         'Neuropixels OR "silicon probe" OR "laminar probe" OR "tetrode" OR electrophysiolog*)')

# region groups: (key, division, synonyms). Synonyms are OR-ed inside TITLE/ABSTRACT.
REGIONS = [
    ('visual_cortex', 'Isocortex', ['"visual cortex"', 'V1', 'VISp', '"higher visual area"', '"higher visual areas"']),
    ('somatosensory_cortex', 'Isocortex', ['"somatosensory cortex"', '"barrel cortex"', 'S1', '"barrel field"']),
    ('motor_cortex', 'Isocortex', ['"motor cortex"', 'M1', 'M2', 'ALM', '"secondary motor"']),
    ('auditory_cortex', 'Isocortex', ['"auditory cortex"', 'A1']),
    ('prefrontal_cortex', 'Isocortex', ['"prefrontal cortex"', 'mPFC', 'prelimbic', 'infralimbic',
                                         '"anterior cingulate"']),
    ('orbitofrontal_cortex', 'Isocortex', ['"orbitofrontal cortex"', 'OFC']),
    ('insular_cortex', 'Isocortex', ['"insular cortex"', 'insula']),
    ('retrosplenial_cortex', 'Isocortex', ['"retrosplenial cortex"', 'RSC']),
    ('parietal_cortex', 'Isocortex', ['"posterior parietal cortex"', 'PPC', '"parietal cortex"']),
    ('perirhinal_ectorhinal', 'Isocortex', ['"perirhinal cortex"', '"ectorhinal cortex"', '"temporal association"']),
    ('cortical_layers', 'Isocortex', ['"cortical layer"', '"cortical layers"', '"layer 5"', '"layer 2/3"',
                                      '"layer 4"', '"layer 6"', 'laminar']),
    ('olfactory_bulb', 'OLF', ['"olfactory bulb"']),
    ('piriform_cortex', 'OLF', ['"piriform cortex"', '"olfactory cortex"']),
    ('olfactory_other', 'OLF', ['"anterior olfactory nucleus"', '"olfactory tubercle"', '"cortical amygdala"']),
    ('hippocampus_ca1', 'HPF', ['CA1', '"hippocampal CA1"']),
    ('hippocampus_ca3_ca2', 'HPF', ['CA3', '"area CA2"', '"CA2 region"', '"CA2 pyramidal"', '"hippocampal CA2"']),
    ('dentate_gyrus', 'HPF', ['"dentate gyrus"', 'hilus', '"dentate spike"', '"dentate spikes"']),
    ('hippocampus', 'HPF', ['hippocampus', 'hippocampal']),
    ('subiculum', 'HPF', ['subiculum', 'presubiculum', 'postsubiculum', 'parasubiculum']),
    ('entorhinal_cortex', 'HPF', ['"entorhinal cortex"', 'MEC', 'LEC']),
    ('claustrum_endopiriform', 'CTXsp', ['claustrum', 'endopiriform']),
    ('amygdala_bla', 'CTXsp', ['"basolateral amygdala"', 'BLA', '"lateral amygdala"', '"basomedial amygdala"']),
    ('amygdala_central_medial', 'STR', ['"central amygdala"', 'CeA', '"medial amygdala"']),
    ('dorsal_striatum', 'STR', ['"dorsal striatum"', 'striatum', 'caudoputamen', '"caudate putamen"',
                                '"striatal"']),
    ('nucleus_accumbens', 'STR', ['"nucleus accumbens"', '"ventral striatum"', 'NAc']),
    ('lateral_septum', 'STR', ['"lateral septum"', '"septal nucleus"']),
    ('globus_pallidus', 'PAL', ['"globus pallidus"', 'GPe', 'GPi', '"entopeduncular nucleus"']),
    ('medial_septum', 'PAL', ['"medial septum"', '"diagonal band"', '"basal forebrain"', '"nucleus basalis"']),
    ('bnst', 'PAL', ['"bed nucleus of the stria terminalis"', 'BNST']),
    ('lgn', 'TH', ['"lateral geniculate"', 'dLGN', 'LGN']),
    ('lateral_posterior_thalamus', 'TH', ['"lateral posterior nucleus"', 'pulvinar', '"LP thalamus"']),
    ('somatosensory_thalamus', 'TH', ['"ventral posteromedial"', '"ventral posterolateral"', 'VPM', 'VPL',
                                      '"posterior medial nucleus"', '"POm"']),
    ('auditory_thalamus', 'TH', ['"medial geniculate"', 'MGB', 'MGN']),
    ('motor_thalamus', 'TH', ['"ventral anterior"', '"ventrolateral thalamus"', '"ventromedial thalamus"',
                              '"motor thalamus"']),
    ('anterior_thalamus', 'TH', ['"anterior thalamus"', '"anterodorsal"', '"anteroventral"', '"anterior thalamic"']),
    ('mediodorsal_thalamus', 'TH', ['"mediodorsal thalamus"', '"mediodorsal nucleus"', '"MD thalamus"']),
    ('midline_intralaminar_thalamus', 'TH', ['"nucleus reuniens"', '"paraventricular thalamus"',
                                             '"intralaminar"', '"centromedian"', '"parafascicular"',
                                             '"central lateral"']),
    ('thalamic_reticular', 'TH', ['"thalamic reticular nucleus"', '"reticular thalamic nucleus"', 'TRN']),
    ('habenula', 'TH', ['habenula', 'habenular']),
    ('thalamus', 'TH', ['thalamus', 'thalamic', 'thalamocortical']),
    ('lateral_hypothalamus', 'HY', ['"lateral hypothalamus"', '"lateral hypothalamic"']),
    ('hypothalamus_nuclei', 'HY', ['"ventromedial hypothalamus"', '"arcuate nucleus"', '"paraventricular nucleus"',
                                   '"suprachiasmatic"', '"preoptic area"', '"dorsomedial hypothalamus"']),
    ('zona_incerta', 'HY', ['"zona incerta"']),
    ('mammillary', 'HY', ['"mammillary body"', '"mammillary nucleus"', '"supramammillary"']),
    ('hypothalamus', 'HY', ['hypothalamus', 'hypothalamic']),
    ('superior_colliculus', 'MB', ['"superior colliculus"']),
    ('inferior_colliculus', 'MB', ['"inferior colliculus"']),
    ('pag', 'MB', ['"periaqueductal gray"', '"periaqueductal grey"', 'PAG']),
    ('vta_snc', 'MB', ['"ventral tegmental area"', 'VTA', '"substantia nigra pars compacta"', 'SNc']),
    ('snr', 'MB', ['"substantia nigra pars reticulata"', 'SNr']),
    ('midbrain_reticular', 'MB', ['"midbrain reticular"', '"mesencephalic reticular"', '"mesencephalic locomotor"',
                                  '"cuneiform"', '"anterior pretectal"', 'pretectum', '"pretectal"']),
    ('raphe', 'MB', ['"dorsal raphe"', '"median raphe"', 'raphe']),
    ('red_nucleus_interpeduncular', 'MB', ['"red nucleus"', '"interpeduncular nucleus"']),
    ('midbrain', 'MB', ['midbrain', 'mesencephalon', 'tegmentum']),
    ('pons', 'P', ['pons', 'pontine', '"pontine nuclei"', '"pontine reticular"', '"pedunculopontine"',
                   '"laterodorsal tegmental"']),
    ('locus_coeruleus', 'P', ['"locus coeruleus"']),
    ('parabrachial', 'P', ['"parabrachial nucleus"', 'parabrachial']),
    ('medulla', 'MY', ['medulla', 'medullary', '"brainstem"', '"brain stem"']),
    ('vestibular_cochlear', 'MY', ['"vestibular nucleus"', '"vestibular nuclei"', '"cochlear nucleus"',
                                   '"cochlear nuclei"']),
    ('solitary_tract', 'MY', ['"nucleus of the solitary tract"', 'NTS', '"nucleus tractus solitarius"']),
    ('inferior_olive', 'MY', ['"inferior olive"', '"olivary"']),
    ('trigeminal_hypoglossal', 'MY', ['"trigeminal nucleus"', '"spinal trigeminal"', '"hypoglossal nucleus"',
                                      '"facial nucleus"']),
    ('cerebellar_cortex', 'CB', ['"cerebellar cortex"', '"Purkinje cell"', '"Purkinje cells"', '"granule cell layer"',
                                 '"complex spike"', '"complex spikes"', 'cerebellum', 'cerebellar']),
    ('cerebellar_nuclei', 'CB', ['"cerebellar nuclei"', '"deep cerebellar"', '"fastigial"', '"interposed nucleus"',
                                 '"dentate nucleus"']),
    ('white_matter', 'fiber tracts', ['"white matter"', '"corpus callosum"', '"internal capsule"', 'fimbria',
                                      'alveus', '"fiber tract"', '"fibre tract"']),
    ('ventricles', 'VS', ['"lateral ventricle"', '"third ventricle"', '"fourth ventricle"', '"cerebral ventricle"',
                          '"choroid plexus"', '"ependymal"']),
]

# topic families (each run once, not crossed with regions)
TA = 'TITLE_ABS:'
TOPICS = [
    # 12-25: the methods and foundation topics now also need a rodent and a brain word (the first run returned
    # cochlear implants, cardiac maps and genomics: "Pinpoint" and "HERBS" are ordinary words)
    ('methods_localization', TA + '(Neuropixels OR "silicon probe" OR "electrode array" OR "high-density probe" OR '
     '"extracellular recording" OR "extracellular recordings") AND ' + TA + '("probe track" OR "electrode track" OR '
     '"probe trajectory" OR "probe location" OR "electrode location" OR "electrode localization" OR '
     '"probe localization" OR "recording sites" OR histology OR "common coordinate framework" OR CCF OR atlas) AND '
     + TA + '(brain OR cortex OR cortical OR hippocampus OR thalamus OR striatum OR neurons) AND ' + RODENT),
    ('methods_region_decoding', TA + '("brain region" OR "brain regions" OR "brain area" OR "brain areas" OR '
     '"anatomical location" OR "anatomical locations") AND ' + TA + '(classif* OR decod* OR predict*) AND ' + TA +
     '(Neuropixels OR "silicon probe" OR "extracellular" OR "single-unit" OR "single unit" OR "multi-unit" OR '
     '"local field potential" OR "spike waveform" OR "spike waveforms") AND ' + RODENT),
    ('methods_track_tools', TA + '("SHARP-Track" OR "AP_histology" OR brainreg OR "brainglobe" OR "probe alignment" OR '
     '"ephys alignment" OR "electrophysiological alignment" OR "DiI track" OR "DiI tracks" OR "track reconstruction" '
     'OR "probe track" OR "probe tracks" OR "electrode track" OR "electrode tracks") AND ' + TA + '(Neuropixels OR '
     '"silicon probe" OR electrode OR electrodes OR probe OR probes) AND ' + TA + '(brain OR mouse OR mice OR rat OR '
     'rats)'),
    # 12-25: the first version (any probe, any tissue) returned cochlear implants and ultrasound; now brain only
    ('orientation_insertion', TA + '(Neuropixels OR "silicon probe" OR "laminar probe" OR "multi-shank" OR '
     '"multishank" OR tetrode OR "recording electrode" OR "electrode array" OR "probe") AND ' + TA +
     '("insertion angle" OR "insertion angles" OR "angled insertion" OR "oblique insertion" OR "insertion trajectory" '
     'OR "insertion trajectories" OR "angle of insertion" OR "angled" OR "tilted" OR "horizontal insertion" OR '
     '"coronal angle" OR "sagittal angle" OR "trajectory" OR "trajectories" OR "penetration angle" OR '
     '"penetrations") AND ' + TA + '(brain OR cortex OR cortical OR hippocampus OR hippocampal OR thalamus OR '
     'striatum OR midbrain OR cerebellum OR neurons OR neuronal) AND (mouse OR mice OR rat OR rats OR rodent)'),
    ('probe_tracks_histology', TA + '(Neuropixels OR "silicon probe" OR "electrode track" OR "probe track" OR '
     '"recording sites") AND ' + TA + '(DiI OR "lesion" OR "histological reconstruction" OR "track reconstruction" OR '
     '"registered to the Allen" OR "Allen Common Coordinate Framework" OR "Allen CCF" OR "CCFv3" OR "light-sheet" OR '
     '"serial section") AND (mouse OR mice)'),
    ('brainwide_datasets', TA + '(Neuropixels OR "silicon probe") AND ' + TA + '(brain-wide OR brainwide OR "across the brain" OR '
     '"many brain regions" OR "multiple brain regions" OR "large-scale") AND ' + MOUSE),
    ('open_data', TA + '(Neuropixels OR "silicon probe") AND (DANDI OR figshare OR Zenodo OR '
     '"open data" OR "data release" OR "publicly available" OR "data availability") AND ' + MOUSE),
    ('lfp_volume_conduction', TA + '("local field potential" OR LFP) AND ' + TA + '("volume conduction" OR "volume-conducted" OR '
     '"current source density" OR "spatial reach" OR "laminar profile")'),
    ('cell_type_waveforms', TA + '("fast-spiking" OR "narrow-spiking" OR "spike width" OR "waveform duration" OR '
     '"trough-to-peak") AND ' + TA + '(cortex OR striatum OR thalamus OR cerebellum OR hippocampus) AND ' + MOUSE),
    ('foundation_ephys', TA + '("foundation model" OR "self-supervised" OR "contrastive learning" OR "transformer") AND '
     + TA + '(Neuropixels OR "spiking activity" OR "extracellular" OR "local field potential" OR '
     '"neural recordings" OR "electrophysiological recordings") AND ' + TA + '(brain OR neurons OR neuronal OR '
     'cortex)'),
]


def _field(terms):
    return 'TITLE_ABS:(%s)' % ' OR '.join(terms)


def region_query(syn):
    return '%s AND %s AND TITLE_ABS:%s' % (_field(syn), MOUSE, EPHYS)


def _get(params, tries=6):
    s = requests.Session()
    s.headers['User-Agent'] = cfg.UA
    for i in range(tries):
        try:
            r = s.get(API, params=params, timeout=120)
            if r.status_code == 200:
                return r.json()
        except requests.RequestException:
            pass
        time.sleep(3 * (i + 1))
    raise RuntimeError('Europe PMC failed: %s' % params.get('query', '')[:120])


OA_API = 'https://api.openalex.org/works'
OA_SELECT = ('id,doi,ids,title,publication_year,primary_location,authorships,cited_by_count,open_access,type,'
             'keywords,abstract_inverted_index,best_oa_location')
_WILD = {'electrophysiolog*': '(electrophysiology OR electrophysiological)',
         '"electrophysiolog*"': '(electrophysiology OR electrophysiological)',
         'classif*': '(classification OR classifier OR classify)', 'decod*': '(decoding OR decode OR decoder)',
         'predict*': '(prediction OR predict OR predicting)'}


def to_openalex(q):
    """Europe PMC query -> OpenAlex title_and_abstract.search value (same words, same Boolean shape)."""
    q = q.replace('TITLE_ABS:', '')
    for k in sorted(_WILD, key=len, reverse=True):
        q = q.replace(k, _WILD[k])
    # bare hyphenated words become phrases; commas would split OpenAlex filters
    out, inq = [], False
    for tok in re.split(r'(\s+|[()])', q):
        if tok.count('"') % 2:
            inq = not inq
        if not inq and '-' in tok and not tok.startswith('"'):
            tok = '"%s"' % tok
        out.append(tok)
    return ''.join(out).replace(',', ' ')


def _oa_get(params, tries=6):
    s = requests.Session()
    s.headers['User-Agent'] = cfg.UA
    last = None
    for i in range(tries):
        try:
            r = s.get(OA_API, params=params, timeout=90)
            if r.status_code == 200:
                return r.json()
            last = 'http %s %s' % (r.status_code, r.text[:300])
            if r.status_code == 400:  # a malformed query does not get better by asking again
                break
        except requests.RequestException as e:
            last = str(e)
        time.sleep(3 * (i + 1))
    raise RuntimeError('OpenAlex failed (%s): %s' % (last, params.get('filter', '')[:120]))


def run_query_oa(q, cap=25000):
    out = []
    cursor = '*'
    hits = None
    flt = 'title_and_abstract.search:' + to_openalex(q)
    while True:
        d = _oa_get({'filter': flt, 'per-page': 200, 'cursor': cursor, 'select': OA_SELECT})
        hits = (d.get('meta') or {}).get('count', hits)
        res = d.get('results', [])
        out += res
        nxt = (d.get('meta') or {}).get('next_cursor')
        if not res or not nxt or len(out) >= cap:
            break
        cursor = nxt
        time.sleep(0.15)
    return hits, out


def _abstract(inv):
    if not inv:
        return None
    pos = []
    for w, ps in inv.items():
        pos += [(p, w) for p in ps]
    return ' '.join(w for _, w in sorted(pos))


def slim_oa(r):
    ids = r.get('ids') or {}
    pl = r.get('primary_location') or {}
    src = pl.get('source') or {}
    boa = r.get('best_oa_location') or {}
    oa = r.get('open_access') or {}
    ft = [u for u in (oa.get('oa_url'), boa.get('pdf_url'), boa.get('landing_page_url')) if u]
    pmid = (ids.get('pmid') or '').rsplit('/', 1)[-1] or None
    pmcid = (ids.get('pmcid') or '').rsplit('/', 1)[-1] or None
    doi = (r.get('doi') or '').replace('https://doi.org/', '') or None
    return {'id': (r.get('id') or '').rsplit('/', 1)[-1], 'src': 'openalex', 'pmid': pmid, 'pmcid': pmcid,
            'doi': doi, 'title': r.get('title'), 'year': r.get('publication_year'),
            'journal': src.get('display_name'),
            'authors': ', '.join((a.get('author') or {}).get('display_name') or '' for a in
                                 (r.get('authorships') or [])[:30]),
            'cited': r.get('cited_by_count', 0), 'oa': 'Y' if oa.get('is_oa') else 'N', 'pubtype': r.get('type'),
            'keywords': [k.get('display_name') for k in (r.get('keywords') or [])[:20]],
            'abstract': _abstract(r.get('abstract_inverted_index')), 'fulltext': list(dict.fromkeys(ft))[:4]}


# ---- PubMed (NCBI E-utilities, no key, no e-mail: 3 requests a second) + iCite citation counts -------------
PM = 'https://eutils.ncbi.nlm.nih.gov/entrez/eutils/'
ICITE = 'https://icite.od.nih.gov/api/pubs'
_last = [0.0]


def _pm(url, data, post=False, tries=6, gap=0.4):
    s = requests.Session()
    s.headers['User-Agent'] = cfg.UA
    last = None
    for i in range(tries):
        w = _last[0] + gap - time.time()
        if w > 0:
            time.sleep(w)
        _last[0] = time.time()
        try:
            r = s.post(url, data=data, timeout=120) if post else s.get(url, params=data, timeout=120)
            if r.status_code == 200:
                return r
            last = 'http %s %s' % (r.status_code, r.text[:300])
            if r.status_code == 400 and not re.search(r'timeout|empty response|temporarily', r.text, re.I):
                break  # a malformed request; NCBI's own back-end timeouts also come back as 400 and are retried
        except requests.RequestException as e:
            last = str(e)
        time.sleep(2 * (i + 1))
    raise RuntimeError('%s failed (%s)' % (url, last))


def to_pubmed(q):
    """Europe PMC query -> PubMed term: every word or phrase searched in title/abstract. Multi-word phrases use
    adjacency ([tiab:~0]) so they do not depend on PubMed's phrase index; truncated words keep [tiab]."""
    q = q.replace('TITLE_ABS:', '')
    out = []
    for t in re.findall(r'"[^"]*"|\(|\)|[^\s()"]+', q):
        if t in ('(', ')', 'AND', 'OR', 'NOT'):
            out.append(t)
            continue
        inner = t.strip('"')
        if ' ' in inner and '*' not in inner:
            out.append('"%s"[tiab:~0]' % inner.replace('-', ' '))
        elif ' ' in inner or '-' in inner or t.startswith('"'):
            out.append('"%s"[tiab]' % inner)
        else:
            out.append('%s[tiab]' % inner)
    return re.sub(r'\(\s+', '(', re.sub(r'\s+\)', ')', ' '.join(out)))


def pm_search(term, lo=1800, hi=2030):
    """(count, pmids, warnings). PubMed hands out at most 9,999 ids per search: larger sets are split by year."""
    r = _pm(PM + 'esearch.fcgi', {'db': 'pubmed', 'term': term, 'retmax': 9999, 'retmode': 'json',
                                   'datetype': 'pdat', 'mindate': str(lo), 'maxdate': str(hi),
                                   'tool': 'sexton-global'}).json()['esearchresult']
    n = int(r.get('count', 0))
    warn = {k: r[k] for k in ('warninglist', 'errorlist') if r.get(k)}
    if n <= 9999 or hi <= lo:
        return n, list(r.get('idlist', [])), warn
    mid = (lo + hi) // 2
    n1, a, w1 = pm_search(term, lo, mid)
    n2, b, w2 = pm_search(term, mid + 1, hi)
    return n, a + b, warn or w1 or w2


def _txt(e):
    return ' '.join(''.join(e.itertext()).split()) if e is not None else None


def pm_fetch(pmids, batch=200):
    """PubMed records (title, abstract, journal, year, authors, ids, keywords, publication types)."""
    import xml.etree.ElementTree as ET
    out = {}
    for i in range(0, len(pmids), batch):
        ids = pmids[i:i + batch]
        x = _pm(PM + 'efetch.fcgi', {'db': 'pubmed', 'id': ','.join(ids), 'retmode': 'xml',
                                      'tool': 'sexton-global'}, post=True).content
        root = ET.fromstring(x)
        for art in root.iter('PubmedArticle'):
            mc = art.find('MedlineCitation')
            a = mc.find('Article')
            pmid = mc.findtext('PMID')
            abst = []
            for t in a.findall('Abstract/AbstractText'):
                lab = t.get('Label')
                s = _txt(t)
                if s:
                    abst.append('%s: %s' % (lab, s) if lab else s)
            yr = a.findtext('Journal/JournalIssue/PubDate/Year') or \
                (a.findtext('Journal/JournalIssue/PubDate/MedlineDate') or '')[:4]
            auth = []
            for au in a.findall('AuthorList/Author')[:30]:
                nm = au.findtext('CollectiveName') or ' '.join(v for v in (au.findtext('LastName'),
                                                                            au.findtext('Initials')) if v)
                if nm:
                    auth.append(nm)
            aid = {e.get('IdType'): e.text for e in art.findall('PubmedData/ArticleIdList/ArticleId')}
            out[pmid] = {'id': pmid, 'src': 'pubmed', 'pmid': pmid, 'pmcid': aid.get('pmc'), 'doi': aid.get('doi'),
                         'title': _txt(a.find('ArticleTitle')), 'year': int(yr) if yr.isdigit() else None,
                         'journal': a.findtext('Journal/Title'), 'authors': ', '.join(auth), 'cited': 0,
                         'oa': 'Y' if aid.get('pmc') else 'N',
                         'pubtype': [_txt(p) for p in a.findall('PublicationTypeList/PublicationType')],
                         'keywords': [_txt(k) for k in mc.findall('KeywordList/Keyword')][:20],
                         'abstract': ' '.join(abst) or None,
                         'fulltext': (['https://www.ncbi.nlm.nih.gov/pmc/articles/%s/' % aid['pmc']]
                                      if aid.get('pmc') else [])}
        if (i // batch) % 20 == 0:
            print('  fetched', len(out), 'of', len(pmids), flush=True)
    return out


def icite(pmids, batch=200):
    """Citation counts (NIH iCite) by PMID."""
    out = {}
    for i in range(0, len(pmids), batch):
        try:
            d = _pm(ICITE, {'pmids': ','.join(pmids[i:i + batch]), 'format': 'json'}, gap=0.2).json()
        except Exception as e:  # noqa: BLE001
            print('icite batch failed', i, e, flush=True)
            continue
        for r in d.get('data', []):
            out[str(r.get('pmid'))] = (r.get('citation_count') or 0, r.get('relative_citation_ratio'))
    return out


def harvest_pubmed():
    cfg.ensure()
    os.makedirs(cfg.LIT, exist_ok=True)
    qlog = []
    groups = defaultdict(list)
    jobs = [('region', k, div, region_query(syn)) for k, div, syn in REGIONS]
    jobs += [('topic', k, '', q) for k, q in TOPICS]
    for kind, key, div, q in jobs:
        t = time.time()
        term = to_pubmed(q)
        try:
            n, ids, warn = pm_search(term)
        except Exception as e:  # noqa: BLE001
            qlog.append({'kind': kind, 'key': key, 'division': div, 'query': q, 'source': 'pubmed', 'sent': term,
                         'error': str(e)})
            print('FAILED', key, e, flush=True)
            continue
        for p in ids:
            groups[p].append(key)
        qlog.append({'kind': kind, 'key': key, 'division': div, 'query': q, 'source': 'pubmed', 'sent': term,
                     'hits': n, 'fetched': len(ids), 'warnings': warn, 'seconds': round(time.time() - t, 1)})
        print(key, n, len(ids), round(time.time() - t), 's', ('WARN %s' % json.dumps(warn)[:300]) if warn else '',
              flush=True)
    cfg.atomic_json(os.path.join(cfg.LIT, 'queries.json'), qlog)
    pmids = sorted(groups, key=int)
    print('unique PMIDs', len(pmids), flush=True)
    recs = pm_fetch(pmids)
    cites = icite(pmids)
    p = os.path.join(cfg.LIT, 'records.jsonl')
    with open(p + '.tmp', 'w') as f:
        for pid in pmids:
            r = recs.get(pid)
            if r is None:
                continue
            c = cites.get(pid)
            if c:
                r['cited'], r['rcr'] = c
            r['groups'] = groups[pid]
            f.write(json.dumps(r) + '\n')
    os.replace(p + '.tmp', p)
    print('records', len(recs), 'with citation counts', len(cites), flush=True)


def run_query(q, cap=25000, page=200):
    """Every record of a query (pages of 200: 1,000-record 'core' pages end prematurely, seen 2026-12-24)."""
    out = []
    cursor = '*'
    hits = None
    while True:
        d = _get({'query': q, 'format': 'json', 'pageSize': page, 'cursorMark': cursor, 'resultType': 'core'})
        hits = d.get('hitCount', hits)
        res = d.get('resultList', {}).get('result', [])
        out += res
        nxt = d.get('nextCursorMark')
        if not res or not nxt or nxt == cursor or len(out) >= cap:
            break
        cursor = nxt
        time.sleep(0.2)
    return hits, out


def slim(r):
    ft = [u.get('url') for u in (r.get('fullTextUrlList') or {}).get('fullTextUrl', []) if u.get('url')]
    kws = (r.get('keywordList') or {}).get('keyword', [])
    return {'id': r.get('id'), 'src': r.get('source'), 'pmid': r.get('pmid'), 'pmcid': r.get('pmcid'),
            'doi': r.get('doi'), 'title': r.get('title'), 'year': r.get('pubYear'),
            'journal': (r.get('journalInfo') or {}).get('journal', {}).get('title') or r.get('bookOrReportDetails'),
            'authors': r.get('authorString'), 'cited': r.get('citedByCount', 0), 'oa': r.get('isOpenAccess'),
            'pubtype': (r.get('pubTypeList') or {}).get('pubType'), 'keywords': kws[:20],
            'abstract': r.get('abstractText'), 'fulltext': ft[:4]}


def harvest(src='pubmed'):
    """src pubmed (default since 2026-12-25: Europe PMC 'core' pages took over 90 s each that night, and OpenAlex
    now wants an account key, i.e. an e-mail address, to page past 200 records), epmc or openalex."""
    if src == 'pubmed':
        return harvest_pubmed()
    cfg.ensure()
    os.makedirs(cfg.LIT, exist_ok=True)
    recs = {}
    qlog = []
    jobs = [('region', k, div, region_query(syn)) for k, div, syn in REGIONS]
    jobs += [('topic', k, '', q) for k, q in TOPICS]
    for kind, key, div, q in jobs:
        t = time.time()
        try:
            hits, res = run_query_oa(q) if src == 'openalex' else run_query(q)
        except Exception as e:  # noqa: BLE001
            qlog.append({'kind': kind, 'key': key, 'division': div, 'query': q, 'source': src, 'error': str(e)})
            print('FAILED', key, e, flush=True)
            continue
        for r in res:
            s = slim_oa(r) if src == 'openalex' else slim(r)
            rid = ('doi:' + s['doi'].lower()) if s.get('doi') else '%s:%s' % (s['src'], s['id'])
            if rid not in recs:
                s['groups'] = []
                recs[rid] = s
            if key not in recs[rid]['groups']:
                recs[rid]['groups'].append(key)
        qlog.append({'kind': kind, 'key': key, 'division': div, 'query': q, 'source': src,
                     'sent': to_openalex(q) if src == 'openalex' else q, 'hits': hits, 'fetched': len(res),
                     'seconds': round(time.time() - t, 1)})
        print(key, hits, len(res), round(time.time() - t), 's', flush=True)
    p = os.path.join(cfg.LIT, 'records.jsonl')
    with open(p + '.tmp', 'w') as f:
        for r in recs.values():
            f.write(json.dumps(r) + '\n')
    os.replace(p + '.tmp', p)
    cfg.atomic_json(os.path.join(cfg.LIT, 'queries.json'), qlog)
    print('records', len(recs), flush=True)


TOPIC_TERMS = {
    'theta': r'\btheta\b', 'gamma': r'\bgamma\b', 'beta': r'\bbeta (?:band|oscillation|rhythm|power)',
    'delta_slow': r'\bdelta\b|slow oscillation|slow-wave|slow wave|up[- ]state|down[- ]state',
    'spindle': r'spindle', 'ripple': r'ripple|sharp[- ]wave', 'hfo': r'high[- ]frequency oscillation|fast ripple',
    'csd': r'current source density|\bCSD\b|sink|laminar profile|phase reversal|polarity reversal',
    'firing_rate': r'firing rate|spontaneous (?:activity|firing)|tonic(?:ally)? (?:firing|active)',
    'burst': r'\bburst', 'waveform': r'spike width|waveform|trough-to-peak|narrow[- ]spiking|fast[- ]spiking',
    'complex_spike': r'complex spike', 'volume_conduction': r'volume conduct',
    'neuropixels': r'neuropixels', 'silicon_probe': r'silicon probe|laminar probe|multi-?shank',
}


def summarize():
    recs = [json.loads(ln) for ln in open(os.path.join(cfg.LIT, 'records.jsonl'))]
    qlog = json.load(open(os.path.join(cfg.LIT, 'queries.json')))
    div_of = {k: d for k, d, _ in REGIONS}
    tab = defaultdict(Counter)
    top = defaultdict(list)
    for r in recs:
        txt = ' '.join([r.get('title') or '', r.get('abstract') or '']).lower()
        tags = [t for t, rx in TOPIC_TERMS.items() if re.search(rx, txt, re.I)]
        r['topics'] = tags
        for g in r['groups']:
            tab[g]['records'] += 1
            for t in tags:
                tab[g][t] += 1
            top[g].append(r)
    rows = []
    for k, d, _ in REGIONS:
        c = tab.get(k, Counter())
        q = next((x for x in qlog if x['key'] == k), {})
        rows.append({'group': k, 'division': d, 'hits': q.get('hits'), 'fetched': q.get('fetched'),
                     **{t: c.get(t, 0) for t in ['records'] + list(TOPIC_TERMS)}})
    for k, _ in TOPICS:
        q = next((x for x in qlog if x['key'] == k), {})
        rows.append({'group': k, 'division': 'topic', 'hits': q.get('hits'), 'fetched': q.get('fetched'),
                     'records': tab.get(k, Counter()).get('records', 0)})
    cfg.atomic_json(os.path.join(cfg.LIT, 'group_table.json'), rows)
    best = {}
    for g, lst in top.items():
        lst = sorted(lst, key=lambda r: -(r.get('cited') or 0))[:60]
        best[g] = [{k: r.get(k) for k in ('title', 'year', 'journal', 'authors', 'doi', 'pmid', 'pmcid', 'cited', 'oa',
                                          'topics')} for r in lst]
    cfg.atomic_json(os.path.join(cfg.LIT, 'top_by_group.json'), best)
    # signature sentences: a region term and a frequency, oscillation or firing statement, top-cited first
    sent = defaultdict(list)
    rx_sig = re.compile(r'(\d+(?:\.\d+)?\s*(?:-|to|–)\s*\d+(?:\.\d+)?\s*Hz|\d+(?:\.\d+)?\s*Hz|oscillat|rhythm|'
                        r'firing rate|spike width|current source density|sink|phase revers|burst)', re.I)
    for g, lst in top.items():
        syn = next((s for k, _, s in REGIONS if k == g), None)
        if not syn:
            continue
        rx_reg = re.compile('|'.join(re.escape(x.strip('"')) for x in syn), re.I)
        for r in sorted(lst, key=lambda r: -(r.get('cited') or 0))[:400]:
            for s in re.split(r'(?<=[.!?])\s+', r.get('abstract') or ''):
                if rx_reg.search(s) and rx_sig.search(s) and 40 < len(s) < 600:
                    sent[g].append({'s': re.sub('<[^>]+>', '', s), 'title': r.get('title'), 'year': r.get('year'),
                                    'doi': r.get('doi'), 'pmid': r.get('pmid'), 'cited': r.get('cited')})
                    if len(sent[g]) >= 40:
                        break
            if len(sent[g]) >= 40:
                break
    cfg.atomic_json(os.path.join(cfg.LIT, 'signature_sentences.json'), sent)
    # probe orientation: sentences that give an insertion angle, from every record (most cited first)
    rx_ang = re.compile(r'\d+(?:\.\d+)?\s*(?:°|º|degrees?|deg\b)', re.I)
    rx_ins = re.compile(r'insert|angle|trajector|tilt|oblique|penetrat|approach', re.I)
    rx_probe = re.compile(r'probe|electrode|shank|neuropixels|tetrode|silicon', re.I)
    rx_brain = re.compile(r'brain|cortex|cortical|hippocamp|thalam|striat|midbrain|cerebell|neuron|mice|mouse|\brats?\b',
                          re.I)
    ori = []
    for r in sorted(recs, key=lambda r: -(r.get('cited') or 0)):
        if not rx_brain.search(' '.join([r.get('title') or '', r.get('abstract') or ''])) or \
                re.search(r'cochlea|ultrasound|myosin|muscle fib', (r.get('title') or ''), re.I):
            continue
        for s in re.split(r'(?<=[.!?])\s+', r.get('abstract') or ''):
            if rx_ang.search(s) and rx_ins.search(s) and rx_probe.search(s) and len(s) < 700:
                ori.append({'s': s, 'title': r.get('title'), 'year': r.get('year'), 'doi': r.get('doi'),
                            'pmid': r.get('pmid'), 'cited': r.get('cited'), 'groups': r.get('groups')})
    cfg.atomic_json(os.path.join(cfg.LIT, 'orientation_sentences.json'), ori[:400])
    # datasets named in abstracts (archives and release words), for the census
    rx_ds = re.compile(r'DANDI|dandiarchive|figshare|Zenodo|GIN\b|CRCNS|OpenNeuro|Allen Brain Observatory|'
                       r'International Brain Laboratory|Brain Wide Map|openly available|publicly available|'
                       r'open dataset|data release', re.I)
    dsl = []
    for r in sorted(recs, key=lambda r: -(r.get('cited') or 0)):
        txt = ' '.join([r.get('title') or '', r.get('abstract') or ''])
        if rx_ds.search(txt) and re.search(r'neuropixels|silicon probe|extracellular|electrophysiolog', txt, re.I):
            dsl.append({'title': r.get('title'), 'year': r.get('year'), 'doi': r.get('doi'), 'pmid': r.get('pmid'),
                        'cited': r.get('cited'), 'named': sorted({m.group(0) for m in rx_ds.finditer(txt)}),
                        'groups': r.get('groups')})
    cfg.atomic_json(os.path.join(cfg.LIT, 'dataset_mentions.json'), dsl[:500])
    years = Counter(r.get('year') for r in recs if r.get('year'))
    cfg.atomic_json(os.path.join(cfg.LIT, 'overview.json'),
                    {'records': len(recs), 'with_abstract': sum(1 for r in recs if r.get('abstract')),
                     'open_access_pmc': sum(1 for r in recs if r.get('pmcid')),
                     'citations_total': int(sum(r.get('cited') or 0 for r in recs)),
                     'years': {str(k): v for k, v in sorted(years.items())},
                     'orientation_sentences': len(ori), 'dataset_mentions': len(dsl),
                     'source': sorted({r.get('src') for r in recs})})
    by_div = Counter(div_of.get(g, 'topic') for r in recs for g in set(r['groups']))
    print('records', len(recs), 'by division (records x groups):', dict(by_div), flush=True)


if __name__ == '__main__':
    {'harvest': harvest, 'summarize': summarize}[sys.argv[1]](*sys.argv[2:])
