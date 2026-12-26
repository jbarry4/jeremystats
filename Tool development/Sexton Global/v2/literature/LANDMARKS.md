# Physiological landmarks for every brain region (Sexton Global v2)

Experienced recorders rarely place a probe from spectra alone. They use landmarks: a ripple says CA1
pyramidale, a dentate spike says hilus, a burst after silence says thalamus, a fast regular cell says pallidum or
substantia nigra reticulata. v2 turns these landmarks into detectors. It runs them on every 40 um bin of every
public probe and gives their outputs to the network beside v1's pattern features. With a few thousand probes, not
millions, the network cannot rediscover these signatures alone; the literature hands them over.

## How this list was made

- **Search.** On 12-25, PubMed E-utilities were queried from the VACC (code `code/sg/lmlit.py`; results in
  `literature/landmarks_pubmed.json`). There were two kinds of query:
  - One per landmark (title and abstract, rodents). The count shows roughly how established a landmark is. These
    queries are broad, so a count is an order of magnitude, not a census.
  - One per cited paper (author, year and title words).
- **PMIDs.** Every PMID below was returned by PubMed for that paper. None was typed from memory. Several
  remembered PMIDs were wrong and were corrected by this step.
- **Not found.** Tolossa et al. ("a conserved code for anatomy", spike-train signatures of brain location) is not
  in PubMed (preprint only), so it is not cited.
- **Species.** Many classic landmark papers are in rats, cats or monkeys. The detectors use the signature and let
  the network learn how strongly it holds in head-fixed mice.

## The detectors (what v2 computes per 40 um bin)

**LF band:** 6 windows of 30 s per probe, against v1's 8 windows of 8 s. Events that appear on most of the shank
at once are treated as artifacts (licks, chewing, movement) and dropped.

| Feature | What it measures |
|---|---|
| `lm_rip_rate` | Ripples per minute. The 130-230 Hz envelope of the local signal must pass 6 robust SD, last 20-250 ms, and not appear on most of the shank at once. |
| `lm_rip_kurt` | Kurtosis of that envelope. Brief bursts score high; a steady fast oscillation scores low. |
| `lm_sw_trig`, `lm_sw_csd` | The 1-30 Hz LFP and CSD at each bin, averaged at the ripples of the probe's best ripple bin. This is the sharp-wave profile. |
| `lm_pos_rate`, `lm_neg_rate` | Large brief positive or negative LFP transients per minute (1-100 Hz, above 5 robust SD, half width 3-30 ms). |
| `lm_ds_trig`, `lm_ds_csd` | The LFP and CSD at each bin, averaged at the positive transients of the best bin. This is the dentate-spike profile, with its reversal and sinks. |
| `lm_spin_rate` | Spindles per minute: 9-16 Hz bursts of the local signal, 0.4-3 s long. |
| `lm_pac_theta` | Theta (5-10 Hz) phase to 30-90 Hz amplitude coupling (Tort modulation index, log10). |
| `lm_pac_resp` | 1-4 Hz phase (breathing band) to 40-90 Hz amplitude coupling. |
| `lm_gam_kurt`, `lm_beta_kurt` | Burstiness of the 40-95 Hz and 15-35 Hz envelopes. |
| `lm_skew_raw`, `lm_skew_loc` | Skewness of the 1-40 Hz LFP, raw and local. Dentate spikes skew it positive; sharp waves in radiatum skew it negative. |
| `lm_lowpk_f`, `lm_lowpk_q` | Frequency and prominence of the largest f x P(f) peak between 1.5 and 12 Hz. Breathing sits at 2-5 Hz; theta at 6-9 Hz. |

**Published spike sorts:** units within 60 um of the bin centre; good units only; spike times from 300 to 1,200 s
of the session. The sorts come from IBL (pykilosort), Allen Visual Coding, Visual Behavior and OpenScope.
Steinmetz, SHIELD and the PFC map have none wired, so these features are missing there.

