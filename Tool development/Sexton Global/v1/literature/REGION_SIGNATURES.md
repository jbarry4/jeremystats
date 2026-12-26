# What a probe sees in each part of the mouse brain

These are curated notes for Sexton Global v1, written 2026-12-25. They say what a shank's LFP, spikes and current source density look like in each brain division, and which of the 63 per-bin features carry that signature to the network.

Each statement is either:
- textbook electrophysiology, said plainly; or
- backed by a record from the PubMed harvest (`README.md`), cited by PMID.

Where the harvested abstract says it in so many words, the sentence is quoted. The model learns from the data, not from these notes. They exist so a person can check a call by eye and see why a call is easy or hard.

## The features, in one paragraph

Every 40 µm bin along the shank gets 63 numbers:

- **LF power.** Log power in 11 bands from 1 to 495 Hz, plus the total. Mains lines are cut out. Each band is computed three ways:
  - raw;
  - after subtracting the ring of bins 80 to 200 µm away (local);
  - as a second spatial difference over ±80 µm (CSD).
- **Spectral shape.** Two 30–95 Hz slopes and a theta peak ratio.
- **Correlations.** In three bands, the correlation with the bins 1, 2 and 4 steps above and below.
- **Theta reversal.** Two values: whether theta flips sign within ±400 µm.
- **AP band (4 values).** Noise, spike rate, the 90th percentile of spike amplitude, and a low-to-high power ratio.

None of these depends on where the recording starts or how long it is. The network reads them in a ±1.9 mm window along the shank, so a bin's call can draw on what lies above and below it.

## Volume conduction: the first caution

The LFP at a contact is not made only by the cells around it.

