# -*- coding: utf-8 -*-
"""Literature for the v2 physiological landmarks (PubMed E-utilities; VACC job, no key, no e-mail).

    python -m sg.lmlit            -> <store>/literature/landmarks_pubmed.json

Two kinds of query:
  * LANDMARKS: one search per landmark (title/abstract, rodents): how many papers report it, and the five most
    relevant (PubMed's relevance order), so the table in LANDMARKS.md says how established each landmark is;
  * CITES: one search per paper cited in LANDMARKS.md (author, year, title words), so every PMID quoted there
    was returned by PubMed for that paper and is not typed from memory.
"""
import json
import os
import time

from . import cfg
from .lit import PM, _pm

ROD = '(mouse[tiab] OR mice[tiab] OR rat[tiab] OR rats[tiab] OR rodent*[tiab])'

LANDMARKS = [
    # region, landmark, PubMed term (rodent studies, title/abstract)
    ('Isocortex', 'slow oscillation / up-down states with a deep-layer polarity', '("slow oscillation"[tiab] OR "up state*"[tiab] OR "up-down"[tiab] OR "UP and DOWN"[tiab]) AND (cortex[tiab] OR cortical[tiab]) AND %s' % ROD),
    ('Isocortex', 'layer 5: dense, large, wide-spiking pyramidal units', '("layer 5"[tiab] OR "layer V"[tiab]) AND (pyramidal[tiab]) AND ("extracellular"[tiab] OR "silicon probe*"[tiab] OR Neuropixels[tiab]) AND %s' % ROD),
    ('Isocortex', 'narrow-spiking fast-spiking interneurons', '("narrow spiking"[tiab] OR "narrow-spiking"[tiab] OR "fast spiking"[tiab] OR "fast-spiking"[tiab]) AND (cortex[tiab] OR cortical[tiab]) AND (waveform*[tiab] OR "spike width"[tiab]) AND %s' % ROD),
    ('Isocortex', 'breathing-coupled delta and gamma', '(respiration[tiab] OR breathing[tiab]) AND (cortex[tiab] OR cortical[tiab]) AND (oscillation*[tiab] OR gamma[tiab] OR delta[tiab]) AND %s' % ROD),
    ('OLF', 'respiration-locked slow LFP rhythm', '("olfactory bulb"[tiab] OR piriform[tiab]) AND (respiration[tiab] OR sniff*[tiab] OR breathing[tiab]) AND ("local field potential"[tiab] OR LFP[tiab] OR rhythm[tiab] OR oscillation*[tiab]) AND %s' % ROD),
    ('OLF', 'gamma and beta bursts', '("olfactory bulb"[tiab] OR piriform[tiab]) AND (gamma[tiab] OR beta[tiab]) AND (oscillation*[tiab]) AND %s' % ROD),
    ('OLF', 'respiration-gamma phase-amplitude coupling', '(respiration[tiab] OR breathing[tiab] OR sniff*[tiab]) AND ("phase-amplitude"[tiab] OR "cross-frequency"[tiab] OR coupling[tiab]) AND gamma[tiab] AND %s' % ROD),
    ('OLF', 'dense layer II principal cells of piriform cortex', '(piriform[tiab]) AND ("layer II"[tiab] OR "layer 2"[tiab]) AND ("single unit*"[tiab] OR "extracellular"[tiab] OR "spiking"[tiab]) AND %s' % ROD),
    ('HPF', 'sharp-wave ripples in CA1 pyramidale', '(ripple*[tiab]) AND ("sharp wave*"[tiab] OR "sharp-wave*"[tiab]) AND hippocamp*[tiab] AND %s' % ROD),
    ('HPF', 'sharp-wave sink in stratum radiatum', '("sharp wave*"[tiab] OR "sharp-wave*"[tiab]) AND ("current source density"[tiab] OR CSD[tiab] OR radiatum[tiab]) AND %s' % ROD),
    ('HPF', 'dentate spikes (DS1, DS2) in the hilus', '("dentate spike*"[tiab] OR "DS1"[tiab] OR "DS2"[tiab]) AND (dentate[tiab] OR hilus[tiab] OR hilar[tiab] OR hippocamp*[tiab]) AND %s' % ROD),
    ('HPF', 'theta phase reversal and theta-gamma coupling', '(theta[tiab]) AND ("phase reversal"[tiab] OR "phase-amplitude"[tiab] OR "theta-gamma"[tiab] OR "cross-frequency"[tiab]) AND hippocamp*[tiab] AND %s' % ROD),
    ('HPF', 'complex-spike bursts of pyramidal cells', '("complex spike*"[tiab] OR "complex-spike*"[tiab] OR burst*[tiab]) AND ("pyramidal cell*"[tiab]) AND hippocamp*[tiab] AND (extracellular[tiab] OR "single unit*"[tiab] OR "place cell*"[tiab]) AND %s' % ROD),
    ('CTXsp', 'low-rate projection neurons, few fast-spiking interneurons (BLA)', '(basolateral[tiab] OR "lateral amygdala"[tiab]) AND ("projection neuron*"[tiab] OR "principal neuron*"[tiab] OR interneuron*[tiab]) AND ("firing rate*"[tiab] OR "extracellular"[tiab] OR "single unit*"[tiab]) AND %s' % ROD),
    ('CTXsp', '4 Hz and theta coupling with hippocampus and prefrontal cortex', '(amygdala[tiab]) AND (theta[tiab] OR "4 Hz"[tiab] OR "4-Hz"[tiab]) AND (synchron*[tiab] OR coherence[tiab] OR oscillation*[tiab]) AND %s' % ROD),
    ('CTXsp', 'BLA gamma bursts', '(amygdala[tiab]) AND gamma[tiab] AND (oscillation*[tiab] OR burst*[tiab]) AND %s' % ROD),
    ('CTXsp', 'claustrum slow waves', '(claustrum[tiab]) AND ("slow wave*"[tiab] OR "slow-wave*"[tiab] OR "sharp wave*"[tiab] OR oscillation*[tiab]) AND %s' % ROD),
    ('STR', 'sparse firing of spiny projection neurons', '(striatum[tiab] OR striatal[tiab]) AND ("spiny projection"[tiab] OR "medium spiny"[tiab] OR "spiny neuron*"[tiab]) AND ("firing rate*"[tiab] OR "in vivo"[tiab]) AND (extracellular[tiab] OR "single unit*"[tiab] OR "unit activity"[tiab]) AND %s' % ROD),
    ('STR', 'tonically active (cholinergic) neurons', '("tonically active"[tiab] OR TANs[tiab] OR "cholinergic interneuron*"[tiab]) AND (striatum[tiab] OR striatal[tiab]) AND (firing[tiab] OR "in vivo"[tiab])'),
    ('STR', 'fast-spiking interneurons', '("fast-spiking"[tiab] OR "fast spiking"[tiab]) AND (striatum[tiab] OR striatal[tiab]) AND ("in vivo"[tiab] OR firing[tiab]) AND %s' % ROD),
    ('STR', 'weak local LFP generators (volume conduction)', '(striatum[tiab] OR striatal[tiab]) AND ("local field potential*"[tiab] OR LFP[tiab]) AND ("volume conduct*"[tiab] OR "local origin"[tiab] OR "locally generated"[tiab] OR "current source density"[tiab])'),
    ('PAL', 'high-frequency pausers of the external globus pallidus', '("globus pallidus"[tiab] OR GPe[tiab] OR pallidal[tiab]) AND ("high-frequency"[tiab] OR "firing rate*"[tiab] OR pause*[tiab]) AND (neuron*[tiab]) AND ("in vivo"[tiab] OR awake[tiab] OR "freely moving"[tiab] OR behaving[tiab])'),
    ('PAL', 'prototypic and arkypallidal GPe cells', '(arkypallidal[tiab] OR prototypic[tiab]) AND ("globus pallidus"[tiab] OR GPe[tiab])'),
    ('PAL', 'theta-rhythmic bursting in the medial septum and diagonal band', '("medial septum"[tiab] OR "diagonal band"[tiab] OR septal[tiab]) AND theta[tiab] AND (rhythmic*[tiab] OR burst*[tiab] OR pacemaker*[tiab]) AND (neuron*[tiab] OR unit*[tiab]) AND %s' % ROD),
    ('PAL', 'basal forebrain bursting neurons', '("basal forebrain"[tiab] OR "substantia innominata"[tiab] OR "nucleus basalis"[tiab]) AND (burst*[tiab] OR "firing"[tiab]) AND ("in vivo"[tiab] OR "single unit*"[tiab] OR awake[tiab]) AND %s' % ROD),
    ('TH', 'low-threshold (T-type) bursts', '(thalam*[tiab] OR geniculate[tiab]) AND ("low-threshold"[tiab] OR "T-type"[tiab] OR "LTS"[tiab]) AND burst*[tiab]'),
    ('TH', 'spindles from the reticular nucleus', '(spindle*[tiab]) AND ("reticular nucleus"[tiab] OR "thalamic reticular"[tiab] OR TRN[tiab] OR nRT[tiab]) AND %s' % ROD),
    ('TH', 'narrowband gamma in the visual thalamus', '("narrowband gamma"[tiab] OR "narrow-band gamma"[tiab]) AND (geniculate[tiab] OR thalam*[tiab] OR LGN[tiab])'),
    ('TH', 'dense units, closed-field LFP', '(thalam*[tiab]) AND ("current source density"[tiab] OR "closed field"[tiab] OR "volume conduct*"[tiab]) AND ("local field potential*"[tiab] OR LFP[tiab])'),
    ('HY', 'theta-rhythmic cells of the supramammillary nucleus and mammillary bodies', '(supramammillary[tiab] OR mammillary[tiab] OR "posterior hypothalam*"[tiab]) AND theta[tiab] AND (rhythmic*[tiab] OR "theta-related"[tiab] OR discharge*[tiab] OR firing[tiab])'),
    ('HY', 'slow tonic firing of identified lateral hypothalamic neurons', '("lateral hypothalam*"[tiab]) AND (orexin[tiab] OR hypocretin[tiab] OR MCH[tiab] OR "melanin-concentrating"[tiab]) AND (discharge*[tiab] OR "firing"[tiab] OR "single unit*"[tiab] OR juxtacellular[tiab])'),
    ('HY', 'theta-coupled and locomotion-related hypothalamic activity', '(hypothalam*[tiab]) AND (theta[tiab]) AND (locomot*[tiab] OR "running"[tiab] OR "hippocampal theta"[tiab]) AND %s' % ROD),
    ('MB', 'dopamine neurons: slow regular pacemaking, wide spikes, bursts', '("dopamine neuron*"[tiab] OR dopaminergic[tiab]) AND ("ventral tegmental"[tiab] OR VTA[tiab] OR "substantia nigra"[tiab]) AND ("burst*"[tiab] OR pacemak*[tiab] OR "spike width"[tiab] OR "waveform"[tiab] OR "firing pattern*"[tiab])'),
    ('MB', 'substantia nigra reticulata: fast regular GABAergic firing', '("pars reticulata"[tiab] OR SNr[tiab] OR SNpr[tiab]) AND ("firing rate*"[tiab] OR "high-frequency"[tiab] OR "tonic"[tiab] OR "regular"[tiab]) AND (neuron*[tiab])'),
    ('MB', 'superior colliculus visual layers', '("superior colliculus"[tiab]) AND (superficial[tiab] OR "visual response*"[tiab] OR "receptive field*"[tiab]) AND (mouse[tiab] OR mice[tiab])'),
    ('P', 'locus coeruleus: slow regular firing, wide spikes', '("locus coeruleus"[tiab]) AND ("firing"[tiab] OR "discharge"[tiab] OR "single unit*"[tiab] OR "spike*"[tiab]) AND (awake[tiab] OR behaving[tiab] OR "in vivo"[tiab] OR unanesthetized[tiab])'),
    ('P', 'breathing-locked units of the parabrachial and Kolliker-Fuse nuclei', '(parabrachial[tiab] OR "Kolliker-Fuse"[tiab] OR "Kölliker-Fuse"[tiab] OR pontine[tiab]) AND (respirat*[tiab] OR breathing[tiab]) AND (neuron*[tiab] OR rhythm*[tiab])'),
    ('P', 'orofacial motor rhythms (whisking, licking, chewing) in brainstem premotor nuclei', '(whisking[tiab] OR licking[tiab] OR chewing[tiab] OR orofacial[tiab]) AND (brainstem[tiab] OR medulla*[tiab] OR "reticular formation"[tiab] OR pons[tiab]) AND (rhythm*[tiab]) AND %s' % ROD),
    ('MY', 'respiratory rhythm generation (preBotzinger complex)', '("pre-Botzinger"[tiab] OR "preBotzinger"[tiab] OR "pre-Bötzinger"[tiab] OR preBötC[tiab]) AND (rhythm*[tiab])'),
    ('MY', 'very regular fast firing of vestibular nucleus neurons', '("vestibular nucle*"[tiab]) AND (neuron*[tiab]) AND ("regular*"[tiab] OR "resting discharge"[tiab] OR "firing rate*"[tiab] OR "spontaneous"[tiab])'),
    ('MY', 'orofacial premotor rhythms in the intermediate reticular formation', '("intermediate reticular"[tiab] OR IRt[tiab] OR "parvicellular reticular"[tiab]) AND (whisk*[tiab] OR lick*[tiab] OR rhythm*[tiab])'),
    ('CB', 'Purkinje simple spikes: high, regular rates; complex spikes about 1 Hz', '(Purkinje[tiab]) AND ("simple spike*"[tiab]) AND ("complex spike*"[tiab]) AND ("firing rate*"[tiab] OR frequency[tiab] OR regular*[tiab])'),
    ('CB', 'Purkinje-layer fast oscillation (about 160-260 Hz)', '(cerebell*[tiab]) AND ("fast oscillation*"[tiab] OR "high-frequency oscillation*"[tiab] OR "160-260"[tiab] OR "200 Hz"[tiab])'),
    ('CB', 'granular-layer 7-25 Hz oscillations', '(cerebell*[tiab]) AND ("granule cell layer"[tiab] OR "granular layer"[tiab]) AND (oscillation*[tiab] OR rhythm*[tiab]) AND ("local field potential*"[tiab] OR LFP[tiab])'),
    ('CB', 'fast firing of cerebellar nuclei neurons', '("cerebellar nucle*"[tiab] OR "deep cerebellar"[tiab] OR "interposed"[tiab] OR "fastigial"[tiab] OR "dentate nucleus"[tiab]) AND ("firing rate*"[tiab] OR "spontaneous"[tiab]) AND ("in vivo"[tiab] OR awake[tiab] OR behaving[tiab])'),
    ('fiber tracts', 'few units; short-duration axonal waveforms', '(axonal[tiab] OR axon*[tiab]) AND ("extracellular"[tiab]) AND ("short duration"[tiab] OR "triphasic"[tiab] OR waveform*[tiab]) AND (recorded[tiab] OR recording*[tiab])'),
    ('fiber tracts', 'passive tissue: volume-conducted LFP, near-zero CSD', '("volume conduct*"[tiab]) AND ("local field potential*"[tiab] OR LFP[tiab]) AND ("current source density"[tiab] OR CSD[tiab])'),
    ('all regions', 'cell-type signatures from spike trains and waveforms across the brain', '(Neuropixels[tiab] OR "high-density"[tiab]) AND ("cell type*"[tiab] OR "cell-type*"[tiab] OR "anatomical location"[tiab]) AND ("spike train*"[tiab] OR waveform*[tiab] OR "autocorrelogram*"[tiab])'),
]