| Feature | What it measures |
|---|---|
| `lm_u_n` | Unit count. |
| `lm_u_rate` | Median log rate. |
| `lm_u_fast`, `lm_u_slow` | Share of units above 20 Hz and below 1 Hz. |
| `lm_u_width`, `lm_u_narrow` | Median trough-to-peak width, and the share of units under 0.4 ms. |
| `lm_u_amp` | Median amplitude. |
| `lm_u_cv2` | Median CV2 (local irregularity of firing). |
| `lm_u_burst` | Share of ISIs under 6 ms. |
| `lm_u_lts` | Low-threshold burst index: ISI of 4 ms or less after at least 100 ms of silence. |
| `lm_u_theta` | Theta rhythmicity of the autocorrelogram. |
| `lm_u_regfast` | Share of units above 20 Hz with CV2 under 0.5. |
| `lm_u_resp` | Rhythmicity of the autocorrelogram at 2.5-5 Hz (breathing). |

Region labels stored in the sorts' own tables are never read.

## Landmarks by region

The PubMed column is the number of rodent title/abstract hits for the landmark's query (12-25). Each row lists the
v2 detectors that carry the landmark.

### Isocortex (well recorded)

| Landmark | Signature | v2 detectors | References (PMID) | PubMed |
|---|---|---|---|---|
| Slow oscillation / up-down states | 0.5-2 Hz waves with a polarity that reverses between superficial and deep layers; strongest in quiet wakefulness | `lm_skew_raw`, `lm_skew_loc`, v1 1-3 Hz power and correlations | Steriade 1993 J Neurosci (8340806); Sakata & Harris 2009 Neuron (19914188) | 365 |
| Layer 5 | The densest band of large, wide-spiking pyramidal units below the layer 4 sink | `lm_u_n`, `lm_u_amp`, `lm_u_width` | Senzai 2019 Neuron (30635232); Jia 2019 J Neurophysiol (30840526); Mitzdorf 1985 Physiol Rev (3880898) | 105 |
| Fast-spiking interneurons | A minority of narrow (under about 0.4 ms), fast units among wide regular-spiking cells | `lm_u_narrow`, `lm_u_fast` | Barthó 2004 J Neurophysiol (15056678) | 25 |
| Breathing-coupled delta and gamma | Cortical delta and gamma follow respiration in awake mice | `lm_pac_resp`, `lm_lowpk_f` | Ito 2014 Nat Commun (24686563); Tort 2018 Trends Neurosci (29429805); Tort 2018 Sci Rep (29691421) | 114 |

### Olfactory areas, OLF (sparse)

| Landmark | Signature | v2 detectors | References (PMID) | PubMed |
|---|---|---|---|---|
| Respiration-locked slow rhythm | The olfactory bulb and piriform LFP follow every breath (2-12 Hz) | `lm_lowpk_f`, `lm_lowpk_q` | Rojas-Líbano 2014 Front Behav Neurosci (24966821); Tort 2018 Sci Rep (29691421) | 88 |
| Gamma and beta bursts | 40-100 Hz gamma on each inhalation; 15-35 Hz beta | `lm_gam_kurt`, `lm_beta_kurt` | Kay 2009 Trends Neurosci (19243843); Neville & Haberly 2003 J Neurophysiol (12917385) | 129 |
| Breathing-gamma coupling | Gamma amplitude locked to the respiratory phase | `lm_pac_resp` | Zhong 2017 PNAS (28396398) | 40 |
| Layer II of piriform cortex | A dense band of principal cells with low spontaneous rates and breathing-locked firing | `lm_u_n`, `lm_u_rate`, `lm_u_resp` | Bolding & Franks 2017 eLife (28379135) | 20 |

### Hippocampal formation, HPF (well recorded)

| Landmark | Signature | v2 detectors | References (PMID) | PubMed |
|---|---|---|---|---|
| Sharp-wave ripples | 130-230 Hz ripples in CA1 pyramidale, at rest and during pauses | `lm_rip_rate`, `lm_rip_kurt` | Buzsáki 2015 Hippocampus (26135716); Sullivan 2011 J Neurosci (21653864) | 554 |
| Sharp wave in radiatum | A large negative wave with a current sink in stratum radiatum at each ripple; reverses at pyramidale | `lm_sw_trig`, `lm_sw_csd` | Buzsáki 2015 (26135716); Buzsáki 2012 Nat Rev Neurosci (22595786) | 34 |
| Dentate spikes, DS1 and DS2 | Large positive spikes in the hilus; they reverse in the molecular layer, with sinks in the outer (DS1) or middle (DS2) third | `lm_pos_rate`, `lm_neg_rate`, `lm_ds_trig`, `lm_ds_csd`, `lm_skew_raw` | Bragin 1995 J Neurophysiol (7643175); Dvorak 2021 Cell Rep (34348165); Farrell 2024 Nature (38480889) | 33 |
| Theta phase reversal and theta-gamma coupling | Theta reverses between CA1 pyramidale and the fissure; gamma amplitude nests in theta phase | v1 `lf_theta_rev_*`, `lm_pac_theta`, `lm_lowpk_f` | Buzsáki 2002 Neuron (11832222); Mizuseki 2009 Neuron (19874793); Tort 2010 J Neurophysiol (20463205) | 283 |
| Complex-spike bursts | Pyramidal cells fire bursts at 3-8 ms intervals; interneurons are theta-rhythmic | `lm_u_burst`, `lm_u_theta` | Ranck 1973 Exp Neurol (4355646); Royer 2012 Nat Neurosci (22446878) | 132 |

