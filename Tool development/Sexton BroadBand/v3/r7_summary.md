# Round 7 (size L) and the seed check

| Arm | IBL held out: within 1 / cell rows (step) | Allen held out | Mean | Five folds: full band within 1 / cell rows; LFP only |
|---|---|---|---|---|
| L | 41.0 / 22.4 (20000) | 66.4 / 62.5 (20000) | 53.7 | 72.1 / 56.5; 87.3 (5 folds) |
| L + reduced anchors | 44.7 / 23.5 (20000) | 69.3 / 60.9 (20000) | 57.0 | 70.3 / 52.7; 86.2 (5 folds) |
| L + reduced anchors + DANN | 46.2 / 27.6 (20000) | 67.6 / 60.2 (20000) | 56.9 | 70.7 / 52.0; 86.7 (5 folds) |

| Seed check (size S) | IBL held out | Allen held out | Mean |
|---|---|---|---|
| S base, seed 0 | 44.0 | 68.3 | 56.1 |
| S base, seed 1 | 44.6 | 67.7 | 56.1 |
| S + DANN, seed 0 | 46.3 | 67.2 | 56.7 |
| S + DANN, seed 1 | 43.8 | 67.8 | 55.8 |
