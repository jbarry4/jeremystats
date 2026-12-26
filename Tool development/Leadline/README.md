# Leadline

**Where is my probe?** Leadline reads an extracellular recording and tells you, contact by contact:

- **Leadline Brain**: the brain division and Allen region at each 40 µm of the shank, and the most likely track
  of the probe through the Allen Common Coordinate Framework (CCF);
- **Leadline Hippocampus**: the hippocampal layer at each contact where the shank crosses the hippocampus (CA1
  strata, the two dentate blades, hilus, CA3).

It needs only the recording, the probe layout and, if you have it, the craniotomy plan. It needs no histology, no
spike sorting and no tuning to your lab. Both models are frozen. They were trained on public recordings from awake
mice only.

A lead line is the weighted sounding line sailors used to find the depth. A plug of tallow in the lead brought up a
sample of the seabed. Depth plus sample, checked against the chart, told the navigator where the ship was. Leadline
does the same with a probe: it samples the physiology along the shank and checks it against the atlas.

## Install

```
pip install leadline                 # numpy, scipy, torch, h5py
pip install "leadline[formats]"      # adds neo, probeinterface and SpikeInterface for more formats and probes
leadline models --fetch <bundle URL> --sha256 <checksum>   # once: about 90 MB, into ~/.leadline/models
```

On a cluster without internet on the compute nodes, unpack the bundle once and set `LEADLINE_MODELS=/path/to/models`.
A container recipe is in `hpc/` (Apptainer and Docker).

## Use

Point-and-click: `leadline gui` opens a local page (served from this computer only). Give it the recording path,
the probe and the plan, then press **Check inputs** and **Read**.

Command line:

```
leadline check run_g0_t0.imec0.lf.bin                        # what Leadline sees: format, rate, length, probe
leadline read run_g0_t0.imec0.lf.bin --ap -2.0 --ml 1.6 --depth 3.8 --out results/m1
leadline read /data/m2 --probe cambridge-h3 --channel-order top-first --ap -2.2 --ml 1.4 --tip-dv 2.2
leadline read session.nwb --plan plan.json --out results/m3
leadline batch recordings.csv --out results/                 # many recordings; --index N for Slurm arrays
```

Python:

```python
import leadline
res = leadline.read('run_g0_t0.imec0.lf.bin', plan={'ap_mm': -2.0, 'ml_mm': 1.6, 'depth_mm': 3.8}, out='results/m1')
```

`leadline.read` also takes a `leadline.io.ArrayRecording` (an array already in memory) or a SpikeInterface
recording object, so it can sit inside an existing pipeline. See `examples/use_in_python.py`.

## Inputs

**Recordings** (`leadline formats`):

| Format | Reader | Probe geometry from the file |
|---|---|---|
| SpikeGLX `.lf.bin` / `.ap.bin` + `.meta` (Neuropixels 1.0, 2.0, NHP) | built in | yes (`snsGeomMap`, `snsShankMap` or the imro table) |
| Open Ephys binary (`structure.oebin`) and legacy `.continuous` | built in | Neuropixels: yes (`settings.xml`) |
| Neuralynx `.ncs` (a folder reads CSC1 to CSCn) | built in | no |
| NWB 2 (`ElectricalSeries`, LFP preferred) | built in (h5py) | yes (`rel_x`, `rel_y`) |
| `.npy`, raw `.dat` / `.bin` with a JSON sidecar or `--fs --n-channels --scale-uv` | built in | no |
| Intan, Blackrock, Plexon, Spike2, TDT, Axon, EDF, BrainVision, MCS | through neo | no |
| Any SpikeInterface recording (Python) | through SpikeInterface | yes, when attached |

Leadline reads the LF band when the file has one, and derives it from a wideband stream otherwise. It uses the spike
band when present. Both models were trained to work without the spike band.

**Probes** (`leadline probes`): Neuropixels 1.0 and 2.0 (single and four shanks), Cambridge NeuroTech H3,
NeuroNexus A1x16, A1x32, A4x8, A4x16 and Buzsaki 32 and 64, and `linear:N:PITCH[:SHANKS:SPACING]`. For any other
probe give a file:

- probeinterface JSON;
- Kilosort `chanMap.mat`;
- a CSV with `channel,x,y[,shank]`;
- a SpikeGLX `.meta` or an Open Ephys `settings.xml`;
- or `pi:<manufacturer>/<model>` (probeinterface's library).

Passive probes also need the channel order (`--channel-order top-first`, `tip-first`, or a file listing the contact
of each channel), because the wiring depends on the headstage adapter.

**Plan** (recommended): the craniotomy and insertion from bregma. Give `--ap`, `--ml` and either `--depth` (below
the brain surface, along the track) or `--tip-dv` (below bregma), plus optional `--ap-tilt` and `--ml-tilt`. You
can also give the tip, or tip and entry, in CCF µm from tools such as Pinpoint, HERBS, brainreg or SHARP-Track
(`--ccf-tip`, `--ccf-entry`). The plan is a soft prior: 500 µm and 5° by default, so the recording can move the
track away from it. Without a plan, the track search cannot tell the hemispheres apart, and it can confuse similar
laminar sequences, such as dorsal and ventral hippocampus.

## Outputs

In the output folder:

- `leadline_result.json`: everything, including the inputs, settings, model checksums and warnings;
- `channels.csv`: one row per channel with the division, region, layer, CCF coordinates on the best track,
  hippocampal layer and confidence;
- `channel_locations_shank<k>.json`: the IBL `channel_locations` format, for tools that read it;
- `report.html`: one page per recording with the calls along each shank.

## What to expect

Accuracy and its limits are given in the paper and `MODEL_CARD.md`, with the split, level and tolerance of every
number. In short (public recordings, 40 µm bins, 12 divisions plus fiber tracts, ventricles and outside the brain;
none of these numbers comes from the sealed test set, which has not been read yet):

- **Brain, with a plan off by about 500 µm:** the right division for about 81% of bins in held-out mice from
  laboratories seen in training, about 71% in an IBL laboratory never seen, and about 83% in the UCL laboratory
  never seen. Without a plan, about 76% and 60%. A better plan helps the track more than the labels: with a perfect
  plan, about 81%; with the tip 1 mm off, about 80%.
- **Short and sparse probes** read less well (network alone, before the track search): 0.64 mm spans about 71%,
  contacts 100 µm apart about 78%, LF band only on a 0.64 mm span about 65%.
- **Regions** at the Allen "Beryl" level are right for only about half of bins; they are a ranked suggestion.
- **Hippocampus:** layers within one contact of expert labels for about 82% of contacts in laboratories seen in
  training and 70 to 79% in laboratories held out (IBL's own annotators agree with each other 85.5% of the time).
- **Awake mouse only.** Anesthesia, other species and very young animals are outside what the models saw.

The calls are probabilities. Where a placement matters, check it against histology.

## License

To be chosen by the lab before release. The models were trained on public data whose own licenses (IBL, Allen
Institute, and the other sources listed in the paper) require attribution.