### Cortical subplate, CTXsp: basolateral and lateral amygdala, claustrum, endopiriform (sparse)

| Landmark | Signature | v2 detectors | References (PMID) | PubMed |
|---|---|---|---|---|
| Quiet projection neurons | Principal cells fire well under 1 Hz; a minority of fast-spiking interneurons | `lm_u_slow`, `lm_u_rate`, `lm_u_narrow` | Likhtik 2006 J Neurophysiol (17110739); Paré & Collins 2000 J Neurosci (10729351) | 53 |
| 4 Hz and theta coupling | A breathing-related 4 Hz rhythm shared with prefrontal cortex; theta synchronized with the hippocampus | `lm_lowpk_f`, `lm_pac_theta`, `lm_pac_resp` | Karalis 2016 Nat Neurosci (26878674); Seidenbecher 2003 Science (12907806) | 141 |
| Gamma bursts | Basolateral gamma (35-45 Hz) bursts, coherent with striatum | `lm_gam_kurt` | Popescu 2009 Nat Neurosci (19430471) | 98 |
| Claustrum slow waves | The claustrum leads cortical slow waves | `lm_neg_rate`, `lm_skew_raw` | Narikiyo 2020 Nat Neurosci (32393895) | 7 |

### Striatum, STR (well recorded; in the Allen tree it also holds the lateral septum and central amygdala)

| Landmark | Signature | v2 detectors | References (PMID) | PubMed |
|---|---|---|---|---|
| Sparse spiny projection neurons | Most units fire below 1 Hz, in brief episodes | `lm_u_slow`, `lm_u_rate` | Berke 2004 Neuron (15363398); Sharott 2009 J Neurosci (19357282) | 49 |
| Tonically active neurons | Cholinergic interneurons fire tonically at about 3-10 Hz, with wide spikes and long after-hyperpolarizations | `lm_u_width`, `lm_u_cv2` | Aosaki 1994 J Neurosci (8207500) | 278 |
| Fast-spiking interneurons | Narrow, fast units that fire before projection neurons | `lm_u_narrow`, `lm_u_fast` | Mallet 2005 J Neurosci (15829638) | 63 |
| Weak local generators | Striatal theta and gamma are largely volume conducted (from hippocampus and piriform), so the local and CSD signals are small next to the raw LFP; internal-capsule bundles leave unit-free stretches | v1 raw versus local and CSD powers, `lm_pac_theta`, `lm_u_n` | Lalla 2017 eNeuro (28966971); Carmichael 2017 J Neurosci (28716962) | 6 |

### Pallidum, PAL: external globus pallidus, medial septum and diagonal band, basal forebrain (sparse)

| Landmark | Signature | v2 detectors | References (PMID) | PubMed |
|---|---|---|---|---|
| High-frequency pausers | Globus pallidus neurons fire tonically at 30-80 Hz with brief pauses | `lm_u_rate`, `lm_u_fast`, `lm_u_regfast` | DeLong 1971 J Neurophysiol (4997823); Benhamou 2012 PLoS One (23028997) | 127 |
| Prototypic and arkypallidal cells | Two GPe classes with different rates and phase preferences | `lm_u_rate`, `lm_u_cv2` | Mallet 2012 Neuron (22726837); Abdi 2015 J Neurosci (25926446) | 55 |
| Theta-rhythmic septal cells | Medial septum and diagonal band neurons fire rhythmic bursts at theta | `lm_u_theta`, `lm_u_burst` | King 1998 Eur J Neurosci (9749709) | 105 |
| Basal forebrain bursting cells | Cholinergic and GABAergic basal forebrain neurons burst briefly on reinforcement | `lm_u_burst`, `lm_u_rate` | Hangya 2015 Cell (26317475) | 42 |

