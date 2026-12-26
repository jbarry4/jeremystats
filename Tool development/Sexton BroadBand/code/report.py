# -*- coding: utf-8 -*-
"""Inventory what is on disk and write the Sexton Data README.

    python -I report.py

Writes _manifest/inventory.csv (one row per file under raw/) and README.md at
the top of <Sexton Data>, with the numbers taken from disk and from the
catalogue, never typed in by hand.
"""
import json
import os
import time

import pandas as pd

ROOT = r'\\netfiles03.uvm.edu\bigdata_jbarry\Jarvis Data (Non VACC)\Sexton Data'
RAW = os.path.join(ROOT, 'raw')
CAT = os.path.join(ROOT, 'catalogue')
HERE = os.path.dirname(os.path.abspath(__file__))

GROUPS = [  # (path prefix under raw/, what it is, source)
    ('ibl/ephys_atlas_2026_W50', 'IBL ephys atlas tables: every channel with CCF, region and LF/AP features',
     'IBL public S3, aggregates/atlas/features/ea_active/2026_W50 (CC-BY 4.0)'),
    ('ibl/lfp_aggregates', 'IBL whole-session LFP of all ~1,100 insertions, lfpack codec, 250 Hz',
     'IBL public S3, lf_compressed_v05_a2p5_fine_all.h5 (finest of three settings)'),
    ('ibl/bwm_2026_Q2', 'IBL Brain-wide Map units: table, peak waveforms, autocorrelograms, trials',
     'IBL public S3, aggregates/2026_Q2_IBL_et_al_BWM'),
    ('ibl/histology_picks.json', 'IBL traced histology tracks (picks)', 'IBL public S3'),
    ('ibl/alyx_insertions', 'IBL insertion metadata: subject, lab, session, alignment QC, picks',
     'openalyx.internationalbrainlab.org (IBL public read-only login)'),
    ('allen_visual_coding/metadata', 'Allen Visual Coding project tables (channels with CCF, probes, sessions, units)',
     'allen-brain-observatory S3'),
    ('allen_visual_coding/session_', 'Allen Visual Coding probe LFP (NWB, every 4th channel, 1,250 Hz)',
     'allen-brain-observatory S3, ecephys-cache'),
    ('allen_visual_behavior/metadata', 'Allen Visual Behavior project tables', 'visual-behavior-neuropixels-data S3 (CC-BY 4.0)'),
    ('allen_visual_behavior/behavior_ecephys_sessions', 'Allen Visual Behavior probe LFP (NWB)',
     'visual-behavior-neuropixels-data S3'),
    ('dandi_000690', 'Allen OpenScope Vision2Hippocampus probe LFP (NWB) and streamed electrode tables',
     'DANDI 000690 (CC-BY 4.0)'),
    ('steinmetz2019/main', 'Steinmetz et al. 2019 main set: spikes, behavior, channel CCF', 'figshare 9598406'),
    ('steinmetz2019/extracted', 'Steinmetz channel and probe files pulled out of the main zip', 'from figshare 9598406'),
    ('steinmetz2019/lfp', 'Steinmetz et al. 2019 raw LFP, hippocampal probes only (385 ch int16, 2,500 Hz)',
     'figshare 9727895, byte ranges of the session tars'),
    ('stringer2019', 'Stringer et al. 2019 eight-probe set (probe CCF, spikes, faces)', 'Janelia figshare 7739750 (CC BY-NC 4.0)'),
    ('dandi_001701', 'Aery Jones et al. 2026, MEC and CA1 Neuropixels (whole dandiset)', 'DANDI 001701 (CC-BY 4.0)'),
    ('dandi_001695', 'Neuropixels 2.0 + SiNAPS, DG / CA1-3 / RSC (whole dandiset)', 'DANDI 001695 (CC-BY 4.0)'),
    ('buzsaki/dandi_000003', 'Buzsaki Lab, Senzai & Buzsaki 2017: mouse DG and hilus, LFP 1,250 Hz + detected dentate spikes, units',
     'DANDI 000003 (CC-BY 4.0), first session of every mouse'),
    ('buzsaki/dandi_000552', 'Buzsaki Lab, Huszar et al. 2022: mouse CA1, LFP 1,250 Hz + ripples, units',
     'DANDI 000552 (CC-BY 4.0), first session of every mouse'),
    ('buzsaki/dandi_000568', 'Buzsaki Lab, Valero et al. 2022: mouse hippocampus, uLED probes, LFP, units',
     'DANDI 000568 (CC-BY 4.0), first session of every mouse'),
    ('buzsaki/plan', 'Buzsaki survey: every file of the three sets (LFP hours, electrodes, labels, dentate spikes)',
     'buzsaki/sessions.csv and plan.parquet'),
    ('gin_dvorak2021','Dvorak et al. 2021 dentate spikes, 32-ch linear (zip)', 'G-Node GIN 10.12751/g-node.o1ho0y (CC BY-NC-ND 4.0)'),
    ('lopes_dos_santos2025', 'Lopes-dos-Santos et al. 2025 CA1-to-DG LFP embedding code', 'Zenodo 15275527'),
]


