# What the lab wants to build (the vision your survey serves)

## The digital twin of the probe

The vision is a live 3D picture of where the probe is in the brain, kept honest by the recording.

1. **Descent: trace it live.**
   - As the probe goes down, the depth profiles update every 1–2 s.
   - The model marks each layer as it arrives on the shank:
     - the CA1 cell layer (ripple power and multi-unit activity peak);
     - the sharp-wave reversal;
     - the hippocampal fissure (theta amplitude maximum);
     - the dentate molecular layers (dentate-spike sinks);
     - the hilus.
   - The person types the manipulator readout at checkpoints. The twin moves the probe down its planned track
     between checkpoints and snaps it to the layers as they appear.
2. **Hold and fit: in-depth correction.**
   - The probe is held still and the recording runs "as long as needed". Today finding the spot takes 30 minutes with
     poor accuracy, so any convergence is a win.
   - A full placement then runs on that stretch: entry point, depth, tilts, size, and a cloud of possible probes.
   - The twin is updated, with how sure it is.
3. **Correct.** The twin says how far and in which direction to move to reach the target layer, then traces the move
   live again.

## The lab already has the placement algorithm (Sextant)

The lab's software, Jarvis, contains **Sextant**. It places a 64-contact H3 in the Allen mouse atlas (CCFv3, 10 µm) from a
recording alone:
- **Input**: every channel at 1250 Hz plus per-second, per-channel band powers. The bands are delta 1–4, theta 6–10,
  gamma 25–45 / 60–100 / 100–150 and ripple 120–180 Hz, plus multi-unit power (about 300–6000 Hz).
- **Detectors** (signals that mark a known layer):
  - ripple / theta peak and multi-unit peak: the CA1 cell layer;
  - sharp-wave reversal, radiatum sink and lacunosum-moleculare source;
  - theta amplitude maximum: the fissure;
  - dentate-spike sinks and source: the molecular layers and the hilus;
  - gamma maximum: the hilus;
  - multi-unit activity rising again below the hippocampus: the thalamus.
- **Fit**: every straight line the atlas allows near the craniotomy (AP −2.2, ML ±1.4 mm from bregma), scored by how
  well the atlas layers along it match the landmarks (method A) and by simulated depth profiles (method B). The result
  is the best probe and a cloud of plausible ones.
- **Cost**: about 1–3 minutes per recording on a cluster node once the per-second features exist. Computing the features
  from raw files takes about 30 s for a 30-minute recording.

**So the live system's receiver must produce the same per-second features from the stream:** a 1250 Hz copy of each
channel, band powers per second, multi-unit power per second, and the theta cross-spectrum per second.

## Pieces and where they run

```
 RIG PC (weak)                    RECEIVER (lab LAN; most likely the Z390 work PC)         LATER / HEAVY
 Cheetah 6.x  --stream-->  lucidify node: a small Python service                   VACC (UVM cluster):
 (sends only; nothing         - NetCom client (or file tail)                          batch Sextant fits,
  heavy runs here)            - ring buffer of the last N minutes, all 64 channels      long-window corrections
                              - every second: 1250 Hz copy, band powers, MUA, theta   (its remote-desktop service
                              - live landmark tracking during descent                 is an option for viewing,
                              - "hold and fit": runs Sextant on the stable window     not for live streaming)
                              - HTTP + WebSocket API, plus a light standalone 3D page
                              - writes depth checkpoints back as Cheetah events
                                          ^
                              Jarvis (full app, on the Z390 or the lab's laptop) talks to the node's API;
                              Jarvis is too heavy to run on the rig PC.
```

- **Receiver options**, to weigh in your report:
  - the Z390 work PC (the likely one);
  - the lab's laptop on the same LAN;
  - a small dedicated box on the rig's switch.
  
  The VACC is for batch work. It is unlikely to reach the rig live through the university firewall, so data would be
  pushed to it, not streamed.
- **The viewer is a standalone, light page** that only Chromium-class browsers open, on the receiver, never on the rig PC.
  Jarvis's 3D brain (Seahorse) may later embed the same view.
- **Recording while streaming.** If streaming turns out to compete with Cheetah's own writing, the person accepts
  streaming during the search and switching to normal recording once the spot is found.

## What the survey must settle

- Which route (NetCom, file tail, raw tap, or other) works here, its latency and its cost on the rig PC.
- Whether the stream works while acquiring but not recording.
- How a depth checkpoint gets into the record (a Cheetah event via NetCom, a typed annotation, or the receiver's own log).
- The real sampling rate, the channel map, whether the input is inverted, and the DSP filters on the CSCs (a live
  1250 Hz copy must match what the lab's offline features assume: wide-band CSCs, not already band-passed).
- The network path from the rig to the receiver: the adapter, firewall, ports and bandwidth.