### Thalamus, TH (well recorded)

| Landmark | Signature | v2 detectors | References (PMID) | PubMed |
|---|---|---|---|---|
| Low-threshold bursts | Bursts of 2-6 spikes at 4 ms or less after at least 100 ms of silence (T-type calcium); common in drowsy, quiet wakefulness | `lm_u_lts`, `lm_u_burst` | Lu 1992 J Neurophysiol (1337104); Sherman 2001 Trends Neurosci (11164943); Bereshpolova 2011 J Neurosci (22131409) | 385 |
| Spindles | 9-16 Hz waxing and waning bursts generated with the reticular nucleus | `lm_spin_rate` | Steriade 1993 Science (8235588); Halassa 2011 Nat Neurosci (21785436); Fernandez & Lüthi 2020 Physiol Rev (31804897) | 78 |
| Dense units, closed field | Many units per bin with little laminar CSD structure (no aligned dendrites) | `lm_u_n`, v1 CSD and correlation features | Buzsáki 2012 Nat Rev Neurosci (22595786) | 28 |
| Narrowband gamma (visual thalamus) | A narrow 55-70 Hz oscillation generated in the lateral geniculate | v1 40-58 and 62-95 Hz powers; not a separate detector (mains at 60 Hz sits inside it) | Saleem 2017 Neuron (28103479); Shin 2023 Neuron (37023711) | 7 |

### Hypothalamus, HY (sparse)

| Landmark | Signature | v2 detectors | References (PMID) | PubMed |
|---|---|---|---|---|
| Theta-rhythmic supramammillary and mammillary cells | Many neurons fire rhythmically with hippocampal theta | `lm_u_theta`, `lm_pac_theta` | Kocsis & Vertes 1994 J Neurosci (7965097); Bland 1995 J Neurophysiol (7472334); Vicente 2020 Neuroscience (32222556) | 64 |
| Slow tonic firing of identified lateral hypothalamic neurons | Orexin and MCH neurons fire slowly and change with arousal | `lm_u_rate`, `lm_u_slow`, `lm_u_cv2` | Lee 2005 J Neurosci (16014733); Hassani 2009 PNAS (19188611) | 107 |
| Theta and locomotion in the posterior hypothalamus | Theta-band synchrony with the hippocampus, tied to movement | `lm_pac_theta`, `lm_lowpk_f` | Bland & Oddie 2001 Behav Brain Res (11718888) | 73 |

### Midbrain, MB (well recorded)

| Landmark | Signature | v2 detectors | References (PMID) | PubMed |
|---|---|---|---|---|
| Dopamine neurons | Slow (1-8 Hz), regular pacemaking with wide spikes and occasional bursts | `lm_u_width`, `lm_u_cv2`, `lm_u_rate`, `lm_u_burst` | Grace & Bunney 1984 J Neurosci (6150070); Ungless & Grace 2012 Trends Neurosci (22459161); Cohen 2012 Nature (22258508) | 653 |
| Substantia nigra reticulata | Fast (above 25 Hz), regular, narrow GABAergic units | `lm_u_regfast`, `lm_u_fast`, `lm_u_narrow` | Deniau 2007 Prog Brain Res (17499113) | 334 |
| Superior colliculus visual layers | Dense, narrow, visually driven units in the superficial layers | `lm_u_n`, `lm_u_narrow`, `lm_gam_kurt` | Wang 2010 J Neurosci (21147997); Ito 2017 J Neurosci (28760858) | 202 |

### Pons, P (sparse)

| Landmark | Signature | v2 detectors | References (PMID) | PubMed |
|---|---|---|---|---|
| Locus coeruleus | Slow (1-5 Hz), regular units with wide spikes; phasic bursts to salient events | `lm_u_rate`, `lm_u_cv2`, `lm_u_width` | Aston-Jones & Bloom 1981 J Neurosci (7346592); Breton-Provencher & Sur 2019 Nat Neurosci (30643295) | 274 |
| Breathing-locked units | Parabrachial and Kölliker-Fuse neurons follow the respiratory cycle | `lm_u_resp`, `lm_pac_resp` | Dutschmann & Dick 2012 Compr Physiol (23720253) | 552 |
| Orofacial motor rhythms | Whisking (8-12 Hz), licking (6-8 Hz) and chewing rhythms in brainstem premotor and motor nuclei | `lm_u_theta`, `lm_lowpk_f` | Moore 2013 Nature (23624373); Takatoh 2022 Nature (36045290) | 42 |