# author[au], year, title words: each must return the one paper cited in LANDMARKS.md
CITES = [
    ('Buzsaki G', 2015, ['sharp', 'ripple', 'biomarker']),
    ('Bragin A', 1995, ['dentate', 'spikes', 'hilar']),
    ('Dvorak D', 2021, ['dentate', 'spikes', 'external']),
    ('Farrell JS', 2024, ['dentate', 'spikes', 'switching']),
    ('Buzsaki G', 2002, ['theta', 'oscillations', 'hippocampus']),
    ('Sullivan D', 2011, ['sharp', 'ripples', 'gamma']),
    ('Mizuseki K', 2009, ['theta', 'temporal', 'windows']),
    ('Ranck JB', 1973, ['single', 'neurons', 'hippocampal']),
    ('Tort AB', 2010, ['phase-amplitude', 'coupling']),
    ('Royer S', 2012, ['bursts', 'place', 'inhibition']),
    ('Steriade M', 1993, ['thalamocortical', 'oscillations', 'aroused']),
    ('Steriade M', 1993, ['novel', 'slow', 'oscillation']),
    ('Lu SM', 1992, ['membrane', 'voltage', 'geniculate']),
    ('Sherman SM', 2001, ['tonic', 'burst', 'relay']),
    ('Halassa MM', 2011, ['reticular', 'bursts', 'spindles']),
    ('Fernandez LMJ', 2020, ['sleep', 'spindles', 'mechanisms']),
    ('Bereshpolova Y', 2011, ['drowsy', 'thalamocortical']),
    ('Saleem AB', 2017, ['narrowband', 'gamma']),
    ('Sakata S', 2009, ['laminar', 'auditory', 'cortex']),
    ('Senzai Y', 2019, ['layer-specific', 'visual', 'cortex']),
    ('Bartho P', 2004, ['principal', 'interneurons', 'extracellular']),
    ('Jia X', 2019, ['high-density', 'backpropagation']),
    ('Ito J', 2014, ['barrel', 'respiration']),
    ('Mitzdorf U', 1985, ['current', 'source-density']),
    ('Buzsaki G', 2012, ['origin', 'extracellular', 'fields']),
    ('Rojas-Libano D', 2014, ['olfactory', 'bulb', 'respiration']),
    ('Kay LM', 2009, ['olfactory', 'oscillations']),
    ('Neville KR', 2003, ['beta', 'gamma', 'olfactory']),
    ('Zhong W', 2017, ['gamma', 'subbands', 'entrainment']),
    ('Tort ABL', 2018, ['respiration-entrained', 'rhythms']),
    ('Bolding KA', 2017, ['odor', 'identity', 'intensity']),
    ('Likhtik E', 2006, ['basolateral', 'amygdala', 'projection']),
    ('Pare D', 2000, ['lateral', 'amygdala', 'fear']),
    ('Seidenbecher T', 2003, ['amygdalar', 'theta', 'synchronization']),
    ('Karalis N', 2016, ['4-Hz', 'prefrontal-amygdala']),
    ('Popescu AT', 2009, ['gamma', 'amygdala', 'striatum']),
    ('Narikiyo K', 2020, ['claustrum', 'slow-wave']),
    ('Berke JD', 2004, ['oscillatory', 'entrainment', 'striatal']),
    ('Aosaki T', 1994, ['tonically', 'active', 'striatum']),
    ('Mallet N', 2005, ['feedforward', 'fast-spiking', 'striatum']),
    ('Sharott A', 2009, ['striatal', 'subtypes', 'cortical']),
    ('Lalla L', 2017, ['striatal', 'theta', 'local']),
    ('DeLong MR', 1971, ['pallidal', 'neurons', 'movement']),
    ('Mallet N', 2012, ['dichotomous', 'globus', 'pallidus']),
    ('Benhamou L', 2012, ['globus', 'pallidus', 'classification']),
    ('King C', 1998, ['rhythmicity', 'medial', 'septum']),
    ('Hangya B', 2015, ['cholinergic', 'reinforcement']),
    ('Kocsis B', 1994, ['supramammillary', 'mammillary', 'theta']),
    ('Bland BH', 1995, ['theta-related', 'caudal', 'diencephalon']),
    ('Bland BH', 2001, ['theta', 'synchrony', 'sensorimotor']),
    ('Lee MG', 2005, ['orexin', 'hypocretin', 'discharge']),
    ('Hassani OK', 2009, ['melanin-concentrating', 'orexin', 'reciprocal']),
    ('Grace AA', 1984, ['nigral', 'dopamine', 'single']),
    ('Ungless MA', 2012, ['physiologically', 'identifying', 'dopamine']),
    ('Cohen JY', 2012, ['neuron-type-specific', 'ventral', 'tegmental']),
    ('Deniau JM', 2007, ['pars', 'reticulata', 'window']),
    ('Wang L', 2010, ['superficial', 'superior', 'colliculus']),
    ('Ito S', 2017, ['superior', 'colliculus', 'locomotion']),
    ('Aston-Jones G', 1981, ['locus', 'coeruleus', 'sleep-waking']),
    ('Breton-Provencher V', 2019, ['locus', 'coeruleus', 'GABAergic']),
    ('Dutschmann M', 2012, ['pontine', 'respiratory', 'control']),
    ('Smith JC', 1991, ['pre-Botzinger', 'respiratory', 'rhythm']),
    ('Moore JD', 2013, ['orofacial', 'rhythms', 'whisking']),
    ('Beraneck M', 2007, ['vestibular', 'nuclei', 'alert', 'mouse']),
    ('du Lac S', 1995, ['medial', 'vestibular', 'temporal']),
    ('Thach WT', 1968, ['Purkinje', 'nuclear', 'alternating']),
    ('Zhou H', 2014, ['cerebellar', 'modules', 'frequencies']),
    ('Van Dijck G', 2013, ['cerebellar', 'cortical', 'neurones', 'species']),
    ('de Solages C', 2008, ['high-frequency', 'purkinje', 'synchrony']),
    ('Hartmann MJ', 1998, ['oscillatory', 'cerebellar', 'hemispheres']),
    ('Courtemanche R', 2002, ['local', 'field', 'cerebellar']),
    ('Robbins AA', 2013, ['short', 'duration', 'axonal']),
    ('Petersen PC', 2021, ['CellExplorer']),
    ('Steinmetz NA', 2019, ['distributed', 'coding', 'choice']),
    ('Siegle JH', 2021, ['survey', 'spiking', 'hierarchy']),
    ('Tolossa GB', 2024, ['anatomy', 'spike', 'trains']),
    ('Tolossa GB', 2025, ['anatomy', 'spike', 'trains']),
    ('Beau M', 2025, ['cell', 'types', 'species']),
    ('International Brain Laboratory', 2025, ['brain-wide', 'map']),
]


