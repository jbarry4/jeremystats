# Track comparison (last evaluation of every run)

## fold 0 (development mice)

| Arm | Run | Step | Fine-pitch tier A: within 1 (mean of last 3 evaluations) / within 50 um / cell rows | Pyramidale / granule bands | Tier B within 1: published / offset frame | Hold-out anchors, median um (anchor: um) |
|---|---|---|---|---|---|---|
| B baseline (round 1, both inputs) | r1c_both_f0 | 20000 | 86.7 (86.8) / 88.8 / 80.8 | 55.6 / 83.3 | 72.2 / 67.8 | A01 40, A02 80, A03 60, A04 80, A06 180, A07 100, A11 235, A12 55, A14 100, A15 80 |
| raw only (round 1) | r1c_raw_f0 | 20000 | 88.3 (88.5) / 89.8 / 90.1 | 66.7 / 88.9 | 73.2 / 68.7 | A01 40, A02 64, A03 60, A04 80, A06 200, A07 100, A11 260, A12 50, A14 80, A15 80 |
| features only (round 1) | r1c_feat_f0 | 20000 | 84.9 (85.4) / 86.8 / 83.0 | 55.6 / 83.3 | 72.2 / 67.9 | A01 40, A02 80, A03 60, A04 80, A06 180, A07 100, A11 250, A12 50, A14 100, A15 100 |
| A: atlas trains subfield/region only | trk_A_f0 | 20000 | 88.6 (88.6) / 90.5 / 86.3 | 44.4 / 77.8 | 47.5 / 46.7 | A01 40, A02 40, A03 80, A04 70, A06 200, A07 140, A11 185, A12 40, A14 60, A15 600 |
| anchors, ripple/sink held out | trk_anc_hoRip_f0 | 20000 | 84.0 (84.4) / 85.9 / 77.3 | 55.6 / 61.1 | 71.2 / 67.3 | A01 40, A02 60, A03 50, A14 100, A15 100 |
| anchors, theta/gamma held out | trk_anc_hoTheta_f0 | 20000 | 82.7 (82.8) / 84.7 / 68.8 | 44.4 / 33.3 | 70.3 / 66.5 | A02 42, A04 80, A06 200, A07 100, A14 40, A15 120 |
| anchors, reduced | trk_anc_reduced_f0 | 20000 | 82.8 (83.3) / 84.7 / 80.1 | 44.4 / 88.9 | 70.6 / 66.8 | A02 42, A06 180, A07 100, A11 250, A12 60, A14 60, A15 100 |
| per-probe slip (shift) | r2c_shift_f0 | 20000 | 85.9 (85.5) / 87.6 / 78.6 | 55.6 / 77.8 | 72.0 / 67.5 | A01 40, A02 80, A03 60, A04 80, A06 200, A07 100, A11 260, A12 65, A14 100, A15 100 |
| F: per-source offsets | trk_F_f0 | 20000 | 87.8 (87.8) / 89.7 / 84.0 | 66.7 / 88.9 | 69.3 / 71.1 | A01 40, A02 40, A03 60, A04 80, A06 200, A07 120, A11 180, A12 40, A14 40, A15 80 |
| F + slip | trk_Fs_f0 | 20000 | 85.5 (85.6) / 87.2 / 85.5 | 55.6 / 88.9 | 69.2 / 70.5 | A01 40, A02 60, A03 60, A04 80, A06 200, A07 120, A11 185, A12 50, A14 40, A15 80 |
| D: candidates + conventions (base of the fake test) | trk_D_f0 | 16000 | 88.0 (87.5) / 89.0 / 88.5 | 77.8 / 88.9 | 70.7 / 68.6 | A02 40, A03 60, A06 200, A07 120, A11 215, A12 48, A14 60, A15 80 |
| round 2: no CSD | r2c_nocsd_f0 | 20000 | 82.9 (83.3) / 84.6 / 83.8 | 55.6 / 88.9 | 72.4 / 67.8 | A01 40, A02 60, A03 60, A04 80, A06 180, A07 100, A11 275, A12 50, A14 85, A15 80 |
| round 2: fixed filterbank | r2c_fixedfb_f0 | 20000 | 88.0 (87.8) / 89.9 / 84.8 | 66.7 / 77.8 | 72.4 / 67.8 | A01 40, A02 60, A03 60, A04 80, A06 180, A07 100, A11 260, A12 60, A14 80, A15 80 |
| round 2: no landmark head | r2c_nolm_f0 | 20000 | 87.3 (87.1) / 88.2 / 84.9 | 66.7 / 88.9 | 72.0 / 67.7 | A01 40, A02 60, A03 60, A04 80, A06 200, A07 100, A11 250, A12 58, A14 100, A15 80 |
| round 2: no extra features | r2c_noextra_f0 | 20000 | 88.5 (87.6) / 90.4 / 88.7 | 44.4 / 88.9 | 72.6 / 68.3 | A01 40, A02 70, A03 60, A04 80, A06 190, A07 100, A11 260, A12 40, A14 85, A15 90 |
| round 2: features only + slip | r2c_featshift_f0 | 20000 | 87.5 (87.6) / 89.3 / 86.8 | 66.7 / 88.9 | 72.1 / 67.8 | A01 40, A02 80, A03 60, A04 80, A06 180, A07 100, A11 260, A12 70, A14 90, A15 100 |
| round 3: public pretraining, fine-tuned | r3c_ft_pub_f0 | 20000 | 85.6 (85.4) / 87.4 / 82.4 | 44.4 / 72.2 | 71.9 / 67.7 | A01 40, A02 60, A03 60, A04 80, A06 200, A07 100, A11 270, A12 55, A14 100, A15 120 |
| round 3: + our WT pretraining, fine-tuned | r3c_ft_all_f0 | 20000 | 86.6 (86.2) / 87.8 / 80.8 | 44.4 / 100.0 | 72.2 / 68.0 | A01 40, A02 50, A03 60, A04 80, A06 200, A07 100, A11 270, A12 60, A14 80, A15 100 |