### Medulla, MY (sparse)

| Landmark | Signature | v2 detectors | References (PMID) | PubMed |
|---|---|---|---|---|
| Respiratory rhythm generator | preBötzinger complex neurons fire with each inspiration | `lm_u_resp`, `lm_lowpk_f` | Smith 1991 Science (1683005) | 658 |
| Vestibular nuclei | Very regular, fast resting firing (tens of Hz) | `lm_u_regfast`, `lm_u_cv2`, `lm_u_fast` | Beraneck & Cullen 2007 J Neurophysiol (17625061); du Lac & Lisberger 1995 J Neurosci (8613737) | 407 |
| Orofacial premotor rhythms | The intermediate reticular formation holds the whisking and licking oscillators | `lm_u_theta`, `lm_u_burst` | Moore 2013 Nature (23624373); Dempsey 2021 Nat Commun (34728601) | 42 |

### Cerebellum, CB (sparse)

| Landmark | Signature | v2 detectors | References (PMID) | PubMed |
|---|---|---|---|---|
| Purkinje simple and complex spikes | Simple spikes at 50-100 Hz, fairly regular; complex spikes at about 1 Hz | `lm_u_rate`, `lm_u_fast`, `lm_u_regfast`, `lm_u_cv2` | Thach 1968 J Neurophysiol (4974877); Zhou 2014 eLife (24843004); Van Dijck 2013 PLoS One (23469215) | 111 |
| Purkinje-layer fast oscillation | A sustained 160-260 Hz oscillation in the Purkinje layer: high ripple-band power without ripple-like bursts | v1 185-295 Hz power, low `lm_rip_kurt` | de Solages 2008 Neuron (18549788) | 66 |
| Granular-layer oscillations | 7-25 Hz LFP oscillations of the granular layer during quiet attention | `lm_lowpk_f`, `lm_beta_kurt` | Hartmann & Bower 1998 J Neurophysiol (9744967); Courtemanche 2002 J Neurophysiol (12163529); Lévesque 2020 Front Syst Neurosci (33240052) | 6 |
| Cerebellar nuclei | Fast (40-90 Hz) tonic firing | `lm_u_fast`, `lm_u_rate` | Thach 1968 (4974877) | 62 |
| Cell-type identity across species | Waveform and autocorrelogram features identify cerebellar cell types | all unit landmarks | Beau 2025 Cell (40023155) | 19 |

### Fiber tracts and ventricles (reported, not regions of the target)

| Landmark | Signature | v2 detectors | References (PMID) | PubMed |
|---|---|---|---|---|
| Few units; axonal spikes | Few sortable units; short-duration (often triphasic) axonal waveforms | `lm_u_n`, `lm_u_width`, `lm_u_narrow`, v1 spike-band features | Robbins 2013 Front Neural Circuits (24348338) | 59 |
| Passive tissue | The LFP is volume conducted from neighbors: near-zero CSD, high correlation with adjacent bins | v1 CSD and correlation features | Buzsáki 2012 Nat Rev Neurosci (22595786) | 15 |
| Ventricles | No units at all and the lowest spike-band noise; the LFP equals that of the walls | `lm_u_n`, v1 spike-band features | Buzsáki 2012 (22595786) | - |

## Reading the landmarks with care

- **State.** Several landmarks depend on state. Spindles, up-down states and low-threshold bursts are commonest in
  quiet or drowsy wakefulness, and less so during a task. Ripples need pauses in movement. The detectors report
  rates; a missing event is weak evidence, a present one is strong.
- **Sorters differ.** IBL's pykilosort, Allen's Kilosort 2 and OpenScope's pipelines define width and quality in
  their own ways (IBL's peak-to-trough runs shorter than Allen's trough-to-peak). The network sees each family's
  own range; scores on new labs show whether this holds.
- **Unknown cases.** A probe without a sort still gets the LF landmarks. Training hides the unit landmarks on a
  quarter of the probes (`--udrop 0.25`) so the model also works without them.
- **Landmarks are evidence, not rules.** No landmark is hard-coded to a region. The network learns how much each
  one means, together with v1's features, and the scores below say whether it helped.

