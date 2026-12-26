# Sexton Global v1: literature

Harvested 2026-12-25 on the VACC. The full records (title, abstract, authors, journal, year, ids, keywords and citation count) stay on the VACC in `store/literature/records.jsonl`, 14,313 records and about 37 MB. This folder holds the small summaries.

## What was searched

**Source.** PubMed, through NCBI E-utilities, with citation counts from NIH iCite. No account, key or e-mail address was sent; the client name is generic.

**Why PubMed.** Two other services were tried first:

- **Europe PMC** was the first choice. That night each 200-record page with abstracts took more than 90 s, timed from the VACC login node.
- **OpenAlex** now asks for an account key, which is an e-mail address, before it will page past the first 200 records.

**Fields.** Every word or phrase is searched in titles and abstracts only. Multi-word phrases must be adjacent (`[tiab:~0]`), so they do not depend on PubMed's phrase index.

**Region groups (68).** Each group is a set of names for one structure, crossed with:

- a mouse term: mouse, mice or murine;
- an electrophysiology term: LFP, CSD, oscillation, rhythm, firing rate, spike waveform, single unit, multi-unit, Neuropixels, silicon probe, tetrode or electrophysiology.

The groups cover every division of the brain: isocortex, olfactory areas, hippocampal formation, cortical subplate, striatum, pallidum, thalamus, hypothalamus, midbrain, pons, medulla, cerebellum, fiber tracts and ventricles. The exact query of each group is in `queries.json`, as sent to PubMed.

**Topics (11).** Each topic is run once on its own, not crossed with the regions:

- probe localization methods;
- decoding a brain region from recordings;
- track reconstruction tools;
- insertion angles and trajectories;
- probe tracks and histology;
- brain-wide datasets;
- open data;
- LFP volume conduction and current source density;
- cell-type waveforms;
- foundation models for electrophysiology.

The first run of the methods and orientation topics returned cochlear implants, ultrasound, cardiac maps and genomics. "Pinpoint" and "HERBS" are also ordinary words. Those topics now also require a rodent term and a brain term.

| | Count |
|---|---|
| Records | 14,313 |
| With an abstract | 14,288 |
| With a PubMed Central copy | 9,228 |
| Citations among them (iCite) | 585,745 |

Records per division, where one record can sit in several groups:

| Division | Records |
|---|---|
| hippocampal formation | 7,114 |
| isocortex | 4,308 |
| hypothalamus | 2,854 |
| midbrain | 1,579 |
| striatum | 1,576 |
| thalamus | 1,530 |
| medulla | 1,331 |
| cerebellum | 1,056 |
| olfactory areas | 471 |
| pallidum | 369 |
| pons | 359 |
| cortical subplate | 313 |
| fiber tracts | 215 |
| ventricles | 82 |
| topics | 1,083 |

## Files here

| File | What it holds |
|---|---|
| `queries.json` | Every query, in Europe PMC form and as sent to PubMed, with its hit count. |
| `group_table.json` | Per region group: hits, records, and how many abstracts mention each signal. The signals are theta, gamma, beta, delta or slow waves, spindles, ripples, high-frequency oscillations, CSD, firing rate, bursts, waveforms, complex spikes, volume conduction, Neuropixels and silicon probes. |
| `top_by_group.json` | The 60 most cited records of every group and topic. |
| `signature_sentences.json` | For each region group, up to 40 abstract sentences, taken from the 400 most cited records, that name the region together with a frequency, rhythm, firing rate, spike width, CSD, sink, phase reversal or burst. These are raw candidates, not checked: many come from disease models or slices. |
| `orientation_sentences.json`, `orientations_ft_*.json` | Insertion angles. Abstracts almost never give them (the abstract pass found none once cochlear and ultrasound papers were filtered out), so a second pass reads the methods sections of open-access full texts in PubMed Central (`sg.litft`, see `PROBE_ORIENTATIONS.md`). |
| `dataset_mentions.json` | Records whose abstracts name a data archive (DANDI, figshare, Zenodo, GIN, CRCNS, OpenNeuro, the Allen Brain Observatory, the IBL) or say the data are openly available. These are a starting list for the census. |
| `REGION_SIGNATURES.md` | Curated notes: what a probe sees in each division and which Sexton Global features carry it, with harvested citations. |
| `PROBE_ORIENTATIONS.md` | Curated notes: how labs angle their probes, from the full-text pass and from the tracks in the public data. |

## Limits

- **Abstracts only.** A signature that sits only in a figure or a methods section is missed. The orientation pass is the exception: it reads methods sections.
- **Few preprints.** PubMed holds few of them, so the newest bioRxiv work, which includes most electrophysiology foundation models, is underrepresented.
- **Matches are not facts.** A record is in a group because its title or abstract names the region; it may only mention it in passing. Counts are search hits, not checked facts.

## How to rerun

These run on the VACC, from `code/`, through `slurm/cpu_job.sh`:

```
python -m sg.lit harvest pubmed    # about 4 minutes
python -m sg.lit summarize
python -m sg.litft harvest         # PubMed Central full texts
```