## 000638 (Shuman) unseen

| Arm | Run | Step | Fine-pitch tier A: within 1 (mean of last 3 evaluations) / within 50 um / cell rows | Pyramidale / granule bands | Tier B within 1: published / offset frame | Hold-out anchors, median um (anchor: um) |
|---|---|---|---|---|---|---|
| B baseline | losoc_shuman_000638 | 20000 | 54.7 (52.8) / 62.1 / 59.6 | 70.0 / 0.0 | - / - | A01 66, A02 54, A03 127, A04 48, A06 181, A07 103, A11 42, A12 86 |
| F: per-source offsets | trk_F_loso_shuman | 20000 | 42.6 (42.2) / 49.3 / 39.7 | 60.0 / 0.0 | - / - | A01 43, A02 108, A03 90, A04 119, A06 115, A07 102, A11 85, A12 102 |
| anchors full | trk_E0_loso_shuman | 20000 | 40.0 (40.2) / 46.0 / 60.8 | 60.0 / 10.0 | - / - | A02 22 |
| anchors reduced | trk_Ered0_loso_shuman | 20000 | 51.7 (51.8) / 58.7 / 72.8 | 70.0 / 0.0 | - / - | A02 43, A06 207, A07 141, A11 41 |
| offsets + anchors full | trk_FE_loso_shuman | 20000 | 48.7 (48.4) / 54.2 / 66.9 | 20.0 / 40.0 | - / - | A02 43 |
| size M | r4_M_loso_shuman | 20000 | 50.7 (50.6) / 56.3 / 39.6 | 40.0 / 10.0 | - / - | A01 36, A02 43, A03 106, A04 114, A06 113, A07 121, A11 84, A12 37 |
| size M + anchors reduced | r4_MancRed_loso_shuman | 20000 | 50.6 (50.8) / 57.6 / 62.6 | 50.0 / 0.0 | - / - | A02 43, A06 119, A07 82, A11 20, A12 35 |
| size L | r4_L_loso_shuman | 20000 | 46.3 (46.5) / 53.6 / 49.1 | 50.0 / 0.0 | - / - | A01 73, A02 43, A03 116, A04 127, A06 112, A07 124, A11 37, A12 37 |
| size L + anchors reduced | r4_LancRed_loso_shuman | 20000 | 62.4 (62.5) / 68.8 / 72.4 | 60.0 / 10.0 | - / - | A02 43, A06 172, A07 87, A11 28, A12 84 |

