# Round 6 on the unseen main-test labs (size S, 20k steps; probes like ours)

Within one contact (Viterbi path) / cell rows / physiology frame; mean of the last three evaluations; step of the last one.

| Arm | IBL held out | Allen held out | Mean within one contact |
|---|---|---|---|
| S + reduced anchors (the base) | 44.0 / 26.2 / 44.0 (136, step 20000) | 68.3 / 62.7 / 72.2 (300, step 20000) | 56.1 |
| S, no anchors | 41.1 / 20.1 / 41.1 (136, step 20000) | 67.7 / 62.2 / 70.5 (300, step 20000) | 54.4 |
| + 400 Hz low-pass for all | 43.0 / 22.5 / 43.0 (136, step 20000) | 66.9 / 59.9 / 70.3 (300, step 20000) | 55.0 |
| + contact-spacing re-sampling | 42.2 / 23.9 / 42.2 (136, step 20000) | 67.9 / 58.1 / 71.9 (300, step 20000) | 55.1 |
| + lab-blind trunk (DANN) | 46.3 / 29.2 / 46.3 (136, step 20000) | 67.2 / 59.8 / 71.1 (300, step 20000) | 56.7 |
| + low-pass, spacing, DANN together | 43.9 / 27.0 / 43.9 (136, step 20000) | 66.1 / 59.8 / 71.2 (300, step 20000) | 55.0 |
| + anchors off the ends, CA1-only crops | 42.0 / 21.7 / 42.0 (136, step 20000) | 68.7 / 61.0 / 70.9 (300, step 20000) | 55.4 |
| + layer labels only from atlas sets near their physiology | 46.0 / 39.5 / 46.0 (136, step 20000) | 62.4 / 58.7 / 66.4 (300, step 20000) | 54.2 |
| + wider hand-label targets | 42.3 / 20.4 / 42.3 (136, step 20000) | 67.7 / 63.1 / 69.8 (300, step 20000) | 55.0 |
| + limited-recording view | 41.4 / 20.8 / 41.4 (136, step 20000) | 68.6 / 60.0 / 71.2 (300, step 20000) | 55.0 |
| + 26 literature markers | 43.4 / 25.6 / 43.4 (136, step 20000) | 67.2 / 58.4 / 71.9 (300, step 20000) | 55.3 |
| - ICA, theta-gamma, waveforms, sorts | 40.9 / 23.0 / 40.9 (136, step 20000) | 65.9 / 62.1 / 68.5 (300, step 20000) | 53.4 |
| no anchors + limited view | 42.2 / 24.4 / 42.2 (136, step 20000) | 69.2 / 62.6 / 71.4 (300, step 20000) | 55.7 |
| no anchors + literature markers | 40.3 / 20.8 / 40.3 (136, step 20000) | 69.3 / 60.8 / 72.8 (300, step 20000) | 54.8 |
| no anchors + low-pass, spacing, DANN, limited view | 43.1 / 24.1 / 43.1 (136, step 20000) | 66.2 / 61.3 / 69.5 (300, step 20000) | 54.7 |
| no anchors - ICA, sorts and the rest | 39.1 / 21.3 / 39.1 (136, step 20000) | 67.7 / 61.4 / 69.7 (300, step 20000) | 53.4 |
