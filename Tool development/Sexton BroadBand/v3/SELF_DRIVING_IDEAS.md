# What self-driving cars do that probe localization can borrow (2026-12-15)

Written for the user, after: "look into how self driving cars are trained, and how they model their environment in
real time ... see if any principles can be used ... to improve our model/outcome/offline or live probe
localization."

A car and a probe have the same problem: a sensor moving through a world that is already mapped, noisy readings,
and a decision needed now, with a known cost of being wrong. The car's map is an HD road map; ours is the mouse atlas
(CCFv3 with the 10 um hippocampal laminae Seahorse already holds). The car's sensors are cameras and lidar; ours are
64 contacts of LFP, CSD and multiunit. The parallels below are ordered by how much they should help us.

## 1. Localize against the map with a Bayes filter (Monte Carlo localization)

**Cars:** the position is not read off one camera frame. A particle filter keeps many guesses of the car's pose,
moves them with the odometry (motion model), weights them by how well the sensors match the HD map at that pose
(measurement model, with the perception's own uncertainty in the likelihood), and resamples. The map also rules
guesses out (a car cannot be inside a building). The output is a pose with a confidence region, and the confidence
is checked against how ambiguous the map is there.

**Us, live and offline:** a guess = one straight probe track in the atlas (entry point, depth, tilts, stretch). Its
weight = how well the atlas layers along that track match Sexton's per-contact layer probabilities. The motion model
= the manipulator readout typed at checkpoints (descent), or "held still". Evidence from every new 2 s window
multiplies in. Tracks that leave the brain or cross the ventricle are ruled out. The result is the most likely
track plus a haze of plausible ones, exactly the PTEN-map picture, but updated live.
**Built into the localizer's stream mode** (a 1-D version along the planned track first: depth offset and
stretch; the full track search reuses `tools/pten_map.py`).

## 2. Fuse over time, and track the borders as objects

**Cars:** BEVFormer-style temporal fusion carries features from earlier frames forward instead of judging each frame
alone; objects are tracked with Kalman filters (state, velocity, covariance), so one bad frame does not move them.

**Us:** each 2 s window is one noisy reading. The live localizer keeps a running log-probability per contact and
layer (with a forgetting factor while the probe moves), and tracks the four borders that matter (CA1 pyramidale
centre, the fissure, the granule layer, the hilus) with a Kalman filter: constant position when held, the
manipulator's step when moved. The display shows each border with its uncertainty shrinking as evidence arrives.
**Built into the stream mode.** Offline, the same idea is a model that reads several windows at once (round 7
candidate).

## 3. Domain randomisation: make the training data look like every lab

**Cars:** perception trained on randomised simulation (lighting, textures, weather, sensor noise) transfers to real
roads (Tobin et al. 2017); the price is slower training.

**Us:** this is the user's own rule from today: high-quality recordings are modified to look like the limited ones.
Round 6 arm `--limited` (400 Hz low-pass, no spike band, no sort, thinned rows, common-average reference) joins
`--pitch-aug` (contact spacing re-sampled) and `--lowpass-all`. Next step, if these help: randomise more
(reference scheme, gain mismatch between contacts, bad contacts, line noise, filter shapes), and a physics
simulator of laminar LFP (current sources in each layer, volume conduction) for synthetic probes with known layers.

## 4. A data engine: shadow mode, triggers, auto-labelling

**Cars:** the next network runs silently beside the driver ("shadow mode"); where it disagrees with the human or
the production network, the clip is sent back; big offline models label it automatically; humans check the hard
cases; retrain; repeat.

**Us:**
- **Shadow mode at the rig:** while the person lowers the probe the usual way, the localizer runs live and logs its
  calls next to the typed depths and the final decision. Every session becomes a test case and a training
  candidate. **Built in: every stream session is saved with its full history.**
- **Triggers:** sessions where the model disagrees with the physiology markers, where the five fold models disagree
  with each other, or where the inputs look unlike training (the Ladybug case) are flagged for review.
- **Auto-labelling (offline teaches online):** the slow offline reading (size L, five models, every window, the
  atlas match) labels recordings for the fast live model (size S): distillation, as Tesla's offline labellers train
  the car's online network. Public unlabelled recordings first; our own recordings only with the user's say.
- **Human corrections:** the localizer lets an expert move a border and saves it with who and why. Whether such
  labels may train anything is the user's decision (the PTEN baselines never: they are score-only).

## 5. Know when you do not know

**Cars:** localization confidence is reported with the estimate and checked against the map's ambiguity; worst-case
error matters more than the average, because everything downstream trusts it.

**Us:** the localizer shows, per contact, the probability, the agreement of the fold models and of the physiology
markers, and an "out of its depth" flag when the recording's inputs fall outside the training range
(tools/input_audit.py's test). Scores on the main test should include the worst 10% of probes, not only the mean.

## 6. Two speeds of thinking, and a latency budget

**Cars:** a fast perception loop at frame rate, slower planning and map updates behind it; models are distilled and
quantised to fit the car's computer.

**Us:** live = size S (0.1 s per window on the lab PC) every 2 s; the size-L reading (1.1 s per window, five models)
runs behind it every 30 s and replaces the fast answer when it lands. The rig PC never computes (Lucidify's rule):
the receiver does.

## 7. Test in replay before the rig ("closed-loop simulation")

**Cars:** every new model is replayed through recorded drives and simulated scenarios before it reaches a car.

**Us:** the stream mode's replay is that simulator. Replaying the main-test development probes (IBL, Allen) through
the live engine gives a new metric: how good the localization is after 30 s, 60 s and 2 minutes of data, the
number that matters at the rig. **Built: `engine/stream.py` replays any recording, and the replay benchmark scores
it against labels where they exist.**

## Sources

- Monte Carlo localization: [Wikipedia](https://en.wikipedia.org/wiki/Monte_Carlo_localization); uncertainty-aware
  particle filter against HD maps: [uPLAM, arXiv 2402.05840](https://arxiv.org/pdf/2402.05840); sparse semantic HD
  map localization: [arXiv 1908.03274](https://arxiv.org/pdf/1908.03274).
- Temporal fusion: [BEVFormer, ECCV 2022](https://www.ecva.net/papers/eccv_2022/papers_ECCV/papers/136690001.pdf);
  [CVT-Occ, arXiv 2409.13430](https://arxiv.org/pdf/2409.13430).
- Domain randomization: [Tobin et al. 2017, arXiv 1703.06907](https://arxiv.org/abs/1703.06907v1); driving survey
  [arXiv 2305.01263](https://arxiv.org/pdf/2305.01263).
- Data engine and shadow mode: [IEEE Spectrum](https://spectrum.ieee.org/tesla-autopilot-data-deluge);
  [Arrow explainer](https://www.arrow.com/en/research-and-events/articles/autonomous-vehicle-training-and-teslas-data-engine-explained).