## Measured in the public data

Run 12-25 03:25 (VACC array 7477708, 48 tasks, about 50 minutes): landmarks for 3,518 of the 3,522 shanks, no
errors. `sg.lmtable` (job 7478447) scores each landmark per division over the development mice (the 12 sealed
test mice excluded), with published labels and 40 um bins: the one-versus-rest AUC (0.5 is chance; below 0.5
means the division sits low). Coverage: 3338 development shanks, 3336 with LF landmarks, 2652 with unit landmarks.

A first run of the table (job 7478422) counted ties in rank order, which pushed every landmark that is 0 in most
bins (rates, shares) below 0.5. It was replaced with average ranks before anything was read from it.

### The predictions of this table, checked

The direction each landmark should take in its division was written down before the table was seen
(`literature/landmark_predictions.json`, 12-25 02:45), with the rule: AUC 0.60 or more in the predicted
direction holds, 0.55 to 0.60 is weak, anything else fails. Result: 20 of 46 hold, 9 are weak, 17 fail.

| Division | Detector | Predicted | AUC | AUC, IBL alone | AUC, Allen alone | Verdict |
|---|---|---|---|---|---|---|
| Isocortex | `lm_u_width` | high | 0.78 | 0.74 | 0.76 | holds |
| Isocortex | `lm_u_amp` | high | 0.49 | 0.46 | 0.47 | fails |
| Isocortex | `lm_pac_resp` | high | 0.56 | 0.53 | 0.58 | weak |
| OLF | `lm_lowpk_q` | high | 0.36 | 0.47 | 0.20 | fails |
| OLF | `lm_gam_kurt` | high | 0.51 | 0.39 | 0.32 | fails |
| OLF | `lm_pac_resp` | high | 0.53 | 0.55 | 0.31 | fails |
| OLF | `lm_u_resp` | high | 0.54 | 0.51 | 0.66 | fails |
| HPF | `lm_rip_rate` | high | 0.75 | 0.79 | 0.76 | holds |
| HPF | `lm_rip_kurt` | high | 0.74 | 0.76 | 0.77 | holds |
| HPF | `lm_pos_rate` | high | 0.50 | 0.48 | 0.55 | fails |
| HPF | `lm_pac_theta` | high | 0.86 | 0.77 | 0.88 | holds |
| HPF | `lm_u_burst` | high | 0.56 | 0.53 | 0.57 | weak |
| HPF | `lm_u_theta` | high | 0.74 | 0.58 | 0.79 | holds |
| CTXsp | `lm_u_slow` | high | 0.60 | 0.61 | none | weak |
| CTXsp | `lm_u_rate` | low | 0.31 | 0.33 | none | holds |
| CTXsp | `lm_gam_kurt` | high | 0.60 | 0.44 | none | weak |
| CTXsp | `lm_pac_resp` | high | 0.51 | 0.46 | none | fails |
| STR | `lm_u_slow` | high | 0.58 | 0.58 | 0.67 | weak |
| STR | `lm_u_rate` | low | 0.34 | 0.35 | 0.33 | holds |
| STR | `lm_u_n` | low | 0.52 | 0.53 | 0.63 | fails |
| PAL | `lm_u_rate` | high | 0.61 | 0.62 | 0.35 | holds |
| PAL | `lm_u_fast` | high | 0.59 | 0.59 | 0.41 | weak |
| PAL | `lm_u_regfast` | high | 0.59 | 0.57 | 0.48 | weak |
| PAL | `lm_u_theta` | high | 0.50 | 0.51 | 0.57 | fails |
| TH | `lm_u_lts` | high | 0.70 | 0.71 | 0.70 | holds |
| TH | `lm_u_burst` | high | 0.69 | 0.66 | 0.70 | holds |
| TH | `lm_spin_rate` | high | 0.43 | 0.47 | 0.42 | fails |
| TH | `lm_u_n` | high | 0.65 | 0.62 | 0.66 | holds |
| HY | `lm_u_theta` | high | 0.57 | 0.58 | 0.55 | weak |
| HY | `lm_pac_theta` | high | 0.32 | 0.35 | 0.24 | fails |
| HY | `lm_u_slow` | high | 0.42 | 0.45 | 0.39 | fails |
| MB | `lm_u_regfast` | high | 0.57 | 0.56 | 0.57 | weak |
| MB | `lm_u_fast` | high | 0.68 | 0.63 | 0.72 | holds |
| MB | `lm_u_narrow` | high | 0.82 | 0.74 | 0.87 | holds |
| MB | `lm_u_n` | high | 0.51 | 0.53 | 0.51 | fails |
| P | `lm_u_resp` | high | 0.46 | 0.46 | none | fails |
| P | `lm_u_cv2` | low | 0.30 | 0.36 | none | holds |
| P | `lm_u_theta` | high | 0.49 | 0.50 | none | fails |
| MY | `lm_u_resp` | high | 0.48 | 0.48 | none | fails |
| MY | `lm_u_regfast` | high | 0.61 | 0.59 | none | holds |
| MY | `lm_u_cv2` | low | 0.28 | 0.35 | none | holds |
| MY | `lm_u_fast` | high | 0.63 | 0.64 | none | holds |
| CB | `lm_u_rate` | high | 0.61 | 0.62 | none | holds |
| CB | `lm_u_fast` | high | 0.65 | 0.66 | none | holds |
| CB | `lm_u_regfast` | high | 0.64 | 0.62 | none | holds |
| CB | `lm_rip_kurt` | low | 0.52 | 0.43 | none | fails |