- **Laminar structures make large, far-reaching fields.** Cortex and the hippocampus are examples. Kajikawa and Schroeder showed that an LFP can be recorded far from where it is generated (["How local is the local field potential?"](https://pubmed.ncbi.nlm.nih.gov/22153379/), Neuron 2011). The spatial reach of the LFP depends on the correlation of the synaptic inputs (["Modeling the spatial reach of the LFP"](https://pubmed.ncbi.nlm.nih.gov/22153380/), Neuron 2011; [Herreras 2016](https://pubmed.ncbi.nlm.nih.gov/28018180/)).
- **Nuclei pick up their neighbors' rhythms.** Nuclei without layers (thalamus, striatum, most of the brainstem) make weak fields of their own, so their raw LFP is often their neighbors' theta or slow waves.

This is why Sexton Global also computes local and CSD versions of every band. Those keep what is made within a few hundred µm and remove what arrives from far away. Respiration-coupled and theta rhythms reach across the whole mouse brain ([Tort et al. 2018, PMID 29691421](https://pubmed.ncbi.nlm.nih.gov/29691421/)). In awake mouse barrel cortex, "delta band oscillation in spike and local field potential (LFP) activity ... is phase locked to respiration" ([PMID 24686563](https://pubmed.ncbi.nlm.nih.gov/24686563/)).

## Division by division

| Division | LFP | Spikes (AP band) | Features that carry it | Common confusions |
|---|---|---|---|---|
| **Outside the brain** (above the surface, in saline or agar) | No physiological rhythm. Broadband noise; mains, if not cut out. Neighbors correlate almost perfectly (one shared bath signal). | Noise only, no spikes. | Low AP rate and amplitude. Neighbor correlations near 1. Local and CSD power near zero. | Ventricles, large fiber tracts. |
| **Isocortex** | Layered. Slow waves and delta in deep layers when the animal is quiet; gamma bursts spatially confined in the layers. A thalamic input makes the earliest sinks in layer 4 and at the junction of layers 5 and 6 (CSD; ["the largest and earliest sinks were coextensive with the two known sites of thalamocortical terminals, layer IV and the junction of layers V and VI"](https://pubmed.ncbi.nlm.nih.gov/1870696/)). Layer-specific features of mouse V1: [PMID 30635232](https://pubmed.ncbi.nlm.nih.gov/30635232/). Laminar gamma: ["multiple gamma oscillators of varying frequency and location"](https://pubmed.ncbi.nlm.nih.gov/19038224/). | Dense. Layer 5 holds the largest units; broad and narrow spikes mix. CSD and spike waveforms are the classic way to find the layer: ["We used current source density analysis to determine laminar location and spike waveforms to discriminate putative excitatory and inhibitory units"](https://pubmed.ncbi.nlm.nih.gov/18650330/). | CSD bands, local gamma, AP amplitude (layer 5), neighbor correlation in the slow band. | Neighboring areas inside the isocortex: the layers look alike across areas, so the area is read mostly from position along the track (where the shank enters the hippocampus or the striatum below). |
| **Olfactory areas** | Respiration-locked slow rhythm. Beta and gamma in the bulb. Removing the bulb ["eliminates respiration-locked delta oscillations and delta-gamma phase-amplitude coupling"](https://pubmed.ncbi.nlm.nih.gov/24686563/) in cortex. | Mitral and tufted cells fire in time with the breath. | Delta and slow bands (local), gamma, the 30–95 Hz slope. | Ventral striatum and cortical subplate near the piriform cortex. |
| **Hippocampal formation** | Theta (6–10 Hz) dominates while the animal moves. Its phase reverses across CA1. Sharp-wave ripples (150–250 Hz) sit in the CA1 pyramidal layer at rest. Dentate spikes arise from the hilus. Theta depends on the medial septum (["Theta oscillations in the limbic system depend on the integrity of the medial septum"](https://pubmed.ncbi.nlm.nih.gov/25197052/)). A respiration-entrained rhythm has its ["highest amplitude at the dentate gyrus"](https://pubmed.ncbi.nlm.nih.gov/26740658/) (a rat study). | Pyramidal and granule layers are thin bands of dense spiking; the strata in between are quiet. | Theta peak ratio, the theta reversal features, the ripple band (185–295 Hz, local), AP rate peaks at the cell layers. | The thalamus below and the cortex above both carry hippocampal theta by volume conduction. Without the reversal and the local features, a call there sees theta and says hippocampus. |
| **Cortical subplate** (claustrum, endopiriform, basolateral amygdala) | Weak and mostly conducted from neighbors. Theta coupling between the lateral amygdala and the ACC during learning: [PMID 20190743](https://pubmed.ncbi.nlm.nih.gov/20190743/). | Sparse. | Local bands, AP rate. | Piriform cortex and striatum. |
| **Striatum** | Weak local fields; much of the raw LFP is cortical. | Medium spiny neurons fire rarely; fast-spiking and tonically active interneurons fire more. Overall the AP band is quiet for a grey region. | Low AP rate with normal noise; local LF power low against raw. | White matter (also quiet). Pallidum below. |
| **Pallidum** (GPe, GPi, medial septum, diagonal band, BNST) | Weak local fields. The medial septum paces hippocampal theta. | GPe neurons fire fast and tonically. PV and non-PV GPe neurons differ: non-PV cells have ["lower spontaneous firing rates"](https://pubmed.ncbi.nlm.nih.gov/24501350/). | AP rate and amplitude. | Striatum, internal capsule. |
| **Thalamus** | Spindles and delta during quiet states, driven with the reticular nucleus (["low-frequency oscillations (<4 Hz) that are modulated by inhibitory inputs from the thalamic reticular nucleus (TRN)"](https://pubmed.ncbi.nlm.nih.gov/26691833/)). Hippocampal theta arrives by conduction from above. | Relay neurons switch between tonic firing and low-threshold bursts. Mouse dLGN cells ["respond best to stimuli of approximately 4 Hz"](https://pubmed.ncbi.nlm.nih.gov/12944530/). The medial habenula's cholinergic neurons ["display spontaneous tonic firing of 2-10 Hz"](https://pubmed.ncbi.nlm.nih.gov/24082085/). | Local spindle band (10–15 Hz), AP rate, the drop of theta in the local and CSD signals below the hippocampus. | The hippocampus above (theta), the hypothalamus and midbrain around it. |
| **Hypothalamus** | Weak local fields. Gamma (30–90 Hz) in the lateral hypothalamus organizes food seeking: [PMID 28146472](https://pubmed.ncbi.nlm.nih.gov/28146472/). | Many small, slow-firing neurons. | AP rate, local gamma. | Thalamus, ventral striatum, amygdala. |
| **Midbrain** | Weak local fields. The superior colliculus is layered; bursts in its intermediate gray layer drive saccades ([PMID 21198984](https://pubmed.ncbi.nlm.nih.gov/21198984/)). | Varied. Dopamine neurons in VTA and SNc are slow with wide spikes. SNr GABA neurons are fast. Raphe serotonin neurons are slow. | AP rate and amplitude, AP low-to-high ratio (wide spikes put more power at low AP frequencies). | Thalamus above, pons behind. |
| **Pons and medulla** | Weak local fields. Respiratory and other rhythms. | Varied. | AP features. Position along the track (deep, behind the midbrain). | Each other, and the cerebellar nuclei. |
| **Cerebellum** | The cortex is layered. Purkinje cells fire simple spikes at high rates and complex spikes about once a second. Nuclear neurons ["have basal firing rates of 10-20 Hz"](https://pubmed.ncbi.nlm.nih.gov/12351719/). The inferior olive, which drives complex spikes, has subthreshold oscillations and 4–10 Hz rhythmic bursts under harmaline ([PMID 20498062](https://pubmed.ncbi.nlm.nih.gov/20498062/)). | Very high multi-unit activity in the Purkinje layer. | AP rate (highest in the brain), the high LF bands, local power. | The brainstem below. |
| **Fiber tracts** (corpus callosum, internal capsule, fimbria, alveus) | Conducted from neighbors only. | Few spikes, and those few are axonal. | Low AP rate, low local power. | Ventricles, striatum. |
| **Ventricles** | Conducted only. | None. | Like outside the brain, but between grey regions. | Fiber tracts. |

## Brain-wide context

- **The datasets.**
  - IBL's brain-wide map: ["A brain-wide map of neural activity during complex behaviour"](https://pubmed.ncbi.nlm.nih.gov/40903598/), Nature 2025.
  - Steinmetz et al.: ["Distributed coding of choice, action and engagement across the mouse brain"](https://pubmed.ncbi.nlm.nih.gov/31776518/), Nature 2019.
  - The Neuropixels probe itself: ["Fully integrated silicon probes for high-density recording of neural activity"](https://pubmed.ncbi.nlm.nih.gov/29120427/), Nature 2017.
- **Ripples are seen brain-wide.** Brain-wide interactions during hippocampal sharp-wave ripples: [PMID 35561219](https://pubmed.ncbi.nlm.nih.gov/35561219/). Ripple-band power far from CA1 can be real coupling, not only conduction.
- **How IBL's labels were made.** IBL places each channel by histology aligned to ephys features: ["Accurate Localization of Linear Probe Electrode Arrays across Multiple Brains"](https://pubmed.ncbi.nlm.nih.gov/34697075/), eNeuro 2021.
- **The labels carry error.** Every source's labels have error of their own. v5 measured the depth frame of each source against its own physiology (v5 README). Sexton Global uses v3's pre-registered shifts and smooths its targets by each source's label error.

## What this means for the calls

- **Easy calls** have a signature of their own:
  - the hippocampus (theta reversal, ripples, thin cell layers);
  - the isocortex as a whole (layers, CSD);
  - the cerebellar cortex (very high spike rates);
  - outside the brain (no physiology, near-perfect neighbor correlation).
- **Hard calls** come from regions with no local field of their own, whose spikes vary from cell to cell. That is most of the thalamus, hypothalamus, midbrain and hindbrain. There the network leans on where the bin sits on the track: what is above it, how far down it is, where the hippocampus or the cortex ends. This is also why the track search helps: a straight line through the atlas must pass the regions in a possible order.
- **Area within the isocortex** (VISp against VISl, MOp against SSp) is not visible in these features. The track search places it from the line, not from the bins.