## 000165 (Aery Jones) unseen

| Arm | Run | Step | Fine-pitch tier A: within 1 (mean of last 3 evaluations) / within 50 um / cell rows | Pyramidale / granule bands | Tier B within 1: published / offset frame | Hold-out anchors, median um (anchor: um) |
|---|---|---|---|---|---|---|
| B baseline | losoc_aeryjones2021_000165 | 20000 | 24.5 (24.2) / 24.5 / 28.1 | 4.2 / 0.0 | - / - | A01 40, A02 150, A03 100, A04 280, A06 100, A07 160, A11 540, A12 200 |
| F: per-source offsets | trk_F_loso_aery | 20000 | 31.5 (31.3) / 31.5 / 34.5 | 25.0 / 0.0 | - / - | A01 48, A02 50, A03 100, A04 100, A06 200, A07 130, A11 620, A12 400 |
| anchors full | trk_E0_loso_aery | 20000 | 33.9 (33.7) / 33.9 / 51.1 | 58.3 / 2.8 | - / - | A02 50 |
| anchors reduced | trk_Ered0_loso_aery | 20000 | 34.2 (34.4) / 34.2 / 49.6 | 54.2 / 0.0 | - / - | A02 100, A06 300, A07 0, A11 440, A12 200 |
| size M | r4_M_loso_aery | 20000 | 23.9 (23.9) / 23.9 / 23.3 | 12.5 / 0.0 | - / - | A01 60, A02 200, A03 100, A04 300, A06 200, A07 200, A11 500, A12 400 |
| size M + anchors reduced | r4_MancRed_loso_aery | 20000 | 39.6 (39.6) / 39.6 / 57.9 | 58.3 / 8.3 | - / - | A02 25, A06 200, A07 200, A11 680, A12 72 |
| size L | r4_L_loso_aery | 20000 | 28.9 (29.6) / 28.9 / 32.7 | 20.8 / 0.0 | - / - | A01 100, A02 250, A03 100, A04 300, A06 100, A07 200, A11 620, A12 400 |
| size L + anchors reduced | r4_LancRed_loso_aery | 20000 | 38.3 (38.7) / 38.3 / 53.0 | 54.2 / 0.0 | - / - | A02 50, A06 200, A07 200, A11 620, A12 400 |

## Five folds pooled (last evaluation of each fold)

| Arm | Folds done | Fine-pitch tier A probes | Within 1 / within 50 um / cell rows | Pyramidale / granule bands | Tier A, all pitches: within 1 | Tier B within 1 |
|---|---|---|---|---|---|---|
| round 1, both inputs (S, 5M parameters) | 0,1,2,3,4 | 34 | 86.6 / 87.9 / 84.6 | 61.8 / 67.9 | 90.7 | 74.2 |
| round 1, raw only | 0,1,2,3,4 | 34 | 83.3 / 85.1 / 79.8 | 58.8 / 75.0 | 89.3 | 74.6 |
| size M (d 384, 12 layers) | 0,1,2,3,4 | 34 | 86.8 / 87.9 / 88.4 | 64.7 / 71.4 | 90.2 | 74.4 |
| size L (d 768, 16 layers) | 0,1,2,3,4 | 34 | 88.8 / 89.8 / 91.9 | 73.5 / 73.2 | 90.7 | 74.4 |
| anchors reduced (S) | 0,1,2,3,4 | 34 | 85.0 / 86.1 / 88.5 | 55.9 / 62.5 | 89.6 | 73.5 |
| size M + anchors reduced | 0,1,2,3,4 | 34 | 85.0 / 86.1 / 82.8 | 67.6 / 85.7 | 90.3 | 73.9 |
| size L + anchors reduced | 0,1,2,3,4 | 34 | 87.1 / 88.0 / 81.9 | 70.6 / 83.9 | 90.8 | 73.9 |
| size XL (d 1024, 16 layers, 273M) | 0,1,2,3,4 | 34 | 87.4 / 88.6 / 85.8 | 61.8 / 69.6 | 90.6 | 74.7 |