def esearch(term, n=5, sort='relevance'):
    r = _pm(PM + 'esearch.fcgi', {'db': 'pubmed', 'term': term, 'retmax': n, 'retmode': 'json', 'sort': sort,
                                   'tool': 'sexton-global'}).json()['esearchresult']
    return int(r.get('count', 0)), list(r.get('idlist', []))


def esummary(ids):
    if not ids:
        return {}
    r = _pm(PM + 'esummary.fcgi', {'db': 'pubmed', 'id': ','.join(ids), 'retmode': 'json',
                                    'tool': 'sexton-global'}).json().get('result', {})
    out = {}
    for i in ids:
        d = r.get(i, {})
        au = d.get('authors') or []
        out[i] = {'pmid': i, 'title': d.get('title'), 'journal': d.get('fulljournalname') or d.get('source'),
                  'year': (d.get('pubdate') or '')[:4], 'first_author': au[0]['name'] if au else None,
                  'n_authors': len(au), 'volume': d.get('volume'), 'pages': d.get('pages'),
                  'doi': next((x['value'] for x in d.get('articleids', []) if x.get('idtype') == 'doi'), None)}
    return out


def main():
    cfg.ensure()
    os.makedirs(cfg.LIT, exist_ok=True)
    t0 = time.time()
    lm_out = []
    for region, name, term in LANDMARKS:
        n, ids = esearch(term, 5)
        lm_out.append({'region': region, 'landmark': name, 'term': term, 'count': n,
                       'top': list(esummary(ids).values())})
        print(region, '|', name, '|', n, flush=True)
    cites = []
    for au, yr, words in CITES:
        if au == 'International Brain Laboratory':
            term = '"International Brain Laboratory"[cn] AND %d[dp] AND %s' % (yr, ' AND '.join('%s[ti]' % w for w in words))
        else:
            term = '%s[au] AND %d[dp] AND %s' % (au, yr, ' AND '.join('%s[ti]' % w for w in words))
        n, ids = esearch(term, 3)
        cites.append({'author': au, 'year': yr, 'words': words, 'term': term, 'count': n,
                      'hits': list(esummary(ids).values())})
        print('cite', au, yr, n, ids, flush=True)
    out = {'made': time.strftime('%Y-%m-%d %H:%M'), 'seconds': round(time.time() - t0), 'landmarks': lm_out,
           'cites': cites}
    p = os.path.join(cfg.LIT, 'landmarks_pubmed.json')
    cfg.atomic_json(p, out)
    print('wrote', p, flush=True)


if __name__ == '__main__':
    main()
