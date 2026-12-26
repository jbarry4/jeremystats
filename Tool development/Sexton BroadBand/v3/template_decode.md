# Decoding by matching the atlas (main test, five folds, probes like ours)

600 atlas tracks; within one contact / cell rows / physiology frame / best shift.

| Arm | Decoder | Full band (IBL, Allen VC) | LFP only (VBN, OpenScope, SHIELD) |
|---|---|---|---|
| r4_L_both_f | viterbi | 227: 72.2 / 56.4 / 55.4 / 78.7 | 635: 86.7 / 71.8 / 83.6 / 88.7 |
| r4_L_both_f | atlas_map | 227: 71.4 / 57.3 / 53.9 / 79.2 | 635: 85.1 / 78.0 / 82.0 / 87.4 |
| r4_L_both_f | atlas_soft | 227: 70.8 / 57.5 / 55.0 / 78.9 | 635: 79.9 / 72.1 / 77.8 / 81.8 |
| r1c_both_f | viterbi | 227: 71.5 / 55.5 / 55.2 / 78.1 | 635: 86.2 / 71.7 / 82.9 / 88.3 |
| r1c_both_f | atlas_map | 227: 70.9 / 57.1 / 54.0 / 78.6 | 635: 84.6 / 78.4 / 81.4 / 87.2 |
| r1c_both_f | atlas_soft | 227: 70.9 / 58.0 / 54.6 / 78.7 | 635: 79.4 / 72.0 / 77.2 / 81.6 |