What held: ripples and theta-gamma coupling in the hippocampus; low-threshold bursts, short bursts and dense
units in the thalamus; wide units in the isocortex; narrow and fast units in the midbrain; quiet units in the
striatum and cortical subplate; fast, regular units in the medulla and cerebellum; regular firing in the pons.
What failed: the breathing landmarks (olfactory areas, pons, medulla), spindles in the thalamus, dentate-spike
rates over the whole hippocampal formation (they belong to the hilus, a small part of it), and the theta
landmarks of the hypothalamus. The detectors never see a breathing trace (none was read), so they only see
a 2.5-5 Hz rhythm that may not be breathing.

### The four strongest landmarks of each division

| Division | First | Second | Third | Fourth |
|---|---|---|---|---|
| Isocortex | `lm_u_width` 0.78 | `lm_u_narrow` 0.30 | `lm_u_rate` 0.34 | `lm_sw_trig` 0.34 |
| HPF | `lm_pac_theta` 0.86 | `lm_rip_rate` 0.75 | `lm_u_theta` 0.74 | `lm_rip_kurt` 0.74 |
| TH | `lm_sw_trig` 0.78 | `lm_u_lts` 0.70 | `lm_u_burst` 0.69 | `lm_u_theta` 0.33 |
| MB | `lm_u_width` 0.18 | `lm_u_narrow` 0.82 | `lm_u_cv2` 0.27 | `lm_u_rate` 0.68 |
| STR | `lm_lowpk_q` 0.24 | `lm_ds_trig` 0.75 | `lm_pac_theta` 0.33 | `lm_u_amp` 0.33 |
| OLF | `lm_u_amp` 0.31 | `lm_u_rate` 0.35 | `lm_lowpk_q` 0.36 | `lm_u_theta` 0.36 |
| HY | `lm_u_width` 0.25 | `lm_u_narrow` 0.73 | `lm_u_cv2` 0.28 | `lm_pac_theta` 0.32 |
| PAL | `lm_ds_trig` 0.75 | `lm_u_width` 0.30 | `lm_u_cv2` 0.31 | `lm_lowpk_q` 0.32 |
| CTXsp | `lm_ds_trig` 0.77 | `lm_u_rate` 0.31 | `lm_u_amp` 0.32 | `lm_lowpk_q` 0.33 |
| P | `lm_u_width` 0.13 | `lm_u_narrow` 0.83 | `lm_neg_rate` 0.72 | `lm_gam_kurt` 0.70 |
| MY | `lm_u_width` 0.14 | `lm_u_narrow` 0.82 | `lm_spin_rate` 0.72 | `lm_beta_kurt` 0.72 |
| CB | `lm_beta_kurt` 0.76 | `lm_u_cv2` 0.26 | `lm_neg_rate` 0.74 | `lm_gam_kurt` 0.73 |

Part of a pooled AUC can come from which dataset records a division: the sorters define spike width
differently, and the pons, medulla and cerebellum are recorded only by IBL. Within IBL alone, narrow units still
mark the pons (0.74) and the medulla (0.74). Full numbers (medians, quartiles, per-family AUCs):
`results/lm_table.json`.