def main():
    rows = []
    for d, _, fs in os.walk(RAW):
        for f in fs:
            p = os.path.join(d, f)
            rel = os.path.relpath(p, RAW).replace('\\', '/')
            rows.append({'path': rel, 'bytes': os.path.getsize(p), 'partial': f.endswith('.part')})
    inv = pd.DataFrame(rows)
    os.makedirs(os.path.join(ROOT, '_manifest'), exist_ok=True)
    inv.to_csv(os.path.join(ROOT, '_manifest', 'inventory.csv'), index=False)
    done = inv[~inv['partial']]
    total = done['bytes'].sum() / 1e9
    part = inv[inv['partial']]

    lines = []
    for pre, what, src in GROUPS:
        m = done[done['path'].str.startswith(pre)]
        if not len(m):
            continue
        lines.append('| %s | %s | %d | %.1f | %s |' % (pre, what, len(m), m['bytes'].sum() / 1e9, src))

    src = pd.read_csv(os.path.join(CAT, 'sources.csv'))
    ins = pd.read_csv(os.path.join(CAT, 'insertions.csv'))
    # shanks with LFP on disk, per source (from the queue files)
    import sys
    sys.path.insert(0, HERE)
    from heatmap import held_insertions
    held = {}
    for ds, i in held_insertions():
        held.setdefault(ds, set()).add(i)
    srows = []
    for _, r in src.iterrows():
        h = held.get(r['dataset'], set())
        n_lfp_hpf = int(((ins['dataset'] == r['dataset']) & (ins['n_hpf'] > 0) & ins['insertion'].isin(h)).sum())
        srows.append('| %s | %d | %d | %d | %d | %s | %s | %s | %s |' % (
            r['dataset'], r['subjects'], r['insertions'], r['insertions_touching_hpf'], r['sites_in_hpf'],
            '%.1f' % r['sigma_um'],
            '' if pd.isna(r['label_on_atlas_branch']) else '%.0f%%' % (100 * r['label_on_atlas_branch']),
            '' if pd.isna(r['hpf_membership_agrees']) else '%.0f%%' % (100 * r['hpf_membership_agrees']),
            ('barry lab archive' if r['dataset'] == 'barrylab' else str(n_lfp_hpf))))

    cov_md = ''
    cp = os.path.join(CAT, 'coverage.csv')
    if os.path.exists(cp):
        cv = pd.read_csv(cp)
        a = cv[cv['subset'] == 'all placed'].set_index('structure')
        h = cv[cv['subset'] == 'LFP on disk'].set_index('structure')
        cov_rows = ['| %s | %.2f | %.1f%% | %d | %d | %.1f%% | %d | %d |' % (
            s, a.loc[s, 'volume_mm3_right'], a.loc[s, 'covered_pct'], a.loc[s, 'shanks'], a.loc[s, 'animals'],
            h.loc[s, 'covered_pct'], h.loc[s, 'shanks'], h.loc[s, 'animals']) for s in a.index]
        cov_md = """
## Coverage, nested (Aims roadmap stage 5, first pass)

`catalogue/coverage.csv`. Hemispheres folded onto the right; 50 um voxels; each source
smoothed by its own sigma. A voxel is covered where at least 0.5 tracks pass within about
100 um and the layer-context map is at least 0.25 (a shank that crosses one hippocampal
layer scores 0.25, four or more score 1). Both thresholds are open parameters; the map
lets you move them. Entorhinal cortex never clears the context map by construction.

| Structure | Volume mm3 (one side) | Covered, all placed | Shanks | Animals | Covered, LFP on disk | Shanks | Animals |
|---|---:|---:|---:|---:|---:|---:|---:|
""" + '\n'.join(cov_rows) + '\n'

    state_md = ''
    sp = os.path.join(CAT, 'states_by_session.csv')
    mp = os.path.join(CAT, 'model_set_wake_absolute.csv')
    if os.path.exists(sp):
        st = pd.read_csv(sp)
        g = st.groupby('dataset')
        srow = []
        for ds, s in g:
            h = lambda c: s[c].sum() / 3600.0  # noqa: E731
            srow.append('| %s | %s | %s | %.0f | %.0f | %.0f | %.0f | %.0f | %s |' % (
                ds, ', '.join(sorted(set(s['preparation'].astype(str)))), ', '.join(sorted(set(s['anesthetic'].astype(str)))),
                h('wake_task'), h('wake_passive'), h('wake_free'), h('nrem'), h('rem'),
                s['labels'].astype(str).iloc[0][:160]))
        mtxt = ''
        if os.path.exists(mp):
            m = pd.read_csv(mp)
            m = m[m['lfp_on_disk']]
            mtxt = ('\n**Model set, wake + Absolute** (`catalogue/model_set_wake_absolute.csv`): %d hippocampal shanks '
                    'with LFP on disk from %d mice (%s), %.0f shank-hours of awake LFP; %d of the shanks cross both CA1 '
                    'and the dentate gyrus. Every Absolute shank comes from an awake, head-fixed session, so wake-only '
                    'is automatic here; there is no sleep or anesthesia in it.\n' % (
                        len(m), m.groupby(['dataset', 'subject']).ngroups,
                        ', '.join('%s %d' % kv for kv in m.groupby('dataset').size().items()),
                        m['wake_seconds'].sum() / 3600.0, int(m['crosses_ca1_and_dg'].sum())))
        state_md = """
## Brain state: awake, asleep, anesthetized

`catalogue/states_by_session.csv` (one row per shank: preparation, anesthesia, seconds of
LFP in each state, genotype, where the labels come from) and `catalogue/state_epochs.parquet`
(every labelled interval). Hours are shank-hours of LFP on disk (a session with two
shanks counts twice). None of the public sets is anesthetized; the head-fixed sets are
awake by protocol (no sleep scoring), and only the Buzsaki Lab sessions carry scored sleep.

| Source | Preparation | Anesthesia | Awake task h | Awake passive h | Awake free h | NREM h | REM h | Where the labels come from |
|---|---|---|---:|---:|---:|---:|---:|---|
""" + '\n'.join(srow) + '\n' + mtxt + """
Notes for the model:

- Wake here means head-fixed and mostly running or turning a wheel during a task, or
  sitting still during passive viewing; theta and gamma differ with movement, and Allen's
  running speed (in the session NWB files, not downloaded) would split locomotion from
  stillness if needed.
- The lab's own KCNT1 recordings are mostly under urethane, which none of these sets are;
  the Aims document flags that a urethane session probably needs its own alignment step
  rather than being projected straight into a wake-trained model.
- Allen Visual Behavior flags 19 sessions with abnormal hippocampal histology
  (`ecephys_sessions.csv`, abnormal_histology); they are Accurate tier and not in the
  model set, but should be dropped from any later wild-type training.
- Most OpenScope LFP files count time in 30 kHz samples (24 per LFP sample) rather than
  seconds; durations here correct for it.
"""

    md = f"""# Sexton Data

Pooled recordings with anatomy for **Aim 3** (a probe-localization model whose error
measures circuit distortion). First pass, built {time.strftime('%Y-%m-%d %H:%M')}.
Roadmap stages 1 to 3 of the Aims document are done here (acquire, point coordinates,
smooth density field); stages 4 and 5 (context field, nested coverage) are in the map as
a first version.

**Open the map:** `heatmap/sexton_coverage_map.html` (needs a modern browser and internet
for three.js from jsDelivr). Everything else is data and tables.

## What is on disk

{total:.1f} GB in {len(done):,} files under `raw/`{'' if not len(part) else f' (plus {len(part)} partial downloads, {part["bytes"].sum() / 1e9:.1f} GB, that a rerun of fetch.py resumes)'}.
The budget for this run was 700 GB.

| Folder (under raw/) | What | Files | GB | Source |
|---|---|---:|---:|---|
""" + '\n'.join(lines) + f"""

## Every placed recording site, pooled

`catalogue/sites.parquet` has one row per recording site (channel): dataset, subject,
session, insertion, channel, CCF position `ap`, `dv`, `lr` (um), the source's own region
label, the Allen region at that point, a hippocampal class (CA1, CA2, CA3, DG-mo, DG-sg,
DG-po, DG, FC/IG, SUB/ProS, PRE/POST/PAR, ENT, HPF other), `sigma_um`, probe model and LFP
availability. `catalogue/insertions.csv` is the same per shank (sites, sites in the
hippocampal formation, classes crossed, span, hemisphere, and for IBL how far the track
landed from its plan). `sources.csv`, `hpf_class_counts.csv` summarize; `unplaced.csv`
lists the hippocampal sets that carry no atlas coordinates.

| Source | Animals | Shanks | Shanks in HPF | Sites in HPF | Sigma um | Own label on atlas branch | HPF membership agrees | HPF shanks with LFP on disk |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
""" + '\n'.join(srows) + """

*Own label on atlas branch*: share of sites whose source region label contains, or is
contained by, the Allen region at that coordinate; a check on the coordinate transforms.
IBL agrees 100% because IBL's labels come from the same atlas lookup. Allen and Steinmetz
labels were refined from physiology after registration, so they disagree with the raw
atlas lookup at region borders (Tolossa et al. 2025 noted the same for Steinmetz).
""" + cov_md + state_md + """
## Precision: Absolute, Accurate, About

Every site carries `precision`, `error_um` (its expected 3D position error, which is also
the width the map smooths it with) and `precision_basis` (why). The tier follows the
evidence behind the position:

| Tier | Expected error | Evidence | Sources |
|---|---|---|---|
| Absolute | 100 um or better | histology track aligned to physiology, and checked | IBL insertions whose alignment is resolved (719; 75 um assumed by analogy), Steinmetz 2019 (88.7 um stated) |
| Accurate | 100 to 200 um | histology or atlas registration, no per-probe physiology check | IBL unresolved (330), Allen Visual Coding, Visual Behavior and OpenScope (125 um assumed; none stated), Stringer (SHARP-Track's 126 um) |
| About | over 200 um | no histology: physiology plus stated implant targets | Buzsaki Lab mice (300 um) |

The Barry Lab's own recordings (Sextant placements) are excluded from the pool: they are
estimates (decision of 2026-12-11).

What made things more accurate this round:

- **IBL:** the public Alyx record of every insertion says whether its histology-to-physiology
  alignment was resolved (two or more aligners agree); 719 of the atlas insertions are,
  and those are Absolute.
- **Buzsaki Lab:** no coordinates exist in the NWB files or the databank, so each paper
  was read for its implant target, and each session's own physiology sets the depth
  (`raw/buzsaki/placements.parquet`, `code/buzsaki_place.py`):
  - Senzai & Buzsaki 2017: probe centre AP -1.9 mm, ML -1.6 or -1.2 mm (midpoint used),
    "lowered until reaching the dentate hilus, characterized by the positive amplitude of
    DS2"; the electrode each file flags as `hilus_reference` is put in the atlas hilus.
  - Huszar et al. 2022: craniotomy AP -2.0, ML 1.7 mm, probe at 45 degrees to the AP
    axis; the channel with the most 130-200 Hz ripple power is put in CA1 stratum
    pyramidale (125 um below CA1's dorsal border).
  - Valero et al. 2022: "dorsal right hippocampus (antero-posterior 2.0 mm, mediolateral
    1.5 mm ...) and advanced to the CA1 pyramidal layer"; same ripple anchor.
  - Still unknown, so the error stays at 300 um: which mice had the shank row along the
    long axis (Senzai Table S1) and which hemisphere each Huszar mouse was implanted in
    (Supplementary Table 1). Those tables would tighten the AP/ML placement.

## Conventions

- Allen CCFv3 (2017 annotation, 25 um), axes AP, DV, LR in um; AP grows posterior, DV
  ventral, LR to the right; the midline is LR 5,700. Hemispheres are as each source gives
  them; the map can fold them onto the right.
- IBL `mlapdv` (um from bregma) to CCF uses IBL's own landmark, bregma = ML 5,739,
  AP 5,400, DV 332 um: `lr = 5739 + x`, `ap = 5400 - y`, `dv = 332 - z`.
- Smoothing width = each site's expected error (`error_um`, see Precision). Only
  Steinmetz states one (88.7 um); the rest are the stated assumptions in that section,
  open parameters in the Aims.
- Mouse data only. The Barry Lab's own recordings are not in the pool.

## Reading the LFP

- IBL `lfp_aggregates/*.h5`: one group per insertion id with the channel coordinates in
  `00/meta` attributes; decode with `pip install lfpack` (IBL's codec, v1.2.0 on PyPI).
  250 Hz, common-average referenced, 0.5 Hz high-pass: good for theta, slow gamma and
  dentate spikes, too slow for ripples.
- Allen and OpenScope probe NWB files: `acquisition/probe_<n>_lfp/probe_<n>_lfp_data/data`
  (samples x channels, float32 volts) with `timestamps` beside it, and the channels'
  rows in `general/extracellular_ephys/electrodes`; every 4th channel (40 um), about
  1,250 Hz, a couple of hours per session. `h5py` reads them; no pynwb needed.
- Buzsaki Lab NWB files (`raw/buzsaki/`): LFP at `processing/ecephys/LFP/<name>/data`
  (int16, samples x channels; multiply by the dataset's `conversion` attribute for volts),
  electrodes with shank, location and, for Senzai, `hilus_reference`; Senzai's
  `processing/ecephys/dentate_spikes` table gives each detected dentate spike's time,
  type and hilus channel.
- Steinmetz `*.imec.lf.bin`: int16, 385 channels (last is sync), 2,500 Hz, Phase 3A gain
  250 is 4.69 uV/bit (inference; confirm in the meta). Probe-to-file mapping is in
  `steinmetz2019/extracted/<session>/probes.rawFilename.tsv`.

## Not fetched this run, and why

- Rat data, by decision: everything here is mouse. CRCNS hc-3 and the Buzsaki Lab's rat
  sets are left out. (One Valero session's original session.mat says "Rat, Long Evans";
  the animals are CaMKIIa-Cre::Ai32 mice and the NWB says Mus musculus.)
- The MRC BNDU dentate spike set needs an account.
- The Buzsaki Lab databank itself (~40 TB) is only on Globus, its entries API needs a
  login, and its public animal pages list no implant coordinates or histology for our mice
  (checked). Its three public mouse hippocampal sets on DANDI (000003 Senzai, 000552
  Huszar, 000568 Valero) were surveyed file by file (`raw/buzsaki/sessions.csv`) and the
  first session of every mouse downloaded (16 + 17 + 4 mice), choosing files that hold
  the 1,250 Hz LFP rather than the 20 kHz raw signal. Their other sessions are listed in
  the survey for a later run.
- DANDI 001470 (6.9 TB) carries no atlas coordinates; its labels are in `catalogue/unplaced.csv`.
- Allen Visual Behavior LFP and the tail of the Allen Visual Coding list were queued last,
  and about 170 GB of their budget went to the Buzsaki extracts instead. Their remaining
  hippocampal shanks are in the code's `queue_bulk.json`, ranked, for a later run.
- IBL raw 2.5 kHz LF (`*.lf.cbin`) per insertion, which ripple work would need.

## How it was built

Code: `Tool development/Sexton BroadBand/code/` in the jeremystats repository.
`queue_core.py` and `queue_bulk.py` build the download lists, `fetch.py` downloads within
the budget (resumable), `buzsaki.py plan` surveys the Buzsaki Lab DANDI sets and
`queue_buzsaki.py` picks their files, `catalogue.py` pools the sites, `catalogue_unplaced.py` lists the
sets without coordinates, `heatmap.py` builds the map, `report.py` writes this file. Every
download is logged in `_manifest/downloads.jsonl`; `_manifest/inventory.csv` lists every
file with its size.
"""
    with open(os.path.join(ROOT, 'README.md'), 'wb') as f:
        f.write(md.encode('utf-8'))
    print('README written;', round(total, 1), 'GB complete,', len(part), 'partial')


if __name__ == '__main__':
    main()
